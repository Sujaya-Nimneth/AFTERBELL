"""Contract tests verifying FastAPI JSON payloads match frontend TypeScript types."""

import json
import re
from pathlib import Path

import api
import pytest
import timeline
from archive import Library
from desktop import app
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "apps/web/app"

TYPE_DECL_RE = re.compile(
    r"(?:^|\n)(?:export\s+)?type\s+(\w+)\s*=",
)
FIELD_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)(\??)\s*:")


def extract_object_fields(text: str, start: int) -> tuple[set[str], set[str]]:
    """Extract top-level (required, optional) keys from a `{ ... }` type body."""
    open_brace = text.index("{", start)
    depth = 0
    end = open_brace
    for idx in range(open_brace, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end = idx
                break
    body = text[open_brace + 1 : end]
    required: set[str] = set()
    optional: set[str] = set()
    depth = 0
    buf: list[str] = []
    for ch in body:
        if ch in "{[(":
            depth += 1
            buf.append(ch)
        elif ch in "}])":
            depth -= 1
            buf.append(ch)
        elif ch in ";\n" and depth == 0:
            segment = "".join(buf).strip()
            buf.clear()
            if segment:
                match = FIELD_RE.match(segment)
                if match:
                    name, opt = match.groups()
                    (optional if opt else required).add(name)
        else:
            buf.append(ch)
    segment = "".join(buf).strip()
    if segment:
        match = FIELD_RE.match(segment)
        if match:
            name, opt = match.groups()
            (optional if opt else required).add(name)
    return required, optional


def ts_type_fields(rel_path: str, type_name: str) -> tuple[set[str], set[str]]:
    text = (WEB / rel_path).read_text()
    for match in TYPE_DECL_RE.finditer(text):
        if match.group(1) == type_name:
            # Find the top-level `{` belonging to this type declaration's RHS
            # (skipping any `Omit<...>` or `Balance &` prefix before `{`).
            rhs_end = text.find(";\n", match.end())
            rhs = text[match.end() : rhs_end if rhs_end != -1 else len(text)]
            offset = rhs.index("{")
            return extract_object_fields(text, match.end() + offset)
    raise AssertionError(f"Type {type_name} not found in {rel_path}")


def assert_contract(
    payload: dict,
    required: set[str],
    optional: set[str] = frozenset(),
    backend_only: set[str] = frozenset(),
    client_only: set[str] = frozenset(),
):
    actual = set(payload.keys())
    expected_required = required - client_only
    missing = expected_required - actual
    unexpected = actual - (required | optional | backend_only)
    assert not missing, f"Backend missing required TS keys: {sorted(missing)}"
    assert not unexpected, f"Backend returned undocumented keys: {sorted(unexpected)}"


def test_contract_helper_catches_missing_and_unexpected_keys():
    with pytest.raises(AssertionError, match="missing required TS keys"):
        assert_contract({"a": 1}, required={"a", "b"})
    with pytest.raises(AssertionError, match="undocumented keys"):
        assert_contract({"a": 1, "extra": 2}, required={"a"})


def test_ten_shares_and_kernel_api_contracts():
    client = TestClient(app)
    client.post("/api/reset").raise_for_status()
    for cmd in api.fixture["commands"][:3]:
        client.post("/api/commands", json=cmd).raise_for_status()

    snap = client.get("/api/snapshot").json()
    snap_req, snap_opt = ts_type_fields("market.ts", "Snapshot")
    assert_contract(snap, snap_req, snap_opt, backend_only={"schemaVersion"})

    bal_req, bal_opt = ts_type_fields("market.ts", "Balance")
    for balance in snap["accounts"].values():
        assert_contract(balance, bal_req, bal_opt)

    fill_req, fill_opt = ts_type_fields("market.ts", "Fill")
    assert_contract(snap["fills"][0], fill_req, fill_opt)

    post_req, post_opt = ts_type_fields("market.ts", "Posting")
    assert_contract(snap["ledger"][0], bal_req | post_req, bal_opt | post_opt)

    kern = client.get("/api/kernel").json()
    kern_req, kern_opt = ts_type_fields("market.ts", "KernelInfo")
    assert_contract(kern, kern_req, kern_opt)

    ev_req, ev_opt = ts_type_fields("market.ts", "Evidence")
    assert_contract(kern["rattle"], ev_req, ev_opt)
    assert_contract(kern["model"], ev_req, ev_opt)
    client.post("/api/reset").raise_for_status()


def test_market_lab_and_replay_api_contracts(tmp_path, monkeypatch):
    monkeypatch.setattr(timeline, "library", Library(tmp_path))
    client = TestClient(app)
    client.post("/api/market", json={}).raise_for_status()

    bal_req, bal_opt = ts_type_fields("market.ts", "Balance")
    post_req, post_opt = ts_type_fields("market.ts", "Posting")
    ev_req, ev_opt = ts_type_fields("market.ts", "Evidence")

    mkt = client.get("/api/market").json()
    env_req, env_opt = ts_type_fields("shock/feed.ts", "Envelope")
    frame_req, frame_opt = ts_type_fields("shock/feed.ts", "Frame")
    assert_contract(
        mkt,
        env_req | frame_req,
        env_opt | frame_opt,
        # Proof-hashed simulation.py/analytics.py emit opening and ohlc.
        backend_only={"opening", "ohlc"},
    )
    cfg_req, cfg_opt = ts_type_fields("shock/feed.ts", "Config")
    assert_contract(mkt["config"], cfg_req, cfg_opt)

    rank_req, rank_opt = ts_type_fields("shock/feed.ts", "Rank")
    assert_contract(mkt["ranks"][0], bal_req | rank_req, bal_opt | rank_opt)

    lab = client.get("/api/lab/shares").json()
    lab_req, lab_opt = ts_type_fields("lab/page.tsx", "Data")
    assert_contract(lab, lab_req, lab_opt)
    assert_contract(
        lab["proof"],
        ev_req | {"assumptions", "model", "details"},
        ev_opt,
    )

    created = client.post("/api/replay", json={"source": "crash"})
    created.raise_for_status()
    rec_id = json.loads(created.text.splitlines()[-1])["id"]

    rec = client.get(f"/api/replay/{rec_id}").json()
    run_req, run_opt = ts_type_fields("replay/recording.ts", "Run")
    # Client attaches id from POST response: { ...data, id }.
    assert_contract(rec, run_req, run_opt, client_only={"id"})

    seek = client.get(f"/api/replay/{rec_id}/seek?tick=660&event=757").json()
    view_req, view_opt = ts_type_fields("replay/recording.ts", "View")
    omitted = {"mode", "sessionId", "branchId", "schemaVersion", "events"}
    assert_contract(
        seek,
        ((env_req | frame_req) - omitted) | view_req,
        ((env_opt | frame_opt) - omitted) | view_opt,
        # opening comes from Session.snapshot(); pending is replay.py's schedule list.
        backend_only={"opening", "pending"},
    )
    assert_contract(seek["postings"][0], bal_req | post_req, bal_opt | post_opt)

    depth = client.get(f"/api/replay/{rec_id}/depth").json()
    assert set(depth[0].keys()) == {"tick", "bids", "asks"}

    holds = client.get(f"/api/replay/{rec_id}/reservations").json()
    hold_req, hold_opt = ts_type_fields("terminal/Panels.tsx", "Hold")
    assert_contract(
        holds[0],
        bal_req | hold_req,
        bal_opt | hold_opt,
        backend_only={"order", "trade"},
    )

    catalog = client.get("/api/replay").json()
    assert set(catalog[0].keys()) == {"id", "label"}
