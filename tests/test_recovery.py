"""Exercise controller death, process timeouts and interrupted wave integration."""

import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from repo_agency import cli, native, worktrees


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "project"
        self.root.mkdir()
        self.call("init")
        self.call("start", "edit source.py")

    def call(self, *args):
        return cli.perform(cli.parser().parse_args(["-C", str(self.root), *args]))

    def test_dead_controller_cannot_leave_writable_requests_for_next_iteration(self):
        # Use a real process, so kill() bypasses finally and releases only OS locks.
        controller = subprocess.Popen(
            [
                sys.executable,
                "-B",
                str(self.root / ".agency/agency.pyz"),
                "run",
                "build",
                "--runtime",
                "native",
                "--allow-write",
                "--timeout",
                "60",
            ],
            cwd=self.root,
        )
        try:
            deadline = time.monotonic() + 10
            while not (jobs := native.workers(self.root)):
                self.assertIsNone(controller.poll())
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.05)
            self.assertTrue(jobs[0]["writable"])
            key = jobs[0]["id"]
            self.assertIn("edit source.py", self.call("worker-brief", key))
        finally:
            if controller.poll() is None:
                controller.kill()
            controller.wait(timeout=5)

        self.assertEqual(self.call("workers"), [])
        self.call("abandon", "stop")
        self.call("start", "new iteration")
        self.assertEqual(self.call("workers"), [])
        with self.assertRaises(ValueError):
            self.call("worker-brief", key)
        with self.assertRaises(ValueError):
            self.call("worker-return", key, "--note", "stale")

    def test_verification_timeout_stops_descendants(self):
        self.call("record", "build", "--by", "writer", "--note", "done")
        child = (
            "from pathlib import Path; import time; "
            "Path('../started').touch(); time.sleep(1.5); Path('late-write').touch()"
        )
        command = (
            "import subprocess, sys, time; "
            f"subprocess.Popen([sys.executable, '-B', '-c', {child!r}]); time.sleep(30)"
        )
        result = self.call("verify", "--timeout", "1", "--", sys.executable, "-B", "-c", command)
        self.assertEqual(result["outcome"], "fail")
        self.assertEqual(result["note"], "timeout")
        self.assertTrue((self.root.parent / "started").exists())
        time.sleep(1.5)
        self.assertFalse((self.root / "late-write").exists())
        self.assertEqual(self.call("status")["checks"]["default"], "fail")


@unittest.skipUnless(shutil.which("git"), "requires Git")
class WaveRecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.path = self.root / "source.py"
        self.path.write_bytes(b"original")
        self.git("init", "-q")
        self.git("add", "source.py")
        self.git("commit", "-qm", "initial")

    def git(self, *args):
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Local",
                "-c",
                "user.email=local@example.invalid",
                "-c",
                "commit.gpgSign=false",
                "-c",
                f"core.hooksPath={os.devnull}",
                *args,
            ],
            cwd=self.root,
            check=True,
        )

    def wave(self, path, callback):
        tasks = [{"id": "t1", "title": "edit", "role": "writer", "paths": [path]}]
        return worktrees.execute(self.root, tasks, callback)

    def test_failed_wave_does_not_launch_waiting_tasks(self):
        tasks = [
            {"id": key, "title": "edit", "role": "writer", "paths": [key]}
            for key in ("first", "second", "third")
        ]
        launched = []

        def reject(task, cwd):
            launched.append(task["id"])
            raise ValueError("worker failure")

        with self.assertRaisesRegex(ValueError, "worker failure"):
            worktrees.execute(self.root, tasks, reject, jobs=1)
        self.assertEqual(launched, ["first"])

    def test_hidden_local_edits_rejected_before_launch(self):
        def unexpected(*args):
            self.fail("worker must not start")

        for flag in ("assume-unchanged", "skip-worktree"):
            with self.subTest(flag=flag):
                self.git("update-index", "--" + flag, self.path.name)
                self.path.write_bytes(b"local draft")
                with self.assertRaisesRegex(ValueError, flag):
                    self.wave(self.path.name, unexpected)
                self.assertEqual(self.path.read_bytes(), b"local draft")
                self.git("update-index", "--no-" + flag, self.path.name)

    def test_literal_route_cannot_bypass_ignores_by_matching_tracked_file(self):
        sibling = self.root / "app/t/page.tsx"
        sibling.parent.mkdir(parents=True)
        sibling.write_bytes(b"sibling")
        self.git("add", "app/t/page.tsx")
        route = "app/[tenant]/page.tsx"
        ignore = self.root / ".gitignore"
        ignore.write_bytes(b"app/*/page.tsx\n")
        with self.assertRaisesRegex(ValueError, "忽略"):
            self.wave(route, lambda *_: self.fail("ignored route must not launch"))

        ignore.write_bytes(b"app/t/page.tsx\n")

        def write_route(task, cwd):
            (cwd / route).parent.mkdir()
            (cwd / route).write_bytes(b"route")
            return "done"

        self.wave(route, write_route)
        self.assertEqual((self.root / route).read_bytes(), b"route")
        self.assertEqual(sibling.read_bytes(), b"sibling")

    def test_interrupt_immediately_after_publication_restores_draft(self):
        self.path.write_bytes(b"local draft")
        replace = os.replace

        def publish_then_interrupt(src, dst):
            replace(src, dst)
            if dst == self.path and self.path.read_bytes() == b"worker":
                raise KeyboardInterrupt

        def update(task, cwd):
            (cwd / self.path.name).write_bytes(b"worker")
            return "done"

        with patch.object(os, "replace", publish_then_interrupt), self.assertRaises(KeyboardInterrupt):
            self.wave(self.path.name, update)
        self.assertEqual(self.path.read_bytes(), b"local draft")
