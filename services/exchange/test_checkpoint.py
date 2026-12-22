from dataclasses import replace

import pytest
from agents import Event, Scenario
from checkpoint import Checkpoint, journal, state_hash
from simulation import Session
from test_simulation import order, run


@pytest.mark.parametrize("tick", [0, 119, 659, 660, 661, 719, 720, 779])
def test_continuation(tick):
    s = Session(Scenario(events=[Event(tick=695, kind="rates up")]))
    s.submit(order("mine", "buy", 1))
    s.submit(order("poor", "buy", 1000000, 1000))
    run(s, tick)
    point = Checkpoint.capture(s)
    other = point.restore(journal(s))
    assert point.sha == state_hash(other)
    assert other.book == s.book and other.receipts == s.receipts
    assert other.submit(order("poor", "buy", 1000000, 1000))["kind"] == "rejected"
    run(s)
    run(other)
    assert s.book == other.book and s.events == other.events
    assert state_hash(s) == state_hash(other)
    other.events[0]["kind"] = "changed"
    assert s.events[0]["kind"] == "open"


def test_integrity():
    s = run(Session(Scenario()), 70)
    p = Checkpoint.capture(s)
    with pytest.raises(ValueError, match="Checkpoint"):
        replace(p, sha="bad").restore(journal(s))
    s.events[0]["tick"] = 2
    with pytest.raises(ValueError, match="Journal"):
        p.restore(journal(s))


def test_wall_clock_and_presentation_are_excluded():
    s = run(Session(Scenario()), 180)
    expected = state_hash(s)
    s.running = True
    s.speed = 20
    assert state_hash(s) == expected
    s.agents["noise-1"].random.random()
    assert state_hash(s) != expected


def test_decompression_limits_and_trailing_data():
    import zlib

    s = Session(Scenario())
    point = Checkpoint.capture(s)
    for raw in (
        b"broken",
        point.data[:-1],
        point.data + b"extra",
        zlib.compress(b" " * (2**21 + 1)),
    ):
        with pytest.raises(ValueError):
            replace(point, data=raw).restore(journal(s))
