"""Dispatch isolated tasks or one writer, then bounded parallel reviews."""

from concurrent.futures import ThreadPoolExecutor, as_completed

from . import iteration as it, scheduling, team
from . import runtimes as runtimes  # Re-export the shared 1.x worker interface.


def verdict(answer):
    lines = answer.strip().splitlines()
    if (
        len(lines) < 2
        or lines[-1].strip() not in ("VERDICT: PASS", "VERDICT: CHANGES")
        or any("VERDICT:" in line.upper() for line in lines[:-1])
    ):
        raise ValueError("评审结果缺少依据或最终结论，未登记通过。")
    return "\n".join(lines[:-1]), lines[-1].strip() == "VERDICT: CHANGES"


def execute(root, s, p, args):
    from . import workflow

    it.editable(s)
    workflow.require_build(s, p)
    mode = args.stage
    if args.assign and (not s.get("tasks") or mode == "reviews"):
        raise ValueError("--assign 仅能用于已规划的图实现任务。")
    schedule = scheduling.Schedule(root, s, p, args)
    if mode in ("all", "build"):
        if not args.allow_write:
            raise ValueError("执行实现任务需明确 --allow-write；只读评审使用 run reviews。")
        if it.overview(s, p)["phase"] == "build" or mode == "build":
            if s.get("tasks"):
                p = team.run(root, s, p, schedule)
            else:
                prompt = it.brief(root, s, p, "build")
                route = schedule.resolve("build", p["writer"], True)
                result, actor = schedule.launch(route, "build", p["writer"], prompt, root, True)
                before = p
                p = it.plan(root, s)
                if p["policy"] != before["policy"]:
                    raise ValueError(
                        "实现期间项目规则、上下文或角色已变化。请核对并恢复预期策略，未登记实现。"
                    )
                it.record(s, p, "build", actor, result)
                it.save(root, s)
        if mode == "build":
            return it.overview(s, p)
    status = it.overview(s, p)
    if status["phase"] == "build":
        raise ValueError("当前候选需先完成实现或返工。")
    pending = [k for k, v in status["reviews"].items() if v != "pass"]
    schedule.restrict(p)
    routes = {rid: schedule.resolve(rid, rid, False) for rid in pending}
    prompts = {k: it.brief(root, s, p, k) for k in pending}
    if prompts:
        schedule.ledger.batch(prompts.values())
    errors = []
    with ThreadPoolExecutor(max_workers=schedule.jobs) as pool:
        futures = {
            pool.submit(
                schedule.launch, routes[rid], rid, rid, msg, root, False, validate=verdict
            ): rid
            for rid, msg in prompts.items()
        }
        for f in as_completed(futures):
            rid = futures[f]
            try:
                (response, changes), actor = f.result()
                after = it.plan(root, s)
                it.record(s, after, rid, actor, response, p["candidate"], changes)
                it.save(root, s)
            except (ValueError, OSError) as exc:
                errors.append(f"{rid} · {exc}")
    result = it.overview(s, it.plan(root, s))
    if errors:
        raise ValueError("\n".join(errors))
    if result["phase"] in ("review", "build", "preflight"):
        raise ValueError("评审未通过或候选变化，使用 handoff 查看问题。")
    return result
