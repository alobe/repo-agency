"""Reconnect, authorization, bounded dispatch and recovery against the real native queue."""

from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import time
from unittest.mock import patch

from repo_agency import harness, iteration, native, project, relay, scheduling
from tests.test_workflow import ProjectCase


def until(observe, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if value := observe():
            return value
        time.sleep(0.04)
    raise AssertionError("Timed out awaiting a live receiver or native worker")


class ReliableReceiver(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.call("start", "Check existing work")
        self.ticket = relay._current(self.root)

    def send(self, slot):
        with project.lock(self.root):
            return relay.send(self.root, slot["id"], self.ticket["candidate"], self.ticket["revision"])

    def test_dead_receiver_does_not_acknowledge_and_new_session_can_immediately_connect(self):
        child = subprocess.Popen(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                ".agency/agency.pyz",
                "receive",
                "--host",
                "codex",
                "--timeout",
                "60",
            ],
            cwd=self.root,
            stdout=subprocess.DEVNULL,
        )
        try:
            stale = until(lambda: relay.waiting(self.root))
        finally:
            child.kill()
            child.wait(timeout=10)
        self.assertIsNone(relay.waiting(self.root))
        with self.assertRaisesRegex(ValueError, "结束"):
            self.send(stale)
        with ThreadPoolExecutor() as pool:
            listener = pool.submit(relay.receive, self.root, "agent", 8)
            fresh = until(lambda: relay.waiting(self.root))
            self.assertNotEqual(fresh["id"], stale["id"])
            with self.assertRaises(ValueError):
                self.send(stale)
            response = self.send(fresh)
            self.assertTrue(response["acknowledged"])
            self.assertEqual(response["mode"], "notify")
            self.assertTrue(listener.result(timeout=8)["received"])
        self.assertIsNone(relay.waiting(self.root))

    def test_unresponsive_receiver_needs_actual_ack(self):
        row = dict(id="test", host="codex", expires=time.time() + 60, mode="notify")
        with project.lock(self.root, relay.OWNER), patch.object(relay, "_ACK_SECONDS", 0.2):
            project.write(self.root, relay.SLOT, project.encode(row))
            project.write(self.root, relay.ACK, project.encode(["test", "old"]))
            with self.assertRaisesRegex(ValueError, "未确认"):
                self.send(row)
            self.assertNotIn("committed", project.read(self.root, relay.SLOT))

    def test_missing_commit_never_delivers_a_ticket(self):
        with ThreadPoolExecutor() as pool, patch.object(relay, "_ACK_SECONDS", 0.15):
            listener = pool.submit(relay.receive, self.root, "agent", 4)
            current = until(lambda: relay.waiting(self.root))
            project.write(
                self.root, relay.SLOT, project.encode({**current, "ticket": self.ticket, "nonce": "test"})
            )
            self.assertFalse(listener.result(timeout=4)["received"])
        self.assertFalse((self.root / relay.ACK).exists())


class HarnessTests(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.config(
            rules=[], checks={"unit": [sys.executable, "-B", "-c", "from source import x; assert x == 1"]}
        )
        self.call("start", "Check a single file", "--accept", "x equals 1", "--acceptance")

    def plan(self):
        return self.call("harness", "inspect")

    def ready_for_review(self):
        self.call("record", "build", "--by", "developer", "--note", "Set x to one in source.py")

    def test_no_unbounded_writer_even_with_explicit_write_authorization(self):
        scope = self.plan()
        self.assertFalse(scope["can_write"])
        with patch.object(harness.dispatch, "execute") as dispatch:
            for args in ([], ["--allow-write"]):
                self.call("harness", "run", "--runtime", "native", "--at", scope["at"], *args, code=2)
            dispatch.assert_not_called()
        self.assertIsNone(harness.status(self.root))
        self.assertEqual(self.path.read_text(), "x = 1")

    def test_requires_reviewed_scope_and_respects_preflight(self):
        self.call("plan", "--paths", "source.py")
        scope = self.plan()
        self.assertTrue(scope["can_write"])
        self.assertEqual(scope["paths"], ["source.py"])
        with patch.object(harness.dispatch, "execute") as dispatch:
            with self.assertRaisesRegex(ValueError, "allow-write"):
                harness.run_plan(self.root, scope["at"])
            self.path.write_text("x = 2")
            with self.assertRaisesRegex(ValueError, "变化"):
                harness.run_plan(self.root, scope["at"], allow_write=True)
            self.call("abandon", "exercise template")
            self.call("start", "New request", "--workflow", "saas")
            self.call("plan", "--paths", "source.py")
            with self.assertRaisesRegex(ValueError, "审批"):
                harness.run_plan(self.root, self.plan()["at"], allow_write=True)
            dispatch.assert_not_called()

    def test_changed_budget_checks_or_evidence_require_fresh_approval(self):
        self.ready_for_review()
        with patch.object(harness.dispatch, "execute") as dispatch:
            at = self.plan()["at"]
            scheduling.manage(self.root, "budget", {"max_jobs": 1})
            with self.assertRaisesRegex(ValueError, "变化"):
                harness.run_plan(self.root, at, run_checks=True)
            at = self.plan()["at"]
            self.config(checks={"new": [sys.executable, "-B", "-c", "raise SystemExit(17)"]})
            with self.assertRaisesRegex(ValueError, "变化"):
                harness.run_plan(self.root, at, run_checks=True)
            at = self.plan()["at"]
            self.call("learn", "Narrow the next review")
            with self.assertRaisesRegex(ValueError, "变化"):
                harness.run_plan(self.root, at)
            dispatch.assert_not_called()

    def test_timeout_never_executes_and_old_grant_cannot_be_replayed(self):
        self.ready_for_review()
        at = self.plan()["at"]
        with patch.object(harness.dispatch, "execute") as dispatch:
            result = self.call("harness", "wait", "--at", at, "--runtime", "native", "--wait", "1")
            self.assertEqual(result["state"], "expired")
            self.assertEqual(self.call("harness", "status"), result)
            with self.assertRaisesRegex(ValueError, "已使用"):
                harness.run_plan(self.root, at)
            dispatch.assert_not_called()

    def test_no_external_route_when_local_only(self):
        scheduling.manage(self.root, "budget", {"local_only": True})
        self.ready_for_review()
        with patch("repo_agency.runtimes.run") as runtime:
            with self.assertRaisesRegex(ValueError, "敏感"):
                harness.run_plan(self.root, self.plan()["at"], runtime="codex")
            self.assertEqual(harness.status(self.root)["state"], "failed")
            runtime.assert_not_called()

    def test_waiter_rejects_plan_changed_before_confirmation(self):
        self.ready_for_review()
        first = self.plan()
        with ThreadPoolExecutor() as pool, patch.object(harness.dispatch, "execute") as dispatch:
            future = pool.submit(harness.run_plan, self.root, first["at"], wait=3)
            slot = until(lambda: relay.waiting(self.root))
            self.path.write_text("x = 2")
            second = self.plan()
            with project.lock(self.root), self.assertRaisesRegex(ValueError, "版本"):
                relay.send(self.root, slot["id"], second["candidate"], second["revision"])
            self.assertEqual(future.result(timeout=5)["state"], "expired")
            dispatch.assert_not_called()

    def test_native_review_failed_attempt_and_resume_require_a_new_grant(self):
        self.ready_for_review()
        original = self.plan()["at"]
        with ThreadPoolExecutor() as pool:
            first = pool.submit(harness.run_plan, self.root, original, timeout=12)
            job = until(lambda: native.workers(self.root))[0]
            self.assertFalse(job["writable"])
            native.respond(self.root, job["id"], "No host", fail=True)
            with self.assertRaises(ValueError):
                first.result(timeout=10)
            self.assertEqual(harness.status(self.root)["state"], "failed")
            with self.assertRaises(ValueError):
                harness.run_plan(self.root, original)
            second = pool.submit(
                harness.run_plan, self.root, self.plan()["at"], timeout=12, wait=9, run_checks=True
            )
            slot = until(lambda: relay.waiting(self.root))
            self.assertFalse(slot["allow_write"])
            self.assertTrue(slot["run_checks"])
            self.assertFalse(native.workers(self.root))
            with project.lock(self.root):
                receipt = relay.send(self.root, slot["id"], slot["candidate"], slot["revision"])
                self.assertEqual(receipt["mode"], "execute")
                self.assertTrue(receipt["acknowledged"])
            job = until(lambda: native.workers(self.root))[0]
            self.assertEqual(harness.status(self.root)["stage"], "reviews")
            self.assertIn("Check a single file", native.pending(self.root, job["id"])["prompt"])
            native.respond(self.root, job["id"], "Verified source.py returns one.\nVERDICT: PASS")
            final = second.result(timeout=12)
            self.assertEqual(final["state"], "completed")
            self.assertEqual(final["phase"], "acceptance")
            self.assertEqual(self.call("status")["checks"], {"unit": "pass"})
            self.assertNotIn("source.py", json.dumps(final))
            self.call("finish", code=2)

    def test_failed_check_resumes_only_missing_checks(self):
        self.ready_for_review()
        ready = self.call("status")
        for role in ready["reviews"]:
            self.call(
                "record",
                role,
                "--by",
                "reviewer",
                "--at",
                ready["candidate"],
                "--note",
                "Verified x in source.py",
            )
        with patch.object(harness.dispatch, "execute") as dispatch:
            with patch("repo_agency.evidence.check", side_effect=OSError("private-log")):
                with self.assertRaises(OSError):
                    harness.run_plan(self.root, self.plan()["at"], run_checks=True)
            self.assertNotIn("private-log", json.dumps(harness.status(self.root)))
            self.assertEqual(self.call("status")["checks"], {"unit": "fail"})
            final = harness.run_plan(self.root, self.plan()["at"], run_checks=True)
            self.assertEqual(final["phase"], "acceptance")
            self.assertEqual([e["kind"] for e in iteration.load(self.root)["events"]].count("build"), 1)
            dispatch.assert_not_called()
