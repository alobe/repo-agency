"""Short-lived coordination markers. Store no command lines, paths or prompts."""

from contextlib import contextmanager
import os
import secrets
import time

from . import project

BASE = ".agency/local/activity"


@contextmanager
def tracking(root, iteration, task, runtime, writable, timeout):
    marker = f"{BASE}/{secrets.token_hex(12)}.json"
    now = time.time()
    project.write(
        root,
        marker,
        project.encode(
            {
                "iteration": iteration,
                "task": task,
                "runtime": runtime,
                "writable": writable,
                "started": int(now),
                "expires": now + timeout,
                "pid": os.getpid(),
            }
        ),
    )
    try:
        yield
    finally:
        project.safe(root, marker).unlink(missing_ok=True)


def running(root, iteration=None):
    result = []
    for path in sorted(project.safe(root, BASE).glob("*.json")):
        try:
            row = project.read(root, path.relative_to(root))
            if (iteration and row["iteration"] != iteration) or row["expires"] <= time.time():
                continue
            if os.name == "posix":
                os.kill(row["pid"], 0)
            result.append({k: row[k] for k in ("task", "runtime", "writable", "started")})
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            continue
    return result
