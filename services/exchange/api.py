"""Single writer for the local HBR session, including idempotent HTTP results."""

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock
from typing import Literal

from agents import Scenario
from domain import MAX_IDS, MAX_SEQUENCE, Action, Balance
from engine import Failure, Reference, Rejected, State, transition
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from live import market, router
from local_only import LocalOnly
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict
from rattle import Compare, Process, Rattle
from simulation import Session

from verification.rattle import evidence

fixture = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/ten-shares.json").read_text()
)


def initial():
    return State(
        {name: Balance(*values) for name, values in fixture["initial"].items()}
    )


def snapshot(state: State):
    cash, shares = state.totals()
    commands = [c.model_dump(exclude_defaults=True) for c in state.commands]
    return {
        "schemaVersion": fixture["schemaVersion"],
        "symbol": fixture["symbol"],
        "referenceCents": fixture["referenceCents"],
        "example": fixture["commands"],
        "manual": commands != fixture["commands"][: state.sequence],
        "accounts": {key: asdict(balance) for key, balance in state.accounts.items()},
        "orders": {
            key: dict(
                **o.limit.model_dump(),
                arrival=o.arrival,
                remaining=o.remaining,
                filled=o.filled,
                cancelled=o.cancelled,
                closeReason=o.closeReason,
            )
            for key, o in state.orders.items()
        },
        "commands": commands,
        "sequence": state.sequence,
        "volume": state.volume,
        "fills": state.fills,
        "ledger": state.ledger,
        "cash": cash,
        "shares": shares,
    }


@dataclass(frozen=True)
class Receipt:
    command: Action
    result: State | dict

    def response(self):
        if isinstance(self.result, State):
            return snapshot(self.result)
        return JSONResponse(self.result, status_code=409)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(market.clock())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        with market.lock:
            market.session.running = False
            if market.child:
                market.child.close()
        if process:
            process.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(LocalOnly)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["127.0.0.1", "localhost", "testserver"],
    www_redirect=False,
)
app.include_router(router)
writer = Lock()
kernel = Reference()
mode = "reference"
process = None
frozen = None
session = initial()
receipts: dict[str, Receipt] = {}


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["reference", "compare", "rattle"]


def status():
    return {
        "mode": mode,
        "unavailable": evidence.unavailable(),
        "frozen": frozen,
        "locked": bool(receipts),
        "rattle": evidence.summary("rattle"),
        "model": evidence.summary("model"),
    }


def make_kernel(selected):
    candidate, child = Reference(), None
    if selected != "reference":
        reason = evidence.unavailable()
        if reason:
            raise Failure("kernel.process", "current local build", reason)
        child = Process(evidence.BINARY)
        candidate = Rattle(child)
        if selected == "compare":
            candidate = Compare(candidate)
        try:
            # Verify the wire version and a partial fill before changing session mode.
            if candidate.fill(3, 7) != 3:
                raise Failure("kernel.probe", 3, "invalid fill")
        except Exception:
            child.close()
            raise
    return candidate, child


def activate(selected):
    global mode, process, kernel, frozen
    candidate, child = make_kernel(selected)
    if process:
        process.close()
    mode, process, kernel, frozen = selected, child, candidate, None


@app.get("/api/kernel")
def read_kernel(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with writer:
        return status()


@app.post("/api/kernel")
def choose(selection: Selection):
    with writer:
        if receipts:
            return JSONResponse(
                {"code": "SESSION_ACTIVE", "detail": "Reset before changing kernels."},
                status_code=409,
            )
        try:
            activate(selection.mode)
        except Failure as exc:
            return JSONResponse(
                {"code": "KERNEL_UNAVAILABLE", "detail": str(exc), "trace": exc.trace},
                status_code=503,
            )
        return status()


@app.exception_handler(RequestValidationError)
async def malformed(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]
    if request.url.path == "/api/market":
        return JSONResponse(
            {
                "code": "INVALID_SCENARIO",
                "detail": error["msg"],
                "trace": {"field": ".".join(map(str, error["loc"]))},
            },
            status_code=422,
        )
    return JSONResponse(
        {
            "code": "INVALID_COMMAND",
            "detail": "Invalid command.",
            "trace": {
                "field": ".".join(map(str, error["loc"])),
                "reason": error["type"],
            },
        },
        status_code=422,
    )


@app.get("/api/snapshot")
def read(response: Response):
    response.headers["Cache-Control"] = "no-store"
    with writer:
        return snapshot(session)


@app.post("/api/reset")
def reset():
    global session, frozen
    with writer:
        session = initial()
        receipts.clear()
        if mode != "reference":
            try:
                activate(mode)
            except Failure as exc:
                # The book was reset. Remain in the requested mode, visibly blocked.
                frozen = exc.trace
        return snapshot(session)


@app.post("/api/commands")
def submit(cmd: Action, response: Response):
    global session
    with writer:
        prior = receipts.get(cmd.id)
        if prior:
            if prior.command != cmd:
                return JSONResponse(
                    {
                        "code": "COMMAND_CONFLICT",
                        "detail": "Command ID already used for a different request.",
                    },
                    status_code=409,
                )
            response.headers["X-Command-Retry"] = "true"
            return prior.response()
        if frozen:
            return JSONResponse(
                {
                    "code": "KERNEL_FROZEN",
                    "detail": "Kernel frozen. Reset to retry.",
                    "trace": frozen,
                },
                status_code=503,
            )
        if len(receipts) >= MAX_IDS:
            return JSONResponse(
                {
                    "code": "ID_LIMIT",
                    "detail": "Command ID limit reached. Reset to start again.",
                },
                status_code=409,
            )
        try:
            if process and process.child.poll() is not None:
                raise Failure("kernel.process", "running", "exited")
            candidate = transition(session, cmd, kernel)
            result = snapshot(candidate)
        except Rejected as exc:
            refusal = Receipt(cmd, {"code": exc.code, "detail": str(exc)})
            receipts[cmd.id] = refusal
            return refusal.response()
        except Exception as exc:
            logging.getLogger(__name__).exception("Aborted HBR command %s", cmd.id)
            # No receipt for an interrupted transition. The same command may retry.
            trace = {"command": cmd.id, "order": cmd.order}
            if session.sequence < MAX_SEQUENCE:
                trace["sequence"] = session.sequence + 1
            if isinstance(exc, Failure):
                trace.update(exc.trace)
            else:
                trace["field"] = "transition"
                trace["reason"] = type(exc).__name__
            if mode != "reference":
                return freeze(trace)
            return JSONResponse(
                {
                    "code": "INVARIANT_FAILED"
                    if isinstance(exc, Failure)
                    else "INTERRUPTED",
                    "detail": "Command aborted. No changes committed.",
                    "trace": trace,
                },
                status_code=500,
            )
        receipts[cmd.id] = Receipt(cmd, candidate)
        session = candidate
        return result


def freeze(trace):
    global frozen
    frozen = trace
    if process:
        process.close()
    return JSONResponse(
        {
            "code": "KERNEL_FROZEN",
            "detail": "Command aborted. Kernel frozen until reset.",
            "trace": trace,
        },
        status_code=503,
    )


@app.post("/api/market")
def create_market(config: Scenario):
    with writer, market.lock:
        child = None
        try:
            selected, child = make_kernel(mode)
            session = Session(config, selected)
        except Exception as exc:
            logging.getLogger(__name__).exception("Market initialization aborted")
            if child:
                child.close()
            return JSONResponse({"detail": str(exc)}, status_code=503)
        market.install(session, mode, child)
        return JSONResponse(market.frame())
