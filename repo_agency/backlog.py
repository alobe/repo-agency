"""Local requirement queue. Callers hold the parent project lock during manage()."""

import re
import secrets

from . import (
    backlog_git as git,
    backlog_sources as sources,
    iteration as it,
    materials,
    project,
    requirements,
    workflow as flows,
)

STORE = ".agency/local/backlog.json"
LIVE = ("active", "delivered")
WEB = ("add", "edit", "import", "start", "cancel", "limit")
ACTIONS = (*WEB, "fetch", "deliver", "merge", "refresh")


def _read(root):
    if not project.safe(root, STORE).is_file():
        return {"schema": 1, "limit": 2, "items": []}
    data = project.read(root, STORE)
    if (
        not isinstance(data, dict)
        or data.get("schema") not in (1, 2)
        or type(data.get("limit")) is not int
        or not 1 <= data["limit"] <= 8
        or not isinstance(data.get("items"), list)
    ):
        raise ValueError("需求池记录无效。")
    return data


def _write(root, board):
    # A legacy coordinator would silently omit the gate when launching a child.
    if any(i.get("acceptance") or i.get("require_customer") or i.get("decisions") for i in board["items"]):
        board["schema"] = 2
    project.write(root, STORE, project.encode(board))


def _text(value, limit):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or any(ord(c) < 32 and c not in "\t\r\n" for c in value)
    ):
        raise ValueError(f"请填写 1 至 {limit} 字的有效文本。")
    return value.strip()


