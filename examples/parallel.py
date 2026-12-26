"""Run an offline native-host simulation with real worktrees, patches and acceptance checks."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time


REQUEST = "修复多租户席位计费。仅本租户有效管理员可查，排除访客和停用成员，按用户去重。"
LESSON = "先按租户、启用状态与角色筛选，再按用户去重。保留跨租户同名用户的回归样例。"
PYTHON = [sys.executable, "-B", "-S", "-X", "utf8"]
RUN = ["run", "all", "--runtime", "native", "--jobs", "2", "--allow-write", "--run-checks"]

# Fixed edits stand in for three model responses. The host only writes the file a task owns.
EDITS = {
    "auth.py": """def may_view(rows, tenant, actor):
    return any(org == tenant and user == actor and role == "admin" and active
               for org, user, role, active in rows)
""",
    "billing.py": """def seats(rows, tenant):
    return len({user for org, user, role, active in rows
                if org == tenant and active and role in {"admin", "member"}})
""",
    "test_seats.py": """import unittest
from auth import may_view
from billing import seats


class Seats(unittest.TestCase):
    rows = [
        ("a", "alex", "admin", True),
        ("a", "bo", "member", True),
        ("a", "bo", "member", True),
        ("a", "cy", "guest", True),
        ("a", "dev", "admin", False),
        ("b", "alex", "member", True),
        ("b", "eve", "admin", True),
    ]

    def test_access(self):
        self.assertIs(may_view(self.rows, "a", "alex"), True)
        self.assertIs(may_view(self.rows, "b", "alex"), False)
        self.assertIs(may_view(self.rows, "a", "dev"), False)

    def test_billing(self):
        self.assertEqual(seats(self.rows * 2, "a"), 2)
        self.assertEqual(seats(self.rows, "b"), 2)
        self.assertEqual(seats([], "a"), 0)
