"""Dispatch isolated tasks or one writer, then bounded parallel reviews."""

from concurrent.futures import ThreadPoolExecutor, as_completed

from . import activity, iteration as it, runtimes, team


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
    it.editable(s)

    def launch(runtime, name, prompt, writable):
        if runtime == "native":
            from . import native

            return native.delegate(root, root, name, prompt, writable, args.timeout)
        with activity.tracking(root, s["id"], name, runtime, writable, args.timeout):
            return runtimes.run(runtime, prompt, root, writable=writable, timeout=args.timeout)

    mode = args.stage
    writer, reader = args.runtime, args.review_runtime or args.runtime
    if args.assign and (not s.get("tasks") or mode == "reviews"):
        raise ValueError("--assign 仅能用于已规划的图实现任务。")
    if mode in ("all", "build"):
        if not args.allow_write:
            raise ValueError("执行实现任务需明确 --allow-write；只读评审使用 run reviews。")
        if it.overview(s, p)["phase"] == "build" or mode == "build":
            if s.get("tasks"):
                p = team.run(root, s, p, args)
            else:
                prompt = it.brief(root, s, p, "build")
                result = launch(writer, "build", prompt, True)
                before = p
                p = it.plan(root, s)
                if p["policy"] != before["policy"]:
                    raise ValueError(
                        "实现期间项目规则、上下文或角色已变化。请核对并恢复预期策略，未登记实现。"
                    )
                it.record(s, p, "build", writer + "/build", result)
                it.save(root, s)
        if mode == "build":
            return it.overview(s, p)
    status = it.overview(s, p)
    if status["phase"] == "build":
        raise ValueError("当前候选需先完成实现或返工。")
    pending = [k for k, v in status["reviews"].items() if v != "pass"]
    prompts = {k: it.brief(root, s, p, k) for k in pending}
    errors = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = {pool.submit(launch, reader, rid, msg, False): rid for rid, msg in prompts.items()}
        for f in as_completed(futures):
            rid = futures[f]
            try:
                response, changes = verdict(f.result())
                after = it.plan(root, s)
                it.record(s, after, rid, reader + "/" + rid, response, p["candidate"], changes)
                it.save(root, s)
            except (ValueError, OSError) as exc:
                errors.append(f"{rid} · {exc}")
    result = it.overview(s, it.plan(root, s))
    if errors:
        raise ValueError("\n".join(errors))
    if result["phase"] in ("review", "build"):
        raise ValueError("评审未通过或候选变化，使用 handoff 查看问题。")
    return result
