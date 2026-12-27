"""First-run UI and lock-free progress in disposable projects."""

from concurrent.futures import ThreadPoolExecutor
import io
import sys
import time
from unittest.mock import patch

from repo_agency import activity, cli, dashboard, iteration, native, project
from tests.test_workflow import ProjectCase


class UI(ProjectCase):
    def test_progress_before_install_is_read_only(self):
        report = self.call("progress", "--json")
        self.assertEqual(report["phase"], "idle")
        self.assertIn("init", report["next"])
        self.assertFalse((self.root / ".agency").exists())

    @patch.object(dashboard, "serve", return_value=0)
    def test_first_run_installs_and_opens_by_default(self, serve):
        self.assertEqual(self.call("ui", raw=True), "")
        serve.assert_called_once_with(self.root, 0, open_browser=True)
        self.assertTrue((self.root / ".agency/agency.pyz").is_file())
        self.assertEqual(set(self.call("doctor")["hosts"]), set(project.HOSTS))
        self.assertFalse((self.root / iteration.ACTIVE).exists())

    @patch.object(dashboard, "serve", return_value=0)
    def test_nested_project_reuses_install_and_original_settings(self, serve):
        self.call("init", "--host", "none")
        self.config(rules=[])
        outer = self.root
        self.root = outer / "src"
        self.root.mkdir()
        with patch.object(project, "install") as install:
            self.call("ui", "--port", "8081", "--no-open", raw=True)
            install.assert_not_called()
        serve.assert_called_once_with(outer, 8081, open_browser=False)
        self.assertFalse((self.root / ".agency").exists())
        self.assertEqual(self.call("doctor")["rules"], 0)

    @patch.object(dashboard, "serve", return_value=0)
    def test_version_change_advises_upgrade_without_rewriting(self, serve):
        self.call("init", "--host", "none")
        manifest = project.read(self.root, project.MANIFEST)
        manifest["version"] = "0.1"
        project.write(self.root, project.MANIFEST, project.encode(manifest))
        with patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(cli.main(["-C", str(self.root), "ui", "--no-open"]), 0)
        self.assertIn("init --upgrade", err.getvalue())
        self.assertEqual(project.read(self.root, project.MANIFEST), manifest)
        serve.assert_called_once_with(self.root, 0, open_browser=False)

    @patch.object(dashboard, "serve")
    def test_invalid_port_or_existing_configuration_stops_before_install(self, serve):
        for port in ("-1", "65536"):
            self.call("ui", "--port", port, code=2)
            self.assertFalse((self.root / ".agency").exists())
        project.write(self.root, project.CONFIG, b"{}")
        self.call("ui", code=2)
        project.write(self.root, project.MANIFEST, b'{"tool":"other"}')
        self.call("ui", code=2)
        self.assertEqual((self.root / project.CONFIG).read_bytes(), b"{}")
        self.assertFalse((self.root / ".agency/agency.pyz").exists())
        serve.assert_not_called()


