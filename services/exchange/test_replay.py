import pytest
from checkpoint import state_hash
from domain import Cancel
from replay import Fork, Input, Recipe, Recording, inspect
from simulation import Session
from test_simulation import order, run


@pytest.fixture(scope="module")
def base():
    return Recording.record(Recipe())


def test_rewind(base):
    live = Session(base.recipe.config)
    for tick in (0, 22, 60, 179, 600, 659, 660, 661, 719, 720, 780):
        run(live, tick)
        replay = base.seek(tick)
        assert replay.snapshot() == live.snapshot()
        assert replay.book == live.book
        assert state_hash(replay) == state_hash(live)
    for n in [757, 758, 759]:
        s = base.seek(660, n)
        assert len(s.events) == 759 and s.halted
        assert s.book.fills[-1]["id"] == "t181"
        assert s.book.accounts["institution-1"].heldShares == 0
    assert base.seek(660, 756).book == s.book
    assert not base.seek(659).halted
    assert base.seek(0, 1).book.sequence == 0
    assert base.seek(0, 2).book.sequence == 1


def test_no_change_and_independence(base):
    for seq in [0, 757]:
        other = base.branch(Fork(tick=660, after=seq))
        assert other.points == base.points and other.log == base.log
        other.events[0]["kind"] = "x"
        other.recipe.config.mix["maker"] = 0
        assert base.recipe.config.mix["maker"] == 4 and base.events[0]["kind"] == "open"


@pytest.mark.parametrize(
    "kind",
    [
        "halt off",
        "halt on",
        "prevent sales",
        "remove shock",
        "maker size",
        "risk",
        "rates up",
        "earnings beat",
    ],
)
def test_interventions(base, kind):
    f = Fork(tick=659, change=kind, amount=12)
    other = base.branch(f)
    assert other.log == Recording.record(other.recipe).log
    assert other.seek(658).book == base.seek(658).book
    s = other.seek(660)
    if kind == "halt off":
        assert not s.halted and inspect(other.seek(780))["halts"] == 0
        assert inspect(base.seek(780))["haltSeconds"] == 60
    if kind == "halt on":
        assert s.halted
    if kind == "prevent sales":
        assert not any(e.get("news") == "sell-off" for e in s.events)
    if kind == "remove shock":
        assert not any(e["kind"] == "news" for e in s.events)
    if kind == "maker size":
        assert all(a.p.size == 12 for a in s.makers)
    if kind == "risk":
        assert all(a.p.risk == 12 for a in s.agents.values())
    if kind in ("rates up", "earnings beat"):
        assert s.valuation == (-12 if kind == "rates up" else 12)


def test_command_boundary_and_visitor_orders(base):
    r = base.branch(
        Fork(tick=660, after=757),
        [
            Input(tick=660, command=order("no", "buy", 1)),
            Input(tick=720, command=order("rest", "buy", 1)),
            Input(
                tick=720,
                command=Cancel(
                    kind="cancel", id="remove", owner="visitor", order="rest"
                ),
            ),
        ],
    )
    s = r.seek(780)
    assert s.receipts["no"][1]["code"] == "HALTED"
    before = r.seek(720, s.receipts["rest"][1]["sequence"])
    assert before.book.accounts["visitor"].heldCash == 1
    assert r.seek(720).book.accounts["visitor"].heldCash == 0
    assert s.book.orders["rest"].cancelled == 1
    assert "rest" not in base.seek(780).book.orders


def test_sell_prevention_between_announcements(base):
    for event in (743, 752):
        branch = base.branch(Fork(tick=660, after=event, change="prevent sales"))
        assert base.events[:event] == branch.events[:event]
        assert not [
            e for e in branch.events[event:] if e.get("owner") == "institution-1"
        ]
        assert branch.seek(780).book.accounts["institution-1"].freeShares == 3000
        assert branch.log == Recording.record(branch.recipe).log


def test_scheduled_inputs_crossing_multiple_checkpoints():
    recipe = Recipe(
        interval=30,
        inputs=[
            Input(tick=42, command=order("myBuy", "buy", 3)),
            Input(tick=669, command=order("blocked", "buy", 1)),
            Input(
                tick=670,
                command=Cancel(
                    id="cancel", kind="cancel", order="myBuy", owner="visitor"
                ),
            ),
        ],
    )
    r = Recording.record(recipe)
    alt = r.branch(Fork(tick=659, change="halt off"))
    assert r.seek(669).receipts["blocked"][1]["code"] == "HALTED"
    assert r.seek(670).book.accounts["visitor"].heldCash == 0
    # With no halt a momentum seller reaches the visitor bid at tick 660.
    trade = next(e for e in alt.events if e.get("buyer") == "visitor")
    assert (
        trade["tick"],
        trade["seller"],
        trade["fill"]["maker"],
        trade["fill"]["priceCents"],
    ) == (660, "momentum-1", "myBuy", 3)
    assert alt.seek(669).book.accounts["visitor"].heldCash == 1
    assert alt.seek(670).receipts["cancel"][1]["code"] == "CLOSED_ORDER"
    assert alt.seek(670).book.accounts["visitor"].heldCash == 1
    assert r.points == r.branch(Fork(tick=42)).points
    assert alt.points == Recording.record(alt.recipe).points
    assert r.seek(779).receipts.keys() != alt.seek(779).receipts.keys()


def test_progress_and_cancellation():
    ticks = []

    def progress(t):
        ticks.append(t)
        if t == 30:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        Recording.record(Recipe(), progress)
    assert ticks == [0, 10, 20, 30]


def test_default_counterfactual(base):
    alt = base.branch(Fork(tick=659, change="halt off"))
    assert base.events[:752] == alt.events[:752]
    assert base.events[752]["cancelled"] == 16
    assert alt.events[752]["cancelled"] == 0
    for recording, expected in [
        (base, (9697, 852, 208, 60, 2895)),
        (alt, (9781, 857, 215, 0, 2920)),
    ]:
        s = recording.seek(780)
        data = inspect(s)
        assert data["ohlc"]["low"] == 9140
        assert (
            s.stats.last,
            s.book.volume,
            data["trades"],
            data["haltSeconds"],
            s.book.accounts["institution-1"].freeShares,
        ) == expected
        assert data["totals"] == (170000000, 12800)


def test_historical_depth_matches_committed_books(base):
    for recording in (base, base.branch(Fork(tick=659, change="halt off"))):
        columns = recording.depth_history()
        assert [c["tick"] for c in columns] == list(range(0, 781, 5))
        for tick in (0, 325, 655, 660, 690, 720, 780):
            frame = recording.seek(tick).snapshot()
            assert columns[tick // 5] == {k: frame[k] for k in ("tick", "bids", "asks")}
    broken = Recording.record(Recipe())
    broken.events[-1]["kind"] = "invalid"
    with pytest.raises(ValueError, match="diverged"):
        broken.depth_history()
