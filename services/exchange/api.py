"""Single writer for the local HBR session, including idempotent HTTP results."""

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import Lock

from domain import MAX_IDS, MAX_SEQUENCE, Action, Balance
from engine import Failure, Reference, Rejected, State, transition
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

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


app = FastAPI()
writer = Lock()
kernel = Reference()
session = initial()
receipts: dict[str, Receipt] = {}


@app.exception_handler(RequestValidationError)
async def malformed(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]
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
    global session
    with writer:
        session = initial()
        receipts.clear()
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
        if len(receipts) >= MAX_IDS:
            return JSONResponse(
                {
                    "code": "ID_LIMIT",
                    "detail": "Command ID limit reached. Reset to start again.",
                },
                status_code=409,
            )
        try:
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
