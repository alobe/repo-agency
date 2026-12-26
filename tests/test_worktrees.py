import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from repo_agency import snapshot, worktrees


def task(key, *paths):
    return {"id": key, "paths": list(paths), "title": "Task " + key, "role": "engineer"}


def git(root, *args):
    return subprocess.check_output(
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
        cwd=root,
    )


@unittest.skipUnless(shutil.which("git"), "Git required")
class WaveTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "my project"
        self.root.mkdir()
        git(self.root, "init", "-q")
        for name in ("api", "ui", "obsolete", "untouched"):
            (self.root / name).write_bytes(b"base")
        (self.root / ".gitignore").write_bytes(b"*.log\n")
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "first")

    def original_git(self):
        return (
            git(self.root, "rev-parse", "HEAD"),
            (self.root / ".git/index").read_bytes(),
            git(self.root, "worktree", "list", "--porcelain"),
        )

    def test_parallel_current_files_modes_and_next_wave(self):
        root = self.root
        (root / "api").write_bytes(b"staged")
        git(root, "add", "api")
        (root / "api").write_bytes(b"unstaged")
        (root / "untouched").write_bytes(b"draft")
        (root / "other").write_bytes(b"mine")
        git(root, "rm", "-q", "obsolete")
        (root / "secret.log").write_bytes(b"not included")
        before = self.original_git()
        barrier, paths = Barrier(2), {}

        def run(item, cwd):
            self.assertTrue((cwd / ".git").is_file())
            self.assertEqual(git(cwd, "rev-parse", "HEAD"), before[0])
            self.assertFalse((cwd / "secret.log").exists())
            self.assertFalse((cwd / "obsolete").exists())
            self.assertEqual((cwd / "other").read_bytes(), b"mine")
            self.assertEqual((cwd / "untouched").read_bytes(), b"draft")
            paths[item["id"]] = cwd
            if item["id"] == "server":
                (cwd / "api").write_bytes((cwd / "api").read_bytes() + b" + server")
                (cwd / "new").mkdir()
                (cwd / "new/file with spaces").write_bytes(b"\x00\xff")
                (cwd / "new/file with spaces").chmod(0o755)
            else:
                (cwd / "ui").unlink()
            barrier.wait(timeout=10)
            if item["id"] == "server":
                self.assertEqual((cwd / "ui").read_bytes(), b"base")
            else:
                self.assertEqual((cwd / "api").read_bytes(), b"unstaged")
            return item["title"]

        tasks = [task("server", "api", "new/file with spaces"), task("client", "ui")]
        self.assertEqual(
            worktrees.execute(root, tasks, run),
            [
                {"id": "server", "files": ["api", "new/file with spaces"], "note": "Task server"},
                {"id": "client", "files": ["ui"], "note": "Task client"},
            ],
        )
        self.assertEqual(len(set(paths.values())), 2)
        self.assertTrue(all(not p.exists() for p in paths.values()))
        self.assertFalse((root / "ui").exists())
        self.assertEqual((root / "api").read_bytes(), b"unstaged + server")
        self.assertEqual((root / "new/file with spaces").read_bytes(), b"\x00\xff")
        if os.name == "posix":
            self.assertTrue(os.access(root / "new/file with spaces", os.X_OK))
        self.assertEqual((root / "untouched").read_bytes(), b"draft")
        self.assertEqual((root / "secret.log").read_bytes(), b"not included")
        self.assertEqual(before, self.original_git())
        (saved,) = (root / ".agency/local/recovery").glob("saved-*")
        self.assertEqual((saved / "before/api").read_bytes(), b"unstaged")
        self.assertNotIn(b".agency", git(root, "--no-optional-locks", "status", "--porcelain"))

        def followup(item, cwd):
            self.assertEqual((cwd / "api").read_bytes(), b"unstaged + server")
            self.assertEqual((cwd / "new/file with spaces").read_bytes(), b"\x00\xff")
            self.assertFalse((cwd / "ui").exists())
            (cwd / "tests").write_bytes(b"tests")
            return "verified"

        worktrees.execute(root, [task("followup", "tests")], followup)
        self.assertEqual((root / "tests").read_bytes(), b"tests")
        self.assertEqual(before, self.original_git())

    def test_reject_before_workers(self):
        cases = [
            [],
            [task("a")],
            [task("a", "api"), task("a", "ui")],
            [task("a", "API"), task("b", "api")],
            [task("a", "p"), task("b", "p/x")],
            [task("a", "p", "p")],
            [task("a", "folder/../api")],
            [task("a", "/absolute")],
            [task("a", ".git/config")],
            [task("a", ".agency/local/active.json")],
            [task("a", ".agents/skills/agency-iterate/x")],
            [task("a", "build.log")],
            [task("a", "api/child")],
            [task("a", "*.py")],
        ]
        calls = []
        for tasks in cases:
            with self.subTest(tasks=tasks), self.assertRaises(ValueError):
                worktrees.execute(self.root, tasks, lambda *args: calls.append(args))
        self.assertEqual(calls, [])

    def test_outside_scope_including_ignored_or_deleted_file_invalidates_wave(self):
        before = snapshot.capture(self.root), self.original_git()
        for extra in ("untouched", "new.py", "ignored.log", ".agency/config.json"):

            def run(item, cwd):
                (cwd / item["id"]).write_bytes(b"valid")
                if item["id"] == "ui":
                    path = cwd / extra
                    if path.exists():
                        path.unlink()
                    else:
                        path.parent.mkdir(exist_ok=True)
                        path.write_bytes(b"invalid")
                return "ok"

            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "超出范围"):
                worktrees.execute(self.root, [task("api", "api"), task("ui", "ui")], run)
            self.assertEqual(before, (snapshot.capture(self.root), self.original_git()))

    def test_callback_failure_blank_note_and_private_commit(self):
        before = snapshot.capture(self.root), self.original_git()
        for kind in ("error", "empty", "stage", "commit"):

            def run(item, cwd):
                (cwd / "api").write_bytes(b"edit")
                if kind == "error":
                    raise RuntimeError("worker failed")
                if kind == "empty":
                    return " "
                git(cwd, "add", "api")
                if kind == "commit":
                    git(cwd, "commit", "-qm", "worker")
                return "ok"

            with self.subTest(kind=kind), self.assertRaises(ValueError):
                worktrees.execute(self.root, [task("api", "api")], run)
            self.assertEqual(before, (snapshot.capture(self.root), self.original_git()))

    @unittest.skipUnless(os.name == "posix", "requires symlinks")
    def test_reject_symlinks_in_input_and_output(self):
        outside = self.root.parent / "outside"
        outside.write_bytes(b"private")
        link = self.root / "alias"
        link.symlink_to(outside)
        with self.assertRaises(ValueError):
            worktrees.execute(self.root, [task("one", "alias")], lambda *_: "invalid")
        link.unlink()

        def run(item, cwd):
            (cwd / "alias").symlink_to(outside)
            return "ok"

        with self.assertRaises(ValueError):
            worktrees.execute(self.root, [task("one", "alias")], run)
        self.assertFalse(link.is_symlink())
        self.assertEqual(outside.read_bytes(), b"private")

    def test_concurrent_edit_preserved(self):
        def run(item, cwd):
            (cwd / "api").write_bytes(b"worker")
            (self.root / "api").write_bytes(b"human")
            return "ok"

        with self.assertRaisesRegex(ValueError, "原工作区"):
            worktrees.execute(self.root, [task("server", "api")], run)
        self.assertEqual((self.root / "api").read_bytes(), b"human")

    def test_ignored_output_from_same_wave_forces_full_rollback(self):
        before = snapshot.capture(self.root), self.original_git()

        def run(item, cwd):
            (cwd / ".gitignore").write_bytes(b"*.log\nresult.txt\n")
            (cwd / "result.txt").write_bytes(b"hidden")
            return "edited ignore rules"

        with self.assertRaisesRegex(ValueError, "忽略规则"):
            worktrees.execute(self.root, [task("one", ".gitignore", "result.txt")], run)
        self.assertEqual(before, (snapshot.capture(self.root), self.original_git()))
        self.assertFalse((self.root / "result.txt").exists())

    def test_unborn_and_non_repository_rejected_before_worker(self):
        nested = self.root / "nested"
        nested.mkdir()
        tasks = [task("one", "f")]
        calls = []
        with self.assertRaises(ValueError):
            worktrees.execute(nested, tasks, lambda *args: calls.append(args))
        git(nested, "init", "-q")
        with self.assertRaises(ValueError):
            worktrees.execute(nested, tasks, lambda *args: calls.append(args))
        with self.assertRaises(ValueError):
            worktrees.execute(self.root, [task("one", "nested/f")], lambda *args: calls.append(args))
        self.assertEqual(calls, [])

    def test_late_error_rolls_back_deletion_creation_and_overwrite(self):
        before = snapshot.capture(self.root), self.original_git()

        def run(item, cwd):
            (cwd / "api").unlink()
            (cwd / "new").mkdir()
            (cwd / "new/file").write_bytes(b"draft")
            (cwd / "obsolete").write_bytes(b"draft")
            (cwd / "ui").write_bytes(b"draft")
            return "ok"

        real_replace = worktrees._replace

        def fail_last(source, target, new):
            if target.name == "ui":
                raise OSError("simulated disk error")
            real_replace(source, target, new)

        with patch.object(worktrees, "_replace", fail_last), self.assertRaises(ValueError):
            worktrees.execute(self.root, [task("server", "api", "new/file", "obsolete", "ui")], run)
        self.assertFalse((self.root / "new").exists())
        self.assertEqual(before, (snapshot.capture(self.root), self.original_git()))

    def test_incomplete_rollback_keeps_backup_and_blocks_new_wave(self):
        def run(item, cwd):
            (cwd / "api").write_bytes(b"edit")
            (cwd / "ui").write_bytes(b"edit")
            return "ok"

        real_replace = worktrees._replace

        def conflict(source, target, new):
            if target.name == "ui":
                (self.root / "api").write_bytes(b"human")
                raise OSError("interrupted")
            real_replace(source, target, new)

        tasks = [task("server", "api", "ui")]
        with (
            patch.object(worktrees, "_replace", conflict),
            self.assertRaisesRegex(ValueError, "恢复记录"),
        ):
            worktrees.execute(self.root, tasks, run)
        self.assertEqual((self.root / "api").read_bytes(), b"human")
        (backup,) = (self.root / ".agency/local/recovery").glob("wave-*")
        self.assertTrue((backup / "manifest.json").exists())
        self.assertEqual((backup / "before/api").read_bytes(), b"base")
        with self.assertRaisesRegex(ValueError, "恢复记录"):
            worktrees.execute(self.root, tasks, run)
