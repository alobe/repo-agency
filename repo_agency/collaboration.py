"""Project-bound work for the shared workbench. Client projections never contain internal fields."""

import secrets
import threading

from . import (
    activity,
    delivery,
    harness,
    iteration as it,
    materials,
    native,
    planner,
    project,
    relay,
    requirements,
    scheduling,
    preview,
    team,
)

STORE = ".agency/local/team.json"
INTERNAL = ("lead", "dev", "qa", "design", "product")
ASSIGN = ("product", "dev", "qa", "design", "client")
LANE = {
    "build": "dev",
    "review": "dev",
    "verify": "dev",
    "approval": "lead",
    "customer": "client",
    "acceptance": "qa",
    "design": "design",
    "ready": "lead",
    "preflight": "product",
}


def label(s, limit=1000):
    if not isinstance(s, str) or not s.strip() or len(s) > limit or "\0" in s:
        raise ValueError(f"请填写有效内容，最长 {limit} 字。")
    return s.strip()


def board(root):
    if not project.safe(root, STORE).is_file():
        return {"drafts": [], "events": [], "assigned": {}, "editions": []}
    return project.read(root, STORE)


def _state(root):
    if not project.safe(root, it.ACTIVE).is_file():
        return {}, None, {"phase": "idle"}
    s = it.load(root)
    if s.get("closed"):
        return s, None, s["result"]
    plan = it.plan(root, s)
    return s, plan, it.overview(s, plan)


def _stamp(b, s, info):
    return project.digest(project.encode([b, s, info.get("candidate")]))


def _packet(s, info, actor):
    for item in reversed(list(s.get("delivery", {}).get("shares", {}).values())):
        if item.get("recipient") != actor["id"]:
            continue
        packet = item["packet"]
        share = next((x for x in info["delivery"]["shares"] if x["id"] == packet["share_id"]), None)
        if share and share["current"] and info.get("phase") != "abandoned":
            return {
                "packet": packet,
                "preview": item.get("preview"),
                "replied": share["replied"],
                "archived": bool(s.get("closed")),
                "answers": [
                    {k: r[k] for k in ("index", "outcome", "note")}
                    for r in s["delivery"].get("feedback", [])
                    if r["share_id"] == packet["share_id"]
                ],
            }
    return None


def _lane(info):
    d = info.get("delivery", {})
    if (
        d.get("same_version_rejected")
        and d.get("require_customer")
        or any(r["status"] == "changes" for r in d.get("rows", []))
    ):
        return "dev"
    if info["phase"] == "customer" and not any(x["current"] and not x["replied"] for x in d["shares"]):
        return "lead"
    return LANE.get(info["phase"])


def _recipients(s, info):
    """An assignment cannot transfer a previously issued online ticket."""
    if s.get("closed"):
        return set()
    shares = s.get("delivery", {}).get("shares", {})
    return {
        shares[item["id"]]["recipient"]
        for item in info.get("delivery", {}).get("shares", [])
        if item["current"] and shares[item["id"]].get("recipient")
    }


def revoke_tickets(root, mid):
    """Cancellation revokes authorization, never erases a customer objection."""
    if not project.safe(root, it.ACTIVE).is_file():
        return
    state = it.load(root)
    if state.get("closed"):
        return
    changed = False
    for share in state.get("delivery", {}).get("shares", {}).values():
        if share.get("recipient") == mid and not share.get("revoked"):
            share["revoked"] = it.now()
            changed = True
    if changed:
        it.save(root, state)


def _client_owner(s, info, members):
    issued = _recipients(s, info)
    return "、".join(m["name"] for m in members if m["id"] in issued)


def _responsible(b, lane, actor):
    assigned = b["assigned"].get(lane)
    if assigned:
        return assigned["id"] == actor["id"]
    return actor["role"] == lane or (actor["role"] == "lead" and lane in ("product", "dev"))


