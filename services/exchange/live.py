"""One bounded market beside Ten shares. Clients share a clock, never a send queue."""

import asyncio
import logging
from threading import Lock
from time import monotonic_ns
from typing import Literal
from uuid import uuid4

from agents import Scenario, Strict
from domain import Action
from engine import Rejected
from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import field_validator
from simulation import Session


class Control(Strict):
    action: Literal["play", "pause", "step", "speed"]
    speed: Literal[1, 5, 20] | None = None

    @field_validator("speed", mode="before")
    @classmethod
    def strict_speed(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError("Speed must be a whole number")
        return value


class Market:
    def __init__(self):
        self.lock = Lock()
        self.listeners = {}
        self.install(Session(Scenario()), "reference", None)

    def install(self, session, mode, child):
        if getattr(self, "child", None):
            self.child.close()
        self.child = child
        self.mode = mode
        self.session = session
        self.identity = {
            "schemaVersion": 1,
            "sessionId": uuid4().hex,
            "branchId": "root",
        }
        self.last = 0
        self.credit = 0
        self.notify()

    def notify(self):
        # Called under the writer lock. A slow reader needs one wake-up, not
        # a queue of stale frames. The next frame contains the entire gap.
        for changed, loop in self.listeners.items():
            if not loop.is_closed():
                loop.call_soon_threadsafe(changed.set)

    def ensure(self, session_id):
        if session_id != self.identity["sessionId"]:
            raise HTTPException(409, "Session replaced. Reload the snapshot.")

    def frame(self, after=0):
        s = self.session
        return dict(
            **self.identity,
            mode=self.mode,
            **s.snapshot(),
            events=[{**self.identity, **e} for e in s.events[after:]],
        )

    def guard(self, fn, *args):
        try:
            return fn(*args)
        except Rejected as exc:
            raise HTTPException(409, str(exc)) from exc
        except Exception as exc:
            logging.getLogger(__name__).exception("Market frozen")
            s = self.session
            s.running = False
            s.frozen = getattr(exc, "trace", {"field": type(exc).__name__})
            s.emit("frozen", trace=s.frozen)
            if self.child:
                self.child.close()

    def advance(self, now):
        s = self.session
        if s.running:
            self.credit += (now - self.last) * s.speed
            self.last = now
            # Retain fractional seconds and any backlog. Never skip a tick.
            for _ in range(min(20, self.credit // 1_000_000_000)):
                self.credit -= 1_000_000_000
                self.guard(s.step)
                if not s.running:
                    break

    def control(self, cmd, now):
        s = self.session
        self.advance(now)
        if s.frozen or s.complete:
            raise HTTPException(409, "Session over. Start a new session.")
        if cmd.speed is not None:
            s.speed = cmd.speed
        s.running = cmd.action == "play" or (cmd.action == "speed" and s.running)
        self.last = now
        if cmd.action == "step":
            self.credit = 0
            self.guard(s.step)

    def pulse(self):
        with self.lock:
            tick = self.session.tick
            self.advance(monotonic_ns())
            if self.session.tick != tick or not self.session.running:
                self.notify()

    async def clock(self):
        while True:
            await asyncio.sleep(0.05)
            if self.session.running:
                await asyncio.to_thread(self.pulse)


market = Market()
router = APIRouter(prefix="/api/market")


@router.get("")
def snapshot():
    with market.lock:
        return JSONResponse(market.frame(), headers={"Cache-Control": "no-store"})


@router.post("/{session_id}/control")
def control(session_id: str, cmd: Control):
    with market.lock:
        market.ensure(session_id)
        try:
            market.control(cmd, monotonic_ns())
        finally:
            market.notify()
        return {"tick": market.session.tick}


@router.post("/{session_id}/orders")
def order(session_id: str, cmd: Action):
    with market.lock:
        market.ensure(session_id)
        if (
            cmd.owner != "visitor"
            or cmd.id.startswith("bot")
            or cmd.order.startswith("bot")
        ):
            raise HTTPException(403, "Use visitor and non-bot identifiers.")
        result = market.guard(market.session.submit, cmd)
        market.notify()
        if result is None:
            raise HTTPException(503, "Market frozen.")
        return JSONResponse(
            result, status_code=409 if result["kind"] == "rejected" else 200
        )


@router.get("/{session_id}/events")
def history(session_id: str, after: int = Query(0, ge=0)):
    with market.lock:
        market.ensure(session_id)
        return [
            {**market.identity, **e} for e in market.session.events[after : after + 256]
        ]


def next_frame(session_id, cursor, previous):
    with market.lock:
        s = market.session
        if session_id != market.identity["sessionId"] or cursor > len(s.events):
            return {"resync": True}, None
        key = (s.tick, len(s.events), s.running, s.speed)
        if key == previous:
            return None, key
        return market.frame(cursor), key


@router.websocket("/{session_id}/stream")
async def stream(socket: WebSocket, session_id: str, after: int = Query(0, ge=0)):
    await socket.accept()
    previous = None
    changed = asyncio.Event()
    with market.lock:
        market.listeners[changed] = asyncio.get_running_loop()
    disconnected = asyncio.create_task(socket.receive())
    wake = None
    try:
        while True:
            changed.clear()
            packet, previous = await asyncio.to_thread(
                next_frame, session_id, after, previous
            )
            if packet:
                await asyncio.wait_for(socket.send_json(packet), timeout=3)
                if packet.get("resync"):
                    await socket.close()
                    return
                after = packet["sequence"]
            wake = asyncio.create_task(changed.wait())
            await asyncio.wait(
                (wake, disconnected), return_when=asyncio.FIRST_COMPLETED
            )
            if disconnected.done():
                if disconnected.result()["type"] != "websocket.disconnect":
                    await socket.close(code=1008)  # Read-only stream
                return
    except (WebSocketDisconnect, TimeoutError):
        return
    finally:
        with market.lock:
            market.listeners.pop(changed, None)
        tasks = [task for task in (disconnected, wake) if task]
        for task in tasks:
            task.cancel()
        # A simultaneous ASGI disconnect can cancel the handler during cleanup.
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        except asyncio.CancelledError:
            pass
