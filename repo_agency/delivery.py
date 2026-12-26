"""Per-criterion acceptance and explicit, offline exchanges with a customer.

Local evidence is never copied into a customer packet automatically. Returned
packets are untrusted observations, never workflow approvals or internal passes.
"""

import re
import secrets

from . import evidence, project


def _stamp(value):
    return project.digest(project.encode(value))


def _binding(s, candidate):
    # Check reruns and review replacements can change the supporting evidence
    # even when the actual code has not moved.
    return _stamp([candidate, s["events"]])


def summary(s, candidate, verified):
    ledger = s.get("delivery", {})
    records = ledger.get("records", [])
    replies = ledger.get("feedback", [])
    enabled = "delivery" in s
    binding = _binding(s, candidate) if enabled or s["criteria"] else None
    latest = {row["index"]: (i, row) for i, row in enumerate(records, 1)}
    feedback = []
    disputed = set()
    for reply in replies:
        index = reply["index"]
        current = reply["binding"] == binding and reply["version"] >= latest[index][0]
        feedback.append(
            {key: reply[key] for key in ("index", "outcome", "time", "share_id")} | {"current": current}
        )
        if current and reply["outcome"] == "changes":
            disputed.add(index)

    rows = []
    for index, expected in enumerate(s["criteria"], 1):
        _, row = latest.get(index, (0, {}))
        status = row.get("outcome", "pending")
        if row and row["binding"] != binding:
            status = "stale"
        elif index in disputed:
            status = "changes"
        rows.append(
            {
                "index": index,
                "expected": expected,
                "status": status,
                **{key: row.get(key, "") for key in ("actual", "evidence", "by", "time")},
            }
        )
    received = {reply["share_id"] for reply in replies}
    shares = [
        {
            "id": key,
            "time": ticket["time"],
            "indices": [row["index"] for row in ticket["packet"]["items"]],
            "replied": key in received,
            "current": ticket["binding"] == binding and ticket["version"] == len(records),
        }
        for key, ticket in ledger.get("shares", {}).items()
    ]
    passed = sum(row["status"] == "pass" for row in rows)
    can_record = bool(rows and verified and not s.get("closed"))
    return {
        "enabled": enabled,
        "at": _stamp([candidate, enabled, binding, records, replies]),
        "rows": rows,
        "total": len(rows),
        "passed": passed,
        "feedback": feedback,
        "shares": sorted(shares, key=lambda share: share["time"]),
        "can_record": can_record,
        "can_share": can_record and passed == len(rows),
    }


def local(overview, s):
    """Explicit local inspection only. Keep customer text out of status, MCP and history."""
    result = overview.get("delivery", {})
    if not result.get("feedback"):
        return overview
    notes = {(r["share_id"], r["index"]): r["note"] for r in s["delivery"]["feedback"]}
    rows = [{**row, "note": notes[(row["share_id"], row["index"])]} for row in result["feedback"]]
    return {**overview, "delivery": {**result, "feedback": rows}}


def _text(value, size, name, *, optional=False):
    if (
        not isinstance(value, str)
        or len(value) > size
        or "\0" in value
        or (not optional and not value.strip())
    ):
        raise ValueError(f"请核对{name}，最多 {size} 字。")
    return value.strip()


def _index(value, total):
    if type(value) is not int or not 1 <= value <= total:
        raise ValueError("验收序号无效。")
    return value


def _outcome(value):
    if value not in ("pass", "changes"):
        raise ValueError("结论应为 pass 或 changes。")
    return value


def _record(data, current, binding, s, now):
    if not current["can_record"]:
        raise ValueError("请先完成本版本的开发、独立评审与实际检查。")
    by = evidence.actor(_text(data.get("by"), 120, "验收人"))
    evidence.independent(s, by)
    outcome = _outcome(data.get("outcome"))
    validate = evidence.completion if outcome == "pass" else lambda v: evidence.report(v, rejected=True)
    return {
        "index": _index(data.get("index"), current["total"]),
        "outcome": outcome,
        "by": by,
        "actual": validate(_text(data.get("actual"), 2000, "实际结果")),
        "evidence": validate(_text(data.get("evidence"), 2000, "核查依据")),
        "binding": binding,
        "time": now,
    }


def _items(value, fields, total):
    if not isinstance(value, list) or not 1 <= len(value) <= 48:
        raise ValueError("每份验收单需包含 1–48 条。")
    used = set()
    for row in value:
        if not isinstance(row, dict) or row.keys() != fields:
            raise ValueError("验收条目字段不正确。")
        index = _index(row["index"], total)
        if index in used:
            raise ValueError("同一份清单不能重复提交同一个条目。")
        used.add(index)
        yield row


def _packet(s, candidate, data, current):
    if not current["can_share"]:
        raise ValueError("请先完成逐条验收。")
    return {
        "schema": 1,
        "iteration": s["id"],
        "candidate": candidate,
        "at": current["at"],
        "share_id": secrets.token_hex(16),
        "title": _text(data.get("title"), 160, "交付标题"),
        "items": [
            {
                "index": item["index"],
                "text": _text(item["text"], 600, "对外验收条件"),
                "result": _text(item["result"], 1000, "对外结果"),
            }
            for item in _items(data.get("items"), {"index", "text", "result"}, current["total"])
        ],
    }