def summary(root, key, actor, members=()):
    s, _, info = _state(root)
    if actor["role"] == "client":
        doc = _packet(s, info, actor)
        return {
            "id": key,
            "name": doc["packet"]["title"] if doc else "我的交付",
            "phase": "replied" if doc and doc["replied"] else ("customer" if doc else "pending"),
            "mine": bool(doc and not doc["replied"]),
        }
    b = board(root)
    lane = _lane(info)
    assigned = b["assigned"].get(lane)
    d = info.get("delivery", {})
    usage = scheduling.model(root)["usage"]
    todo = any(_responsible(b, "dev" if x.get("approved") else "product", actor) for x in b["drafts"])
    mine = _responsible(b, lane, actor) or todo
    owner = assigned and assigned["name"]
    if lane == "client":
        owner = _client_owner(s, info, members) or owner
    return {
        "id": key,
        "name": root.name,
        "phase": info["phase"],
        "request": info.get("request", ""),
        "owner": owner,
        "lane": lane,
        "mine": bool(mine),
        "drafts": len(b["drafts"]),
        "alerts": [e for e in b["events"] if e.get("to") == actor["id"] and not e.get("seen")][-12:],
        "risk": len(info.get("risks", [])),
        "returned": sum(x["status"] == "changes" for x in d.get("rows", [])),
        "done": d.get("passed", 0),
        "total": d.get("total", 0),
        "usage": usage if actor["role"] == "lead" else None,
    }


def _log(b, actor, text, **extra):
    b["events"].append(
        {"id": secrets.token_hex(8), "time": it.now(), "by": actor["name"], "body": text, **extra}
    )


def _person(members, mid, role=None):
    for m in members:
        if m["id"] == mid and (not role or m["role"] in (role, "lead")):
            return m
    raise ValueError("请指定有对应权限的成员。")


def _batch(root, uploads):
    if not isinstance(uploads, list) or len(uploads) > 32:
        raise ValueError("最多 32 份文件。")
    batch = materials.Batch().collect(root, [], uploads)
    if batch.skipped:
        raise ValueError("、".join(batch.skipped[:3]))
    return batch


def _prepare(root, data, b):
    previous = next((x for x in b["drafts"] if x["id"] == data.get("id")), None)
    batch = materials.restore(root, previous) if previous else _batch(root, data.get("files", []))
    proposed = batch.suggest()
    title = label(data.get("request") or proposed["title"], 2000)
    criteria = data.get("criteria") or proposed["criteria"]
    if not isinstance(criteria, list) or len(criteria) > 24:
        raise ValueError("最多 24 条验收条件。")
    criteria = [label(x, 600) for x in criteria]
    suggestions = requirements.suggest(title, criteria, batch.files)
    row = {
        "id": previous["id"] if previous else secrets.token_hex(10),
        "request": title,
        "criteria": criteria,
        "suggestions": suggestions,
        "require_customer": data.get("require_customer", True) is True,
        "decisions": requirements.draft(data.get("decisions"), criteria),
        "approved": False,
    }
    if previous and previous.get("inherited"):
        row["inherited"] = previous["inherited"]
        answers = {d["id"]: d for d in row["decisions"]}
        for question in row["inherited"]:
            prior = answers.get(question["id"], {})
            if prior and (
                prior["optional"]
                or prior["question"] != question["question"]
                or prior.get("replaces", []) != question.get("replaces", [])
            ):
                raise ValueError("修订时请保留原必答问题及替换关系，重新填写决定。")
            answers[question["id"]] = {**question, "answer": prior.get("answer", "")}
        row["decisions"] = requirements.draft(list(answers.values()), criteria)
    if previous and previous.get("require_customer"):
        row["require_customer"] = True
    if previous and previous.get("parent"):
        row["parent"] = previous["parent"]
        row["rejected_snapshots"] = previous.get("rejected_snapshots", [])
        row["design"] = previous.get("design", [])
    batch.attach(row, False)
    return row, batch


def _get(b, data):
    row = next((x for x in b["drafts"] if x["id"] == data.get("id")), None)
    if not row:
        raise ValueError("需求已变化，请刷新。")
    return row


def _plan(root, row, data):
    if not row.get("approved"):
        raise ValueError("请先确认产品决议。")
    paths = data.get("paths", [])
    if not isinstance(paths, list) or len(paths) > 48:
        raise ValueError("请核对文件范围。")
    batch = materials.restore(root, row)
    s = it.start(
        root,
        row["request"],
        paths,
        [],
        row["criteria"],
        persist=False,
        attachments=batch,
        acceptance=True,
        require_customer=row["require_customer"],
        decisions=row["decisions"],
    )
    if s["criteria"] != row["resolved"]:
        raise ValueError("决议与预期已变化，请重新确认。")
    s["team_request"] = {k: row[k] for k in ("id", "owner", "approved", "decisions", "criteria")}
    s["schema"] = 3
    if row["require_customer"] and row.get("rejected_snapshots"):
        s["delivery"]["rejected_snapshots"] = row["rejected_snapshots"]
    s["design"] = row.get("design", [])
    if paths or s["understanding"]["impact"]:
        proposal = planner.propose(root, s, it.config(root), s["targets"])
        team.apply(root, s, proposal)
    p = it.plan(root, s, s["baseline"])
    doc = {
        "tasks": s.get("tasks", []),
        "writer": p["writer"],
        "reviews": list(p["reviews"]),
        "criteria": s["criteria"],
        "paths": paths,
        "risks": p["risks"],
        "blockers": harness.blockers(root, p, bool(s.get("tasks"))),
        "require_customer": row["require_customer"],
    }
    doc["at"] = project.digest(project.encode([doc, p["snapshot"], p["policy"], row]))
    return s, doc


