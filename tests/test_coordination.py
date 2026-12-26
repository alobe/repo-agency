"""Graph, history and workbench tests with a disposable plain project."""

import io
import json
import re
import sys
from http.client import HTTPConnection
from importlib.resources import files
from threading import Thread
from unittest.mock import Mock, patch

from repo_agency import dashboard, iteration, planner, project, runtimes
from tests.test_workflow import ProjectCase

OPTIONAL = "testing-api-tester"
WRITER = "engineering-minimal-change-engineer"


def task(key, path, *deps):
    return {"id": key, "title": key, "role": WRITER, "paths": [path], "depends": list(deps)}


class Coordination(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.active = self.root / iteration.ACTIVE

    def complete(self, key, by="author", code=0):
        return self.call(
            "task-record",
            key,
            "--by",
            by,
            "--at",
            self.call("graph")["candidate"],
            "--note",
            "done " + key,
            code=code,
        )

    def test_preview_is_read_only_and_clauses_match_files(self):
        self.call(
            "start",
            "access.py 限制授权。billing.py 修复去重。",
            "--path",
            "access.py",
            "--path",
            "billing.py",
        )
        before = self.active.read_bytes()
        draft = self.call("plan", "--preview")
        self.assertEqual(before, self.active.read_bytes())
        self.assertEqual(self.call("graph")["tasks"], [])
        self.assertEqual(draft["tasks"], self.call("plan")["tasks"])
        self.assertNotIn("去重", draft["tasks"][0]["title"])
        self.assertIn("去重", draft["tasks"][1]["title"])
        self.assertEqual(draft["waves"], [["t1", "t2"]])
        self.call("plan", code=2)
        self.assertNotEqual(self.call("plan", "--replace")["candidate"], draft["candidate"])

    def test_repeat_plan_fails_before_model_launch(self):
        self.call("start", "small edit", "--path", "./source.py")
        draft = self.call("plan")
        self.assertEqual(draft["tasks"][0]["paths"], ["source.py"])
        with patch.object(runtimes, "run") as model:
            self.call("plan", "--runtime", "codex", code=2)
            model.assert_not_called()
        draft = self.call("plan", "--paths", "./source.py", "--replace")
        self.assertEqual(draft["tasks"][0]["paths"], ["source.py"])

    def test_planner_collapses_cycle_and_rejects_explicit_cycle(self):
        context = {
            "dependencies": [
                {"source": "auth.py", "target": "billing.py"},
                {"source": "billing.py", "target": "auth.py"},
            ]
        }
        items = planner.automatic(
            self.root,
            "billing",
            iteration.config(self.root),
            context,
            ["auth.py", "billing.py", "test_both.py"],
        )
        self.assertEqual(items[0]["paths"], ["auth.py", "billing.py"])
        self.assertEqual(items[1]["depends"], [items[0]["id"]])
        with self.assertRaises(ValueError):
            planner.validate(self.root, [task("a", "foo", "b"), task("b", "bar", "a")])

    def test_disallowed_graphs(self):
        for other in ("Foo", "foo/bar", "../bad", ".git/config", "*.txt", ".agency/context.md", ""):
            with self.subTest(other=other), self.assertRaises(ValueError):
                planner.validate(self.root, [task("a", "foo"), task("b", other)])
        for item in (
            {**task("a", "a"), "role": []},
            {**task("a", "a"), "command": "x"},
            task("a", "foo", "x"),
        ):
            with self.assertRaises(ValueError):
                planner.validate(self.root, [item])

    def test_planning_model_cannot_change_scope_role_or_source(self):
        self.call("start", "small fix", "--path", "source.py")
        before = self.active.read_bytes()
        proposal = task("nice", "source.py")
        for answer in (
            "not json",
            json.dumps([task("a", "other.py")]),
            json.dumps([{**proposal, "role": "academic-anthropologist"}]),
        ):
            with patch.object(runtimes, "run", return_value=answer) as model:
                self.call("plan", "--runtime", "codex", code=2)
                self.assertFalse(model.call_args.kwargs["writable"])
                self.assertEqual(self.active.read_bytes(), before)

        def mutating(*args, **kwargs):
            self.path.write_text("x=2")
            return json.dumps([proposal])

        with patch.object(runtimes, "run", side_effect=mutating):
            self.call("plan", "--runtime", "dsh", code=2)
        self.assertEqual(self.active.read_bytes(), before)
        with patch.object(runtimes, "run", return_value=json.dumps([proposal])):
            self.assertEqual(self.call("plan", "--runtime", "claude")["waves"], [["nice"]])

    def test_manual_graph_enforces_version_and_contributor_separation(self):
        self.call("start", "small change")
        with patch(
            "sys.stdin", io.StringIO(json.dumps([task("a", "source.py"), task("b", "test.py", "a")]))
        ):
            graph = self.call("plan", "--file", "-")
        self.call("brief", "build", code=2)
        self.call("record", "build", "--by", "aa", "--note", "none", code=2)
        self.complete("b", code=2)
        self.path.write_text("x=3")
        self.call("task-record", "a", "--by", "a", "--note", "done", "--at", graph["candidate"], code=2)
        self.complete("a")
        self.assertIn("done a", self.call("task-brief", "b", raw=True))
        reviewed = self.complete("b", "other")
        self.assertEqual(reviewed["phase"], "review")
        for contributor in ["AUTHOR", "Other", "task-team"]:
            self.call(
                "record",
                "engineering-code-reviewer",
                "--by",
                contributor,
                "--note",
                "self",
                "--at",
                reviewed["candidate"],
                code=2,
            )
        self.path.write_text("x=4")
        self.assertEqual(self.call("status")["tasks"], {"a": "stale", "b": "blocked"})
        self.complete("a")
        self.assertEqual(self.call("status")["tasks"], {"a": "done", "b": "ready"})

    def test_learning_recall_avoids_raw_notes_and_abandoned_iterations(self):
        self.call("start", "edit", "--path", "source.py", "--role", OPTIONAL)
        self.call("rate", OPTIONAL, "5", "--reason", "premature", code=2)
        built = self.call("record", "build", "--by", "writer", "--note", "private-a")
        for rid in built["reviews"]:
            self.call("record", rid, "--by", "reader", "--note", "private-b", "--at", built["candidate"])
        self.call("rate", OPTIONAL, "5", "--reason", "useful")
        self.call("learn", "public lesson")
        self.call("verify", "--", sys.executable, "-B", "-c", "from source import x; assert x==1")
        self.call("finish")
        self.call("start", "n/a", "--path", "file.rs")
        self.call("learn", "ignored note")
        self.call("abandon", "cancelled")
        stats = self.call("insights")
        self.assertEqual((stats["finished"], stats["abandoned"]), (1, 1))
        self.assertEqual(stats["roles"][OPTIONAL]["mean"], 5)
        self.assertEqual(len(stats["lessons"]), 1)
        state = self.call("start", "edit", "--path", "source.py")
        self.assertIn(OPTIONAL, state["reviews"])
        brief = self.call("brief", "build", raw=True)
        self.assertIn("public lesson", brief)
        self.assertNotIn("private-", brief)
        self.assertNotIn("ignored note", brief)
        self.assertNotIn(OPTIONAL, self.call("retire", OPTIONAL, "--reason", "irrelevant")["reviews"])

    def test_only_optional_roles_can_exit_and_no_replaying_old_approval(self):
        self.call("start", "租户")
        built = self.call("record", "build", "--by", "writer", "--note", "checked")
        for role in built["reviews"]:
            self.call("retire", role, "--reason", "required", code=2)
        self.call("invite", OPTIONAL)
        after = self.call("retire", OPTIONAL, "--reason", "out of scope")
        self.assertNotEqual(after["candidate"], built["candidate"])
        self.assertEqual(after["build"], "stale")
        self.assertEqual(after["retired"][OPTIONAL], "out of scope")

    def test_missing_local_role_and_invalid_config_do_not_lock_out_cancellation(self):
        local = self.root / ".agency/roles/qa.md"
        local.write_text("# QA\nTest")
        self.call("start", "small fix", "--role", "qa")
        local.unlink()
        self.call("retire", "qa", "--reason", "removed")
        cfg = self.root / project.CONFIG
        old = cfg.read_bytes()
        cfg.write_text("{")
        self.call("finish", code=2)
        summary = self.call("abandon", "cancelled by owner")
        self.assertIsNone(summary["candidate"])
        self.assertEqual(self.call("history")[0]["phase"], "abandoned")
        cfg.write_bytes(old)
        self.call("start", "retry")

    def test_workbench_ignores_disconnect_only_during_response(self):
        with dashboard.server(self.root, 0) as server:
            handler = server.RequestHandlerClass
            for disconnect in (BrokenPipeError, ConnectionResetError):
                response = Mock()
                response.wfile.write.side_effect = disconnect()
                handler.reply(response, 200, b"{}")
                response.wfile.write.assert_called_once_with(b"{}")
            response.wfile.write.side_effect = OSError("other I/O failure")
            with self.assertRaises(OSError):
                handler.reply(response, 200, b"{}")

    def test_workbench_assets_are_bundled_and_inlined(self):
        from zipfile import ZipFile

        with ZipFile(io.BytesIO(project.bundle())) as package:
            for live in (False, True):
                page = dashboard.render(self.root, "session" if live else "")
                for name in ("dashboard.css", "studio.css", "studio.js"):
                    expected = files("repo_agency").joinpath(name).read_bytes()
                    self.assertEqual(package.read("repo_agency/" + name), expected)
                    self.assertIn(expected.decode().replace("\r\n", "\n").encode(), page)
                self.assertNotRegex(page, rb"__(DASHBOARD_CSS|STUDIO_JS|STUDIO_CSS|TOKEN|STATE)__")
                self.assertNotIn(b'<link rel="stylesheet"', page)

    def test_dashboard_escape_and_offline_export(self):
        attack = "</script><script>window.invalid=1</script>"
        candidate = self.call("start", attack)["candidate"]
        self.call("dashboard")
        html = (self.root / ".agency/local/dashboard.html").read_text(encoding="utf-8")
        self.assertNotIn(attack, html)
        self.assertIn(r"\u003c/script>", html)
        self.assertIn('token = ""', html)
        self.assertEqual(candidate, self.call("status")["candidate"])
        self.call("dashboard", "--serve", "--port", "99999", code=2)

    def test_live_dashboard_rejects_foreign_requests_and_stale_commands(self):
        start = self.call("start", "fix source")
        srv = dashboard.server(self.root, 0)
        self.addCleanup(srv.server_close)
        loop = Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        loop.start()
        self.addCleanup(srv.shutdown)

        def request(path, headers, payload=None):
            client = HTTPConnection(srv.address, timeout=5)
            try:
                client.request(
                    "POST" if payload else "GET", path, json.dumps(payload) if payload else None, headers
                )
                res = client.getresponse()
                return res.status, res.read().decode()
            finally:
                client.close()

        self.assertEqual(request("/", {"Host": "other.example"})[0], 404)
        status, html = request("/", {})
        self.assertEqual(status, 200)
        token = re.search(r'token = "([a-f0-9]{64})"', html)[1]
        headers = {
            "X-Agency-Token": token,
            "Origin": "http://" + srv.address,
            "Content-Type": "application/json",
        }
        message = {"candidate": start["candidate"], "action": "invite", "value": OPTIONAL}
        for key in ["Origin", "X-Agency-Token", "Content-Type", "Host"]:
            self.assertEqual(request("/manage", {**headers, key: "invalid"}, message)[0], 403)
        self.assertEqual(request("/manage", headers, {**message, "action": "run"})[0], 409)
        self.assertEqual(request("/manage", headers, message)[0], 200)
        self.assertIn(OPTIONAL, self.call("status")["reviews"])
        self.assertEqual(request("/manage", headers, message)[0], 409)