""",
}
REVIEWS = {
    "engineering-code-reviewer": ("test_seats", "完整回归测试通过"),
    "engineering-identity-access-engineer": ("test_seats.Seats.test_access", "跨租户权限被拒绝"),
    "engineering-payments-billing-engineer": (
        "test_seats.Seats.test_billing",
        "重复输入不增加席位",
    ),
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def demo(base, archive):
    root = base / "saas"
    root.mkdir()
    git = shutil.which("git")
    require(git, "需要安装 Git。")
    # Keep repository selection, Git settings, temp worktrees and model credentials isolated.
    env = {k: os.environ[k] for k in ("SystemRoot", "COMSPEC", "PATHEXT") if k in os.environ}
    env.update(
        PATH=os.path.dirname(git),
        HOME=str(base),
        USERPROFILE=str(base),
        TMPDIR=str(base),
        TEMP=str(base),
        TMP=str(base),
        GIT_CONFIG_NOSYSTEM="1",
    )
    installed = root / ".agency/agency.pyz"

    def execute(cmd, cwd=root):
        out = subprocess.run(cmd, cwd=cwd, env=env, timeout=30, capture_output=True, encoding="utf-8")
        require(out.returncode == 0, out.stderr or "命令执行失败")
        return out.stdout

    def agency(*args):
        program = archive if args[0] == "init" else installed
        text = execute([*PYTHON, "-I", program, *args])
        return text if args[0] == "worker-brief" else json.loads(text)

    execute([git, "init", "--quiet", "--template="])
    (root / "auth.py").write_text("def may_view(rows, tenant, actor):\n    return True\n")
    (root / "billing.py").write_text("def seats(rows, tenant):\n    return len(rows)\n")
    execute([git, "add", "auth.py", "billing.py"])
    execute(
        [
            git,
            "-c",
            "user.name=Demo",
            "-c",
            "user.email=demo@example.invalid",
            "commit",
            "--quiet",
            "-m",
            "Initial example",
        ]
    )
    agency("init", "--host", "none")
    config_file = root / ".agency/config.json"
    config = json.loads(config_file.read_text(encoding="utf-8"))
    config["checks"] = {"unit": [*PYTHON, "-m", "unittest", "-v", "test_seats"]}
    config_file.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    agency("start", REQUEST)
    graph = agency("plan", *(f"--paths={name}" for name in EDITS))
    targets = {t["id"]: t["paths"][0] for t in graph["tasks"]}
    require([len(w) for w in graph["waves"]] == [2, 1], "预期两个并行实现任务和一个后续测试任务")
    require(set(targets.values()) == set(EDITS), "任务与预期文件不一致")
    for index, wave in enumerate(graph["waves"], 1):
        print(f"第 {index} 批", "、".join(f"{key} → {targets[key]}" for key in wave))

    def handle(job):
        key, task = job["id"], job["task"]
        cwd = Path(job["cwd"]).resolve(strict=True)
        prompt = agency("worker-brief", key)
        require(REQUEST in prompt, "未收到原始需求")
        if job["writable"]:
            require(cwd.is_relative_to(base) and not cwd.is_relative_to(root), "工作树未隔离")
            name = targets[task]
            require(name in prompt and (cwd / ".git").is_file(), "未收到工作树或目标文件")
            if name == "test_seats.py":
                for source in ("auth.py", "billing.py"):
                    require((cwd / source).read_text() == EDITS[source], "上游修改未进入测试工作树")
            (cwd / name).write_text(EDITS[name], encoding="utf-8")
            note = f"模拟实现已在独立工作树写入 {name}"
            if name == "test_seats.py":
                execute(config["checks"]["unit"], cwd)
                note += "，两项集成测试通过"
        else:
            require(cwd == root and task in REVIEWS, "评审任务不符")
            target, evidence = REVIEWS[task]
            execute([*PYTHON, "-m", "unittest", target])
            note = f"模拟独立评审运行 {target}，{evidence}\nVERDICT: PASS"
        agency("worker-return", key, "--note", note)
        return task, note.splitlines()[0]

    print("$ repo-agency", *RUN, flush=True)
    pending = set(targets) | set(REVIEWS)
    first_wave = True
    deadline = time.monotonic() + 90
    with tempfile.TemporaryFile() as log:
        controller = subprocess.Popen(
            [*PYTHON, "-I", installed, *RUN, "--timeout", "45"],
            cwd=root,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                while controller.poll() is None:
                    require(time.monotonic() < deadline, "等待协调进程超时")
                    jobs = agency("workers")
                    if not jobs or (first_wave and len(jobs) < 2):
                        time.sleep(0.05)
                        continue
                    if first_wave:
                        require(
                            {j["task"] for j in jobs} == set(graph["waves"][0]),
                            "首批任务未并行派出",
                        )
                        require(len({j["cwd"] for j in jobs}) == 2, "并行任务共用同一个工作树")
                        first_wave = False
                    for task, evidence in pool.map(handle, jobs):
                        pending.remove(task)
                        print(task, evidence, flush=True)
        finally:
            if controller.poll() is None:
                controller.kill()
            controller.wait()
        log.seek(0)
        require(controller.returncode == 0, log.read().decode("utf-8", errors="replace"))

    status = agency("status")
    require(not pending and status["phase"] == "ready", "仍有任务或评审未通过")
    require(status["checks"] == {"unit": "pass"}, "集成后的项目检查未通过")
    require(set(status["changed"]) == set(EDITS), "集成结果不符")
    print("主工作区已合入 3 个文件，项目检查通过。")
    role = "engineering-payments-billing-engineer"
    agency("rate", role, "5", "--reason", "重复输入回归已验证")
    agency("learn", LESSON)
    require(agency("finish")["phase"] == "finished", "归档失败")
    result = agency("insights")
    require(result["finished"] == 1 and result["roles"][role]["mean"] == 5, "历史统计异常")
    require(result["lessons"][0]["note"] == LESSON, "复盘经验未归档")
    print("$ repo-agency insights")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="模拟宿主接收并行任务并回传独立评审结果")
    parser.add_argument(
        "pyz",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "dist/repo-agency.pyz",
    )
    archive = parser.parse_args().pyz.resolve()
    require(archive.is_file(), "请先运行 python3 tools/build.py，或传入已信任的 pyz。")
    print("离线演示。实现者和评审者均为脚本模拟，工作树、代码修改、回归测试与归档均真实执行。")
    with tempfile.TemporaryDirectory(prefix="agency-parallel-") as directory:
        demo(Path(directory).resolve(), archive)