def _image(root, upload):
    batch = _batch(root, [upload])
    if len(batch.files) != 1 or not materials._image(batch.files[0]) or batch.size > 4 * 1024 * 1024:
        raise ValueError("请上传不超过 4 MiB 的 PNG、JPEG 或 WebP。")
    batch.persist(root)
    return batch.fields(False)["materials"][0]


def _internal(root, b, s, p, info, actor, members, options):
    role = actor["role"]
    d = delivery.local(info, s) if info.get("delivery") else info
    h = harness.status(root)
    result = {
        "name": root.name,
        "stamp": _stamp(b, s, info),
        "role": role,
        "me": actor["id"],
        "info": d,
        "members": [{k: m[k] for k in ("id", "name", "role")} for m in members],
        "board": b,
        "design": s.get("design", []),
        "can_revise": bool(s.get("team_request")) and info["phase"] != "abandoned",
        "decisions": s.get("requirements", {}).get("decisions", []),
        "work": h if h and h["iteration"] == s.get("id") else None,
        "lane": _lane(info),
        "signer": _client_owner(s, info, members),
        "pending_signatures": [
            {
                "id": k,
                "name": next((m["name"] for m in members if m["id"] == ticket["recipient"]), "原收件人"),
            }
            for k, ticket in s.get("delivery", {}).get("shares", {}).items()
            if role == "lead"
            and not s.get("closed")
            and ticket.get("recipient")
            and any(
                row["id"] == k and row["current"] and not row["replied"] for row in d["delivery"]["shares"]
            )
        ],
        "files": [f for f in (p or {}).get("files", {}) if f.endswith(".html")] if role == "lead" else [],
        "tasks": team.graph(s, p)["tasks"] if p else [],
        "receiver": relay.waiting(root) if p else None,
        "runtime": {k: options[k] for k in ("runtime", "allow_write", "run_checks")}
        if options and options.get("runtime")
        else None,
        "rerun": sorted(options["checks"])
        if p
        and options
        and options.get("qa_checks")
        and p["checks"] == options["checks"]
        and info["build"] == "done"
        else [],
    }
    if h and role not in ("lead", "dev") and result.get("work"):
        result["work"] = {k: v for k, v in h.items() if k in ("stage", "state", "runtime")}
    if options and options.get("runtime") == "trial":
        from . import trial

        result["trial_paths"] = trial.PATHS
    if role == "lead":
        result["usage"] = scheduling.model(root)["usage"]
    if s:
        result["review_target"] = preview.reference(s, info.get("candidate"))
        result["checked_preview"] = preview.checked(s, info.get("candidate"))
        if preview.current(s, info.get("candidate")):
            result["preview"] = s["preview"]["asset"]
            result["preview_source"] = s["preview"]["target"].get("path")
    return result


def _dispatch(root, at, options, actor):
    try:
        if options["runtime"] == "trial":
            from . import trial

            return trial.run(root, at, actor)
        harness.run_plan(
            root,
            at,
            actor=actor,
            runtime=options["runtime"],
            allow_write=options["allow_write"],
            run_checks=options["run_checks"],
        )
    except (ValueError, OSError) as e:
        with project.lock(root, ".agency/local/team.lock"):
            b = board(root)
            _log(b, {"name": "执行器"}, "执行未完成 · " + str(e)[:220])
            project.write(root, STORE, project.encode(b))


def _recheck(root, name, command, candidate, revision, actor):
    try:
        with project.lock(root):
            state = it.load(root)
            if (
                project.digest(project.encode(state)) != revision
                or it.plan(root, state)["candidate"] != candidate
            ):
                raise ValueError("项目已变化，未运行检查。")
            event = it.verify(root, state, name, command, 300)
            result = "通过" if event["outcome"] == "pass" else "未通过"
    except (ValueError, OSError):
        result = "未完成，请核对项目及运行环境"
    with project.lock(root, ".agency/local/team.lock"):
        b = board(root)
        _log(b, actor, "复验 " + name + " · " + result, candidate=candidate)
        project.write(root, STORE, project.encode(b))


