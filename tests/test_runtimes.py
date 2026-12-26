"""Integration tests with executable stand-ins only. No CLI accounts required."""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from repo_agency.runtimes import available, run


FAKE = r"""
import json, os, subprocess, sys, time
from pathlib import Path

task = sys.stdin.buffer.read().decode("utf-8")
Path("invocation").write_text(json.dumps({
    "args": sys.argv[1:], "task": task, "mode": os.getenv("DSH_PERMISSION_MODE")
}), encoding="utf-8")
if task == "hang":
    subprocess.Popen([sys.executable, "-c",
        "import time, pathlib; time.sleep(1.5); pathlib.Path('leak').touch()"])
    time.sleep(60)
sys.stderr.write("private diagnostics")
sys.stdout.buffer.write(Path("reply").read_bytes())
sys.exit(int(os.getenv("FAKE_CODE", "0")))
"""

PROMPT = "复核租户权限\n$HOME && echo 'private request'\n"
FINAL = "检查完毕\n两条建议"
CODEX = [
    {"type": "thread.started", "thread_id": "t"},
    {"type": "turn.started"},
    {
        "type": "item.completed",
        "item": {"type": "agent_message", "text": "progress", "phase": "commentary"},
    },
    {
        "type": "item.completed",
        "item": {"type": "agent_message", "text": FINAL, "phase": "final_answer"},
    },
    {"type": "turn.completed"},
]
CLAUDE = {
    "type": "result",
    "subtype": "success",
    "is_error": False,
    "result": FINAL,
    "permission_denials": [],
    "stop_reason": "end_turn",
}
DSH = [
    {"type": "session", "sessionId": "s"},
    {"type": "thinking", "text": "private reasoning"},
    {"type": "tool_result", "status": "completed", "result": "private details"},
    {"type": "text", "text": "progress"},
    {"type": "final", "sessionId": "s", "reason": {"kind": "completed"}, "text": FINAL},
]


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.root = base / "project 空格"
        self.root.mkdir()
        self.bin = base / "bin"
        self.bin.mkdir()
        fake = self.bin / "fake.py"
        fake.write_text(FAKE, encoding="utf-8")
        env = patch.dict(
            os.environ,
            PATH=str(self.bin),
            FAKE_EXE=sys.executable,
            FAKE_FILE=str(fake),
            FAKE_CODE="0",
            DSH_PERMISSION_MODE="unsafe",
        )
        env.start()
        self.addCleanup(env.stop)

    def install(self, name):
        if os.name == "nt":
            (self.bin / (name + ".cmd")).write_text(
                '@echo off\n"%FAKE_EXE%" "%FAKE_FILE%" %*\n', encoding="ascii"
            )
        else:
            file = self.bin / name
            file.write_text('#!/bin/sh\nexec "$FAKE_EXE" "$FAKE_FILE" "$@"\n', encoding="ascii")
            file.chmod(0o700)

    def reply(self, *records):
        (self.root / "reply").write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n", encoding="utf-8"
        )

    def invoke(self, name, writable):
        self.assertEqual(run(name, PROMPT, self.root, writable=writable), FINAL)
        actual = json.loads((self.root / "invocation").read_text(encoding="utf-8"))
        self.assertEqual(actual["task"], PROMPT)
        flags = actual["args"]
        self.assertNotIn("private", " ".join(flags))
        self.assertNotRegex(" ".join(flags), "bypass|danger|skip-permissions")
        return flags, actual["mode"]

    def test_discovery_and_invalid_requests_do_not_start_any_cli(self):
        self.install("claude")
        self.assertEqual(available(), {"codex": False, "claude": True, "dsh": False})
        for name in ("other", "codex", "dsh"):
            with self.assertRaises(ValueError):
                run(name, PROMPT, self.root)
        for args in ({"timeout": 0}, {"timeout": -1}, {"writable": "false"}):
            with self.assertRaises(ValueError):
                run("claude", PROMPT, self.root, **args)
        with self.assertRaises(ValueError):
            run("claude", "  ", self.root)
        self.assertFalse((self.root / "invocation").exists())

    def test_codex(self):
        self.install("codex")
        warning = {"type": "item.completed", "item": {"type": "error", "severity": "warning"}}
        self.reply(CODEX[0], warning, *CODEX[1:])
        for write in (False, True):
            args, _ = self.invoke("codex", write)
            self.assertEqual(args[0], "exec")
            self.assertEqual(args[-1], "-")
            self.assertIn("--json", args)
            self.assertIn("--ephemeral", args)
            self.assertIn("approval_policy=never", args)
            self.assertEqual(
                args[args.index("--sandbox") + 1], "workspace-write" if write else "read-only"
            )

    def test_claude(self):
        self.install("claude")
        self.reply(CLAUDE)
        for write in (False, True):
            args, _ = self.invoke("claude", write)
            self.assertIn("-p", args)
            self.assertIn("--strict-mcp-config", args)
            self.assertEqual(args[args.index("--output-format") + 1], "json")
            self.assertEqual(args[args.index("--permission-mode") + 1], "dontAsk")
            tools = "Read,Grep,Glob" + (",Edit,Write" if write else "")
            self.assertEqual(args[args.index("--tools") + 1], tools)
            self.assertEqual("Edit(./**)" in args, write)

    def test_dsh(self):
        self.install("dsh")
        self.reply(*DSH)
        for write in (False, True):
            args, env_mode = self.invoke("dsh", write)
            self.assertEqual(args[0], "headless")
            self.assertEqual(args[-1], "-")
            self.assertIn("--json", args)
            self.assertEqual(args[args.index("--approval-policy") + 1], "never")
            self.assertEqual(args[args.index("--permission-mode") + 1], env_mode)
            self.assertEqual(env_mode, "workspace-write" if write else "read-only")

    def test_failed_incomplete_and_denied_responses(self):
        for name in ("codex", "claude", "dsh"):
            self.install(name)
        denied = {"type": "item.completed", "item": {"type": "command_execution", "status": "declined"}}
        failed = {"type": "item.completed", "item": {"type": "file_change", "status": "failed"}}
        cases = [
            ("codex", CODEX[:-1]),
            ("codex", CODEX[:-2] + CODEX[-1:]),
            ("codex", CODEX[:-1] + [{"type": "turn.failed"}]),
            ("codex", CODEX[:2] + [denied] + CODEX[2:]),
            ("codex", CODEX[:2] + [failed] + CODEX[2:]),
            ("claude", [dict(CLAUDE, permission_denials=[{"tool_name": "Edit"}])]),
            ("claude", [dict(CLAUDE, is_error=True)]),
            ("claude", [dict(CLAUDE, stop_reason="refusal")]),
            ("claude", [dict(CLAUDE, result=" ")]),
            ("dsh", DSH[:-1]),
            ("dsh", DSH[:-1] + [dict(DSH[-1], sessionId="other")]),
            ("dsh", DSH[:-1] + [dict(DSH[-1], reason={"kind": "aborted"})]),
            ("dsh", DSH[:1] + [{"type": "tool_result", "status": "error"}] + DSH[1:]),
        ]
        for name, rows in cases:
            with self.subTest(name=name, rows=rows):
                self.reply(*rows)
                with self.assertRaises(ValueError):
                    run(name, PROMPT, self.root)

    def test_errors_do_not_echo_input_or_output(self):
        self.install("claude")
        for code, output in (
            ("0", b"private malformed"),
            ("0", b"\xff"),
            ("0", b"[]"),
            ("1", json.dumps(dict(CLAUDE, result="private answer")).encode()),
        ):
            os.environ["FAKE_CODE"] = code
            (self.root / "reply").write_bytes(output)
            with self.assertRaises(ValueError) as caught:
                run("claude", PROMPT, self.root)
            self.assertNotIn("private", str(caught.exception))

    def test_timeout_stops_the_process_tree(self):
        self.install("codex")
        with self.assertRaisesRegex(ValueError, "超时"):
            run("codex", "hang", self.root, timeout=1)
        time.sleep(1)
        self.assertFalse((self.root / "leak").exists())
