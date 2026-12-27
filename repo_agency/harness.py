"""Run a reviewed task graph once. Authority comes from the local process, never the browser."""

from contextlib import ExitStack, contextmanager
import secrets
import time
from types import SimpleNamespace

from . import dispatch, iteration as it, project, relay, runtimes, scheduling, team


STATE = ".agency/local/harness.json"
OWNER = ".agency/local/harness-owner.lock"
RUNTIMES = ("native", "adapter", *project.HOSTS)


def register(add):
    parser = add("harness", help="预览授权范围、接手一次任务或查看执行结果")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("inspect", help="显示候选版本、文件范围、批次、评审与检查命令")
    actions.add_parser("status", help="查看上次接手状态，执行中可用")
    for name, description in (("run", "立即执行当前版本"), ("wait", "等工作台确认后执行一次")):
        command = actions.add_parser(name, help=description)
        command.add_argument("--at", required=True, help="harness inspect 返回的 at")
        command.add_argument("--runtime", choices=RUNTIMES, required=True)
        command.add_argument("--review-runtime", choices=RUNTIMES)
        command.add_argument("--adapter", help="已授权的项目外本地程序绝对路径")
        command.add_argument("--allow-write", action="store_true", help="允许任务图内的开发任务")
        command.add_argument("--run-checks", action="store_true", help="允许执行已审阅的项目检查")
        command.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
        command.add_argument("--timeout", type=int, default=600, help="单个任务或检查最长等待秒数")
        if name == "wait":
            command.add_argument("--wait", type=int, default=300, help="交接等待秒数，1 至 900")


def perform(root, args):
    if args.action == "status":
        return status(root)
    if args.action == "inspect":
        return inspect_plan(root)
    return run_plan(
        root,
        args.at,
        runtime=args.runtime,
        review_runtime=args.review_runtime,
        adapter=args.adapter,
        allow_write=args.allow_write,
        run_checks=args.run_checks,
        jobs=args.jobs,
        timeout=args.timeout,
        wait=getattr(args, "wait", None),
    )


def status(root):
    """No project lock, prompts, command lines, raw agent responses or application paths."""
    if not project.safe(root, STATE).is_file():
        return None
    data = project.read(root, STATE)
    if data["state"] in ("waiting", "running") and not relay.live(root, OWNER):
        data.update(state="interrupted", message="执行器已退出。核对进度并确认旧任务停止后，再次预览。")
    return data


def _scope(root, state, plan):
    return {
        "revision": project.digest(project.encode(state)),
        "candidate": plan["candidate"],
        "budget": scheduling._budget(root),
    }


def _stamp(root, scope):
    # Consume the last authorization even if the prior attempt failed before
    # writing any evidence, e.g. a review timed out or the receiver crashed.
    previous = status(root)
    return project.digest(project.encode([scope, previous and previous["id"]]))


GIT_REQUIRED = "开发需要 Git 和已有提交。请打开已提交的项目根目录，或在桌面选择「试用示例」。"


def blockers(root, plan, build):
    missing = []
    if build and (not plan["head"] or not (root / ".git").exists() or (root / ".git").is_symlink()):
        missing.append("git")
    if not plan["checks"]:
        missing.append("checks")
    return missing


def inspect_plan(root):
    """Read-only owner preview. Do not publish check_commands to team members."""
    state = it.load(root)
    it.editable(state)
    plan = it.plan(root, state)
    graph = team.graph(state, plan)
    scope = _scope(root, state, plan)
    paths = sorted({name for task in graph["tasks"] for name in task["paths"]})
    return {
        **{
            k: graph[k]
            for k in ("iteration", "request", "candidate", "phase", "tasks", "waves", "reviews", "checks")
        },
        "at": _stamp(root, scope),
        "revision": scope["revision"],
        "existing": bool(state.get("existing")),
        "check_commands": plan["checks"],
        "blockers": blockers(root, plan, graph["phase"] == "build" and bool(paths)),
        "paths": paths,
        "can_write": bool(paths) and graph["phase"] == "build" and not state.get("existing"),
        "budget": scope["budget"],
    }


def _persist(root, data, state, stage, message):
    data.update(state=state, stage=stage, updated=it.now(), message=message)
    project.write(root, STATE, project.encode(data))
    return dict(data)


@contextmanager
def _coordinator(root):
    # HTTP confirmation may still be dropping its project lock. Limit the
    # wait, then revalidate the exact version under the project lock.
    deadline = time.monotonic() + 2
    with ExitStack() as locks:
        while True:
            try:
                locks.enter_context(project.lock(root))
                break
            except project.LockBusy:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)
        yield


def _authorize(root, at, args, run_checks):
    state = it.load(root)
    it.editable(state)
    plan = it.plan(root, state)
    scope = _scope(root, state, plan)
    if at != _stamp(root, scope):
        raise ValueError("执行预览已变化或已使用，请重新运行 harness inspect。")
    info = it.overview(state, plan)
    phase = info["phase"]
    if phase not in ("build", "review", "verify"):
        raise ValueError("请先核对当前阶段的审批或验收要求。")
    if phase == "build":
        if state.get("existing"):
            raise ValueError("仅验收已有成果，请由实际实现者重新登记。")
        if not args.allow_write:
            raise ValueError("未授权实现。明确允许写入已核对的任务范围后加 --allow-write。")
        if not state.get("tasks"):
            raise ValueError("需要有明确文件范围的任务图。请先调用 plan 并核对各任务。")
        if all(v == "done" for v in plan["task_status"].values()):
            raise ValueError("请先核对返工范围，使用 reopen 重开相关任务。")
        if "git" in blockers(root, plan, True):
            raise ValueError(GIT_REQUIRED)
    if run_checks and not plan["checks"]:
        raise ValueError("项目没有配置 checks，不执行。")
    if phase == "verify" and not run_checks:
        raise ValueError("当前只需执行项目检查。请核对命令后加 --run-checks。")
    if phase == "verify" and not any(info["checks"][k] != "pass" for k in plan["checks"]):
        raise ValueError("已配置的检查均已通过。请核对其余手动检查。")
    return scope, state["id"], phase