def handle(root, data, actor, members, options):
    op = data["op"]
    if op == "view":
        s, p, info = _state(root)
        if actor["role"] == "client":
            return {"role": "client", "delivery": _packet(s, info, actor)}
        return _internal(root, board(root), s, p, info, actor, members, options)
    with project.lock(root, ".agency/local/team.lock"), project.lock(root):
        b = board(root)
        s, p, info = _state(root)
        if actor["role"] == "client":
            if op != "reply":
                raise PermissionError
            doc = _packet(s, info, actor)
            if not doc or doc["replied"] or not p or data.get("share_id") != doc["packet"]["share_id"]:
                raise ValueError("此交付已更换或已收到反馈。")
            reply = {k: v for k, v in doc["packet"].items() if k not in ("title", "items")}
            reply["items"] = data["items"]
            delivery.manage(
                root, "feedback", {"at": info["delivery"]["at"], "feedback": reply}, recipient=actor["id"]
            )
            _log(
                b,
                actor,
                "客户退回，请核对意见"
                if any(x["outcome"] == "changes" for x in reply["items"])
                else "客户已确认",
                candidate=info["candidate"],
            )
            result = {}
        else:
            if data.get("stamp") != _stamp(b, s, info):
                raise ValueError("项目有更新，请刷新后核对。")
            result = _act(root, b, s, p, info, actor, members, options, data)
        project.write(root, STORE, project.encode(b))
    if isinstance(result, threading.Thread):
        result.start()
        return {}
    return result or {}


