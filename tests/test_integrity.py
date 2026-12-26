"""Regression tests for ownership, candidate freshness and snapshot coverage."""

import io
import json
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

from repo_agency import project, worktrees
from tests.test_workflow import ProjectCase


class IntegrityTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")

    def complete(self, actor):
        graph = self.call("graph")
        return self.call(
            "task-record", "t1", "--by", actor, "--at", graph["candidate"], "--note", "done"
        )

    def review(self, state, actor="reader", code=0):
        for role in state["reviews"]:
            self.call(
                "record",
                role,
                "--by",
                actor,
                "--at",
                state["candidate"],
                "--note",
                "checked",
                code=code,
            )

    def ready(self, state):
        self.review(state)
        self.call("verify", "--", sys.executable, "-B", "-c", "pass")
        self.assertEqual(self.call("status")["phase"], "ready")

    def test_upgrade_respects_existing_project_lock_and_dry_run(self):
        archive = ".agency/agency.pyz"
        manifest = project.read(self.root, project.MANIFEST)
        old = b"previous release"
        project.write(self.root, archive, old)
        manifest["managed"][archive] = project.digest(old)
        project.write(self.root, project.MANIFEST, project.encode(manifest))
        lock = self.root / ".agency/local/lock"
        args = ("init", "--host", "codex", "--upgrade")
        self.assertFalse(lock.exists())
        preview = self.call(*args, "--dry-run")
        self.assertFalse(lock.exists())
        self.assertIn(archive, preview["files"])
        with project.lock(self.root):
            self.assertIn("另一个协调命令", self.call(*args, code=2))
            self.assertEqual(self.call(*args, "--dry-run"), preview)
            self.assertEqual(project.read(self.root, project.MANIFEST), manifest)
            self.assertEqual((self.root / archive).read_bytes(), old)
            self.assertFalse((self.root / project.skill_path("codex")).exists())
        self.assertEqual(self.call(*args)["files"], preview["files"])
        self.assertNotEqual((self.root / archive).read_bytes(), old)

    def test_rebuild_rejects_late_replies_and_previous_contributors(self):
        initial = self.call("start", "edit")
        first = self.call("record", "build", "--by", "Alice", "--note", "implemented")
        self.assertEqual(initial["candidate"], first["candidate"])
        self.ready(first)
        second = self.call(
            "record", "build", "--by", "Bob", "--at", first["candidate"], "--note", "rechecked"
        )
        self.assertNotEqual(first["candidate"], second["candidate"])
        self.assertEqual(second["candidate"], self.call("status")["candidate"])
        self.assertEqual(second["checks"], {"default": "pending"})
        self.review(first, code=2)
        self.review(second, "ALICE", code=2)
        self.ready(second)

    def test_reopening_does_not_erase_earlier_task_authorship(self):
        self.call("start", "edit")
        self.call("plan", "--paths", "source.py")
        self.path.write_text("x = 2")
        first = self.complete("Alice")
        self.call("reopen", "t1")
        second = self.complete("Bob")
        self.assertNotEqual(first["candidate"], second["candidate"])
        self.review(second, "alice", code=2)
        self.review(second, "Bob", code=2)
        self.ready(second)

    def test_plain_directory_rejects_excluded_paths_and_imports(self):
        target = self.root / "dist/output.py"
        target.parent.mkdir()
        target.write_text("x = 1")
        self.call("start", "edit", "--path", "dist/output.py", code=2)
        self.call("start", "edit")
        task = {
            "id": "out",
            "role": "engineering-backend-architect",
            "paths": ["dist/output.py"],
            "title": "edit",
        }
        with patch("sys.stdin", io.StringIO(json.dumps([task]))):
            self.assertIn("快照", self.call("plan", "--file", "-", code=2))
        self.assertEqual(self.call("graph")["tasks"], [])

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_ignored_target_cannot_appear_after_approval(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text("generated.py\n")
        target = self.root / "generated.py"
        target.write_text("old")
        self.call("start", "edit")
        with patch("repo_agency.runtimes.run") as model:
            self.assertIn(
                "快照", self.call("plan", "--paths", target.name, "--runtime", "codex", code=2)
            )
            model.assert_not_called()
        target.unlink()
        self.call("plan", "--paths", target.name)
        self.ready(self.complete("writer"))
        target.write_text("unreviewed")
        self.assertIn("快照", self.call("finish", code=2))
        self.assertEqual(self.call("abandon", "excluded file")["phase"], "abandoned")

    def test_real_deletion_remains_reviewable(self):
        self.call("start", "delete", "--path", self.path.name)
        self.call("plan")
        self.path.unlink()
        self.ready(self.complete("writer"))
        self.assertEqual(self.call("finish")["changed"], [self.path.name])

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_external_edit_of_integrated_file_is_not_credited_to_worker(self):
        def git(*args):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.invalid",
                    "-c",
                    "commit.gpgSign=false",
                    *args,
                ],
                cwd=self.root,
                check=True,
            )

        git("init", "-q")
        git("add", self.path.name)
        git("commit", "-qm", "baseline")
        self.call("start", "edit")
        self.call("plan", "--paths", self.path.name)
        execute = worktrees.execute

        def worker(runtime, prompt, cwd, **options):
            (cwd / self.path.name).write_text("x = 2")
            return "set x to 2"

        def overlap(*args, **kwargs):
            result = execute(*args, **kwargs)
            self.assertEqual(self.path.read_text(), "x = 2")
            self.path.write_text("x = 3")
            return result

        with (
            patch("repo_agency.runtimes.run", side_effect=worker),
            patch.object(worktrees, "execute", side_effect=overlap),
        ):
            self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        status = self.call("status")
        self.assertEqual(status["tasks"], {"t1": "ready"})
        self.assertIn("额外变化", status["last_error"]["message"])
        self.assertEqual(self.path.read_text(), "x = 3")

    def test_literal_route_and_replacement_preserve_adopted_paths(self):
        self.call("start", "edit", "--path", "source.py")
        route = "app/[tenant]/page.tsx"
        first = self.call("plan", "--paths", route)
        self.assertEqual(first["tasks"][0]["paths"], [route])
        second = self.call("plan", "--replace")
        self.assertEqual(second["tasks"][0]["paths"], [route])
        self.assertNotEqual(first["candidate"], second["candidate"])
