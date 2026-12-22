"""Run both loopback services in their own process groups, including Next's worker."""

import os
import signal
import subprocess
import sys
import time


def stop(*_):
    raise KeyboardInterrupt


signal.signal(signal.SIGTERM, stop)
children = []
try:
    children.append(
        subprocess.Popen(
            [
                ".venv/bin/python",
                "-m",
                "uvicorn",
                "desktop:app",
                "--app-dir",
                "../..",
                "--host",
                "127.0.0.1",
                "--port",
                "8000",
            ],
            cwd="services/exchange",
            start_new_session=True,
        )
    )
    children.append(
        subprocess.Popen(
            [
                "node_modules/.bin/next",
                "start" if "--production" in sys.argv else "dev",
                "--hostname",
                "127.0.0.1",
                "--port",
                "3000",
            ],
            cwd="apps/web",
            start_new_session=True,
        )
    )
    while all(child.poll() is None for child in children):
        time.sleep(0.25)
    raise SystemExit("A service exited. Check the logs above.")
except KeyboardInterrupt:
    pass
finally:
    for child in children:
        try:
            os.killpg(child.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for child in children:
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