def _act(root, b, s, p, info, actor, members, options, data):
    op = data["op"]

    def allow(*roles):
        if actor["role"] not in roles:
            raise PermissionError

    def live():
        if not p:
            raise ValueError("需要进行中的需求。")
        it.editable(s)

    def note(text, **extra):
        _log(b, actor, text, iteration=s.get("id"), **extra)

    def mine(lane):
        assignee = b["assigned"].get(lane)
        if assignee and assignee["id"] != actor["id"]:
            raise PermissionError

    if op in ("prepare", "draft", "decide"):
        allow("product", "lead")
        if op != "prepare":
            mine("product")
        if data.get("id"):
            _get(b, data)
        row, batch = _prepare(root, data, b)
        if op == "prepare":
            return {**row, "documents": batch.preview()["files"]}
        if len(b["drafts"]) >= 100 and not data.get("id"):
            raise ValueError("待办需求过多，请先处理。")
        row["owner"] = actor["name"]
        if op == "decide":
            resolved, contract = requirements.resolve(
                row["request"], row["criteria"], row["decisions"], batch.files
            )
            if not resolved:
                raise ValueError("至少需要一条可验证条件。")
            row.update(approved=actor["name"], resolved=resolved)
        batch.persist(root)
        b["drafts"] = [x for x in b["drafts"] if x["id"] != row["id"]] + [row]
        note(("确认规则 · " if row["approved"] else "保存需求 · ") + row["request"][:120])
        return {"id": row["id"]}
    if op == "materials":
        return materials.restore(root, _get(b, data) if data.get("id") else s).preview()
    if op in ("plan", "start"):
        allow("dev", "lead", "product")
        if op == "start":
            allow("dev", "lead")
            mine("dev")
        row = _get(b, data)
        if options and options.get("runtime") == "trial":
            from . import trial

            if data.get("paths") != trial.PATHS:
                raise ValueError("本机示例只允许按预设顺序修改规则和页面。")
        state, doc = _plan(root, row, data)
        if op == "plan":
            return doc
        if data.get("at") != doc["at"]:
            raise ValueError("方案发生变化，请重新预览。")
        it.save(root, state)
        b["drafts"].remove(row)
        note("建立新版本 · " + row["request"][:120], version=state["id"])
        return {"id": state["id"]}
    if op == "assign":
        allow("lead")
        lane = data["lane"]
        if lane not in ASSIGN:
            raise ValueError("未知职责。")
        if lane == "client":
            issued = _recipients(s, info)
            if issued and issued != {data.get("to")}:
                raise ValueError("已有客户验收单。请先完成签回，或撤回待签单后重新发单。")
        if not data.get("to"):
            b["assigned"].pop(lane, None)
            note("取消指派 · " + lane)
            return
        person = _person(members, data["to"], lane)
        if lane == "client" and person["role"] != "client":
            raise ValueError("需选择客户本人。")
        b["assigned"][lane] = {"id": person["id"], "name": person["name"]}
        note("指派给 " + person["name"], to=person["id"])
        return
    if op == "comment":
        dest = data.get("to")
        if dest and _person(members, dest)["role"] == "client":
            raise ValueError("请使用正式交付单联系客户。")
        note(label(data.get("body")), to=dest)
        return
    if op == "seen":
        for e in b["events"]:
            if e.get("to") == actor["id"]:
                e["seen"] = True
        return
    if op == "revise":
        allow("product", "lead")
        mine("product")
        if not s or not s.get("team_request"):
            raise ValueError("此需求来自本地开发工作台。")
        original = s["team_request"]
        if any(x.get("parent") == s["id"] for x in b["drafts"]):
            raise ValueError("已有变更草稿。")
        manual = [
            dict(question, answer="")
            for question in original["decisions"]
            if question["id"].startswith("manual:")
        ]
        row = {
            "id": secrets.token_hex(10),
            "parent": s["id"],
            "rejected_snapshots": delivery.rejected_snapshots(s),
            "design": s.get("design", []),
            "request": s["request"],
            "owner": actor["name"],
            "criteria": original["criteria"],
            "decisions": manual,
            "inherited": [q for q in manual if not q["optional"]],
            "approved": False,
            "require_customer": info["delivery"].get("require_customer", False),
        }
        batch = materials.restore(root, s)
        batch.attach(row, False)
        row["suggestions"] = requirements.suggest(row["request"], row["criteria"], batch.files)
        if p:
            if native.workers(root) or activity.running(root):
                raise ValueError("请先停止执行中的任务。")
            it.close(root, s, p, "产品变更 · " + label(data.get("body")))
        b["editions"].append(
            {
                "id": s["id"],
                "candidate": info["candidate"],
                "criteria": info["criteria"],
                "decisions": original["decisions"],
                "phase": info["phase"],
            }
        )
        b["drafts"].append(row)
        note("重新确认需求 · " + label(data.get("body")))
        return
    if op == "images":
        item = next((x for x in s.get("design", []) if x["id"] == data.get("id")), None)
        if not item:
            raise ValueError("找不到标注。")
        return {
            "images": [
                materials._image(r) for r in materials.restore(root, {"materials": item["images"]}).files
            ]
        }
    live()
    if op == "reopen":
        allow("dev", "lead")
        mine("dev")
        if activity.running(root) or native.workers(root):
            raise ValueError("请等待当前执行完成。")
        key = data.get("id")
        if key not in s.get("results", {}):
            raise ValueError("此任务尚未完成。")
        affected = team.invalidate(s, key)
        note("重开 " + "、".join(sorted(affected)) + " · " + label(data.get("body")))
        it.save(root, s)
        return
    if op == "rerun":
        allow("lead", "qa")
        mine("qa")
        name = data.get("name")
        if not options or not options.get("qa_checks"):
            raise PermissionError
        if p["checks"] != options["checks"] or name not in p["checks"]:
            raise ValueError("检查不在主机授权清单内，请重新核对。")
        if info["build"] != "done" or native.workers(root) or activity.running(root):
            raise ValueError("需等待实现完成。")
        note("请求复验 · " + name, candidate=info["candidate"])
        return threading.Thread(
            target=_recheck,
            args=(
                root,
                name,
                p["checks"][name],
                info["candidate"],
                project.digest(project.encode(s)),
                actor,
            ),
        )
    if op == "run":
        allow("lead")
        if not options or not options.get("runtime"):
            raise PermissionError
        scope = harness.inspect_plan(root)
        if scope["phase"] == "build" and (not scope["can_write"] or not options["allow_write"]):
            raise ValueError("开发需要明确任务文件、写入授权和任务图。请在项目主机核对。")
        if "git" in scope["blockers"]:
            raise ValueError(harness.GIT_REQUIRED)
        if scope["phase"] == "build" and all(t["status"] == "done" for t in scope["tasks"]):
            raise ValueError("请选择需要返工的开发任务，填写原因并重开。")
        if scope["phase"] == "verify" and not options["run_checks"]:
            raise ValueError("还需项目检查。请在主机核对并授权项目命令。")
        if options["run_checks"] and not scope["check_commands"]:
            raise ValueError("项目没有配置检查，请先在主机核对检查命令。")
        if scope["check_commands"] != options["checks"]:
            raise ValueError("检查命令已更改，需重开工作台确认。")
        if options["runtime"] == "trial":
            from . import trial

            trial.validate(root, s, scope["tasks"])
        if data.get("at") != scope["at"]:
            return {
                "confirm": scope["at"],
                "paths": scope["paths"],
                "checks": list(scope["check_commands"]),
            }
        note("提交已批准的执行范围给 " + options["runtime"])
        return threading.Thread(target=_dispatch, args=(root, scope["at"], options, actor["id"]))
    if op == "notify":
        allow("lead", "dev")
        mine("dev")
        result = relay.send(
            root, data["receiver"], info["candidate"], project.digest(project.encode(s)), actor=actor["id"]
        )
        note("已收到执行器确认" if result.get("mode") == "execute" else "会话已收到通知，尚未派工")
        return result
    if op in ("design", "resolve"):
        allow("design", "lead")
        mine("design")
        if op == "design":
            images = data.get("images", [])
            if len(images) != 2:
                raise ValueError("需选择设计稿和实测截图。")
            pos = data["point"]
            if len(pos) != 2 or any(type(i) not in (float, int) or not 0 <= i <= 100 for i in pos):
                raise ValueError("请标出差异位置。")
            item = {
                "id": secrets.token_hex(8),
                "by": actor["name"],
                "body": label(data["body"]),
                "point": pos,
                "images": [_image(root, x) for x in images],
                "candidate": info["candidate"],
                "time": it.now(),
            }
            s.setdefault("design", []).append(item)
            note("提出设计修改 · " + item["body"])
        else:
            item = next((x for x in s.get("design", []) if x["id"] == data.get("id")), None)
            if not item:
                raise ValueError("找不到标注。")
            item["review"] = {
                "target": preview.reference(s, info["candidate"]),
                "by": actor["name"],
                "body": label(data.get("body")),
                "candidate": info["candidate"],
                "time": it.now(),
            }
            note("复核设计 · " + item["review"]["body"])
        it.save(root, s)
        return
    if op == "verify":
        allow("qa", "lead")
        mine("qa")
        delivery.manage(
            root,
            "record",
            {
                "at": info["delivery"]["at"],
                "by": actor["name"],
                **{k: data[k] for k in ("index", "outcome", "actual", "evidence")},
            },
        )
        note(
            "逐条验收 · 第 "
            + str(data["index"])
            + " 条 · "
            + ("通过" if data["outcome"] == "pass" else "退回")
        )
        return
    if op == "withdraw":
        allow("lead")
        key = data.get("id")
        ticket = s.get("delivery", {}).get("shares", {}).get(key)
        if (
            not ticket
            or not ticket.get("recipient")
            or not any(
                row["id"] == key and row["current"] and not row["replied"]
                for row in info["delivery"]["shares"]
            )
        ):
            raise ValueError("只能撤回当前尚未签回的在线验收单。")
        ticket["revoked"] = it.now()
        it.save(root, s)
        note("撤回待签单", candidate=info["candidate"], recipient=ticket["recipient"])
        return
    if op == "preview":
        allow("lead")
        selection = preview.bind(root, s, p, label(data.get("source")))
        if s.get("preview", {}).get("candidate") == info["candidate"] and any(
            x["current"] for x in info["delivery"]["shares"]
        ):
            raise ValueError("已交付的预览不可替换，请发布新版本。")
        s["preview"] = selection
        it.save(root, s)
        note("已绑定可体验版本", candidate=info["candidate"])
        return
    if op == "publish":
        allow("lead")
        person = _person(members, data["to"])
        if (
            person["role"] != "client"
            or b["assigned"].get("client", {}).get("id", person["id"]) != person["id"]
        ):
            raise PermissionError
        if not preview.current(s, info["candidate"]):
            raise ValueError("请先绑定本版本的实际预览。")
        if _packet(s, info, person):
            raise ValueError("此版本已发送给该客户。")
        if info["delivery"]["require_customer"] and len(data["items"]) != len(s["criteria"]):
            raise ValueError("需要客户确认的项目应覆盖全部条目。请先改写敏感信息。")
        delivery.manage(
            root,
            "share",
            {"at": info["delivery"]["at"], "title": data["title"], "items": data["items"]},
            recipient=person["id"],
            preview=s["preview"]["asset"],
        )
        note("已交给 " + person["name"], candidate=info["candidate"])
        return
    if op == "finish":
        allow("lead")
        it.close(root, s, p)
        note("已归档", candidate=info["candidate"])
        return
    raise ValueError("不支持的操作。")
