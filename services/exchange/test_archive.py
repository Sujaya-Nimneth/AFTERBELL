import json

import pytest
import timeline
from archive import Library, export, imported
from checkpoint import canonical, digest
from desktop import app
from fastapi.testclient import TestClient
from replay import Recipe, Recording
from test_simulation import order


def test_corruption(tmp_path):
    run = Recording.record(Recipe())
    store = Library(tmp_path)
    key = store.save(run)
    raw = export(run)
    assert imported(raw).log == run.log
    for change in ["model", "version", "journal", "hashes"]:
        data = json.loads(raw)
        d = data["recording"]
        if change == "model":
            d["recipe"]["model"] = "unknown"
        elif change == "version":
            data["version"] = 2
        elif change == "journal":
            d["journal"]["events"][0]["tick"] = 3
        else:
            d["hashes"]["60"] = "wrong"
        data["digest"] = digest(d)
        with pytest.raises(ValueError):
            imported(canonical(data))
    fresh = Library(tmp_path)
    assert fresh.recent() == [key]
    assert fresh.get(key).seek(660).book == run.seek(660).book
    (tmp_path / (key + ".json")).write_bytes(b"{}")
    with pytest.raises(ValueError):
        Library(tmp_path).get(key)


def last(res):
    res.raise_for_status()
    return json.loads(res.text.splitlines()[-1])


def test_api(tmp_path, monkeypatch):
    monkeypatch.setattr(timeline, "library", Library(tmp_path))
    client = TestClient(app)
    session = client.post("/api/market", json={}).json()["sessionId"]
    client.post(
        "/api/market/" + session + "/orders", json=order("myBid", "buy", 1).model_dump()
    ).raise_for_status()
    path = "/api/replay"
    key = last(client.post(path, json={"source": "live", "interval": 90}))["id"]
    url = path + "/" + key
    holds = client.get(url + "/reservations").json()
    current = client.get(path + "/" + session + "/reservations?live=true").json()
    assert holds[: len(current)] == current
    assert current[-1]["order"] == "myBid"
    assert current[-1]["heldCash"] == 1
    assert client.get(url + "/depth").json()[0]["bids"][-1] == [1, 1]
    assert client.get(url + "/seek?tick=1").json()["visitorOrders"][0]["id"] == "myBid"
    assert client.get(url + "/seek?tick=0&event=700").status_code == 422
    branch = last(
        client.post(
            path,
            json={
                "source": "fork",
                "baseline": key,
                "fork": {"tick": 659, "change": "halt off"},
            },
        )
    )["id"]
    assert client.get(path + "/" + branch + "/seek?tick=660").json()["halted"] is False
    assert client.get(url + "/seek?tick=660").json()["halted"]
    data = client.get(path + "/" + branch + "/export").content
    assert last(client.post(path + "/import", content=data)) == {
        "id": branch,
        "parent": key,
    }
    assert "error" in last(client.post(path + "/import", content=b"{}"))
    assert [i["id"] for i in client.get(path).json()] == [branch, key]
    assert Library(tmp_path).get(branch).parent == key
    assert client.get("/api/market").json()["tick"] == 0


def test_import_limits_and_duplicate_fields():
    from archive import TRANSFER_LIMIT

    for malformed in [
        b'{"version":1,"version":1}',
        b"[]",
        b"{",
        b"x" * (TRANSFER_LIMIT + 1),
    ]:
        with pytest.raises(ValueError):
            imported(malformed)
    client = TestClient(app)
    assert (
        client.post(
            "/api/replay/import", content=b"x" * (TRANSFER_LIMIT + 1)
        ).status_code
        == 413
    )
    assert (
        client.post("/api/replay", json={"source": "crash", "interval": 1}).status_code
        == 422
    )


def test_cache_does_not_hide_corruption_or_overwrite_it(tmp_path):
    store = Library(tmp_path)
    run = Recording.record(Recipe())
    key = store.save(run)
    path = tmp_path / (key + ".json")
    path.write_bytes(b"damaged")
    with pytest.raises(ValueError, match="corrupt"):
        store.get(key)
    with pytest.raises(ValueError, match="damaged"):
        store.save(run)
    assert path.read_bytes() == b"damaged"
    path.unlink()
    path.symlink_to(tmp_path / "missing")
    with pytest.raises(ValueError):
        store.save(run)
    assert not store.catalog()


def test_library_quota_and_interrupted_publication(tmp_path, monkeypatch):
    import archive

    store = Library(tmp_path)
    run = Recording.record(Recipe())
    with monkeypatch.context() as m:
        m.setattr(archive, "LIBRARY_LIMIT", 1)
        with pytest.raises(ValueError, match="library full"):
            store.save(run)

    def interrupt(*_):
        raise OSError("disk full")

    with monkeypatch.context() as m:
        m.setattr(archive.os, "link", interrupt)
        with pytest.raises(OSError, match="disk full"):
            store.save(run)
    assert not list(tmp_path.iterdir())
    key = store.save(run)
    assert store.save(run) == key and Library(tmp_path).get(key).log == run.log


def test_rewind_rejects_replaced_live_market(tmp_path, monkeypatch):
    monkeypatch.setattr(timeline, "library", Library(tmp_path))
    client = TestClient(app)
    old = client.post("/api/market", json={}).json()["sessionId"]
    current = client.post("/api/market", json={}).json()
    result = last(client.post("/api/replay", json={"source": "live", "sessionId": old}))
    assert "Session replaced" in result["error"]
    assert timeline.library.recent() == []
    assert client.get("/api/market").json() == current
