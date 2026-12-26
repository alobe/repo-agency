"""A local queue for hosts with their own subagent APIs, without nested CLI calls."""

import errno
import os
import re
import time
import secrets
from . import project

BASE = ".agency/local/workers"


def _path(key, item):
    if not re.fullmatch(r"[0-9a-f]{24}", key):
        raise ValueError("无效任务标识。")
    return f"{BASE}/{key}/{item}"


def _lock(stream, *, owner):
    """Hold a per-request lease, or probe it without locking out other readers."""
    try:
        if os.name == "nt":
            import msvcrt

            mode = msvcrt.LK_NBLCK if owner else msvcrt.LK_NBRLCK
            msvcrt.locking(stream.fileno(), mode, 1)
        else:
            import fcntl

            mode = fcntl.LOCK_EX if owner else fcntl.LOCK_SH
            fcntl.flock(stream.fileno(), mode | fcntl.LOCK_NB)
    except OSError as exc:
        if owner or exc.errno not in (errno.EAGAIN, errno.EACCES, errno.EDEADLK):
            raise
        return False
    return True


def workers(root):
    result = []
    for directory in sorted(project.safe(root, BASE).glob("*")):
        try:
            message = pending(root, directory.name)
            result.append({k: message[k] for k in ("id", "cwd", "task", "writable", "expires")})
        except (ValueError, FileNotFoundError):
            continue
    return result


def pending(root, key):
    # The controller's exclusive lock goes away even after a crash. Never
    # expose an abandoned writable directory to the next iteration.
    try:
        msg = project.read(root, _path(key, "request.json"))
        with project.safe(root, _path(key, "owner.lock")).open("rb") as stream:
            if _lock(stream, owner=False):
                raise ValueError("协调进程已退出，任务已失效。")
    except FileNotFoundError as exc:
        raise ValueError("任务不存在或已结束。") from exc
    if msg["expires"] <= time.time() or project.safe(root, _path(key, "answer")).exists():
        raise ValueError("任务已超时或已返回。")
    return msg


def respond(root, key, text, fail=False):
    pending(root, key)
    if not text.strip() or len(text) > 60000:
        raise ValueError("任务说明应在 1–60000 字之间。")
    temp = project.safe(root, _path(key, secrets.token_hex(10)))
    with temp.open("xb") as stream:
        stream.write(project.encode({"note": text.strip(), "failure": fail}))
    try:
        pending(root, key)
        os.link(temp, project.safe(root, _path(key, "answer")))
    except FileExistsError as exc:
        raise ValueError("该任务已返回。") from exc
    finally:
        temp.unlink(missing_ok=True)
    return {"returned": key}


def delegate(root, cwd, task, prompt, writable, timeout):
    key = secrets.token_hex(12)
    directory = project.safe(root, f"{BASE}/{key}")
    directory.mkdir(mode=0o700, parents=True)
    try:
        message = {
            "id": key,
            "task": task,
            "cwd": str(cwd),
            "prompt": prompt,
            "writable": writable,
            "expires": time.time() + timeout,
        }
        with project.safe(root, _path(key, "owner.lock")).open("xb") as stream:
            _lock(stream, owner=True)
            project.write(root, _path(key, "request.json"), project.encode(message))
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if project.safe(root, _path(key, "answer")).exists():
                    data = project.read(root, _path(key, "answer"))
                    if data["failure"]:
                        raise ValueError(f"原生任务 {task} 未完成。{data['note'][:400]}")
                    return data["note"]
                time.sleep(0.15)
            raise ValueError(f"原生任务 {task} 超时。确认旧代理已停止后再重派。")
    finally:
        for name in ("request.json", "answer", "owner.lock"):
            project.safe(root, _path(key, name)).unlink(missing_ok=True)
        try:
            directory.rmdir()
        except OSError:
            pass
