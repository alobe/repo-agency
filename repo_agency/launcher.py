"""Install one personal Skill and manage one local workbench per project."""

import json
import os
import re
from contextlib import closing
from http.client import HTTPConnection, HTTPException
import subprocess
import sys
import tempfile
from threading import Thread
import time
from importlib.resources import files
from pathlib import Path

from . import __version__, iteration, project

STATE = ".agency/local/workbench.json"
LOCK = ".agency/local/workbench.lock"
RECEIPT = ".repo-agency.json"
PROGRAM = "scripts/agency.pyz"


def register(add):
    skill = add("skill", help="管理当前用户的 agency-iterate 技能，供多个项目复用")
    skill.add_argument("action", choices=["install", "status", "remove"])
    skill.add_argument("--host", required=True, choices=list(project.HOSTS))
    skill.add_argument("--dry-run", action="store_true", help="只预览，不写入或启动")
    skill.add_argument("--upgrade", action="store_true", help="更新未修改的用户技能")
    skill.add_argument("--launch", action="store_true", help="安装后初始化并打开当前项目")
    skill.add_argument("--no-open", action="store_true", help="启动后只返回网址")
    bench = add("workbench", help="后台打开、查看或停止当前项目的本机工作台")
    bench.add_argument("action", choices=["open", "status", "stop"], nargs="?", default="open")
    bench.add_argument("--source", action="append", default=[], help="用本机文件或文件夹预填草稿，可重复")
    bench.add_argument("--port", type=int, default=0, help="首次启动的端口，默认自动选择")
    bench.add_argument("--no-open", action="store_true", help="只返回网址，不打开浏览器")


def _personal_files(host):
    program = project.bundle()
    skill = files("repo_agency").joinpath("skill.md").read_text(encoding="utf-8")
    start = skill.index("<!-- program -->")
    end = skill.index("<!-- /program -->") + len("<!-- /program -->")
    path = Path(project.skill_path(host)).parent.as_posix()
    instructions = (
        f'这是用户技能 v{__version__}。下文 `RA` 代表 `python3 -I -S "$HOME/{path}/{PROGRAM}"`'
        f"（Windows 用 `py -3 -I -S` 和用户目录）。首次运行前核对程序 SHA-256 为 "
        f"`{project.digest(program)}`，不匹配就停止。在用户指定的项目根目录执行，"
        "不要切换到技能目录，也不要运行项目里来源不明的程序。"
    )
    payload = {"SKILL.md": (skill[:start] + instructions + skill[end:]).encode(), PROGRAM: program}
    payload[RECEIPT] = project.encode(
        {
            "tool": "repo-agency",
            "host": host,
            "version": __version__,
            "managed": {name: project.digest(data) for name, data in payload.items()},
        }
    )
    return payload


def personal(args):
    if args.action != "install" and (args.upgrade or args.launch or args.no_open):
        raise ValueError("--upgrade、--launch、--no-open 仅用于 skill install。")
    home = Path.home().resolve()
    target = project.safe(home, str(Path(project.skill_path(args.host)).parent))
    result = {"host": args.host, "path": str(target), "dry_run": args.dry_run, "installed": False}
    if target.exists():
        if not project.safe(target, RECEIPT).is_file():
            raise ValueError(f"保留已有非托管技能目录 {target}")
        prior = project.read(target, RECEIPT)
        if (
            not isinstance(prior, dict)
            or prior.get("tool") != "repo-agency"
            or prior.get("host") != args.host
            or not isinstance(prior.get("managed"), dict)
            or set(prior["managed"]) != {"SKILL.md", PROGRAM}
        ):
            raise ValueError("用户技能安装记录无效，未改动。")
        modified = []
        for name, checksum in prior["managed"].items():
            item = project.safe(target, name)
            if not item.is_file() or project.digest(item.read_bytes()) != checksum:
                modified.append(name)
        result.update(installed=True, version=prior.get("version"), modified=modified)
        if args.action == "status":
            return result
        if modified:
            raise ValueError("用户技能已被修改，未改动 " + ", ".join(modified))
        if args.action == "remove":
            if not args.dry_run:
                for name in [*prior["managed"], RECEIPT]:
                    project.safe(target, name).unlink()
                for folder in [target / "scripts", target]:
                    if not any(folder.iterdir()):
                        folder.rmdir()
            return dict(result, installed=args.dry_run, files=[*prior["managed"], RECEIPT])
    elif args.action != "install":
        return result

    payload = _personal_files(args.host)
    if result["installed"] and project.safe(target, RECEIPT).read_bytes() == payload[RECEIPT]:
        return dict(result, files=[])
    if result["installed"] and not args.upgrade:
        raise ValueError("已有其他版本的用户技能。核对变更后用 skill install --upgrade 更新。")
    if not args.dry_run:
        if result["installed"]:
            for name, data in payload.items():
                project.write(target, name, data)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=target.parent) as temp:
                for name, data in payload.items():
                    project.write(Path(temp), name, data)
                os.rename(temp, target)
        result.update(installed=True, version=__version__)
    return dict(result, files=list(payload))


def _running(root):
    """A stale record cannot start a browser. Never signal a PID from a file."""
    state = project.safe(root, STATE)
    if not state.is_file() or not project.safe(root, LOCK).is_file():
        return None
    try:
        with project.lock(root, LOCK):
            return None
    except project.LockBusy:
        try:
            record = project.read(root, STATE)
        except FileNotFoundError:
            return None
    port = record.get("port") if isinstance(record, dict) else None
    if type(port) is not int or not 0 < port <= 65535:
        raise ValueError("工作台记录无效，请关闭旧工作台。")
    return {"url": f"http://127.0.0.1:{port}", "version": record["version"]}


