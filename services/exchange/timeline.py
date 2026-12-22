"""HTTP replay workspace. Expensive jobs run on bounded workers with a cancellable stream."""

import asyncio
import logging
from threading import BoundedSemaphore, Event
from typing import Literal

from agents import Strict
from archive import TRANSFER_LIMIT, Library, export, imported, label
from checkpoint import canonical, state_hash
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from live import market
from pydantic import Field, ValidationError
from replay import Fork, Input, Recipe, Recording, inspect
from simulation import END

router = APIRouter(prefix="/api/replay")
library = Library()
workers = BoundedSemaphore(2)


class Build(Strict):
    source: Literal["crash", "live", "fork"]
    interval: int = Field(default=60, ge=15, le=390)
    sessionId: str | None = Field(default=None, min_length=1, max_length=64)
    baseline: str = ""
    fork: Fork | None = None
    orders: list[Input] = Field(default=[], max_length=128)


def build(cmd, progress):
    if cmd.source == "fork":
        if not cmd.fork:
            raise ValueError("Choose a fork point")
        return library.get(cmd.baseline).branch(cmd.fork, cmd.orders, progress)
    if cmd.source == "crash":
        return Recording.record(Recipe(interval=cmd.interval), progress)
    with market.lock:
        if cmd.sessionId is not None and cmd.sessionId != market.identity["sessionId"]:
            raise ValueError(
                "Session replaced. Reload the live market before rewinding."
            )
        s = market.session
        if market.mode != "reference" or s.frozen:
            raise ValueError("Only healthy Python reference markets can be recorded")
        inputs = [
            Input(tick=e["tick"], command=c)
            for c, e in s.receipts.values()
            if c.owner == "visitor"
        ]
        recipe = Recipe(config=s.config, inputs=inputs, interval=cmd.interval)
        tick, expected = s.tick, state_hash(s)
    run = Recording.record(recipe, progress)
    if state_hash(run.seek(tick)) != expected:
        raise ValueError("Live capture did not reproduce the original ledger")
    return run


def publish(run, progress, parent):
    # An imported alternative carries all baseline inputs for independent comparison.
    if run.recipe.fork:
        recipe = run.recipe.model_copy(update={"fork": None, "orders": []})
        if progress:
            root = Recording.record(recipe, progress)
            parent = library.save(root)
    return library.save(run, parent), parent


class Cancelled(Exception):
    pass


def stream(work, restore_parent=False, parent=None):
    stop = Event()
    tick = 0

    def progress(now):
        nonlocal tick
        if stop.is_set():
            raise Cancelled
        tick = now

    def run():
        if not workers.acquire(blocking=False):
            return {"error": "Replay workers busy. Try again shortly."}
        try:
            recording = work(progress)
            progress(recording.end)
            key, original = publish(
                recording, progress if restore_parent else None, parent
            )
            return {"id": key, "parent": original}
        except Cancelled:
            return {"error": "Cancelled"}
        except (ValueError, ValidationError) as exc:
            return {"error": str(exc)[:300]}
        except Exception:
            logging.getLogger(__name__).exception("Recording failed")
            return {
                "error": "Could not validate recording. Existing sessions are unchanged."
            }
        finally:
            workers.release()

    async def messages():
        task = asyncio.create_task(asyncio.to_thread(run))
        try:
            while not task.done():
                yield canonical({"tick": tick, "end": END}) + b"\n"
                await asyncio.wait([task], timeout=0.05)
            yield canonical(task.result()) + b"\n"
        finally:
            stop.set()

    return StreamingResponse(messages(), media_type="application/x-ndjson")


@router.post("")
def create(cmd: Build):
    return stream(
        lambda progress: build(cmd, progress),
        parent=cmd.baseline if cmd.source == "fork" else None,
    )


@router.post("/import")
async def load(request: Request):
    raw = bytearray()
    async for block in request.stream():
        if len(raw) + len(block) > TRANSFER_LIMIT:
            raise HTTPException(413, "Recording exceeds 6 MiB")
        raw.extend(block)
    return stream(lambda progress: imported(raw, progress), True)


@router.get("")
def recent():
    return library.catalog()


def get(key):
    try:
        return library.get(key)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


@router.get("/{key}")
def recording(key: str):
    run = get(key)
    return JSONResponse({**run.describe(), "label": label(run)})


@router.get("/{key}/export")
def download(key: str):
    return Response(
        export(get(key)),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="afterbell-{key[:10]}.json"'
        },
    )


@router.get("/{key}/seek")
def seek(key: str, tick: int, event: int = 0):
    run = get(key)
    try:
        s = run.seek(tick, event)
        return JSONResponse(inspect(s))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/{key}/depth")
def depth(key: str):
    run = get(key)
    if not workers.acquire(blocking=False):
        raise HTTPException(503, "Replay workers busy. Try again shortly.")
    try:
        return JSONResponse(run.depth_history())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        workers.release()


@router.get("/{key}/reservations")
def reservations(key: str, live: bool = False):
    """The public event stream embeds executions and releases, but not initial holds."""
    if live:
        with market.lock:
            market.ensure(key)
            rows = list(market.session.book.ledger)
    else:
        rows = get(key).log["ledger"]
    return JSONResponse(
        [row for row in rows if row["reason"] == "Reserve"],
        headers={"Cache-Control": "no-store"},
    )
