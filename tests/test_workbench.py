"""Drive the loopback workbench from ordinary HTTP clients, with no browser or models."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
import re
import subprocess
import sys
from threading import Thread
import time
from unittest.mock import patch

from repo_agency import activity, dashboard, iteration, native, project, runtimes
from tests.test_workflow import ProjectCase


class Workbench(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.active = self.root / iteration.ACTIVE
        self.address, self.headers = self.session()

    def session(self):
        server = dashboard.server(self.root, 0)
        self.assertEqual(server.server_address[0], "127.0.0.1")
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 5)
        self.addCleanup(server.shutdown)
        html = self.request("/", address=server.address)
        token = re.search(r'\btoken\s*=\s*"([0-9a-f]{64})"', html)
        self.assertIsNotNone(token)
        return server.address, {
            "X-Agency-Token": token[1],
            "Origin": "http://" + server.address,
            "Content-Type": "application/json",
        }

    def request(self, path, data=None, *, status=200, address=None, headers=None):
        client = HTTPConnection(address or self.address, timeout=8)
        try:
            body = None if data is None else json.dumps(data)
            if headers is None:
                headers = {} if path == "/" else self.headers
            client.request("GET" if body is None else "POST", path, body, headers)
            response = client.getresponse()
            contents = response.read().decode()
            self.assertEqual(response.status, status)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return contents if path == "/" else json.loads(contents)
        finally:
            client.close()

    def post(self, action, *, status=200, **data):
        return self.request("/manage", {"action": action, **data}, status=status)

    def test_state_pulse_and_creation_require_this_server_session(self):
        _, other = self.session()
        request = {"action": "preview", "request": "edit source.py", "paths": ["source.py"]}
        for headers in ({}, {"X-Agency-Token": other["X-Agency-Token"]}):
            for endpoint in ("/state", "/pulse"):
                self.assertEqual(self.request(endpoint, headers=headers, status=403), {})
            combined = {**self.headers, "X-Agency-Token": headers.get("X-Agency-Token", "")}
            self.request("/manage", request, status=403, headers=combined)
        self.request("/manage", request, status=403, headers={**self.headers, "Origin": other["Origin"]})
        state = self.request("/state")
        self.assertEqual(state["current"], {})
        self.assertEqual(self.request("/pulse"), {"revision": state["revision"]})
        self.assertFalse(self.active.exists())

    def test_preview_creates_exact_graph_once_without_running_workers(self):
        data = {
            "request": "update source.py and test_source.py",
            "paths": ["source.py", "test_source.py", "source.py"],
            "criteria": ["exercise empty input", "exercise empty input"],
        }
        initial = self.request("/pulse")
        with patch.object(runtimes, "run") as model, patch.object(native, "delegate") as delegate:
            draft = self.post("preview", **data)
            self.assertEqual(self.request("/pulse"), initial)
            self.assertFalse(self.active.exists())
            self.assertEqual(len(draft["tasks"]), 2)
            created = self.post("create", preview=draft["preview"], **data)
            before = self.active.read_bytes()
            self.post("create", status=409, preview=draft["preview"], **data)
            self.assertEqual(self.active.read_bytes(), before)
            model.assert_not_called()
            delegate.assert_not_called()
        self.assertNotEqual(self.request("/pulse"), initial)
        saved = iteration.load(self.root)
        self.assertEqual(saved["tasks"], draft["tasks"])
        self.assertEqual(saved["criteria"], ["exercise empty input"])
        state = self.request("/state")
        summary = state["current"]["summary"]
        self.assertEqual(summary["iteration"], created["iteration"])
        self.assertEqual(set(summary["reviews"]), set(draft["reviews"]))
        self.assertEqual(list(summary["tasks"].values()), ["ready", "blocked"])
        self.assertEqual(summary["phase"], "build")
        self.assertIn(data["request"], state["handoff"])
        self.assertEqual(state["revision"], self.request("/pulse")["revision"])

    def test_preview_rejects_stale_files_policy_criteria_and_previous_iteration(self):
        data = {"request": "change", "paths": ["source.py"]}
        token = self.post("preview", **data)["preview"]
        for changes in (
            {"request": "other"},
            {"criteria": ["check empty inputs"]},
            {"paths": ["other.py"]},
        ):
            self.post("create", status=409, preview=token, **{**data, **changes})
        self.path.write_text("x=9")
        self.post("create", status=409, preview=token, **data)
        self.assertFalse(self.active.exists())
        token = self.post("preview", **data)["preview"]
        self.config(rules=[])
        self.post("create", status=409, preview=token, **data)
        self.assertFalse(self.active.exists())
        token = self.post("preview", **data)["preview"]
        self.call("start", "different iteration")
        self.call("abandon", "cancel")
        before = self.active.read_bytes()
        self.post("create", status=409, preview=token, **data)
        self.assertEqual(self.active.read_bytes(), before)

    def test_invalid_or_busy_preview_does_not_start_an_iteration(self):
        for data in (
            {"request": ""},
            {"request": "a" * 2001},
            {"request": "change", "paths": ["../outside"]},
            {"request": "change", "paths": [False]},
            {"request": "change", "criteria": [None]},
        ):
            self.post("preview", status=409, **data)
        self.post("create", status=409, request="edit", paths=["source.py"])
        with project.lock(self.root):
            self.post("preview", status=409, request="edit", paths=["source.py"])
        self.assertFalse(self.active.exists())

    def test_failed_finish_does_not_record_an_unaccepted_file(self):
        self.call("start", "edit")
        before = self.active.read_bytes()
        (self.root / "new.py").touch()
        state = self.request("/state")
        summary = state["current"]["summary"]
        self.assertIn("new.py", summary["paths"])
        self.post("finish", status=409, candidate=summary["candidate"], revision=state["revision"])
        self.assertEqual(self.active.read_bytes(), before)
        self.assertEqual(self.request("/state")["history"], [])

    def test_finish_requires_confirmation_of_latest_handoff_and_activity(self):
        self.call("start", "edit")
        build = self.call("record", "build", "--by", "author", "--note", "done")
        candidate = build["candidate"]
        role = next(iter(build["reviews"]))
        self.call("record", role, "--at", candidate, "--by", "reader", "--note", "checked")
        self.call("verify", "--", sys.executable, "-B", "-c", "pass")
        shown = self.request("/state")
        self.assertEqual(shown["current"]["summary"]["phase"], "ready")
        self.post("finish", status=409, candidate=candidate)

        self.call("record", role, "--at", candidate, "--by", "second", "--note", "new evidence")
        revised = self.request("/state")
        self.assertNotEqual(shown["handoff"], revised["handoff"])
        self.assertEqual(revised["current"]["summary"]["candidate"], candidate)
        before = self.active.read_bytes()
        self.post("finish", status=409, candidate=candidate, revision=shown["revision"])
        self.post("finish", status=409, candidate="old", revision=revised["revision"])

        with activity.tracking(self.root, build["iteration"], role, "codex", False, 30):
            self.post("finish", status=409, candidate=candidate, revision=revised["revision"])
        self.assertEqual(self.active.read_bytes(), before)
        latest = self.request("/state")
        self.assertEqual(latest["history"], [])
        self.assertEqual(latest["handoff"], revised["handoff"])
        self.assertNotEqual(latest["revision"], revised["revision"])
        self.post("finish", status=409, candidate=candidate, revision=revised["revision"])
        self.post("finish", candidate=candidate, revision=latest["revision"])
        self.assertEqual(self.request("/state")["current"]["summary"]["phase"], "finished")

    def test_reopen_and_feedback_respect_candidates_and_keep_prior_evidence(self):
        self.call("start", "edit", "--path", "source.py")
        graph = self.call("plan")
        self.call("task-record", "t1", "--at", graph["candidate"], "--by", "author", "--note", "done")
        summary = self.request("/state")["current"]["summary"]
        candidate = summary["candidate"]
        role = graph["tasks"][0]["role"]
        self.assertEqual(summary["tasks"], {"t1": "done"})
        prior = self.active.read_bytes()
        self.post("rate", status=409, candidate=candidate, value=role, score=True, note="invalid")
        self.post("reopen", status=409, candidate=graph["candidate"], value="t1")
        self.assertEqual(prior, self.active.read_bytes())
        self.post("rate", candidate=candidate, value=role, score=4, note="good tests")
        self.post("learn", candidate=candidate, value="check empty inputs")
        self.post("reopen", candidate=candidate, value="t1")
        state = self.request("/state")
        self.assertEqual(state["ratings"][role]["score"], 4)
        self.assertEqual(state["lessons"], ["check empty inputs"])
        self.assertEqual(state["current"]["summary"]["tasks"], {"t1": "ready"})
        self.assertNotEqual(state["current"]["summary"]["candidate"], candidate)
        self.assertTrue(any(event.get("by") == "author" for event in state["events"]))

    def test_real_check_is_visible_while_locked_then_finish_freezes_history(self):
        self.call("start", "edit")
        build = self.call("record", "build", "--by", "author", "--note", "done")
        for role in build["reviews"]:
            self.call("record", role, "--at", build["candidate"], "--by", "reader", "--note", "checked")
        initial = self.request("/pulse")
        release = self.active.parent / "release"
        check = (
            "from pathlib import Path\nimport time\n"
            "while not Path('.agency/local/release').exists(): time.sleep(0.05)\n"
        )
        process = subprocess.Popen(
            [
                sys.executable,
                "-B",
                ".agency/agency.pyz",
                "verify",
                "--timeout",
                "15",
                "--name",
                "unit",
                "--",
                sys.executable,
                "-B",
                "-c",
                check,
                "private-check-argument",
            ],
            cwd=self.root,
            stdout=subprocess.DEVNULL,
        )
        try:
            deadline = time.monotonic() + 8
            while not activity.running(self.root, build["iteration"]):
                self.assertIsNone(process.poll())
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.03)
            state = self.request("/state")
            self.assertNotEqual(self.request("/pulse"), initial)
            self.assertNotIn("private-check-argument", json.dumps(state))
            (job,) = state["workers"]
            self.assertEqual((job["runtime"], job["task"], job["writable"]), ("verify", "unit", False))
            self.post("finish", status=409, candidate=build["candidate"], revision=state["revision"])
        finally:
            release.touch()
            process.wait(timeout=10)
        self.assertEqual(process.returncode, 0)
        end = self.request("/state")
        self.assertEqual(end["workers"], [])
        self.assertEqual(end["current"]["summary"]["phase"], "ready")
        self.post("finish", candidate=build["candidate"], revision=end["revision"])
        self.path.write_text("x=4")
        frozen = self.request("/state")
        self.assertEqual(frozen["current"]["summary"]["phase"], "finished")
        self.assertEqual(frozen["history"][0]["overview"], frozen["current"]["summary"])
        self.assertIn("unit", frozen["handoff"])
        self.assertEqual(frozen["history"][0]["id"], build["iteration"])

    def test_live_native_and_cli_workers_are_scoped_and_omit_private_input(self):
        key = self.call("start", "edit")["iteration"]
        with (
            ThreadPoolExecutor(max_workers=1) as pool,
            activity.tracking(self.root, key, "a", "codex", True, 15),
            activity.tracking(self.root, "another-iteration", "b", "dsh", False, 15),
        ):
            future = pool.submit(
                native.delegate, self.root, self.root, "c", "private native prompt", False, 10
            )
            deadline = time.monotonic() + 5
            while not (jobs := native.workers(self.root)):
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.02)
            try:
                state = self.request("/state")
                self.assertNotIn("private native prompt", json.dumps(state))
                self.assertNotIn(jobs[0]["id"], json.dumps(state))
                workers = {(w["task"], w["runtime"], w["writable"]) for w in state["workers"]}
                self.assertEqual(workers, {("a", "codex", True), ("c", "native", False)})
                for worker in state["workers"]:
                    self.assertTrue({"prompt", "cwd", "pid"}.isdisjoint(worker))
            finally:
                native.respond(self.root, jobs[0]["id"], "done")
            self.assertEqual(future.result(timeout=3), "done")
        self.assertEqual(self.request("/state")["workers"], [])

    def test_expiry_refreshes_pulse_and_exception_cleans_marker(self):
        key = self.call("start", "edit")["iteration"]
        with patch.object(activity, "time") as clock:
            clock.time.return_value = time.time()
            with self.assertRaisesRegex(RuntimeError, "stopped"):
                with activity.tracking(self.root, key, "a", "claude", True, 60):
                    live = self.request("/pulse")
                    self.assertEqual(len(self.request("/state")["workers"]), 1)
                    clock.time.return_value += 61
                    self.assertEqual(self.request("/state")["workers"], [])
                    self.assertNotEqual(self.request("/pulse"), live)
                    raise RuntimeError("stopped")
        self.assertFalse(list((self.root / activity.BASE).glob("*.json")))