class Progress(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.active = self.root / iteration.ACTIVE

    def report(self):
        return self.call("progress", "--json")

    def test_idle_does_not_create_local_state(self):
        self.assertIn("尚未开始", self.call("progress", raw=True))
        data = self.report()
        self.assertEqual(data["phase"], "idle")
        self.assertIn("start", data["next"])
        self.assertEqual(data["build"], {"done": 0, "total": 0})
        self.assertFalse(self.active.parent.exists())

    def test_graph_progress_rescans_without_lock_or_write(self):
        self.call("start", "fix", "--path", "source.py", "--path", "test_source.py")
        graph = self.call("plan")
        data = self.report()
        self.assertEqual(data["build"], {"done": 0, "total": 2})
        self.assertIn("t2", " ".join(data["blockers"]))
        self.assertIn("task-brief t1", data["next"])
        self.call("task-record", "t1", "--at", graph["candidate"], "--by", "a", "--note", "ok")
        self.assertEqual(self.report()["build"], {"done": 1, "total": 2})
        before = self.active.read_bytes()
        with project.lock(self.root):
            self.path.write_text("x=5")
            (self.root / "billing.py").touch()
            data = self.report()
            self.assertEqual(data["build"]["done"], 0)
            self.assertIn("任务过期", " ".join(data["blockers"]))
            self.assertIn("实现 0/2", self.call("progress", raw=True))
        self.assertEqual(before, self.active.read_bytes())
        self.assertEqual(data["candidate"], self.call("status")["candidate"])

    def test_single_writer_rework_check_and_archived_result(self):
        self.call("start", "tiny change")
        data = self.report()
        self.assertEqual(data["build"], {"done": 0, "total": 1})
        self.assertEqual(data["checks"], {"done": 0, "total": 1})
        for changes in (["--changes"], []):
            build = self.call("record", "build", "--by", "author", "--note", "updated")
            self.assertEqual(self.report()["phase"], "review")
            role = next(iter(build["reviews"]))
            self.call(
                "record",
                role,
                "--at",
                build["candidate"],
                "--by",
                "reader",
                "--note",
                "review",
                *changes,
            )
            if changes:
                data = self.report()
                self.assertIn(role, " ".join(data["blockers"]))
                self.assertIn("handoff", data["next"])
        data = self.report()
        self.assertEqual(data["phase"], "verify")
        self.assertEqual(data["reviews"], {"done": 1, "total": 1})
        self.call("verify", "--", sys.executable, "-B", "-c", "raise SystemExit(5)", code=1)
        self.assertIn("检查未通过", self.call("progress", raw=True))
        self.call("verify", "--replace-command", "--", sys.executable, "-B", "-c", "pass")
        self.assertIn("finish", self.report()["next"])
        self.call("finish")
        self.path.write_text("x=2")
        frozen = self.report()
        self.assertEqual(frozen["phase"], "finished")
        self.assertEqual(frozen["candidate"], build["candidate"])
        self.assertEqual(frozen["checks"], {"done": 1, "total": 1})

    def test_configured_checks_abandon_and_terminal_control_characters(self):
        self.config(checks={"unit": ["python"], "lint": ["lint"]})
        self.call("start", "edit\n\x1b[31mtext")
        self.assertNotIn("\x1b", self.call("progress", raw=True))
        self.assertEqual(self.report()["checks"]["total"], 2)
        self.call("abandon", "cancelled")
        self.assertEqual(self.report()["phase"], "abandoned")
        self.assertIn("start", self.report()["next"])

    def test_live_check_is_not_reported_as_failed(self):
        self.call("start", "tiny change")
        self.call("record", "build", "--by", "author", "--note", "updated")

        def observe(*_, env):
            data = self.report()
            self.assertTrue(env["REPO_AGENCY_PREVIEW"].endswith("preview.json"))
            self.assertNotIn(env["REPO_AGENCY_PREVIEW"], str(data))
            self.assertNotIn("REPO_AGENCY_RESULTS", env)
            self.assertEqual(data["running"][0]["runtime"], "verify")
            self.assertEqual(data["running"][0]["task"], "unit")
            self.assertEqual(data["blockers"], [])
            self.assertNotIn("private", str(data))
            return 0

        with patch("repo_agency.runtimes.run_process", side_effect=observe):
            self.call("verify", "--name", "unit", "--", "example", "private")
        self.assertEqual(self.report()["checks"]["done"], 1)

    def test_pending_workers_and_cli_activity_during_run(self):
        state = self.call("start", "small change")
        with project.lock(self.root), ThreadPoolExecutor(max_workers=1) as pool:
            with activity.tracking(self.root, state["iteration"], "t2", "codex", True, 15):
                self.assertEqual(self.report()["running"][0]["runtime"], "codex")
                job = pool.submit(native.delegate, self.root, self.root, "t1", "private", True, 10)
                deadline = time.monotonic() + 5
                while not native.workers(self.root) and time.monotonic() < deadline:
                    time.sleep(0.02)
                worker = self.report()["workers"][0]
                self.call("worker-return", worker["id"], "--note", "done")
                self.assertEqual(job.result(timeout=3), "done")
                self.assertNotIn("prompt", worker)
                self.assertEqual(worker["task"], "t1")
                self.assertIn("codex", self.call("progress", raw=True))
        self.assertEqual(self.report()["running"], [])
        self.assertEqual(self.report()["workers"], [])
