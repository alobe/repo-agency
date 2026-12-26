"""Offline CLI demo: local roles, reference material, approval gates and real checks."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

PYTHON = [sys.executable, "-B", "-S", "-X", "utf8"]
AUDITOR = "ledger-auditor"
DEV = "ledger-developer"
TEST = [*PYTHON, "-m", "unittest", "-v", "test_ledger"]
TESTS = """import unittest
from ledger import total


class LedgerTests(unittest.TestCase):
    def test_retry(self):
        self.assertEqual(total([("a", 200), ("a", 200)]), 200)

    def test_distinct(self):
        self.assertEqual(total([("a", 200), ("b", 200)]), 400)

    def test_changed_amount(self):
        with self.assertRaises(ValueError):
            total([("a", 200), ("a", 201)])
"""
FIX = """def total(rows):
    entries = {}
    for receipt, amount in rows:
        if receipt in entries and entries[receipt] != amount:
            raise ValueError("conflicting amount")
        entries[receipt] = amount
    return sum(entries.values())
"""


def require(value, message):
    if not value:
        raise RuntimeError(message)


def demo(base, archive):
    root = base / "ledger-project"
    root.mkdir()
    env = {key: os.environ[key] for key in ("SystemRoot", "COMSPEC", "PATHEXT") if key in os.environ}
    env.update(HOME=str(base), USERPROFILE=str(base), PATH=os.path.dirname(sys.executable))
    installed = root / ".agency/agency.pyz"

    def run(command, *, payload=None, code=0):
        result = subprocess.run(
            command,
            cwd=root,
            env=env,
            encoding="utf-8",
            input=payload,
            capture_output=True,
            timeout=30,
        )
        require(result.returncode == code, f"{command} · {result.stderr}")
        return result

    def cli(*args, data=None):
        program = archive if args[0] == "init" else installed
        command = [*PYTHON, "-I", program, *args]
        if data is not None:
            command.extend(["--file", "-"])
        result = run(command, payload=None if data is None else json.dumps(data))
        return result.stdout if args[0] in ("brief", "task-brief") else json.loads(result.stdout)

    def sign(by, note):
        step = cli("workflow", "brief")
        require("冲销" in step["brief"], "签核任务书缺少原始目标")
        return cli("workflow", "approve", "--at", step["at"], "--by", by, "--note", note)

    print("临时项目 · 开发、评审与签核由脚本模拟，测试实际运行，不调用模型。")
    ledger = root / "ledger.py"
    ledger.write_text("def total(rows):\n    return sum(v for _, v in rows)\n", encoding="utf-8")
    (root / "test_ledger.py").write_text(TESTS, encoding="utf-8")
    cli("init", "--host", "none")
    for kind, key, text in (
        ("skills", "retry-check", "重复输入原始请求，再比较汇总结果。"),
        ("knowledge", "receipts", "凭证号是幂等键，金额单位为分。"),
    ):
        cli("library", "save", data={"kind": kind, "id": key, "text": text})
    draft = cli(
        "agent",
        "preview",
        data={
            "format": "claude",
            "text": "---\nname: ledger-auditor\ndescription: 复核冲销\ntools: Read, Bash\n---\n复核重复凭证与金额冲突。",
        },
    )
    role = draft["role"]
    require(role["mode"] == "review" and not role["tools"], "不应继承来源工具或写权限")
    cli(
        "agent",
        "save",
        data={
            **role,
            "skills": ["retry-check"],
            "knowledge": ["receipts"],
            "keywords": ["冲销"],
            "acceptance": "同一凭证重复提交只冲销一次。",
        },
    )
    cli(
        "agent",
        "save",
        data={
            "id": DEV,
            "name": "台账开发",
            "mode": "build",
            "body": "维护凭证汇总函数。",
            "paths": ["ledger.py"],
            "acceptance": "重复凭证不重复累计。",
        },
    )
    cli(
        "workflow",
        "save",
        data={
            "id": "ledger-release",
            "name": "台账交付",
            "before": [{"name": "确认边界", "goal": "核对冲销与重试规则", "role": AUDITOR}],
            "after": [{"name": "验收签核", "goal": "复核三个凭证场景及独立评审"}],
        },
    )
    cli("start", "修复重试时重复冲销", "--workflow", "ledger-release", "--path", "ledger.py")
    graph = cli("plan")
    require(graph["phase"] == "preflight", "开发前应有待签核步骤")
    (task,) = graph["tasks"]
    require(task["role"] == DEV and AUDITOR in graph["reviews"], "开发和评审分配不正确")
    require("幂等键" in cli("workflow", "brief")["brief"], "知识未进入审批任务书")
    broken = run(TEST, code=1)
    require("failures=2" in broken.stderr, "示例应先出现两处回归失败")
    sign("demo-owner", "已复现重复累计和冲突金额未拒绝，确认修复范围。")
    print(f"开发前签核通过 · 开发 {DEV} · 评审 {', '.join(graph['reviews'])}")

    require("维护凭证汇总函数" in cli("task-brief", task["id"]), "开发角色未进入任务书")
    ledger.write_text(FIX, encoding="utf-8")
    report = cli(
        "task-record",
        task["id"],
        "--at",
        cli("graph")["candidate"],
        "--by",
        "demo-developer",
        "--note",
        "按凭证号去重，并拒绝金额冲突。",
    )
    for rid in report["reviews"]:
        brief = cli("brief", rid)
        if rid == AUDITOR:
            require("重复输入原始请求" in brief and "幂等键" in brief, "缺少绑定的技能或知识")
        checks = run(TEST)
        require("Ran 3 tests" in checks.stderr, "评审未运行预期回归测试")
        cli(
            "record",
            rid,
            "--at",
            report["candidate"],
            "--by",
            "demo-review-" + rid,
            "--note",
            "逐项执行 test_ledger，重试、不同凭证和金额冲突三个场景通过。",
        )
    outcome = cli("verify", "--name", "unit", "--", *TEST)
    require(outcome["outcome"] == "pass", "本轮检查失败")
    require(cli("status")["phase"] == "approval", "归档前还应等待最终签核")
    ready = sign("demo-approver", "核对独立评审与 3 项实际测试结果。")
    require(ready["phase"] == "ready", "尚未满足归档条件")
    final = cli("finish")
    require(final["phase"] == "finished" and len(cli("history")) == 1, "未成功归档")
    print("3 项回归通过 · 最终签核通过 · 本机归档完成")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="agency-studio-") as tmp:
        base = Path(tmp).resolve()
        if len(sys.argv) > 1:
            package = Path(sys.argv[1]).resolve(strict=True)
        else:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from repo_agency.project import bundle

            package = base / "repo-agency.pyz"
            package.write_bytes(bundle())
        demo(base, package)
