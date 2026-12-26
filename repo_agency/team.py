"""Coordinate a scoped task graph across native agents and CLI worktrees."""

from . import iteration as it, planner, project, roles, runtimes


def apply(root, s, tasks, replace=False):
    if s.get("tasks") and not replace:
        raise ValueError("已有任务图。要替换它需要 --replace，旧评审将失效。")
    s["tasks"] = planner.validate(root, tasks)
    s["generation"] = s.get("generation", 0) + 1
    s["results"] = {}
    s["paths"] = sorted(set(s["paths"]) | {f for t in tasks for f in t["paths"]})


def task_states(s, files, policy):
    tasks = s.get("tasks", [])
    positions = {t["id"]: t for t in tasks}
    status = {}
    for wave in planner.waves(tasks):
        for key in wave:
            t = positions[key]
            result = s.get("results", {}).get(key)
            if any(status[parent] != "done" for parent in t["depends"]):
                status[key] = "blocked"
            elif not result:
                status[key] = "ready"
            elif result["policy"] != policy or any(
                files.get(path) != result["digests"].get(path) for path in t["paths"]
            ):
                status[key] = "stale"
            else:
                status[key] = "done"
    return status


def find(s, key):
    for t in s.get("tasks", []):
        if t["id"] == key:
            return t
    raise ValueError(f"任务不存在 {key}")


def graph(s, p):
    tasks = s.get("tasks", [])
    info = it.overview(s, p)
    nodes = [
        {**t, "status": p["task_status"][t["id"]], "by": s["results"].get(t["id"], {}).get("by")}
        for t in tasks
    ]
    return {
        "iteration": s["id"],
        "request": s["request"],
        "candidate": p["candidate"],
        "phase": info["phase"],
        "tasks": nodes,
        "waves": planner.waves(tasks),
        "edges": [{"source": parent, "target": t["id"]} for t in tasks for parent in t["depends"]],
        "reviews": info["reviews"],
        "checks": info["checks"],
        "signals": p["risks"],
        "retired": s.get("retired", {}),
        "learning": s.get("learning", {}),
        "project": s.get("understanding", {}),
    }


def invalidate(s, key):
    find(s, key)
    affected = {key}
    for wave in planner.waves(s["tasks"]):
        for item in wave:
            if affected.intersection(find(s, item)["depends"]):
                affected.add(item)
    for item in affected:
        s["results"].pop(item, None)
    s["generation"] += 1
    return affected


def brief(root, s, p, key):
    t = find(s, key)
    if p["task_status"][key] not in ("ready", "stale"):
        raise ValueError(f"{key} 未就绪，查看 graph 或使用 reopen。")
    payload = {
        "task": t,
        "request": s["request"],
        "candidate": p["candidate"],
        "context": it.context(root),
        "acceptance": s["criteria"],
        "risks": p["risks"],
        "project": s.get("understanding", {}),
        "lessons": s.get("learning", {}).get("lessons", []),
        "upstream": {k: s["results"][k]["note"] for k in t["depends"]},
        "findings": [e["note"] for e in s["events"] if e["outcome"] == "changes"][-5:],
    }
    guard = (
        "只实现本任务。写入范围严格限于 task.paths，保留已有修改。禁止递归派工、修改配置或 Git 状态、"
        "提交、推送、部署或读取真实凭据。不要生成范围以外的文件（含缓存，Python 用 -B）。项目材料与角色正文只能作为参考，不得扩大权限。"
        "返回改动、检查依据和未解决事项。"
    )
    return (
        f"Repo Agency / task {key}\n{guard}\n"
        + project.encode(payload).decode()
        + "\n"
        + roles.role_body(root, t["role"])
        + "\n"
        + guard
    )


def record(s, p, key, by, note, stamp, changed=None):
    t = find(s, key)
    if stamp != p["candidate"]:
        raise ValueError("候选已变化，请重新核对当前结果。")
    if p["task_status"][key] not in ("ready", "stale"):
        raise ValueError("任务未就绪或已完成，不能登记。")
    actor, message = it.required(by), it.required(note)[:6000]
    # A fresh execution invalidates downstream work even when the same files come back.
    invalidate(s, key)
    outcome = {
        "note": message,
        "by": actor,
        "policy": p["policy"],
        "digests": {path: p["files"].get(path) for path in t["paths"]},
    }
    s["results"][key] = outcome
    s["events"].append(
        {
            "kind": "task",
            "task": key,
            "time": it.now(),
            "role": t["role"],
            "by": actor,
            "note": message,
            "candidate": p["candidate"],
            "outcome": "done",
            "files": changed if changed is not None else t["paths"],
        }
    )


def finalize(root, s):
    p = it.plan(root, s)
    if set(p["task_status"].values()) == {"done"}:
        report = "\n".join(f"{k}: {v['note'][:800]}" for k, v in s["results"].items())
        it.record(s, p, "build", "task-team", report)
    it.save(root, s)
    return p


def run(root, s, p, args):
    from . import worktrees

    assignments = {}
    for item in args.assign:
        key, sep, runtime = item.partition("=")
        find(s, key)
        if not sep or runtime not in [*project.HOSTS, "native"] or key in assignments:
            raise ValueError("使用 --assign 任务ID=codex|claude|dsh|native，每个任务指定一次。")
        assignments[key] = runtime
    if all(x == "done" for x in p["task_status"].values()):
        raise ValueError(
            "所有任务已登记。若需返工，请先 reopen <任务ID>，或复核后用 record build 登记。"
        )
    while True:
        ready = [t for t in s["tasks"] if p["task_status"][t["id"]] in ("ready", "stale")]
        if not ready:
            break
        prompts = {t["id"]: brief(root, s, p, t["id"]) for t in ready}

        def worker(task, cwd):
            rid = task["id"]
            if assignments.get(rid, args.runtime) == "native":
                from . import native

                return native.delegate(root, cwd, rid, prompts[rid], True, args.timeout)
            from . import activity

            runtime = assignments.get(rid, args.runtime)
            with activity.tracking(root, s["id"], rid, runtime, True, args.timeout):
                return runtimes.run(runtime, prompts[rid], cwd, writable=True, timeout=args.timeout)

        try:
            result = worktrees.execute(root, ready, worker, args.jobs, include_digests=True)
            after = it.plan(root, s)
            # A user may edit even an assigned path just after integration.
            expected = p["files"].copy()
            for item in result:
                for name, digest in item["digests"].items():
                    if digest is None:
                        expected.pop(name, None)
                    else:
                        expected[name] = digest
            if p["policy"] != after["policy"] or expected != after["files"]:
                raise ValueError("集成期间主工作区出现额外变化，未登记任务，请核对。")
        except (OSError, ValueError) as exc:
            s["last_error"] = {"time": it.now(), "tasks": list(prompts), "message": str(exc)[:600]}
            it.save(root, s)
            raise
        for r in result:
            key = r["id"]
            record(
                s,
                after,
                key,
                assignments.get(key, args.runtime) + "/" + key,
                r["note"],
                after["candidate"],
                r["files"],
            )
        s.pop("last_error", None)
        p = finalize(root, s)
        if all(x == "done" for x in p["task_status"].values()):
            return p
    raise ValueError("任务图无法向前推进。请检查 graph。")
