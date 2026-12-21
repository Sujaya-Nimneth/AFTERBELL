"""Single-writer bridge to the local kernel. No shell, paths or flags from HTTP."""

import select
import subprocess
import time
from pathlib import Path
from struct import Struct

from domain import MAX_CASH, MAX_PRICE, MAX_QTY, MAX_SEQUENCE, Balance
from engine import Failure, Reference, bounded, check

VERSION = 1
REQUEST = Struct("<8I")
RESPONSE = Struct("<3I5Q")


class Process:
    """One outstanding request. A transport failure invalidates the process."""

    def __init__(self, binary: Path, timeout=1.0):
        self.serial = 0
        self.timeout = timeout
        try:
            self.child = subprocess.Popen(
                [binary.resolve(strict=True)],
                cwd=binary.parent,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env={},
                start_new_session=True,
                bufsize=0,
            )
        except OSError as exc:
            raise Failure("kernel.process", "executable", "unavailable") from exc

    def close(self):
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait()
        self.child.stdin.close()
        self.child.stdout.close()

    def exchange(self, op, *values):
        if self.child.poll() is not None:
            raise Failure("kernel.process", "running", "exited")
        self.serial += 1
        header = VERSION, op, bounded("serial", self.serial, 2**32 - 1, 1)
        frame = REQUEST.pack(*header, *values, *([0] * (5 - len(values))))
        end = time.monotonic() + self.timeout
        try:
            # A single frame is smaller than PIPE_BUF. There is no queued writer.
            check("kernel.write", len(frame), self.child.stdin.write(frame))
            reply = bytearray()
            stream = self.child.stdout
            while len(reply) < RESPONSE.size:
                left = end - time.monotonic()
                if left <= 0 or not select.select([stream], [], [], left)[0]:
                    raise Failure("kernel.response", "on time", "timeout")
                chunk = stream.read(RESPONSE.size + 1 - len(reply))
                if not chunk:
                    raise Failure("kernel.response", RESPONSE.size, len(reply))
                reply.extend(chunk)
            check("kernel.bytes", RESPONSE.size, len(reply))
            result = RESPONSE.unpack(reply)
            check("kernel.header", header, result[:3])
            return result[3:]
        except Failure:
            self.close()
            raise
        except OSError as exc:
            self.close()
            raise Failure("kernel.process", "running", "pipe closed") from exc


def flag(value):
    check("side is boolean", True, type(value) is bool)
    return int(value)


class Rattle:
    def __init__(self, process: Process):
        self.process = process

    def fill(self, resting, incoming):
        bounded("resting", resting, MAX_QTY, 1)
        bounded("incoming", incoming, MAX_QTY, 1)
        qty, *pad = self.process.exchange(1, resting, incoming)
        check("fill.padding", (0,) * 4, tuple(pad))
        return bounded("fill.qty", qty, min(resting, incoming), 1)

    def settle(self, qty, price, limit, requested):
        bounded("buyer request", requested, MAX_QTY, 1)
        bounded("fill.qty", qty, requested, 1)
        bounded("limit", limit, MAX_PRICE, 1)
        bounded("price", price, limit, 1)
        refund, debit, credit, cost, stock = self.process.exchange(
            2, qty, requested, price, limit
        )
        return (
            Balance(
                bounded("buyer.freeCash", refund, MAX_CASH),
                -bounded("buyer.heldCash", debit, MAX_CASH, 1),
                bounded("buyer.freeShares", credit, MAX_QTY, 1),
            ),
            Balance(
                freeCash=bounded("seller.freeCash", cost, MAX_CASH, 1),
                heldShares=-bounded("seller.heldShares", stock, MAX_QTY, 1),
            ),
        )

    def first(self, buying, a, t, b, u):
        for p in (a, b):
            bounded("price", p, MAX_PRICE, 1)
        for arrival in (t, u):
            bounded("arrival", arrival, MAX_SEQUENCE, 1)
        check("distinct arrivals", True, t != u)
        side = flag(buying)
        left, *pad = self.process.exchange(3, side, a, t, b, u)
        check("priority.padding", (0,) * 4, tuple(pad))
        return bool(bounded("priority.first", left, 1))

    def release(self, bid, qty, limit):
        bounded("open", qty, MAX_QTY)
        bounded("limit", limit, MAX_PRICE, 1)
        side = flag(bid)
        cash, shares, remaining, *pad = self.process.exchange(4, side, qty, limit)
        check("release.padding", (0, 0), tuple(pad))
        bounded("release.cash", cash, MAX_CASH)
        bounded("release.shares", shares, MAX_QTY)
        bounded("release.remaining", remaining, qty)
        return Balance(cash, -cash, shares, -shares), remaining


def fields(operation, value):
    if operation == "settle":
        for party, balance in zip(("buyer", "seller"), value, strict=True):
            for name, delta in vars(balance).items():
                yield f"{party}.{name}", delta
    elif operation == "release":
        for name, delta in vars(value[0]).items():
            yield f"release.{name}", delta
        yield "release.remaining", value[1]
    else:
        yield "fill.qty" if operation == "fill" else "priority.first", value


class Compare:
    """Compare immutable scalars before returning any decision to the book."""

    def __init__(self, candidate):
        self.reference = Reference()
        self.candidate = candidate
        self.failure = None
        self.calls = dict.fromkeys(("fill", "settle", "first", "release"), 0)

    def decide(self, operation, *args):
        if self.failure:
            raise self.failure
        expected = dict(fields(operation, getattr(self.reference, operation)(*args)))
        actual = {}
        try:
            result = getattr(self.candidate, operation)(*args)
            actual = dict(fields(operation, result))
            for field, value in expected.items():
                check(field, value, actual[field])
        except Failure as exc:
            exc.trace.update(
                operation=operation, inputs=args, reference=expected, candidate=actual
            )
            self.failure = exc
            raise
        self.calls[operation] += 1
        return result

    def fill(self, *args):
        return self.decide("fill", *args)

    def settle(self, *args):
        return self.decide("settle", *args)

    def first(self, *args):
        return self.decide("first", *args)

    def release(self, *args):
        return self.decide("release", *args)
