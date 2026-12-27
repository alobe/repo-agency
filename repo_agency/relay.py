"""One local notification with a live receiver and a bounded acknowledgement."""

from contextlib import ExitStack
import secrets
import time

from . import iteration, native, project

SLOT = ".agency/local/receive.json"
LOCK = ".agency/local/receive.lock"
OWNER = ".agency/local/receive-owner.lock"
ACK = ".agency/local/receive-ack.json"
_ACK_SECONDS = 4.0


def live(root, owner):
    """OS releases the exclusive lease on exit, including SIGKILL and crashes."""
    try:
        with project.safe(root, owner).open("rb") as stream:
            return not native._lock(stream, owner=False)
    except FileNotFoundError:
        return False


def _slot(root):
    if not live(root, OWNER) or not project.safe(root, SLOT).is_file():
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
    """Only disclose the public handle and the flags of a pre-authorized run."""
    try:
        slot = _slot(root)
        if slot and not slot.get("ticket") and isinstance(slot.get("id"), str):
            fields = ("host", "id", "expires", "mode")
            if slot["mode"] == "execute":
                fields += (
                    "candidate",
                    "revision",
                    "runtime",
                    "review_runtime",
                    "jobs",
                    "allow_write",
                    "run_checks",
                )
            return {k: slot[k] for k in fields}
    except (KeyError, ValueError, TypeError, OSError):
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


def send(root, receiver, candidate, revision, *, actor=None):
    """Called under the project lock. An offer alone cannot start execution."""
    with project.lock(root, LOCK):
        slot = waiting(root)
        if not slot or receiver != slot["id"]:
            raise ValueError("接手会话已结束，请在编程工具中重新等待。")
        ticket = _current(root)
        if ticket["candidate"] != candidate or ticket["revision"] != revision:
            raise ValueError("迭代已变化，请刷新后再交接。")
        if slot["mode"] == "execute" and (slot["candidate"], slot["revision"]) != (candidate, revision):
            raise ValueError("授权版本已变化，请重新核对执行范围。")
        nonce = secrets.token_hex(16)
        offer = {**slot, "ticket": ticket, "nonce": nonce}
        if actor and slot["mode"] == "execute":
            offer["actor"] = actor
        project.write(root, SLOT, project.encode(offer))
        # The recipient does not acquire the sender's project lock. It confirms
        # the exact offer on its own channel and waits for the commit below.
        deadline = time.monotonic() + _ACK_SECONDS
        while time.monotonic() < deadline and time.time() < slot["expires"] and live(root, OWNER):
            if project.safe(root, ACK).is_file() and project.read(root, ACK) == [receiver, nonce]:
                project.write(root, SLOT, project.encode({**offer, "committed": True}))
                return {"ok": True, "acknowledged": True, "mode": slot["mode"]}
            time.sleep(0.04)
        raise ValueError("接手会话未确认收到，未派工。请重新连接。")


def receive(root, host, timeout, *, execution=None):
    """Wait once. The optional grant is supplied in memory by the CLI harness only."""
    if host not in (*project.HOSTS, "agent") or type(timeout) is not int or not 1 <= timeout <= 900:
        raise ValueError("请选择本机宿主及 1–900 秒等待时间。")
    slot = {
        "host": host,
        "expires": time.time() + timeout,
        "id": secrets.token_hex(16),
        "mode": "execute" if execution else "notify",
        **(execution or {}),
    }
    with ExitStack() as lease:
        with project.lock(root, LOCK):
            if live(root, OWNER):
                raise ValueError("本项目已在等待接手，请勿重复启动。")
            for path in (SLOT, ACK):
                project.safe(root, path).unlink(missing_ok=True)
            lease.enter_context(project.lock(root, OWNER))
            project.write(root, SLOT, project.encode(slot))
        try:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                current = _slot(root)
                if not current or current.get("id") != slot["id"]:
                    break
                if current.get("ticket"):
                    ticket = current["ticket"]
                    if execution and any(ticket[k] != execution[k] for k in ("candidate", "revision")):
                        raise ValueError("授权版本已变化，未派工。")
                    project.write(root, ACK, project.encode([slot["id"], current["nonce"]]))
                    end = time.monotonic() + _ACK_SECONDS + 1
                    while time.monotonic() < end:
                        if project.read(root, SLOT) == {**current, "committed": True}:
                            if ticket != _current(root):
                                raise ValueError("交接后迭代有变化，请重新核对进度。")
                            return {
                                **ticket,
                                "received": True,
                                **({"actor": current["actor"]} if execution and "actor" in current else {}),
                                "hint": "先核对 progress、handoff 和 graph，沿用原会话的授权。",
                            }
                        time.sleep(0.04)
                    break
                time.sleep(0.08)
            return {"received": False, "reason": "等待超时，未派工。"}
        finally:
            # Keep the lease until cleanup completes so a replacement receiver
            # cannot accidentally have its slot removed by the outgoing one.
            for path in (SLOT, ACK):
                project.safe(root, path).unlink(missing_ok=True)
