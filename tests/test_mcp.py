"""Exercise the installed zipapp over real pipes. No model, network or MCP SDK."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from repo_agency import project


def rpc(method, params=None):
    return {"jsonrpc": "2.0", "method": method, "params": params or {}}


def call(name, **values):
    return rpc("tools/call", {"name": "agency_" + name, "arguments": values})


INIT = rpc(
    "initialize",
    {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "offline-client", "version": "1"},
    },
)


def content(reply):
    return reply["result"]["content"][0]["text"]


class StdioClientTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "示例 project"
        self.root.mkdir()
        (self.root / "app.py").write_text("a = 1\n")
        project.install(self.root, [])
        self.active = self.root / ".agency/local/active.json"

    def send(self, *requests, writable=False):
        cmd = [sys.executable, str(self.root / ".agency/agency.pyz"), "-C", str(self.root), "mcp"]
        if writable:
            cmd.append("--writable")
        wire = []
        for index, message in enumerate(requests):
            if isinstance(message, bytes):
                wire.append(message)
                continue
            if "id" not in message and not message["method"].startswith("notifications/"):
                message = dict(message, id=index)
            wire.append(json.dumps(message, ensure_ascii=False).encode())
        result = subprocess.run(
            cmd, cwd=self.base, input=b"\n".join(wire) + b"\n", capture_output=True, timeout=20
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, b"")
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_legacy_handshake_read_only_and_recovery(self):
        pre, init, pong, listing, disabled, bad, role, found = self.send(
            rpc("tools/list"),
            INIT,
            rpc("notifications/initialized"),
            dict(rpc("ping"), id="ok"),
            rpc("tools/list"),
            call("start", request="ignored"),
            b"{",
            call("role", id="engineering-code-reviewer"),
            call("roles", query="review", limit=2),
        )
        self.assertIn("error", pre)
        self.assertEqual(init["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(pong, {"id": "ok", "jsonrpc": "2.0", "result": {}})
        tools = listing["result"]["tools"]
        self.assertEqual(
            {t["name"] for t in tools},
            {
                "agency_" + n
                for n in (
                    "roles",
                    "role",
                    "doctor",
                    "brief",
                    "status",
                    "task_brief",
                    "handoff",
                    "history",
                    "analyze",
                    "insights",
                    "graph",
                    "workers",
                    "worker_brief",
                )
            },
        )
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        self.assertEqual(disabled["error"]["code"], -32602)
        self.assertEqual(bad["error"]["code"], -32700)
        self.assertIn("Code Reviewer", content(role))
        self.assertEqual(len(json.loads(content(found))), 2)
        self.assertFalse(self.active.parent.exists())

    def test_modern_discovery_and_tool_call_without_initialize(self):
        version = "io.modelcontextprotocol/protocolVersion"
        meta = {version: "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}
        invalid = {**meta, version: "2999-01-01"}
        discovery, bad, doctor = self.send(
            rpc("server/discover", {"_meta": meta}),
            rpc("tools/list", {"_meta": invalid}),
            rpc("tools/call", {"_meta": meta, "name": "agency_doctor"}),
        )
        self.assertIn(meta[version], discovery["result"]["supportedVersions"])
        self.assertEqual(bad["error"]["code"], -32022)
        self.assertEqual(doctor["result"]["resultType"], "complete")
        self.assertEqual(json.loads(content(doctor))["project"], str(self.root))

    def test_no_dangerous_tools_argument_injection_or_stdin_reads(self):
        forbidden = ["init", "uninstall", "verify", "run", "abandon", "finish", "shell", "exec"]
        invalid = [
            call("plan", file="../x"),
            call("plan", runtime="codex"),
            call("role", id="../x"),
            call("roles", limit=True),
            call("roles", limit=101),
            call("status", project=str(self.base)),
            call("status", argv=["verify"]),
            call("record", task="build", by="who", note="-"),
            call("task_brief", id="../app"),
            call("worker_brief", id="../app"),
            call("worker_return", id="g" * 24, note="invalid"),
            call("start", request="no", paths=["../x"]),
            call("start", request="no", paths=["C:/x"]),
            call("start", request="no", paths=[str(self.base)]),
        ]
        if os.name != "nt":
            (self.root / "link").symlink_to(self.base, target_is_directory=True)
            invalid.append(call("start", request="no", paths=["link/x"]))
        notification = json.dumps(call("start", request="no")).encode()
        responses = self.send(
            INIT, notification, *(call(n) for n in forbidden), *invalid, rpc("ping"), writable=True
        )
        for reply in responses[1 : 1 + len(forbidden)]:
            self.assertEqual(reply["error"]["code"], -32602)
        for reply in responses[1 + len(forbidden) : -1]:
            self.assertTrue(reply["result"]["isError"])
        self.assertEqual(responses[-1]["result"], {})
        self.assertFalse(self.active.exists())

    def test_write_coordination_and_read_only_status(self):
        _, started, built = self.send(
            INIT,
            call("start", request="--help", paths=["app.py"], accept=["保留导出"]),
            call("record", task="build", by="worker", note="--version"),
            writable=True,
        )
        self.assertEqual(json.loads(content(started))["request"], "--help")
        self.assertEqual(json.loads(content(built))["build"], "done")
        before = self.active.stat().st_mtime_ns
        _, current, brief, summary = self.send(
            INIT, call("status"), call("brief", task="build"), call("handoff")
        )
        self.assertIn("candidate", json.loads(content(current)))
        self.assertIn("保留导出", content(brief))
        self.assertIn("--version", content(summary))
        self.assertEqual(before, self.active.stat().st_mtime_ns)

    def test_invite_and_retire(self):
        role = "engineering-backend-architect"
        _, listing, start, invite, retire = self.send(
            INIT,
            rpc("tools/list"),
            call("start", request="更新数值"),
            call("invite", role=role),
            call("retire", role=role, reason="无后端改动"),
            writable=True,
        )
        writes = {
            tool["name"]
            for tool in listing["result"]["tools"]
            if not tool["annotations"]["readOnlyHint"]
        }
        self.assertEqual(
            writes,
            {
                "agency_" + n
                for n in (
                    "start",
                    "invite",
                    "retire",
                    "plan",
                    "record",
                    "task_record",
                    "worker_return",
                )
            },
        )
        self.assertNotIn(role, json.loads(content(start))["reviews"])
        self.assertIn(role, json.loads(content(invite))["reviews"])
        self.assertNotIn(role, json.loads(content(retire))["reviews"])

    def test_native_bridge_works_during_controller_lock(self):
        from repo_agency import native

        prompt = "复查 app.py"
        note = "已检查边界值。\nVERDICT: PASS"
        with project.lock(self.root), ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(
                native.delegate,
                self.root,
                self.root,
                "engineering-code-reviewer",
                prompt,
                False,
                12,
            )
            deadline = time.monotonic() + 5
            while True:
                _, workers = self.send(INIT, call("workers"))
                jobs = json.loads(content(workers))
                if jobs or time.monotonic() >= deadline:
                    break
                time.sleep(0.03)
            self.assertEqual(len(jobs), 1)
            key = jobs[0]["id"]
            returning = call("worker_return", id=key, note=note)
            _, brief, refused = self.send(INIT, call("worker_brief", id=key), returning)
            self.assertIn(prompt, content(brief))
            self.assertEqual(refused["error"]["code"], -32602)
            _, sent = self.send(INIT, returning, writable=True)
            self.assertFalse(sent["result"]["isError"], sent)
            self.assertEqual(future.result(timeout=5), note)

    def test_plan_task_handoff_and_candidate(self):
        _, analysis, insights, started, planned = self.send(
            INIT,
            call("analyze"),
            call("insights"),
            call("start", request="更新数值"),
            call("plan", paths=["app.py"]),
            writable=True,
        )
        for reply in (analysis, insights, started, planned):
            self.assertFalse(reply["result"]["isError"], reply)
        graph = json.loads(content(planned))
        key = graph["tasks"][0]["id"]
        _, brief, stale = self.send(
            INIT,
            call("task_brief", id=key),
            call("task_record", id=key, by="author", note="已改", at="0" * 64),
            writable=True,
        )
        self.assertIn("app.py", content(brief))
        self.assertTrue(stale["result"]["isError"])
        (self.root / "app.py").write_text("a = 2\n")
        _, latest = self.send(INIT, call("graph"))
        stamp = json.loads(content(latest))["candidate"]
        _, recorded, final = self.send(
            INIT,
            call("task_record", id=key, by="author", note="值改为 2", at=stamp),
            call("graph"),
            writable=True,
        )
        self.assertFalse(recorded["result"]["isError"], recorded)
        self.assertEqual(json.loads(content(final))["tasks"][0]["status"], "done")
