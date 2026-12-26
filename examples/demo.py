"""Offline walkthrough. All repo-agency commands and regression tests are real."""

import argparse
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


OLD = """def seat_usage(rows, tenant, actor):
    return len(rows)
"""

FIXED = """def seat_usage(rows, tenant, actor):
    active = [(user, role) for org, user, role, enabled in rows if org == tenant and enabled]
    if not any(user == actor and role in {"admin", "owner"} for user, role in active):
        raise PermissionError
    return len({user for user, role in active if role in {"admin", "owner", "member"}})
"""

TESTS = """import unittest
from billing import seat_usage


class SeatUsageTests(unittest.TestCase):
    rows = [
        ("a", "alex", "admin", True),
        ("a", "bo", "member", True),
        ("a", "bo", "member", True),
        ("a", "chris", "guest", True),
        ("a", "dev", "member", False),
        ("b", "alex", "admin", False),
        ("b", "alex", "member", True),
        ("b", "eve", "owner", True),
    ]

    def test_unique_active_seats(self):
        self.assertEqual(seat_usage(self.rows, "a", "alex"), 2)

    def test_no_cross_tenant_privileges(self):
        with self.assertRaises(PermissionError):
            seat_usage(self.rows, "b", "alex")

    def test_owner_can_query(self):
        self.assertEqual(seat_usage(self.rows, "b", "eve"), 2)
"""

RUN = ("run", "all", "--runtime", "codex", "--review-runtime", "claude", "--allow-write")
REQUEST = "修复多租户席位计费。仅本租户有效管理员和所有者可查，排除访客和停用成员，按用户去重。"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def stub():
    """Emit the wire format expected by the adapters, without invoking a model."""
    require(Path.cwd() == Path(os.environ["DEMO_PROJECT"]), "模拟进程工作目录错误")
    runtime = Path(sys.argv[2]).name
    prompt = sys.stdin.read()
    task = prompt.splitlines()[0].removeprefix("Repo Agency / ")
    file = Path("billing.py")
    require(REQUEST in prompt, "任务缺少原始需求")
    if runtime == "codex":
        require(task == "build" and "workspace-write" in sys.argv, "实现任务授权不符")
        file.write_text(FIXED, encoding="utf-8")
        print(json.dumps({"type": "thread.started", "thread_id": "offline-demo"}))
        print(json.dumps({"type": "turn.started"}))
        print(
            json.dumps(
                {
                    "type": "item.completed",
                    "item": {
                        "type": "agent_message",
                        "text": "模拟实现已修改 billing.py，等待真实回归测试。",
                    },
                }
            )
        )
        print(json.dumps({"type": "turn.completed"}))
    else:
        require(runtime == "claude" and "Read,Grep,Glob" in sys.argv, "评审任务权限不符")
        evidence = {
            "engineering-code-reviewer": "def seat_usage(rows, tenant, actor):",
            "engineering-identity-access-engineer": "if org == tenant and enabled",
            "engineering-payments-billing-engineer": "len({user for user, role in active",
        }[task]
        verdict = "PASS" if evidence in file.read_text(encoding="utf-8") else "CHANGES"
        print(
            json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": f"模拟评审核对片段 {evidence}\nVERDICT: {verdict}",
                }
            )
        )


def demo(base, archive):
    project = base / "saas"
    tools = base / "bin"
    project.mkdir()
    tools.mkdir()
    require(os.pathsep not in str(tools), "临时目录含 PATH 分隔符，已停止。")
    require(not any((p / ".git").exists() for p in project.parents), "请在仓库以外设置临时目录。")
    for name in ("codex", "claude"):
        shim = tools / name
        shim.write_text('#!/bin/sh\nexec "$DEMO_PY" -I -S -B -X utf8 "$DEMO_FILE" --stub "$0" "$@"\n')
        shim.chmod(0o700)
    # Never append the caller's PATH or copy provider keys, even if a shim fails.
    env = {
        "PATH": str(tools),
        "HOME": str(base),
        "TMPDIR": str(base),
        "DEMO_PY": sys.executable,
        "DEMO_FILE": str(Path(__file__).resolve()),
        "DEMO_PROJECT": str(project),
    }
    code = project / "billing.py"
    code.write_text(OLD, encoding="utf-8")
    (project / "test_billing.py").write_text(TESTS, encoding="utf-8")
    tests = [sys.executable, "-B", "-S", "-m", "unittest", "-v"]
    failed = subprocess.run(tests, cwd=project, env=env, capture_output=True)
    require(failed.returncode == 1 and b"failures=3" in failed.stderr, "起始缺陷未被测试捕获")
    print("已确认原始实现未通过 3 项回归测试。")

    def cli(*args, refused=False):
        print("$ repo-agency", shlex.join(args), flush=True)
        program = archive if args[0] == "init" else project / ".agency/agency.pyz"
        result = subprocess.run(
            [sys.executable, "-I", "-S", "-B", "-X", "utf8", program, *args],
            cwd=project,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        require(result.returncode == (2 if refused else 0), result.stderr or "命令退出状态异常")
        if result.stderr:
            print(result.stderr.strip())
        if not refused:
            return json.loads(result.stdout)

    cli("init")
    plan = cli("start", REQUEST, "--path", "billing.py")
    print("实现角色", plan["writer"])
    print("评审角色", *plan["reviews"], sep="\n  ")
    require(len(plan["reviews"]) == 3, "未选出预期的三位评审")
    for attempt in (1, 2):
        review = cli(*RUN)
        require(review["phase"] == "verify" and review["changed"] == ["billing.py"], "评审未完成")
        print("模拟评审结果", review["reviews"])
        check = cli("verify", "--", *tests)
        require(check["outcome"] == "pass" and check["exit"] == 0, "回归测试未通过")
        if attempt == 1:
            print("验收后故意把 billing.py 改回缺陷版本。")
            code.write_text(OLD, encoding="utf-8")
            status = cli("status")
            require(
                status["build"] == "stale"
                and status["checks"]["default"] == "stale"
                and set(status["reviews"].values()) == {"stale"},
                "旧证据未失效",
            )
            print("实现、评审和测试均已变为 stale。以下 finish 应被拒绝。")
            cli("finish", refused=True)
            print("重新执行实现、评审和回归测试。")
    require(cli("finish")["phase"] == "finished", "归档失败")
    require(len(cli("history")) == 1, "归档数量异常")
    print("演示通过。旧版本被拒绝，重新验证后归档 1 次。")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--stub"]:
        stub()
    else:
        parser = argparse.ArgumentParser(description="Repo Agency 离线演示")
        parser.add_argument(
            "pyz",
            nargs="?",
            type=Path,
            default=Path(__file__).resolve().parents[1] / "dist/repo-agency.pyz",
        )
        archive = parser.parse_args().pyz.resolve()
        require(os.name == "posix", "模拟 CLI 需要 POSIX 环境。Windows 可用 WSL 运行。")
        require(
            archive.is_file(), f"找不到 {archive}，请先运行 python3 tools/build.py 或指定 pyz 路径。"
        )
        print("离线演示。Codex 和 Claude 为模拟进程，Repo Agency 命令、代码改动和测试均真实执行。")
        with tempfile.TemporaryDirectory(prefix="repo-agency-demo-") as temp:
            demo(Path(temp).resolve(), archive)
