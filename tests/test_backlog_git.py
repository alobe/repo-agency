"""Exercise real branches and isolated iterations in disposable repositories."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from repo_agency import agents, backlog, backlog_git, iteration as it, project, workflow


@unittest.skipUnless(shutil.which("git"), "requires Git")
class GitPoolTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.git("init", "-q")
        self.git("config", "user.name", "Local")
        self.git("config", "user.email", "local@example.invalid")
        self.git("config", "commit.gpgSign", "false")
        (self.root / "source.py").write_bytes(b"x = 1\n")
        (self.root / "other.py").write_bytes(b"y = 2\n")
        (self.root / ".gitignore").write_bytes(b".env\n*.log\n")
        self.git("add", ".")
        self.git("commit", "-qm", "initial")
        self.initial = self.git("rev-parse", "HEAD")
        project.install(self.root, ["codex", "claude", "dsh"])

    def git(self, *args, cwd=None):
        return (
            subprocess.check_output(
                ["git", "-c", f"core.hooksPath={os.devnull}", *args], cwd=cwd or self.root
            )
            .decode()
            .strip()
        )

    def call(self, action, key="", **data):
        with project.lock(self.root):
            result = backlog.manage(self.root, action, {"id": key, **data})
        if not result.get("id"):
            return result
        return next(item for item in result["items"] if item["id"] == result["id"])

    def queue(self, *paths, **opts):
        return self.call("add", request="edit", paths=list(paths), **opts)["id"]

    def launch(self, *paths, **opts):
        return self.call("start", self.queue(*paths, **opts))

    def accept(self, row):
        path = Path(row["workspace"])
        state = it.load(path)
        plan = it.plan(path, state)
        it.record(state, plan, "build", "writer", "changed")
        for role in plan["reviews"]:
            it.record(state, plan, role, "reader", "reviewed", plan["candidate"])
        # A real check in the child worktree, bound to its exact source.
        check = "from pathlib import Path; assert Path('source.py').is_file()"
        it.verify(path, state, "unit", [sys.executable, "-B", "-c", check], 10)
        it.close(path, state, plan)

    def test_two_live_branches_conflicts_capacity_and_preserved_cancellation(self):
        first = self.launch("source.py", "docs/guide.md")
        second = self.launch("other.py")
        third = self.queue("new.py")
        blocked = self.queue("SOURCE.py")
        rows = {r["id"]: r for r in backlog.model(self.root)["items"]}
        self.assertEqual(rows[blocked]["conflicts"], [first["id"]])
        self.assertNotEqual(first["iteration"], second["iteration"])
        self.assertNotEqual(first["branch"], second["branch"])
        self.assertFalse((self.root / it.ACTIVE).exists())
        self.assertRaisesRegex(ValueError, "上限", self.call, "start", third)
        self.assertRaises(ValueError, self.call, "limit", limit=1)
        self.call("limit", limit=3)
        self.assertRaisesRegex(ValueError, "占用", self.call, "start", blocked)
        self.assertRaisesRegex(ValueError, "占用", self.call, "start", self.queue("docs"))
        child = Path(first["workspace"])
        self.assertEqual(self.git("branch", "--show-current", cwd=child), first["branch"])
        (child / "source.py").write_bytes(b"draft")
        self.assertRaises(ValueError, self.call, "cancel", first["id"])
        state = it.load(child)
        it.close(child, state, it.plan(child, state), "paused")
        cancelled = self.call("cancel", first["id"])
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual((child / "source.py").read_bytes(), b"draft")
        self.assertEqual((self.root / "source.py").read_bytes(), b"x = 1\n")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)
        self.assertEqual(self.call("start", third)["phase"], "build")

    def test_child_inherits_reviewed_resources_not_secrets_or_parent_state(self):
        workflow.manage(
            self.root,
            "save",
            {"id": "qa", "name": "Review", "before": [{"name": "confirm", "goal": "verify scope"}]},
        )
        agents.manage(self.root, "team", {"roles": ["engineering-backend-architect"]})
        for name in ("knowledge/scope.md", "skills/test.md", "roles/helper.md", "context.md"):
            project.write(self.root, ".agency/" + name, b"# Guidelines\nFollow scope.\n")
        project.write(self.root, ".agency/scheduling.json", b'{"max_jobs": 1}')
        private = (
            ".agency/local/history/private.json",
            ".agency/local/usage/id.json",
            ".agency/local/agent-history/private.json",
            ".agency/private.json",
            ".env",
        )
        for name in private:
            project.write(self.root, name, b"private")
        row = self.launch("source.py", workflow="qa", criteria=["tested"])
        child = Path(row["workspace"])
        self.assertEqual(row["phase"], "preflight")
        self.assertEqual(it.load(child)["criteria"], ["tested"])
        for name in private:
            self.assertFalse((child / name).exists())
        for name in (
            project.CONFIG,
            project.MANIFEST,
            project.skill_path("codex"),
            ".agency/agency.pyz",
            ".agency/roles/helper.md",
            ".agency/agents.json",
            ".agency/workflows.json",
            ".agency/context.md",
            ".agency/knowledge/scope.md",
            ".agency/skills/test.md",
            ".agency/scheduling.json",
        ):
            self.assertEqual((child / name).read_bytes(), (self.root / name).read_bytes())
        output = subprocess.check_output(
            [sys.executable, "-B", ".agency/agency.pyz", "status"], cwd=child
        )
        self.assertIn(row["iteration"].encode(), output)
        nested = backlog.manage(child, "add", {"request": "nested", "paths": ["other.py"]})
        self.assertRaises(ValueError, backlog.manage, child, "start", {"id": nested["id"]})

    def test_parallel_delivery_requires_refresh_and_reapproval_after_first_merge(self):
        a, b = self.launch("source.py"), self.launch("other.py")
        for item, file, code in ((a, "source.py", b"x = 3\n"), (b, "other.py", b"y = 4\n")):
            path = Path(item["workspace"])
            (path / file).write_bytes(code)
            self.assertRaisesRegex(ValueError, "finish", self.call, "deliver", item["id"])
            self.accept(item)
            commit = self.call("deliver", item["id"])["commit"]
            self.assertEqual(self.git("rev-parse", "HEAD", cwd=path), commit)
            self.assertEqual(self.git("diff", "--name-only", self.initial, commit), file)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)
        self.assertEqual(self.call("merge", a["id"])["status"], "merged")
        self.assertRaisesRegex(ValueError, "基线", self.call, "merge", b["id"])
        fresh = self.call("refresh", b["id"])
        self.assertEqual(fresh["phase"], "build")
        self.assertNotEqual(fresh["workspace"], b["workspace"])
        self.assertNotEqual(fresh["iteration"], b["iteration"])
        self.assertEqual(fresh["previous"][0]["workspace"], b["workspace"])
        self.assertEqual((Path(b["workspace"]) / "source.py").read_bytes(), b"x = 1\n")
        self.assertEqual((Path(fresh["workspace"]) / "source.py").read_bytes(), b"x = 3\n")
        self.assertEqual((Path(fresh["workspace"]) / "other.py").read_bytes(), b"y = 4\n")
        self.assertRaises(ValueError, self.call, "deliver", b["id"])
        self.accept(fresh)
        self.call("deliver", b["id"])
        self.call("merge", b["id"])
        self.assertEqual((self.root / "source.py").read_bytes(), b"x = 3\n")
        self.assertEqual((self.root / "other.py").read_bytes(), b"y = 4\n")
        self.assertEqual(backlog.model(self.root)["active"], 0)

    def test_delivery_rejects_extra_files_late_edits_and_dirty_target(self):
        row = self.launch("source.py")
        child = Path(row["workspace"])
        file = child / "source.py"
        file.write_bytes(b"x=5")
        self.accept(row)
        file.write_bytes(b"x=6")
        self.assertRaisesRegex(ValueError, "验收", self.call, "deliver", row["id"])
        file.write_bytes(b"x=5")
        self.git("add", "source.py", cwd=child)
        self.assertRaisesRegex(ValueError, "暂存", self.call, "deliver", row["id"])
        self.git("restore", "--staged", "source.py", cwd=child)
        self.call("deliver", row["id"])
        (self.root / "other.py").write_bytes(b"local")
        self.assertRaisesRegex(ValueError, "未提交", self.call, "merge", row["id"])
        self.assertEqual((self.root / "other.py").read_bytes(), b"local")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)
        (self.root / "other.py").write_bytes(b"y = 2\n")
        (child / "extra.py").write_bytes(b"unreviewed")
        self.assertRaises(ValueError, self.call, "merge", row["id"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)

    def test_accepted_changes_outside_scope_and_overlapping_refresh_are_blocked(self):
        row = self.launch("source.py")
        child = Path(row["workspace"])
        (child / "other.py").write_bytes(b"outside")
        self.accept(row)
        self.assertRaisesRegex(ValueError, "范围", self.call, "deliver", row["id"])
        self.call("cancel", row["id"])
        item = self.launch("source.py")
        (Path(item["workspace"]) / "source.py").write_bytes(b"agent")
        self.accept(item)
        self.call("deliver", item["id"])
        (self.root / "source.py").write_bytes(b"human")
        self.git("commit", "-qam", "other edit")
        self.assertRaisesRegex(ValueError, "冲突", self.call, "refresh", item["id"])
        self.assertEqual((self.root / "source.py").read_bytes(), b"human")

    def test_new_literal_route_and_deletion_deliver_only_assigned_files(self):
        route = "app/[tenant]/page.tsx"
        item = self.launch("other.py", route)
        child = Path(item["workspace"])
        (child / "other.py").unlink()
        (child / route).parent.mkdir(parents=True)
        (child / route).write_text("export default Page;")
        self.accept(item)
        self.call("deliver", item["id"])
        self.call("merge", item["id"])
        self.assertFalse((self.root / "other.py").exists())
        self.assertTrue((self.root / route).is_file())

    def test_failed_creation_keeps_reservation_and_never_discards_local_files(self):
        key = self.queue("source.py")
        with patch.object(it, "start", side_effect=ValueError("interrupted")):
            self.assertRaisesRegex(ValueError, "interrupted", self.call, "start", key)
        row = backlog.model(self.root)["items"][0]
        self.assertEqual(row["phase"], "blocked")
        self.assertTrue((Path(row["workspace"]) / "source.py").is_file())
        self.call("cancel", key)
        self.assertTrue(Path(row["workspace"]).exists())

    def test_unknown_managed_path_ignored_target_and_symlinks_are_blocked(self):
        key = self.queue("build.log")
        self.assertRaisesRegex(ValueError, "忽略", self.call, "start", key)
        self.assertFalse((self.root / backlog_git.DIRECTORY).exists())
        key = self.queue("source.py")
        if os.name == "posix":
            folder = self.root / backlog_git.DIRECTORY
            folder.symlink_to(self.root.parent, target_is_directory=True)
            self.assertRaises(ValueError, self.call, "start", key)
            folder.unlink()
        manifest = project.read(self.root, project.MANIFEST)
        manifest["managed"][".agency/local/other.json"] = "spoof"
        project.write(self.root, project.MANIFEST, project.encode(manifest))
        self.assertRaisesRegex(ValueError, "安装", self.call, "start", key)
        self.assertFalse((self.root / backlog_git.DIRECTORY).exists())

    def test_lost_file_and_tampered_review_evidence_invalidate_delivery(self):
        item = self.launch("new.txt")
        child = Path(item["workspace"])
        added = child / "new.txt"
        added.write_bytes(b"approved")
        self.accept(item)
        added.unlink()
        self.assertRaisesRegex(ValueError, "验收", self.call, "deliver", item["id"])
        added.write_bytes(b"approved")
        evidence = child / ".agency/local/history" / (item["iteration"] + ".json")
        original = evidence.read_bytes()
        evidence.write_bytes(b"{}")
        self.assertRaisesRegex(ValueError, "证据", self.call, "deliver", item["id"])
        evidence.write_bytes(original)
        self.call("deliver", item["id"])
        (child / ".agency/context.md").write_bytes(b"changed")
        self.assertRaisesRegex(ValueError, "配置", self.call, "merge", item["id"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)

    def test_merge_rejects_hidden_edits_foreign_branch_and_moved_delivery(self):
        item = self.launch("source.py")
        child = Path(item["workspace"])
        (child / "source.py").write_bytes(b"updated")
        self.accept(item)
        self.call("deliver", item["id"])
        self.git("update-index", "--assume-unchanged", "source.py")
        (self.root / "source.py").write_bytes(b"private")
        self.assertRaises(ValueError, self.call, "merge", item["id"])
        self.assertEqual((self.root / "source.py").read_bytes(), b"private")
        self.git("update-index", "--no-assume-unchanged", "source.py")
        (self.root / "source.py").write_bytes(b"x = 1\n")
        original = self.git("branch", "--show-current")
        self.git("switch", "-qc", "different")
        self.assertRaisesRegex(ValueError, "分支", self.call, "merge", item["id"])
        self.git("switch", "-q", original)
        self.git("commit", "--allow-empty", "-qm", "moved", cwd=child)
        self.assertRaisesRegex(ValueError, "交付", self.call, "merge", item["id"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)

    def test_untracked_destination_even_if_ignored_is_never_clobbered(self):
        item = self.launch("new.txt")
        child = Path(item["workspace"])
        (child / "new.txt").write_bytes(b"approved")
        self.accept(item)
        self.call("deliver", item["id"])
        (self.root / "new.txt").write_bytes(b"local")
        self.assertRaises(ValueError, self.call, "merge", item["id"])
        (self.root / ".git/info/exclude").write_text("new.txt\n")
        self.assertRaisesRegex(ValueError, "覆盖", self.call, "merge", item["id"])
        self.assertEqual((self.root / "new.txt").read_bytes(), b"local")
        self.assertEqual(self.git("rev-parse", "HEAD"), self.initial)

    def test_git_conversion_cannot_publish_different_bytes(self):
        (self.root / ".gitattributes").write_bytes(b"*.py text eol=lf\n")
        self.git("add", ".gitattributes")
        self.git("commit", "-qm", "normalize")
        item = self.launch("source.py")
        child = Path(item["workspace"])
        (child / "source.py").write_bytes(b"x = 9\r\n")
        self.accept(item)
        self.assertRaisesRegex(ValueError, "字节", self.call, "deliver", item["id"])
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=child), item["base"])
        self.assertEqual(self.git("diff", "--cached", "--name-only", cwd=child), "")

    def test_private_tracked_files_and_metadata_links_block_creation(self):
        key = self.queue("source.py")
        if os.name == "posix":
            folder = self.root / ".agency/knowledge"
            folder.mkdir(exist_ok=True)
            (folder / "guidance.md").symlink_to(self.root / "source.py")
            self.assertRaises(ValueError, self.call, "start", key)
            (folder / "guidance.md").unlink()
        (self.root / "credentials.json").write_bytes(b"{}")
        self.git("add", "credentials.json")
        self.git("commit", "-qm", "possible credentials")
        self.assertRaisesRegex(ValueError, "敏感", self.call, "start", key)
        self.assertFalse((self.root / backlog_git.DIRECTORY).exists())
