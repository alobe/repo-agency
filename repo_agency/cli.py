"""Terminal interface, also suitable for scripted use."""

import argparse
from contextlib import nullcontext
import json
import subprocess
import sys
from pathlib import Path

from . import (
    __version__,
    dispatch,
    iteration as it,
    launcher,
    materials,
    memory,
    planner,
    project,
    roles,
    runtimes,
    snapshot,
    team,
)


def positive(x):
    n = int(x)
    if n <= 0:
        raise argparse.ArgumentTypeError("必须为正数")
    return n


def parser():
    cli = argparse.ArgumentParser(
        prog="repo-agency", description="在现有软件项目内选择专家、协调实现和评审、记录验收。"
    )
    cli.add_argument("-C", "--project", type=Path, default=Path.cwd(), help="项目目录，默认当前目录")
    cli.add_argument("--version", action="version", version=__version__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser
    launcher.register(add)
    from . import harness, hub

    harness.register(add)
    hub.register(add)
    add("desktop", help="打开桌面项目选择器")
    trial = add("trial", help="在独立副本体验订阅升级。需要 Git，不调用模型")
    trial.add_argument(
        "--parent", type=Path, default=Path.home() / ".repo-agency/trials", help="示例副本的上级目录"
    )
    trial.add_argument("--no-open", action="store_true", help="只显示一次性入口")
    listener = add("receive", help="等候一次本机工作台交接，不执行命令")
    listener.add_argument("--host", choices=[*project.HOSTS, "agent"], default="agent")
    listener.add_argument("--timeout", type=positive, default=300)
    delivery = add("delivery", help="逐条验收、交付与客户反馈")
    delivery.add_argument(
        "action",
        nargs="?",
        default="show",
        choices=["show", "enable", "record", "share", "feedback", "followup"],
    )
    payload = delivery.add_mutually_exclusive_group()
    payload.add_argument("--file", type=Path, help="JSON 数据文件，- 为标准输入")
    payload.add_argument("--data", help="JSON 数据对象")
    ui = add(
        "ui",
        help="首次自动安装到当前目录，启动本机工作台并打开浏览器",
        description=(
            "在项目根目录首次运行会安装工具及宿主技能。已有安装时直接复用，"
            "包括从子目录启动。更新源码后请用新版程序运行 init --upgrade。"
        ),
    )
    ui.add_argument("--port", type=int, default=0, help="监听端口，默认 0 由系统选择")
    ui.add_argument("--no-open", action="store_true", help="只显示本机网址，不打开浏览器")
    progress = add("progress", help="查看阶段、完成数、阻塞和下一步，执行期间也可用")
    progress.add_argument("--json", action="store_true", help="输出结构化 JSON")
    init = add("init", help="安装到项目目录，不覆盖已有文件")
    init.add_argument("path", nargs="?", type=Path)
    init.add_argument("--host", choices=[*project.HOSTS, "all", "none"], default="all")
    init.add_argument("--dry-run", action="store_true")
    init.add_argument("--upgrade", action="store_true", help="更新未被手动修改的托管文件")
    add("uninstall", help="只移除未被修改的工具和 Skill").add_argument("--dry-run", action="store_true")
    add("workers", help="列出执行中的原生任务和工作区")
    add("worker-brief", help="读取原生任务指令").add_argument("id")
    respond = add("worker-return", help="向等待中的协调进程返回任务证据")
    respond.add_argument("id")
    respond.add_argument("--note", required=True)
    respond.add_argument("--fail", action="store_true")
    add("analyze", help="读取语言、技术栈、业务模块、依赖和可能的检查")
    add("insights", help="统计历史角色表现、返工与复盘经验")
    add("graph", help="展示任务图、依赖和可执行任务")
    plan = add("plan", help="拆解需求并启用任务图")
    source = plan.add_mutually_exclusive_group()
    source.add_argument("--file", type=Path, help="包含任务数组的 JSON 文件，- 读取标准输入")
    source.add_argument("--runtime", choices=list(project.HOSTS), help="显式使用本机只读模型规划")
    plan.add_argument("--paths", action="append", default=[], help="分配的精确可写路径，可重复")
    plan.add_argument("--replace", action="store_true", help="替换现有任务图并作废关联证据")
    plan.add_argument("--preview", action="store_true", help="仅查看结果")
    add("task-brief", help="生成图中一项任务的独立指令").add_argument("id")
    task = add("task-record", help="登记人工或原生子代理完成的一项任务")
    task.add_argument("id")
    task.add_argument("--by", required=True)
    task.add_argument("--note", required=True)
    task.add_argument("--at", required=True)
    add("reopen", help="重做任务及所有下游任务").add_argument("id")
    retire = add("retire", help="退出非强制评审角色")
    retire.add_argument("role")
    retire.add_argument("--reason", required=True)
    rate = add("rate", help="评价本轮实际参与的角色")
    rate.add_argument("role")
    rate.add_argument("score", type=int, choices=range(1, 6))
    rate.add_argument("--reason", required=True)
    add("learn", help="记录可传入同类任务的经验").add_argument("note")
    add("mcp", help="通过标准输入输出提供 MCP 工具").add_argument("--writable", action="store_true")
    dashboard = add("dashboard", help="导出离线工作台，或在本机启动管理界面")
    dashboard.add_argument("--serve", action="store_true", help="仅监听本机")
    dashboard.add_argument("--port", type=int, default=0)
    check = add("doctor", help="本地检查配置和可用 CLI，不发送请求")
    check.add_argument("--roles", action="store_true", help="检查全部角色、绑定资源、权限和工作流")
    upgrade = add("sync-rules", help="预览 2.4 新增的评审规则，保留现有项目规则")
    upgrade.add_argument("--apply", action="store_true", help="将缺少的规则追加到项目配置")
    search = add("roles", help="在离线角色目录中检索")
    search.add_argument("query", nargs="?", default="")
    search.add_argument("--limit", type=positive, default=10)
    add("role", help="查看一位专家的完整定义").add_argument("id")
    start = add("start", help="创建一轮迭代并按风险选择专家")
    start.add_argument("request", nargs="?")
    start.add_argument("--source", action="append", default=[], help="只读需求文件或目录，可重复")
    start.add_argument(
        "--share-materials", action="store_true", help="将资料文字摘录交给规划、实现和评审 Agent"
    )
    intake = add("materials", help="预览本机需求资料，查看本轮附件")
    intake.add_argument("action", choices=("preview", "list", "show"))
    intake.add_argument("inputs", nargs="*")
    start.add_argument("--acceptance", action="store_true", help="归档前要求逐条验收")
    start.add_argument("--require-customer", action="store_true", help="归档需客户确认")
    start.add_argument("--decisions", help="JSON 决议列表文件，- 使用标准输入")
    start.add_argument("--questions", action="store_true", help="仅预览待解决的问题")
    start.add_argument("--workflow", help="工作流 ID，默认 quick")
    from . import studio

    for domain, description in studio.DOMAINS.items():
        group = add(domain, help=description, description=description)
        group.add_argument("action", nargs="?", default="list")
        src = group.add_mutually_exclusive_group()
        src.add_argument("--file", type=Path, help="JSON 对象文件，- 读取标准输入")
        src.add_argument("--data", help="内联 JSON 对象")
        group.add_argument("--id")
        group.add_argument("--text-file", type=Path, help="从本地文件读取 text，- 读取标准输入")
        if domain == "agent":
            group.add_argument("--apply", action="store_true", help="确认安装已预览的团队包")
        if domain == "workflow":
            for param in ("--at", "--by", "--note"):
                group.add_argument(param)

    start.add_argument("--path", action="append", default=[], help="预计影响路径，可重复")
    start.add_argument("--role", action="append", default=[], help="额外评审角色，可重复")
    start.add_argument("--accept", action="append", default=[], help="附加验收标准，可重复")
    add("invite", help="本轮追加一个独立评审角色，重新核对候选").add_argument("role")
    add("status", help="扫描最新代码和规则，展示任务、风险及验证状态")
    add("handoff", help="输出可交接的 Markdown 摘要")
    add("history", help="列出已归档迭代")
    add("brief", help="生成原生子代理任务书").add_argument("task", help="build 或 status 中的评审角色 ID")
    record = add("record", help="登记真实的子代理或人工工作结果")
    record.add_argument("task")
    record.add_argument("--by", required=True, help="实际执行者标识")
    record.add_argument("--note", required=True, help="简短结论及证据，- 从 stdin 读取")
    record.add_argument("--at", help="评审开始时 status 中的 candidate 值，评审必填")
    record.add_argument("--changes", action="store_true", help="评审要求返工")
    run = add("run", help="显式调用本机 CLI。默认仅执行待办评审")
    run.add_argument("stage", choices=["build", "reviews", "all"], default="reviews", nargs="?")
    run.add_argument("--runtime", choices=[*project.HOSTS, "native", "adapter"], required=True)
    run.add_argument(
        "--review-runtime", choices=[*project.HOSTS, "native", "adapter"], help="改用另一 CLI 评审"
    )
    run.add_argument("--model", help="实现使用的模型")
    run.add_argument("--review-model", help="评审模型")
    run.add_argument("--role-runtime", action="append", default=[], help="角色路由，如 role=codex:model")
    run.add_argument("--allow-route", action="append", default=[], help="允许项目指定的执行器或 执行器:模型")
    run.add_argument("--fallback", help="只读评审的备用执行器或 执行器:模型")
    run.add_argument("--adapter", help="明确授权的本机适配器绝对路径")
    run.add_argument("--assign", action="append", default=[], help="图中任务的执行器覆盖，如 t1=codex")
    run.add_argument("--run-checks", action="store_true", help="依次执行已审阅的项目配置检查")
    run.add_argument("--finish", action="store_true", help="验证通过后归档")
    run.add_argument("--allow-write", action="store_true")
    run.add_argument("--jobs", type=int, choices=range(1, 5), default=2)
    run.add_argument("--timeout", type=positive, default=600)
    check = add("verify", help="执行明确给出的本地命令并把退出状态绑定到候选版本")
    check.add_argument("--name", default="default", help="每一项必过检查使用固定且不同的名称")
    check.add_argument(
        "--replace-command", action="store_true", help="确认更正同名检查的命令，仍校验项目配置"
    )
    check.add_argument("--timeout", type=positive, default=600)
    check.add_argument("command", nargs=argparse.REMAINDER, help="-- 命令 [参数...]")
    add("finish", help="只在当前版本通过所有评审及检查时归档")
    add("abandon", help="中止并保留历史，不撤销代码").add_argument("reason")
    return cli


def perform(args):
    cmd = args.cmd
    start = args.project.resolve()
    if cmd == "trial":
        from . import trial

        return trial.launch(args)
    if cmd == "hub":
        from . import hub

        return hub.launch(args)
    if cmd == "desktop":
        from . import desktop

        return desktop.main()
    if cmd in ("skill", "workbench"):
        return launcher.perform(args)
    if cmd == "init":
        dest = (start / args.path).resolve() if args.path else start
        hosts = list(project.HOSTS) if args.host == "all" else [] if args.host == "none" else [args.host]
        return project.install(dest, hosts, args.dry_run, args.upgrade)
    if cmd == "ui":
        from . import dashboard

        if not 0 <= args.port <= 65535:
            raise ValueError("端口号应在 0–65535 之间。")
        root = project.locate(start, missing_ok=True)
        if root is None:
            project.install(start, list(project.HOSTS))
            root = start
        else:
            manifest = project.read(root, project.MANIFEST)
            if not isinstance(manifest, dict) or manifest.get("tool") != "repo-agency":
                raise ValueError("已有其他工具的 .agency/installation.json")
            it.config(root)
            if manifest.get("version") != __version__:
                print(
                    f"Repo Agency · 工作台版本 {__version__} 与项目安装版本不同。"
                    "本次未更新项目内的程序或技能。升级时在项目根目录用新版程序执行 "
                    "init --upgrade --host none --dry-run，核对后移除 --dry-run 重试。",
                    file=sys.stderr,
                )
        return dashboard.serve(root, args.port, open_browser=not args.no_open)
    if cmd == "materials":
        root = project.locate(start, missing_ok=args.action == "preview") or start
        return materials.cli(root, args.action, args.inputs)
    root = project.locate(start, missing_ok=cmd == "progress")
    if cmd == "harness":
        from . import harness

        return harness.perform(root, args)
    if cmd == "receive":
        from . import relay

        return relay.receive(root, args.host, args.timeout)
    if cmd == "delivery":
        from . import delivery

        value = args.data or "{}"
        if args.file:
            value = sys.stdin.read() if str(args.file) == "-" else args.file.read_text(encoding="utf-8-sig")
        payload = json.loads(value)
        if not isinstance(payload, dict):
            raise ValueError("请提供 JSON 对象。")
        with project.lock(root):
            return delivery.manage(root, args.action, payload)
    if cmd == "progress":
        from . import progress

        report = progress.collect(root)
        return report if args.json else progress.render(report)
    if cmd in ("workers", "worker-brief", "worker-return"):
        from . import native

        if cmd == "workers":
            return native.workers(root)
        if cmd == "worker-brief":
            return native.pending(root, args.id)["prompt"]
        return native.respond(root, args.id, sys.stdin.read() if args.note == "-" else args.note, args.fail)
    if cmd == "mcp":
        from . import mcp

        return mcp.serve(root, writable=args.writable)
    if cmd == "dashboard":
        from . import dashboard

        if args.serve:
            if not 0 <= args.port <= 65535:
                raise ValueError("端口号应在 0–65535 之间。")
            return dashboard.serve(root, args.port)
        return dashboard.export(root)
    if cmd == "analyze":
        from . import insight

        return insight.analyze(root)
    if cmd == "insights":
        return memory.stats(root)
    if cmd == "uninstall" and args.dry_run:
        return project.uninstall(root, True)
    if cmd == "doctor":
        if args.roles:
            from . import role_health

            return role_health.audit(root)
        cfg = it.config(root)
        data = project.read(root, project.MANIFEST)
        return {
            "project": str(root),
            "version": __version__,
            "hosts": data["hosts"],
            "roles": len(roles.load_catalog(root)),
            "rules": len(cfg["rules"]),
            "head": snapshot.capture(root)["head"],
            "cli_found": runtimes.available(),
        }
    if cmd == "sync-rules":
        from . import role_health

        with project.lock(root) if args.apply else nullcontext():
            return role_health.sync(root, args.apply)
    if cmd == "roles":
        return roles.search(root, args.query, args.limit)
    if cmd == "role":
        return roles.role_body(root, args.id)
    readonly = getattr(args, "read_only", False)
    with nullcontext() if readonly else project.lock(root):
        from . import studio

        if cmd in studio.DOMAINS:
            return studio.cli(root, args)
        if cmd == "uninstall":
            return project.uninstall(root)
        if cmd == "history":
            files = sorted(project.safe(root, ".agency/local/history").glob("*.json"))
            return [project.read(root, f.relative_to(root))["result"] for f in files]
        if cmd == "start":
            batch = materials.Batch().collect(root, args.source, []) if args.source else None
            if batch and not batch.files:
                raise ValueError("没有可用的需求资料。" + "、".join(batch.skipped[:4]))
            if not batch and (not args.request or args.share_materials):
                raise ValueError("请提供需求目标，或用 --source 指定需求资料。")
            suggestion = batch.suggest() if batch else {}
            if getattr(args, "questions", False):
                from . import requirements

                return requirements.suggest(
                    args.request or suggestion["title"],
                    args.accept or (suggestion.get("criteria", []) if args.share_materials else []),
                    batch.files if batch else (),
                )
            decisions = getattr(args, "decisions", None)
            s = it.start(
                root,
                args.request or suggestion["title"],
                args.path,
                args.role,
                args.accept or (suggestion.get("criteria", []) if args.share_materials else []),
                attachments=batch,
                share_materials=args.share_materials,
                workflow=getattr(args, "workflow", None),
                acceptance=getattr(args, "acceptance", False),
                require_customer=getattr(args, "require_customer", False),
                decisions=json.loads(
                    sys.stdin.read() if decisions == "-" else Path(decisions).read_text(encoding="utf-8-sig")
                )
                if decisions
                else None,
            )
        else:
            s = it.load(root)
        if cmd == "graph" and s.get("closed"):
            return s.get("graph", s["result"])
        if cmd == "status" and s.get("closed"):
            return s["result"]
        if cmd == "handoff" and s.get("closed"):
            return s["handoff"]
        it.editable(s)
        if cmd != "finish" and hasattr(args, "expected") and it.plan(root, s)["candidate"] != args.expected:
            raise ValueError("当前版本发生变化，请刷新工作台。")
        if cmd == "invite":
            if args.role not in s["extra"]:
                s["extra"].append(args.role)
                s["generation"] = s.get("generation", 0) + 1
            s.get("retired", {}).pop(args.role, None)
        if cmd == "retire":
            active = set(s["extra"]) | (set(s.get("adaptive", [])) - set(s.get("retired", {})))
            if args.role in s["extra"]:
                s["extra"].remove(args.role)
            s.setdefault("retired", {})[args.role] = it.required(args.reason)
            p = it.plan(root, s)
            if args.role in p["reviews"] or args.role not in active:
                raise ValueError("只能退出已加入且不属于项目强制评审的角色。")
            s["generation"] = s.get("generation", 0) + 1
        if cmd == "rate":
            memory.rate(s, args.role, args.score, args.reason)
        if cmd == "learn":
            s.setdefault("lessons", []).append(it.required(args.note)[:800])
        if cmd == "plan":
            if s.get("tasks") and not args.replace:
                raise ValueError("已有任务图。替换时需指定 --replace，旧评审将失效。")
            if args.file:
                if args.paths:
                    raise ValueError("导入时按 JSON 文件分配路径，不能同时指定 --paths。")
                tasks = json.loads(
                    sys.stdin.read() if str(args.file) == "-" else args.file.read_text(encoding="utf-8")
                )
            else:
                previous = [f for task in s.get("tasks", []) for f in task["paths"]]
                targets = [planner.relative(f) for f in args.paths or previous or s.get("targets", [])]
                snap = snapshot.capture(root)
                planner.check_snapshot(root, targets, snap["files"])
                prior = it.plan(root, s, snap)["candidate"] if args.runtime else None
                s["understanding"] = planner.inspect_project(root, s["request"], targets, snap["files"])
                tasks = planner.propose(root, s, it.config(root), targets, args.runtime)
                if prior and prior != it.plan(root, s)["candidate"]:
                    raise ValueError("模型规划期间工作区或策略发生变化，未采用新任务图。")
            team.apply(root, s, tasks, args.replace)
            s["plan_epoch"] = s.get("plan_epoch", 0) + 1
        if cmd == "reopen":
            from . import workflow

            workflow.require_build(s, it.plan(root, s))
            team.invalidate(s, args.id)
            s.pop("last_error", None)
        try:
            p = it.plan(root, s)
        except (ValueError, KeyError, OSError, TypeError) as error:
            if cmd == "abandon":
                return it.abandon_unreadable(root, s, args.reason, error)
            raise
        # Preserve observed risk paths before handing work off. Dashboard actions
        # must only persist once their validation and result construction succeed.
        handoff = cmd in ("task-brief", "task-record", "brief", "handoff", "record", "run", "verify")
        if handoff and not readonly and not hasattr(args, "expected"):
            it.save(root, s)
        if cmd == "task-brief":
            return team.brief(root, s, p, args.id)
        if cmd == "task-record":
            team.record(s, p, args.id, args.by, sys.stdin.read() if args.note == "-" else args.note, args.at)
            p = team.finalize(root, s)
            return team.graph(s, p)
        if cmd == "brief":
            return it.brief(root, s, p, args.task)
        if cmd == "handoff":
            return it.handoff(s, p)
        if cmd == "record":
            note = sys.stdin.read() if args.note == "-" else args.note
            it.record(s, p, args.task, args.by, note, args.at, args.changes)
        if cmd == "run":
            if args.run_checks and not p["checks"]:
                raise ValueError("项目没有配置 checks，不执行。")
            if args.stage == "build" and (args.finish or args.run_checks):
                raise ValueError("自动检查及归档只适用于 all 或 reviews。")
            result = dispatch.execute(root, s, p, args)
            if args.run_checks:
                for label, command in p["checks"].items():
                    if it.plan(root, s)["policy"] != p["policy"]:
                        raise ValueError("项目策略已变化。")
                    outcome = it.verify(root, s, label, command, args.timeout)
                    if outcome["outcome"] != "pass":
                        raise ValueError(f"检查失败 {label}，见 handoff。")
                result = it.overview(s, it.plan(root, s))
            if args.finish:
                it.close(root, s, it.plan(root, s))
                result = s["result"]
            return result
        if cmd == "verify":
            argv = args.command
            if argv[:1] == ["--"]:
                argv = argv[1:]
            return it.verify(root, s, args.name, argv, args.timeout, args.replace_command)
        if cmd in ("finish", "abandon"):
            if cmd == "finish" and hasattr(args, "expected"):
                from . import dashboard

                # Another review or check can update the handoff without changing code.
                if p["candidate"] != args.expected or dashboard.revision(root) != args.expected_revision:
                    raise ValueError("候选版本或交接记录已变化，请刷新后重新确认。")
            it.close(root, s, p, getattr(args, "reason", None))
            return s["result"]
        result = team.graph(s, p) if cmd in ("graph", "plan", "reopen") else it.overview(s, p)
        if cmd == "start" and batch:
            result.update(materials.summary(s), skipped=batch.skipped[:50])
        if not readonly and not (cmd == "plan" and args.preview):
            it.save(root, s)
        return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = perform(args)
        if args.cmd in ("mcp", "ui", "desktop", "hub", "trial") or (args.cmd == "dashboard" and args.serve):
            return result
        print(result if isinstance(result, str) else json.dumps(result, indent=2, ensure_ascii=False))
        if args.cmd == "doctor" and args.roles and not result["ok"]:
            return 1
        if args.cmd == "verify" and result["outcome"] != "pass":
            return 1
        return 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError, subprocess.SubprocessError) as exc:
        print(f"repo-agency · {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("中断，请用 status 核对当前代码。", file=sys.stderr)
        return 130
