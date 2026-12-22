"""Protocol faults and atomicity only. No test double supplies proof evidence."""

import select
import sys
from copy import deepcopy
from dataclasses import replace

import pytest
from api import fixture, initial
from domain import MAX_PRICE, MAX_QTY, Action
from engine import Failure, Reference, transition
from pydantic import TypeAdapter
from rattle import Compare, Process, Rattle

parse = TypeAdapter(Action).validate_python


@pytest.fixture
def child(tmp_path):
    children = []

    def create(body):
        # Only for transport fault injection. Never a substitute kernel.
        path = tmp_path / "fault"
        path.write_text(
            f"#!{sys.executable}\nimport os, struct, time\n"
            "os.write(1, b'R')\n"
            "frame = os.read(0, 32)\n" + body + "\n"
        )
        path.chmod(0o700)
        process = Process(path, timeout=0.5)
        children.append(process)
        # Isolate interpreter startup from the fault under test. Consume the
        # fixture-only ready byte before sending the first protocol frame.
        stream = process.child.stdout
        assert select.select([stream], [], [], 5)[0], "Fault fixture did not start"
        assert stream.read(1) == b"R"
        return process

    yield create
    for process in children:
        process.close()


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("time.sleep(5)", "timeout"),
        ("os.write(1, b'bad')", "kernel.response"),
        ("os.write(1, bytes(53))", "kernel.bytes"),
        ("os.write(1, bytes(52))", "kernel.header"),
        ("os.write(1, frame[:8] + bytes(44))", "kernel.header"),
        ("os.write(1, frame[:12] + bytes(40))", "fill.qty"),
        ("os.write(1, frame[:12] + bytes([1])*40)", "fill.padding"),
        (
            "os.write(1, frame[:12] + struct.pack('<5Q', 2**64-1,0,0,0,0))",
            "18446744073709551615",
        ),
    ],
)
def test_bad_reply(child, body, reason):
    kernel = Compare(Rattle(child(body)))
    with pytest.raises(Failure, match=reason) as exc:
        kernel.fill(3, 7)
    assert exc.value.trace["inputs"] == (3, 7)
    with pytest.raises(Failure) as frozen:
        kernel.fill(2, 2)
    assert frozen.value is exc.value


def test_unavailable(tmp_path):
    with pytest.raises(Failure, match="unavailable"):
        Process(tmp_path / "absent")


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("fill", (False, 1)),
        ("fill", (1, MAX_QTY + 1)),
        ("settle", (4, 1, 1, 3)),
        ("settle", (3, 8, 7, 7)),
        ("settle", (0, 1, 1, 1)),
        ("settle", (1, 1, MAX_PRICE + 1, 1)),
        ("first", (0, 1, 1, 2, 2)),
        ("first", (True, 1, 1, 2, 1)),
        ("first", (True, 1, 1, 2, 1025)),
        ("release", (False, -1, 1)),
        ("release", (True, 1, 2**64)),
        ("release", (True, 1.0, 1)),
    ],
)
def test_reject_before_io(method, args):
    with pytest.raises(Failure):
        getattr(Rattle(None), method)(*args)


class RequestedCredit(Reference):
    def settle(self, qty, price, limit, requested):
        buy, sell = super().settle(qty, price, limit, requested)
        return replace(buy, freeShares=requested), sell


def test_c3_mismatch_freezes_first_field_before_any_posting():
    state = initial()
    kernel = Compare(RequestedCredit())
    c1, c2, c3, _ = map(parse, fixture["commands"])
    state = transition(transition(state, c1, kernel), c2, kernel)
    before = deepcopy(state)
    with pytest.raises(Failure) as err:
        transition(state, c3, kernel)
    trace = err.value.trace
    assert trace["field"] == "buyer.freeShares"
    assert trace["inputs"] == (3, 10000, 10100, 7)
    assert trace["reference"]["buyer.freeShares"] == 3
    assert trace["candidate"]["buyer.freeShares"] == 7
    assert state == before
    assert state.totals() == (200000, 10)
    assert state.totals()[1] + trace["actual"] - trace["expected"] == 14


@pytest.mark.parametrize(
    ("operation", "args", "reply", "field"),
    [
        (
            "settle",
            (3, 10_000, 10_100, 7),
            (300, 30_300, 7, 30_000, 3),
            "buyer.freeShares",
        ),
        ("settle", (1, 1, 1, 1), (0, 1, 1, 2**64 - 1, 1), "seller.freeCash"),
        ("first", (True, 1, 1, 2, 2), (2, 0, 0, 0, 0), "priority.first"),
        ("first", (False, 1, 2, 1, 1), (1, 0, 0, 0, 0), "priority.first"),
        ("release", (True, 4, 10_100), (40_400, 0, 4, 0, 0), "release.remaining"),
        ("release", (False, 0, 1), (0, 1, 0, 0, 0), "release.freeShares"),
    ],
)
def test_unsound_responses_freeze_before_another_decision(
    child, operation, args, reply, field
):
    process = child(f"os.write(1, frame[:12] + struct.pack('<5Q', *{reply}))")
    compare = Compare(Rattle(process))
    with pytest.raises(Failure) as err:
        getattr(compare, operation)(*args)
    assert err.value.trace["field"] == field
    assert err.value.trace["inputs"] == args
    with pytest.raises(Failure) as frozen:
        compare.fill(1, 1)
    assert frozen.value is err.value
    assert process.serial == 1