def _fields(root, data):
    request = _text(data.get("request"), 2000)
    priority = data.get("priority", 3)
    if type(priority) is not int or not 1 <= priority <= 5:
        raise ValueError("优先级为 1–5 的整数，1 最高。")
    workflow = data.get("workflow", "")
    if not isinstance(workflow, str) or (workflow and not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", workflow)):
        raise ValueError("工作流标识不合法。")
    if workflow:
        flows.select(root, workflow)
    paths = data.get("paths", [])
    criteria = data.get("criteria", [])
    if (
        not isinstance(paths, list)
        or len(paths) > 48
        or not isinstance(criteria, list)
        or len(criteria) > 24
    ):
        raise ValueError("请使用路径与验收条件数组，最多 48 个文件、24 条验收条件。")
    gates = ("acceptance", "wantAcceptance", "require_customer")
    if any(type(data.get(key, False)) is not bool for key in gates):
        raise ValueError("验收和客户签回开关应为布尔值。")
    required = data.get("require_customer", False)
    acceptance = required or data.get("acceptance", False) or data.get("wantAcceptance", False)
    criteria = [_text(c, 600) for c in criteria]
    decisions = requirements.draft(data.get("decisions", []), criteria)
    if acceptance and not criteria and not decisions:
        raise ValueError("请先在需求中明确验收条件。")
    targets = []
    for name in paths:
        git.check_path(root, name)
        if name in targets:
            continue
        if any(git.overlap(name, other) for other in targets):
            raise ValueError("同一需求的文件路径不能重叠。")
        targets.append(name)
    return {
        "request": request,
        "paths": targets,
        "criteria": criteria,
        "acceptance": acceptance,
        "require_customer": required,
        "decisions": decisions,
        "workflow": workflow,
        "priority": priority,
    }


def _add(root, board, data, *, imported=False):
    if len(board["items"]) >= 500:
        raise ValueError("本地需求池最多保存 500 条记录。")
    item = {
        **_fields(root, data),
        "id": "req-" + secrets.token_hex(6),
        "source": data["source"] if imported else "local",
        "external_id": data["external_id"] if imported else "",
        "status": "queued",
        "iteration": "",
        "branch": "",
        "workspace": "",
        "created": it.now(),
        "updated": it.now(),
    }
    board["items"].append(item)
    return item


def _active(board):
    return [i for i in board["items"] if i["status"] in LIVE]


def _conflicts(item, active):
    return [
        other["id"]
        for other in active
        if other["id"] != item["id"]
        and any(git.overlap(p, q) for p in item["paths"] for q in other["paths"])
    ]


def _summary(root, item, active, available, branch, head):
    conflicts = _conflicts(item, active)
    blockers = []
    row = {k: v for k, v in item.items() if k not in ("settings", "material_origins")}
    if "materials" in item:
        row.update(materials.summary(item))
    row.update(phase=item["status"], blockers=blockers, conflicts=conflicts)
    if item["status"] == "queued":
        if not item["paths"]:
            blockers.append("请先指定需求可修改的具体文件。")
        if not head:
            blockers.append("需要已有提交的 Git 分支。")
        if available <= 0:
            blockers.append("已达到并行需求上限。")
        if conflicts:
            blockers.append("文件占用：" + "、".join(conflicts))
    elif item["status"] in LIVE:
        try:
            path = git.child(root, item)
            state = it.load(path)
            if state["id"] != item["iteration"]:
                raise ValueError("工作树当前迭代不匹配。")
            plan = it.plan(path, state)
            info = it.overview(state, plan)
            row["phase"] = info["phase"]
            row["acceptance"] = info["delivery"]["enabled"]
            row["require_customer"] = info["delivery"]["require_customer"]
            row["progress"] = {k: info[k] for k in ("build", "tasks", "reviews", "checks", "candidate")}
            if set(plan["changed"]) - set(item["paths"]):
                blockers.append("工作树存在需求范围外的改动。")
            if info["phase"] == "finished" and state["result"]["candidate"] != plan["candidate"]:
                blockers.append("验收后代码或策略已改变。")
            if head != item["base"] or branch != item["target"]:
                blockers.append("目标分支或提交已变化，合入前须重新核对。")
        except (OSError, ValueError, KeyError, TypeError):
            row["phase"] = "blocked"
            blockers.append("工作树或迭代状态异常，请检查保留的分支和目录。")
    return row


def model(root):
    board = _read(root)
    active = _active(board)
    available = board["limit"] - len(active)
    try:
        branch, head = git.identity(root)
    except (OSError, ValueError):
        branch, head = "", ""
    rows = sorted(board["items"], key=lambda i: i["priority"])
    return {
        "items": [_summary(root, item, active, available, branch, head) for item in rows],
        "limit": board["limit"],
        "active": len(active),
        "available": available,
        "git": bool(head),
        "branch": branch,
        "head": head,
        "revision": project.digest(project.encode(board)),
    }


def _launch(root, board, item, *, previous=None, transplant=None):
    if root.parent.parts[-3:] == (".agency", "local", "workspaces"):
        raise ValueError("请在原项目管理并发需求，不能在需求工作树中再次分配工作树。")
    if not item["paths"]:
        raise ValueError("请先指定需求可修改的具体文件。")
    active = _active(board)
    if not previous and len(active) >= board["limit"]:
        raise ValueError("已达到并行需求上限。")
    conflicts = _conflicts(item, active)
    if conflicts:
        raise ValueError("文件已被其他需求占用：" + "、".join(conflicts))
    _fields(root, item)
    from . import workflow

    workflow.select(root, item.get("workflow") or "quick")
    materials.writable(item, item["paths"])
    batch = materials.restore(root, item) if item.get("materials") else None
    # Resolve before reserving a branch. Invalid decisions must not leave an
    # occupied slot or partially created worktree.
    effective, contract = requirements.resolve(
        item["request"], item["criteria"], item.get("decisions"), batch.files if batch else []
    )
    if item.get("acceptance") and not effective:
        raise ValueError("请先在需求中明确验收条件。")
    # Freeze the normalized answers (including generated question IDs and
    # replacements) so delivery cannot silently accept a different decision.
    item["decisions"] = contract.get("decisions", [])
    if contract.get("specs"):
        item["acceptance"] = True
    files, settings = git.prepare(root, item, previous)
    # Persist the reservation before creating a worktree. A crash leaves a
    # discoverable path and an occupied slot instead of an invisible branch.
    item["updated"] = it.now()
    _write(root, board)
    git.launch(root, item, files, settings, transplant=transplant, attachments=batch)


def _transition(root, board, item, action, data):
    status = item["status"]
    if action in ("edit", "start") and status == "queued":
        if action == "edit":
            updated = _fields(root, {**item, **data})
            if any(item.get(key) and not updated[key] for key in ("require_customer", "acceptance")):
                raise ValueError("已要求的验收或签回不能在编辑中关闭。")
            item.update(updated)
        else:
            _launch(root, board, item)
    elif action == "cancel" and status in ("queued", *LIVE):
        if status in LIVE and item["iteration"] and git.location(root, item)[0].exists():
            path = git.child(root, item)
            with project.lock(path):
                state = it.load(path)
                if state["id"] != item["iteration"] or not state.get("closed"):
                    raise ValueError("请先在子工作区完成或中止当前迭代，再释放占用。")
        item["status"] = "cancelled"
    elif (status, action) in (
        ("active", "deliver"),
        ("delivered", "merge"),
        ("delivered", "refresh"),
    ):
        path = git.child(root, item)
        with project.lock(path):
            if action == "deliver":
                git.deliver(root, item, path)
            elif action == "merge":
                git.merge(root, item, path)
            else:
                changed = git.verified(root, item, path)
                previous = item.copy()
                # The child may have upgraded the delivery policy after launch.
                accepted = it.load(path)
                if "delivery" in accepted:
                    item["acceptance"] = True
                    item["require_customer"] = accepted["delivery"].get("require_customer", False)
                if accepted.get("requirements"):
                    item["decisions"] = accepted["requirements"]["decisions"]
                item["attempt"] = item.get("attempt", 1) + 1
                item.setdefault("previous", []).append(
                    {k: item[k] for k in ("workspace", "branch", "commit", "iteration")}
                )
                _launch(root, board, item, previous=previous, transplant=(path, changed))
    else:
        raise ValueError("需求状态与操作不匹配。")
    item["updated"] = it.now()


def manage(root, action, data, *, web=False, attachments=None):
    """Mutate one parent queue. All payloads contain data, never CLI arguments."""
    if action not in (WEB if web else ACTIONS) or not isinstance(data, dict):
        raise ValueError("不支持此需求操作。")
    board = _read(root)
    if "revision" in data and data["revision"] != project.digest(project.encode(board)):
        raise ValueError("需求池已变化，请刷新后再操作。")
    result = {"ok": True}
    if action == "limit":
        limit = data.get("limit")
        if type(limit) is not int or not 1 <= limit <= 8 or limit < len(_active(board)):
            raise ValueError("并发上限为 1–8，且不能低于已占用数量。")
        board["limit"] = limit
    elif action in ("import", "fetch"):
        source = data.get("source")
        payload = sources.fetch(data) if action == "fetch" else data.get("items")
        known = {(i["source"], i["external_id"]) for i in board["items"]}
        imported = skipped = 0
        for proposal in sources.exported(source, payload):
            key = (source, proposal["external_id"])
            if key in known:
                skipped += 1
            else:
                _add(root, board, proposal, imported=True)
                imported += 1
                known.add(key)
        result.update(imported=imported, skipped=skipped)
    elif action == "add":
        item = _add(root, board, data)
        result["id"] = item["id"]
    else:
        item = next((i for i in board["items"] if i["id"] == data.get("id")), None)
        if not item:
            raise ValueError("需求不存在。")
        _transition(root, board, item, action, data)
        result["id"] = item["id"]
    if action in ("add", "edit"):
        if attachments is not None:
            item.update(attachments.fields(data.get("share_materials", False)))
        materials.writable(item, item["paths"])
        if attachments is not None:
            attachments.persist(root)
    _write(root, board)
    return {**result, **model(root)}