def _feedback(s, candidate, reply):
    ledger = s.get("delivery", {})
    keys = {"schema", "iteration", "candidate", "at", "share_id", "items"}
    if (
        not isinstance(reply, dict)
        or reply.keys() != keys
        or type(reply["schema"]) is not int
        or reply["schema"] != 1
        or not isinstance(reply["share_id"], str)
    ):
        raise ValueError("反馈格式不正确，请使用客户验收单生成的原始反馈。")
    ticket = ledger.get("shares", {}).get(reply["share_id"])
    if not ticket or any(reply[k] != ticket["packet"][k] for k in ("iteration", "candidate", "at")):
        raise ValueError("找不到对应的客户验收单，请核对需求和版本。")
    if any(item["share_id"] == reply["share_id"] for item in ledger.get("feedback", [])):
        raise ValueError("此单的客户反馈已导入。")
    version = len(ledger.get("records", []))
    binding = _binding(s, candidate)
    if ticket["binding"] != binding or ticket["version"] != version:
        raise ValueError("交付版本已变化，请重新导出验收单。")
    issued = {row["index"] for row in ticket["packet"]["items"]}
    rows = []
    for item in _items(reply["items"], {"index", "outcome", "note"}, len(s["criteria"])):
        if item["index"] not in issued:
            raise ValueError("反馈包含未对外提供的条目。")
        outcome = _outcome(item["outcome"])
        rows.append(
            {
                "index": item["index"],
                "outcome": outcome,
                "note": _text(item["note"], 1000, "反馈说明", optional=outcome == "pass"),
                "binding": binding,
                "version": version,
                "share_id": reply["share_id"],
            }
        )
    # Each copy admits one reply. Reject truncation so a missing objection
    # cannot silently consume the receipt for an entire delivery.
    if len(rows) != len(issued):
        raise ValueError("客户反馈不完整，请核对验收单上的所有条目。")
    return ticket["packet"], rows


def _followup(root, reply):
    iteration = reply.get("iteration") if isinstance(reply, dict) else None
    if not isinstance(iteration, str) or not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[a-f0-9]{6}", iteration):
        raise ValueError("反馈中的迭代标识无效。")
    path = f".agency/local/history/{iteration}.json"
    if not project.safe(root, path).is_file():
        raise ValueError("找不到该需求的交付记录。")
    s = project.read(root, path)
    if s["id"] != iteration or s.get("closed") != "finished":
        raise ValueError("只有已完成的交付才能从反馈创建后续需求。")
    packet, replies = _feedback(s, s["result"]["candidate"], reply)
    changes = [r for r in replies if r["outcome"] == "changes"]
    if not changes:
        raise ValueError("没有需要返工的条目。")
    # Advisory draft only. No mutation, dispatch or impersonation of a signatory.
    return {
        "request": f"复核客户反馈 · {packet['title']}（{iteration}）",
        "criteria": [s["criteria"][row["index"] - 1] for row in changes],
        "feedback": [{"index": row["index"], "note": row["note"]} for row in changes],
    }


def manage(root, action, data):
    """Call with the project lock held for changes. Validate before one atomic write."""
    from . import iteration as it

    if not isinstance(data, dict):
        raise ValueError("交付参数应为对象。")
    if action == "followup":
        return _followup(root, data.get("feedback"))
    s = it.load(root)
    if s.get("closed") and action == "show":
        return local(s["result"], s).get("delivery", {})
    it.editable(s)
    p = it.plan(root, s)
    overview = it.overview(s, p)
    if action == "show":
        return local(overview, s)["delivery"]
    current = overview["delivery"]
    if data.get("at") != current["at"]:
        raise ValueError("验收版本已变化，请刷新后核对。")
    if not s["criteria"]:
        raise ValueError("请先在需求中明确验收条件。")
    binding = _binding(s, p["candidate"])
    now = it.now()
    if action == "record":
        row = _record(data, current, binding, s, now)
        s.setdefault("delivery", {}).setdefault("records", []).append(row)
    elif action == "enable":
        s.setdefault("delivery", {})
    elif action == "share":
        packet = _packet(s, p["candidate"], data, current)
        ledger = s["delivery"]
        ledger.setdefault("shares", {})[packet["share_id"]] = {
            "packet": packet,
            "binding": binding,
            "version": len(ledger["records"]),
            "time": now,
        }
    elif action == "feedback":
        _, rows = _feedback(s, p["candidate"], data.get("feedback"))
        s["delivery"].setdefault("feedback", []).extend({**r, "time": now} for r in rows)
    else:
        raise ValueError("未知的交付操作。")
    s["schema"] = 2
    it.save(root, s)
    return packet if action == "share" else it.overview(s, p)["delivery"]
