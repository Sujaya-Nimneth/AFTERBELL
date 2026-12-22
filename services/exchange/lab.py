"""Disposable counterfactuals. No live session, kernel registration or write endpoint."""

from copy import deepcopy
from dataclasses import replace
from typing import Literal

from api import fixture, initial, snapshot
from domain import Action
from engine import (
    Failure,
    Order,
    Reference,
    check,
    reconcile,
    reservation,
    settle,
    transition,
)
from fastapi import APIRouter
from pydantic import TypeAdapter

from verification.rattle import evidence

router = APIRouter()
Fault = Literal["shares", "cash", "priority", "partial", "release", "negative"]
RULES = {
    "shares": (
        "Buyer receives exactly the filled quantity",
        "P2",
        "settle · buyer_credit",
        "Δ free shares = fill",
    ),
    "cash": (
        "Seller receives the execution value",
        "P2",
        "settle · transfers",
        "Δ free cash = fill × execution price",
    ),
    "priority": (
        "Earlier equal-price ask wins",
        "P3",
        "first · fifo",
        "maker arrival = earliest eligible arrival",
    ),
    "partial": (
        "Partial fills preserve order size",
        "P1",
        "fill_law",
        "filled + cancelled + open = submitted",
    ),
    "release": (
        "Cancel returns the entire outstanding hold",
        "P4",
        "release · bid_balance",
        "held cash = sum of open bid obligations",
    ),
    "negative": (
        "Reserved shares cannot be negative",
        "P2",
        "settlement",
        "seller held shares ≥ 0",
    ),
}


def sequence(fault):
    commands = fixture["commands"]
    if fault == "priority":
        # Split S's ten into two equal-price asks, then take only one.
        ask, bid = commands[:2]
        commands = [
            dict(ask, qty=5),
            dict(ask, id="c2", order="s2", qty=5),
            dict(bid, id="c3", qty=5),
        ]
    return [TypeAdapter(Action).validate_python(row) for row in commands]


def propose(before, cmd, fault):
    """Stage a private proposal. Never insert it in a session or reuse it as input."""
    if fault == "priority":
        candidate = before.stage(cmd)
        incoming = Order(cmd, candidate.sequence, cmd.qty)
        candidate.orders[cmd.order] = incoming
        candidate.post(cmd.order, reservation(cmd, cmd.qty), "Reserve")
        # Deliberately skip the queue head. The two asks have the same price.
        _, arrival, key = candidate.asks.pop()
        settle(candidate, before.orders[key], incoming, Reference())
        return candidate, ("maker.arrival", before.asks[0][1], arrival)

    candidate = transition(before, cmd, Reference())
    order = candidate.orders[cmd.order]
    if fault == "partial":
        # Count the original request as filled but leave the remainder open.
        candidate.orders[cmd.order] = replace(order, filled=cmd.qty)
        return candidate, (cmd.order + ".filled", order.filled, cmd.qty)

    def change(reason, field, value):
        # Posting dictionaries in the shared prefix are append-only.
        index = next(
            i
            for i in range(len(before.ledger), len(candidate.ledger))
            if candidate.ledger[i]["reason"] == reason
        )
        entry = candidate.ledger[index].copy()
        candidate.ledger[index] = entry
        name = entry["owner"]
        old = entry[field]
        entry[field] = value
        b = candidate.accounts[name]
        candidate.accounts[name] = replace(
            b, **{field: getattr(b, field) + value - old}
        )
        return (name + "." + field, old, value)

    if fault == "shares":
        delta = change("Buy", "freeShares", cmd.qty)
    elif fault == "cash":
        fill = candidate.fills[-1]
        delta = change("Sell", "freeCash", fill["qty"] * cmd.limitCents)
    elif fault == "negative":
        delta = change("Sell", "heldShares", -cmd.qty)
    else:
        # Close the bid without posting either side of the release.
        delta = change("Release", "heldCash", 0)
        change("Release", "freeCash", 0)
    return candidate, delta


def inspect_candidate(candidate, delta):
    errors = []
    for validate in (lambda: check(*delta), lambda: reconcile(candidate)):
        try:
            validate()
        except Failure as exc:
            errors.append(exc.trace)
    if not errors:
        raise RuntimeError("Fault failed to diverge")
    return errors


def display(state):
    # snapshot() correctly refuses negative balances. Serialize those separately.
    balances = list(state.accounts.values())
    return {
        "sequence": state.sequence,
        "commands": [c.model_dump() for c in state.commands],
        "accounts": {k: vars(v) for k, v in state.accounts.items()},
        "orders": {
            key: {
                **o.limit.model_dump(),
                **{k: v for k, v in vars(o).items() if k != "limit"},
            }
            for key, o in state.orders.items()
        },
        "fills": state.fills,
        "ledger": state.ledger,
        "shares": sum(b.freeShares + b.heldShares for b in balances),
        "cash": sum(b.freeCash + b.heldCash for b in balances),
    }


def proof():
    summary = evidence.summary("rattle")
    folder = evidence.OUTPUT if summary["origin"] == "Local" else evidence.ARCHIVE
    report = evidence.read("rattle", folder) or {}
    details = {}
    for name, target in report.get("targets", {}).items():
        diagnostic = target.get("diagnostic", "")
        outcome = target["outcome"]
        if outcome == "Stale":
            result = "Stale evidence"
        elif "timed out" in diagnostic.lower() or "timeout" in diagnostic.lower():
            result = "Timeout"
        elif (
            name in ("program", "mutation")
            and (outcome == "Failed" or (name == "mutation" and outcome == "Passed"))
            and "The hypotheses hold, and the goal fails" in diagnostic
        ):
            result = "Counterexample"
        elif name == "mutation" and outcome == "Passed":
            result = "Unresolved obligation"
        elif outcome == "Failed":
            result = (
                "Unresolved obligation"
                if "goal " in diagnostic
                else "Verification failure"
            )
        else:
            result = outcome
        details[name] = {
            "result": result,
            "diagnostic": diagnostic,
            "obligation": target.get("obligation"),
        }
    return dict(
        **summary,
        details=details,
        assumptions=evidence.ASSUMPTIONS,
        model=evidence.summary("model"),
    )


@router.get("/api/lab/{fault}")
def experiment(fault: Fault):
    correct = initial()
    frames = [{"left": snapshot(correct), "right": snapshot(correct)}]
    trigger = "c4" if fault == "release" else "c3"
    rejected = None
    for cmd in sequence(fault):
        before = correct
        correct = transition(before, cmd, Reference())
        if cmd.id == trigger:
            bad, delta = propose(deepcopy(before), cmd, fault)
            errors = inspect_candidate(bad, delta)
            rejected = display(bad) if fault == "negative" else snapshot(bad)
        frames.append(
            {"left": snapshot(correct), "right": rejected or snapshot(correct)}
        )
    first = next(i for i, pair in enumerate(frames) if pair["left"] != pair["right"])
    rule, target, function, equation = RULES[fault]
    return {
        "frames": frames,
        "first": first,
        "errors": errors,
        "rule": rule,
        "target": target,
        "function": function,
        "equation": equation,
        "proof": proof(),
    }
