"""Isolated subscription trial. Only a newly created copy receives an offline runner."""

import base64
from importlib.resources import files
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import harness, hub, iteration, project

PATHS = ["policy.txt", "index.html"]
CHECKS = {"billing": [sys.executable, "-E", "-S", "-B", "-X", "utf8", "verify.py"]}


def create(parent):
    git = shutil.which("git")
    if not git:
        raise ValueError("运行示例需要安装 Git。只想试算，可直接打开 examples/subscription/index.html。")
    parent = parent.expanduser().resolve()
    parent.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="订阅升级-", dir=parent))
    # Never inherit a caller's repository, templates, commit signing or hooks.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")

    def run(*args):
        subprocess.run(
            [
                git,
                "-c",
                "core.autocrlf=false",
                "-c",
                "core.hooksPath=" + str(root / ".git/hooks"),
                "-c",
                "user.name=Repo Agency Trial",
                "-c",
                "user.email=trial@example.invalid",
                *args,
            ],
            cwd=root,
            env=env,
            capture_output=True,
            check=True,
            timeout=20,
        )

    try:
        sources = project.trial_files()
        for name, content in sources.items():
            project.write(root, name, content)
        run("init", "--quiet", "--template=")
        run("add", "--", *sources)
        run("commit", "--quiet", "-m", "Start isolated subscription example")
        project.install(root, [])
        config = project.read(root, project.CONFIG)
        config["checks"] = CHECKS
        project.write(root, project.CONFIG, project.encode(config))

        # Seed through the ordinary team API. No policy, implementation or sign-off is preselected.
        room = hub.Hub([root])
        pid = next(iter(room.roots))
        session = room.connect(room.invite("owner").split("#join=")[1])["session"]
        stamp = room.route(session, dict(op="view", project=pid))["stamp"]
        uploads = [
            dict(name=k, data=base64.b64encode(sources[k]).decode()) for k in ("需求单.md", "报价表.csv")
        ]
        room.route(session, dict(op="draft", project=pid, stamp=stamp, files=uploads, require_customer=False))
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return root


def open_trial(parent):
    root = create(parent)
    options = dict(runtime="trial", allow_write=True, run_checks=True, checks=CHECKS, qa_checks=False)
    return root, hub.server([root], execution=options)


def validate(root, state, tasks):
    instructions = {t["id"]: t["paths"] for t in tasks}
    if instructions != {"t1": [PATHS[0]], "t2": [PATHS[1]]}:
        raise ValueError("示例只执行 policy.txt 和 index.html 两项任务，请按原顺序核对分工。")
    answers = {q["id"]: q["answer"] for q in state.get("requirements", {}).get("decisions", [])}
    rule = answers.get("billing-start")
    if rule not in ("same_day", "next_day"):
        raise ValueError("示例只支持需求单与报价表中的两种起算日。")
    originals = project.trial_files()
    for name, content in originals.items():
        if name not in PATHS and project.safe(root, name).read_bytes() != content:
            raise ValueError("示例源文件已更改，请重新打开一份示例。")
    if iteration.config(root).get("checks") != CHECKS:
        raise ValueError("示例检查已更改，请重新打开一份示例。")
    return rule


def run(root, at, actor):
    state = iteration.load(root)
    rule = validate(root, state, state["tasks"])
    with tempfile.TemporaryDirectory() as folder:
        adapter = Path(folder).resolve() / "worker.py"
        adapter.write_bytes(files("repo_agency").joinpath("trial_worker.py").read_bytes())
        adapter.with_suffix(".txt").write_text(rule, encoding="ascii")
        return harness.run_plan(
            root,
            at,
            actor=actor,
            runtime="adapter",
            adapter=str(adapter),
            allow_write=True,
            run_checks=True,
            timeout=40,
        )


def launch(args):
    from . import launcher

    root, http = open_trial(args.parent)
    with http:
        print("本机示例 · 固定脚本，不调用模型", root, flush=True)
        link = http.hub.invite("owner")
        print("一次性入口（请勿转发）", link, flush=True)
        if not args.no_open:
            launcher._browse(link)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
