"""Terminal interface, also suitable for scripted use."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__, dispatch, iteration as it, project, roles, runtimes, snapshot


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
    init = add("init", help="安装到项目目录，不覆盖已有文件")
    init.add_argument("path", nargs="?", type=Path)
    init.add_argument("--host", choices=[*project.HOSTS, "all", "none"], default="all")
    init.add_argument("--dry-run", action="store_true")
    init.add_argument("--upgrade", action="store_true", help="更新未被手动修改的托管文件")
    add("uninstall", help="只移除未被修改的工具和 Skill").add_argument("--dry-run", action="store_true")
    add("doctor", help="本地检查配置和可用 CLI，不发送请求")
    search = add("roles", help="在离线角色目录中检索")
    search.add_argument("query", nargs="?", default="")
    search.add_argument("--limit", type=positive, default=10)
    add("role", help="查看一位专家的完整定义").add_argument("id")
    start = add("start", help="创建一轮迭代并按风险选择专家")
    start.add_argument("request")
    start.add_argument("--path", action="append", default=[], help="预计影响路径，可重复")
    start.add_argument("--role", action="append", default=[], help="额外评审角色，可重复")
    start.add_argument("--accept", action="append", default=[], help="附加验收标准，可重复")
    add("invite", help="本轮追加一个独立评审角色，重新核对候选").add_argument("role")
    add("status", help="扫描最新代码和规则，展示任务、风险及验证状态")
    add("handoff", help="输出可交接的 Markdown 摘要")
    add("history", help="列出已归档迭代")
    add("brief", help="生成原生子代理任务书").add_argument(
        "task", help="build 或 status 中的评审角色 ID"
    )
    record = add("record", help="登记真实的子代理或人工工作结果")
    record.add_argument("task")
    record.add_argument("--by", required=True, help="实际执行者标识")
    record.add_argument("--note", required=True, help="简短结论及证据，- 从 stdin 读取")
    record.add_argument("--at", help="评审开始时 status 中的 candidate 值，评审必填")
    record.add_argument("--changes", action="store_true", help="评审要求返工")
    run = add("run", help="显式调用本机 CLI。默认仅执行待办评审")
    run.add_argument("stage", choices=["build", "reviews", "all"], default="reviews", nargs="?")
    run.add_argument("--runtime", choices=list(project.HOSTS), required=True)
    run.add_argument("--review-runtime", choices=list(project.HOSTS), help="改用另一 CLI 评审")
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
    if cmd == "init":
        dest = (start / args.path).resolve() if args.path else start
        hosts = list(project.HOSTS) if args.host == "all" else [] if args.host == "none" else [args.host]
        return project.install(dest, hosts, args.dry_run, args.upgrade)
    root = project.locate(start)
    if cmd == "uninstall" and args.dry_run:
        return project.uninstall(root, True)
    if cmd == "doctor":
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
    if cmd == "roles":
        return roles.search(root, args.query, args.limit)
    if cmd == "role":
        return roles.role_body(root, args.id)
    with project.lock(root):
        if cmd == "uninstall":
            return project.uninstall(root)
        if cmd == "history":
            files = sorted(project.safe(root, ".agency/local/history").glob("*.json"))
            return [project.read(root, f.relative_to(root))["result"] for f in files]
        if cmd == "start":
            s = it.start(root, args.request, args.path, args.role, args.accept)
        else:
            s = it.load(root)
        if cmd == "status" and s.get("closed"):
            return s["result"]
        if cmd == "handoff" and s.get("closed"):
            return s["handoff"]
        it.editable(s)
        if cmd == "invite" and args.role not in s["extra"]:
            s["extra"].append(args.role)
        p = it.plan(root, s)
        it.save(root, s)
        if cmd == "brief":
            return it.brief(root, s, p, args.task)
        if cmd == "handoff":
            return it.handoff(s, p)
        if cmd == "record":
            note = sys.stdin.read() if args.note == "-" else args.note
            it.record(s, p, args.task, args.by, note, args.at, args.changes)
        if cmd == "run":
            return dispatch.execute(root, s, p, args)
        if cmd == "verify":
            argv = args.command
            if argv[:1] == ["--"]:
                argv = argv[1:]
            return it.verify(root, s, args.name, argv, args.timeout, args.replace_command)
        if cmd in ("finish", "abandon"):
            it.close(root, s, p, getattr(args, "reason", None))
        it.save(root, s)
        return it.overview(s, p)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = perform(args)
        print(result if isinstance(result, str) else json.dumps(result, indent=2, ensure_ascii=False))
        if args.cmd == "verify" and result["outcome"] != "pass":
            return 1
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"repo-agency · {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("中断，请用 status 核对当前代码。", file=sys.stderr)
        return 130
