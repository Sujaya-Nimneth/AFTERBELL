"""Run one trusted local tool without shell expansion. Logs stay private."""

import os
import resource
import signal
import subprocess
import sys
import time

from .evidence import OUTPUT


def run(command, work, label, timeout, env=None):
    log = OUTPUT / f"{label}.log"
    start = time.monotonic()
    with log.open("wb") as stream:
        child = subprocess.Popen(
            command,
            cwd=work,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        try:
            code = child.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
            code = None
    text = log.read_text(errors="replace")
    print(text[-3500:])
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {
        "command": list(map(str, command)),
        "exit": code,
        "seconds": round(time.monotonic() - start, 3),
        "childPeakKiBSoFar": int(
            usage.ru_maxrss / (1024 if sys.platform == "darwin" else 1)
        ),
        "diagnostic": "Timeout" if code is None else text.strip()[-4500:],
        "outcome": "Unchecked" if code is None else "Failed",
    }
    return result, text


def mutate(path, before, after):
    text = path.read_text()
    if text.count(before) != 1:
        raise ValueError("Mutation site has changed")
    path.write_text(text.replace(before, after))
