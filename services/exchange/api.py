import json
from dataclasses import asdict
from pathlib import Path
from threading import Lock

from engine import Action, Balance, Reference, Rejected, State, transition
from fastapi import FastAPI, HTTPException, Response

fixture = json.loads(
    (Path(__file__).resolve().parents[2] / "contracts/ten-shares.json").read_text()
)


def initial():
    return State(
        {name: Balance(*values) for name, values in fixture["initial"].items()}
    )


def snapshot(state: State):
    cash, shares = state.totals()
    return {
        "schemaVersion": fixture["schemaVersion"],
        "symbol": fixture["symbol"],
        "referenceCents": fixture["referenceCents"],
        "example": fixture["commands"],
        "manual": [c.model_dump(exclude_defaults=True) for c in state.commands]
        != fixture["commands"][: len(state.commands)],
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
        "commands": [c.model_dump(exclude_defaults=True) for c in state.commands],
        "sequence": state.sequence,
        "volume": state.volume,
        "fills": state.fills,
        "ledger": state.ledger,
        "cash": cash,
        "shares": shares,
    }


app = FastAPI()
writer = Lock()
kernel = Reference()
session = initial()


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
        return snapshot(session)


@app.post("/api/commands")
def submit(cmd: Action):
    global session
    with writer:
        try:
            session = transition(session, cmd, kernel)
        except Rejected as exc:
            raise HTTPException(409, str(exc)) from exc
        return snapshot(session)
