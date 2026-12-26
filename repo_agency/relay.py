"""One-shot handoff to a waiting local host. No executable fields, prompts or user content."""

import secrets
import time

from . import iteration, project

SLOT = ".agency/local/receive.json"
LOCK = ".agency/local/receive.lock"


def _slot(root):
    if not project.safe(root, SLOT).is_file():
        return None
    row = project.read(root, SLOT)
    if not isinstance(row, dict) or row.get("host") not in (*project.HOSTS, "agent"):
        return None
    if (
        not isinstance(row.get("expires"), (float, int))
        or not time.time() < row["expires"] <= time.time() + 905
    ):
        return None
    return row


def waiting(root):
    """Show only a fresh, unused receiver. Never return the on-disk payload."""
    try:
        slot = _slot(root)
        if slot and not slot.get("ticket") and isinstance(slot.get("id"), str):
            return {k: slot[k] for k in ("host", "id", "expires")}
    except (ValueError, TypeError, OSError):
        pass
    return None


def _current(root):
    state = iteration.load(root)
    iteration.editable(state)
    plan = iteration.plan(root, state)
    status = iteration.overview(state, plan)
    if status["phase"] not in ("build", "verify", "review", "preflight"):
        raise ValueError("当前阶段需要负责人核对。")
    return {
        "iteration": state["id"],
        "candidate": plan["candidate"],
        "revision": project.digest(project.encode(state)),
        "phase": status["phase"],
        "existing": bool(state.get("existing")),
    }


def send(root, receiver, candidate, revision):
    """Called under the project lock. The recipient still checks its normal permissions."""
    with project.lock(root, LOCK):
        slot = waiting(root)
        if not slot or receiver != slot["id"]:
            raise ValueError("接手会话已结束，请在编程工具中重新等待。")
        ticket = _current(root)
        if ticket["candidate"] != candidate or ticket["revision"] != revision:
            raise ValueError("迭代已变化，请刷新后再交接。")
        project.write(root, SLOT, project.encode({**slot, "ticket": ticket}))
    return {"ok": True}


def receive(root, host, timeout):
    if host not in (*project.HOSTS, "agent") or not 1 <= timeout <= 900:
        raise ValueError("请选择本机宿主及 1–900 秒等待时间。")
    slot = {"host": host, "expires": time.time() + timeout, "id": secrets.token_hex(16)}
    with project.lock(root, LOCK):
        if _slot(root):
            raise ValueError("本项目已在等待接手，请勿重复启动。")
        project.write(root, SLOT, project.encode(slot))
    try:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            current = _slot(root)
            if not current or current.get("id") != slot["id"]:
                break
            if current.get("ticket"):
                try:
                    with project.lock(root):
                        ticket = _current(root)
                except project.LockBusy:
                    time.sleep(0.1)
                    continue
                if current["ticket"] != ticket:
                    raise ValueError("交接后迭代有变化，请重新核对进度。")
                return {
                    **ticket,
                    "received": True,
                    "hint": "先核对 progress、handoff 和 graph，沿用原会话的授权。",
                }
            time.sleep(0.3)
        return {"received": False, "reason": "等待超时，未派工。"}
    finally:
        with project.lock(root, LOCK):
            path = project.safe(root, SLOT)
            if path.is_file() and project.read(root, SLOT).get("id") == slot["id"]:
                path.unlink()