def _execute(root, scope, args, data):
    state = it.load(root)
    it.editable(state)
    plan = it.plan(root, state)
    if _scope(root, state, plan) != scope:
        raise ValueError("项目、任务或授权范围已变化，未派工。")
    # Persist any newly observed risk paths before sending out the first brief.
    it.save(root, state)
    info = it.overview(state, plan)
    for phase, stage, label in (
        ("build", "build", "按批次执行开发任务"),
        ("review", "reviews", "正在独立评审"),
    ):
        if info["phase"] != phase:
            continue
        args.stage = stage
        _persist(root, data, "running", stage, label)
        policy = plan["policy"]
        result = dispatch.execute(root, state, plan, args)
        plan = it.plan(root, state)
        if (
            policy != plan["policy"]
            or result["candidate"] != plan["candidate"]
            or scope["budget"] != scheduling._budget(root)
        ):
            raise ValueError("执行期间项目或预算变化，已停止后续任务。")
        info = it.overview(state, plan)
        data["phase"] = info["phase"]

    if data["run_checks"] and info["phase"] == "verify":
        _persist(root, data, "running", "checks", "正在运行已授权的项目检查")
        for name, command in plan["checks"].items():
            if info["checks"][name] == "pass":
                continue
            if it.plan(root, state)["candidate"] != plan["candidate"]:
                raise ValueError("候选已变化，停止后续检查。")
            event = it.verify(root, state, name, command, args.timeout)
            if event["outcome"] != "pass":
                raise ValueError(f"检查失败 {name}，请查看 handoff。")
        info = it.overview(state, it.plan(root, state))
        data["phase"] = info["phase"]

    messages = {
        "ready": "检查已通过，等待归档。",
        "approval": "检查已通过，等待签核。",
        "design": "检查已通过，等待设计复核。",
        "customer": "检查已通过，等待客户确认。",
        "acceptance": "检查已通过，等待逐条验收。",
    }
    if info["phase"] in messages:
        return _persist(root, data, "completed", "done", messages[info["phase"]])
    return _persist(root, data, "paused", "checks", "待完成项目检查。请核对 progress 中的下一步。")


def run_plan(
    root,
    at,
    *,
    runtime="native",
    allow_write=False,
    run_checks=False,
    jobs=2,
    timeout=600,
    review_runtime=None,
    adapter=None,
    wait=None,
    actor=None,
):
    """One synchronous run. Only trusted local arguments can grant capabilities.

    The caller must not supply arbitrary HTTP options. A web owner should provide
    only an inspected revision under the limits set when the service was started.
    """
    if runtime not in RUNTIMES or (review_runtime is not None and review_runtime not in RUNTIMES):
        raise ValueError("执行器无效。")
    if (
        type(jobs) is not int
        or not 1 <= jobs <= 4
        or type(timeout) is not int
        or not 1 <= timeout <= 86400
        or type(allow_write) is not bool
        or type(run_checks) is not bool
        or (wait is not None and (type(wait) is not int or not 1 <= wait <= 900))
    ):
        raise ValueError("请核对并发、时限和执行权限。")
    if "adapter" in (runtime, review_runtime):
        adapter = runtimes.adapter_path(adapter, root)
    elif adapter is not None:
        raise ValueError("未选择 adapter，不能指定程序。")
    args = SimpleNamespace(
        actor=actor,
        runtime=runtime,
        review_runtime=review_runtime,
        adapter=adapter,
        assign=[],
        allow_write=allow_write,
        jobs=jobs,
        timeout=timeout,
    )
    with project.lock(root, OWNER):
        with _coordinator(root):
            scope, iteration, phase = _authorize(root, at, args, run_checks)
            flags = dict(
                runtime=runtime,
                review_runtime=review_runtime or runtime,
                jobs=min(jobs, scope["budget"]["max_jobs"]),
                run_checks=run_checks,
                allow_write=phase == "build" and allow_write,
            )
            data = {"id": secrets.token_hex(16), "iteration": iteration, "phase": phase, **flags}
            _persist(
                root,
                data,
                "waiting" if wait else "running",
                "wait" if wait else "build",
                "等待工作台确认。" if wait else "正在核对执行范围。",
            )
        try:
            if wait:
                grant = {**flags, "candidate": scope["candidate"], "revision": scope["revision"]}
                response = relay.receive(root, "agent", wait, execution=grant)
                args.actor = response.get("actor")
                if not response["received"]:
                    return _persist(root, data, "expired", "wait", "等待超时，未派工。")
            with _coordinator(root):
                return _execute(root, scope, args, data)
        except Exception:
            _persist(
                root, data, "failed", data["stage"], "执行失败。核对进度、交接记录和原执行器后重新预览。"
            )
            raise
        except BaseException:
            _persist(root, data, "interrupted", data["stage"], "执行器已中断，请核对实际改动后重新预览。")
            raise