def _detach(script, *args):
    flags = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS}
        if os.name == "nt"
        else {"start_new_session": True}
    )
    process = subprocess.Popen(
        [sys.executable, "-I", "-S", "-B", "-c", script, *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **flags,
    )
    # The desktop picker may outlive many browser and workbench processes.
    # Reap finished children without keeping the parent alive on exit.
    Thread(target=process.wait, daemon=True).start()
    return process


def _browse(url):
    _detach("import sys, webbrowser; webbrowser.open(sys.argv[1])", url)


def serve(root, port, open_browser=False):
    from . import dashboard

    running = _running(root)
    if running:
        print("Repo Agency · " + running["url"], flush=True)
        if open_browser:
            _browse(running["url"])
        return 0
    with project.lock(root, LOCK), dashboard.server(root, port) as httpd:
        state = project.safe(root, STATE)
        project.write(
            root,
            STATE,
            project.encode(
                {"port": httpd.server_port, "version": __version__, "session_digest": httpd.session_digest}
            ),
        )
        try:
            url = "http://" + httpd.address
            print("Repo Agency · " + url, flush=True)
            if open_browser:
                _browse(url)
            # Only a local process with access to the project can request shutdown.
            httpd.timeout = 0.25
            while state.exists():
                httpd.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            state.unlink(missing_ok=True)
    return 0


def _spawn(root, port, program):
    # Load this exact source tree, site-packages directory or pyz. Never load
    # Python modules from the user's working directory or PYTHONPATH.
    child = _detach(
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "from pathlib import Path; from repo_agency.launcher import serve; "
        "serve(Path(sys.argv[2]), int(sys.argv[3]))",
        str(program or Path(__file__).resolve().parents[1]),
        str(root),
        str(port),
    )
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        running = _running(root)
        if running:
            return running
        if child.poll() is not None:
            break
        time.sleep(0.05)
    if child.poll() is None:
        child.terminate()
    raise ValueError("未能启动工作台，请检查端口是否可用，或用 ui --no-open 查看详细错误。")


def _prefill(root, running, sources):
    """Send paths directly to this project's server. No paths or file text in URLs."""
    record = project.read(root, STATE)
    origin = running["url"]
    if origin != f"http://127.0.0.1:{record['port']}" or not record.get("session_digest"):
        raise ValueError("请停止旧工作台后用新版重新打开。")
    try:
        # Loopback only. No proxy or redirects. Verify the server before supplying paths.
        with closing(HTTPConnection("127.0.0.1", record["port"], timeout=45)) as conn:
            conn.request("GET", "/")
            page = conn.getresponse()
            match = re.search(rb'\btoken\s*=\s*"([0-9a-f]{64})"', page.read(1024 * 1024))
            if page.status != 200 or not match or project.digest(match[1]) != record["session_digest"]:
                raise ValueError("无法确认本项目工作台，请重新启动。")
            conn.request(
                "POST",
                "/intake",
                project.encode({"action": "prepare", "paths": sources}),
                {"X-Agency-Token": match[1].decode(), "Origin": origin, "Content-Type": "application/json"},
            )
            reply = conn.getresponse()
            data = json.loads(reply.read(65536))
            if reply.status != 200 or not re.fullmatch("[0-9a-f]{40}", data.get("draft", "")):
                raise ValueError(data.get("error", "无法创建资料草稿。"))
            return {
                **running,
                "url": origin + "/#draft=" + data["draft"],
                "files": data["files"],
                "skipped": data["skipped"],
            }
    except (OSError, HTTPException) as exc:
        raise ValueError("无法连接本机工作台，请检查 workbench status。") from exc


def workbench(start, action, port, no_open, *, program=None, sources=()):
    if sources and action != "open":
        raise ValueError("--source 仅在打开工作台时使用。")
    if not 0 <= port <= 65535:
        raise ValueError("端口号应在 0–65535 之间。")
    root = project.locate(start, missing_ok=True)
    initialized = root is None
    if initialized:
        if action != "open":
            return {"running": False, "project": str(start)}
        root = next((p for p in (start, *start.parents) if (p / ".git").exists()), start)
        if root in (root.parent, Path.home().resolve()):
            raise ValueError("请指定具体项目目录。")
        project.install(root, [])
    manifest = project.read(root, project.MANIFEST)
    if not isinstance(manifest, dict) or manifest.get("tool") != "repo-agency":
        raise ValueError("已有其他工具的 .agency/installation.json")
    result = {"project": str(root), "project_version": manifest.get("version")}
    running = _running(root)
    if action == "stop" and running:
        project.safe(root, STATE).unlink(missing_ok=True)
        deadline = time.monotonic() + 5
        while True:
            try:
                with project.lock(root, LOCK):
                    break
            except project.LockBusy:
                if time.monotonic() > deadline:
                    raise ValueError("工作台还在关闭，请稍后查看状态。")
                time.sleep(0.05)
        running = None
    if action == "open":
        result.update(initialized=initialized, reused=bool(running))
        if not running:
            iteration.config(root)
            running = _spawn(root, port, program)
        if sources:
            running = _prefill(root, running, sources)
        if not no_open:
            _browse(running["url"])
    if running:
        result.update(running)
        if running["version"] != result["project_version"]:
            result["warning"] = "工作台与项目版本不同。项目文件未升级。"
    return dict(result, running=bool(running))


def perform(args):
    start = args.project.resolve()
    if args.cmd == "workbench":
        return workbench(start, args.action, args.port, args.no_open, sources=args.source)
    result = personal(args)
    if args.launch and not args.dry_run:
        # The downloaded installer may be removed as soon as this command exits.
        program = Path(result["path"]) / PROGRAM
        result["workbench"] = workbench(start, "open", 0, args.no_open, program=program)
        result["url"] = result["workbench"]["url"]
    return result
