import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from repo_agency.snapshot import capture, changed


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "project"
        self.root.mkdir()

    def write(self, name, data=b"v1"):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path


class PlainSnapshotTests(Workspace):
    def test_exclusions_only_skip_expected_paths(self):
        for name in (
            "src/__pycache__/test.pyc",
            "packages/web/node_modules/tool/index.js",
            "dist/bundle",
            ".venv/bin/python",
            ".env",
            ".env.local",
            "secrets.json",
            ".ssh/id_ed25519",
            "config/private.key",
            ".agency/runs/state.json",
            ".agents/skills/agency-iterate/SKILL.md",
            ".claude/skills/agency-iterate/data",
            ".dsh/skills/agency-iterate/SKILL.md",
        ):
            self.write(name)
        keep = [".env.example", ".agents/skills/other/SKILL.md", "src/.agency/a", "src/a.py"]
        for name in keep:
            self.write(name)
        snapshot = capture(self.root)
        self.assertEqual(sorted(snapshot["files"]), sorted(keep))
        self.assertIsNone(snapshot["head"])
        self.assertEqual(snapshot["dirty"], [])

    def test_binary_edit_and_revert(self):
        original = b"\xff\0" * (512 * 1024)
        path = self.write("asset.bin", original + b"A")
        before = capture(self.root)
        path.write_bytes(original + b"B")
        after = capture(self.root)
        self.assertNotEqual(before["id"], after["id"])
        self.assertEqual(changed(before, after), ["asset.bin"])
        path.write_bytes(original + b"A")
        self.assertEqual(before, capture(self.root))

    @unittest.skipUnless(os.name == "posix", "requires symlinks")
    def test_links_hash_target_name_without_traversal(self):
        outside = self.root.parent / "outside"
        outside.write_text("first", encoding="utf-8")
        (self.root / "file_link").symlink_to(outside)
        (self.root / "directory_link").symlink_to(self.root.parent)
        before = capture(self.root)
        self.assertEqual(sorted(before["files"]), ["directory_link", "file_link"])
        outside.unlink()
        self.assertEqual(before, capture(self.root))
        (self.root / "file_link").unlink()
        (self.root / "file_link").symlink_to("missing")
        self.assertEqual(changed(before, capture(self.root)), ["file_link"])

    def test_bad_inputs(self):
        for path in (self.root / "missing", self.write("file")):
            with self.assertRaises(ValueError):
                capture(path)
        for snapshot in (None, {}, {"files": []}, {"files": {"file": None}}):
            with self.assertRaises(ValueError):
                changed({"files": {}}, snapshot)


@unittest.skipUnless(shutil.which("git"), "Git CLI required")
class GitSnapshotTests(Workspace):
    def git(self, *args):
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
            cwd=self.root,
        )

    def setUp(self):
        super().setUp()
        self.git("init", "--quiet")

    def test_unborn_head_ignored_files_and_commit_stability(self):
        empty = capture(self.root)
        self.assertIsNone(empty["head"])
        self.assertEqual(empty["files"], {})
        self.assertFalse((self.root / ".git/index").exists())
        self.write(".gitignore", b"*.ignore\n")
        self.write("test.ignore")
        self.write("a file")
        self.write(".agency/state")
        self.write(".dsh/skills/agency-iterate/SKILL.md")
        before = capture(self.root)
        self.assertEqual(before["dirty"], [".gitignore", "a file"])
        self.assertEqual(changed(empty, before), before["dirty"])
        self.git("add", ".")
        self.assertEqual(before, capture(self.root))
        self.git("commit", "-qm", "first")
        after = capture(self.root)
        self.assertEqual(before["id"], after["id"])
        self.assertEqual(after["dirty"], [])
        self.assertEqual(after["head"], self.git("rev-parse", "HEAD").decode().strip())

    def test_mixed_changes_and_no_index_updates(self):
        for name in ("staged", "modified", "deleted", "gone", "old", "unchanged"):
            self.write(name)
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        before = capture(self.root)
        self.write("staged", b"v2")
        self.git("add", "staged")
        self.write("modified", b"v3")
        (self.root / "deleted").unlink()
        self.git("rm", "-q", "gone")
        self.git("mv", "old", "new name")
        self.write("folder/中文")
        index = self.root / ".git/index"
        index_before = index.read_bytes(), index.stat().st_mtime_ns
        after = capture(self.root)
        self.assertEqual((index.read_bytes(), index.stat().st_mtime_ns), index_before)
        expected = ["deleted", "folder/中文", "gone", "modified", "new name", "old", "staged"]
        self.assertEqual(after["dirty"], expected)
        self.assertEqual(changed(before, after), expected)
        self.assertEqual(changed(after, before), expected)

    def test_subdirectory_filters_other_projects(self):
        self.write("app/src/file")
        self.write("elsewhere")
        self.write("app/.agency/state.json")
        with patch.dict(os.environ, {"GIT_LITERAL_PATHSPECS": "1"}):
            snapshot = capture(self.root / "app")
        self.assertEqual(list(snapshot["files"]), ["src/file"])
        self.assertEqual(snapshot["dirty"], ["src/file"])
        self.assertIn("app/.agency/state.json", capture(self.root)["files"])

    def test_digest_follows_worktree_when_index_changes(self):
        self.write("file")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        before = capture(self.root)
        self.write("file", b"staged")
        self.git("add", "file")
        self.write("file")
        after = capture(self.root)
        self.assertEqual(after["dirty"], ["file"])
        self.assertEqual(after["id"], before["id"])
        self.assertEqual(changed(before, after), [])

    @unittest.skipUnless(os.name == "posix", "requires Unix paths and modes")
    def test_mode_change_and_file_with_newline(self):
        name = "my\ncommand"
        path = self.write(name)
        path.chmod(0o644)
        self.git("config", "core.filemode", "true")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        before = capture(self.root)
        path.chmod(0o755)
        after = capture(self.root)
        self.assertEqual(after["dirty"], [name])
        self.assertEqual(changed(before, after), [name])

    @unittest.skipUnless(os.name == "posix", "requires symlinks")
    def test_tracked_directory_replaced_by_link(self):
        path = self.write("src/file")
        self.git("add", ".")
        path.unlink()
        path.parent.rmdir()
        (self.root.parent / "file").write_bytes(b"outside")
        path.parent.symlink_to(self.root.parent)
        self.assertEqual(list(capture(self.root)["files"]), ["src"])

    def test_broken_index_is_not_treated_as_plain_tree(self):
        (self.root / ".git/index").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            capture(self.root)
