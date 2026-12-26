"""Local requirements, consent, snapshots, real loopback and isolated worktrees."""

import base64
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from repo_agency import dashboard, iteration, materials, scheduling, studio, team
from tests import test_workbench as http, test_backlog_git as git_tests
from tests.test_workflow import ProjectCase


def upload(name, raw=b"note"):
    return {"name": name, "data": base64.b64encode(raw).decode()}


SECRET = "内测数字 203.45"
PRD = f"# 改进结算\n\n{SECRET} 退款\n\n## 验收条件\n- 负数不入账\n- 空值不保存\n"


class Intake(ProjectCase):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve() / "产品 需求"
        self.folder.mkdir()
        self.doc = self.folder / "方案.md"
        self.doc.write_text(PRD, encoding="utf-8")

    def test_preview_before_install_and_snapshot_after_edit(self):
        preview = self.call("materials", "preview", str(self.folder))
        self.assertEqual(preview["title"], "改进结算")
        self.assertIn("负数不入账", preview["criteria"])
        self.assertNotIn(SECRET, str(preview))
        self.assertFalse((self.root / ".agency").exists())
        self.call("init", "--host", "none")
        overview = self.call("start", "--source", str(self.folder))
        self.assertEqual(overview["request"], preview["title"])
        self.assertEqual(overview["criteria"], [])
        self.assertFalse(overview["share_materials"])
        self.assertNotIn("engineering-payments-billing-engineer", overview["reviews"])
        self.doc.unlink()
        row = self.call("materials", "list")["materials"][0]
        self.assertNotIn(str(self.folder), str(row))
        saved = self.call("materials", "show", row["id"])
        self.assertIn(SECRET, saved["text"])
        self.assertEqual(Path(saved["file"]).read_bytes(), PRD.encode())
        for raw in [
            self.call("brief", "build", raw=True),
            self.call("handoff", raw=True),
            (self.root / iteration.ACTIVE).read_text(),
        ]:
            self.assertNotIn(SECRET, raw)
        self.call("abandon", "检查完成")
        self.assertNotIn(SECRET, next((self.root / ".agency/local/history").glob("*.json")).read_text())
        Path(saved["file"]).write_bytes(b"other")
        self.assertIn("校验失败", self.call("materials", "show", row["id"], code=2))

    def test_shared_excerpts_reach_planning_build_review_and_gate(self):
        self.call("init", "--host", "none")
        data = self.call("start", "--source", str(self.doc), "--share-materials")
        reviewer = "engineering-payments-billing-engineer"
        self.assertIn(reviewer, data["reviews"])
        self.assertIn("负数不入账", data["criteria"])
        for task in ["build", reviewer]:
            brief = self.call("brief", task, raw=True)
            self.assertIn(SECRET, brief)
            self.assertIn("reference_policy", brief)
            self.assertNotIn(str(self.folder), brief)
        self.call("abandon", "next")
        self.call("start", "goal", "--workflow", "saas", "--source", str(self.doc), "--share-materials")
        self.assertIn(SECRET, self.call("workflow", "brief", raw=True))

    def test_safety_limits_and_non_executable_previews(self):
        for name in ("~$book.xlsx", "secret.json", ".env.md", "empty.txt", "bad.py", "credentials.json"):
            (self.folder / name).write_bytes(b"abc" if name != "empty.txt" else b"")
        (self.folder / "node_modules").mkdir()
        with (self.folder / "large.txt").open("wb") as fp:
            fp.truncate(materials.FILE + 1)
        files = [
            upload(n) for n in ("../out.md", "/root/a.md", "C:/a.md", "..\\outside.md", "x/.ssh/id.md")
        ]
        files += [
            {"name": "bad.txt", "data": "%%%"},
            upload("hello.svg", b"<svg onload='alert(1)'/>"),
            upload("image.png", b"<html>"),
            upload("demo.png", b"\x89PNG\r\n\x1a\nbytes"),
        ]
        rows = materials.Batch().collect(self.root, [str(self.folder)], files).preview()
        self.assertEqual(len(rows["files"]), 4)
        self.assertEqual(len(rows["skipped"]), 14)
        self.assertFalse(rows["files"][-3]["image"])
        self.assertFalse(rows["files"][-2]["image"])
        self.assertTrue(rows["files"][-1]["image"].startswith("data:image/png;"))
        self.assertFalse((self.root / "out.md").exists())

    @unittest.skipIf(os.name == "nt", "symlinks may require developer mode")
    def test_no_links_or_pipes(self):
        (self.root / "link").symlink_to(self.folder)
        (self.folder / "link.md").symlink_to(self.doc)
        os.mkfifo(self.folder / "pipe.md")
        rows = materials.Batch().collect(self.root, ["link/方案.md", str(self.folder)], [])
        self.assertEqual(len(rows.files), 1)
        self.assertEqual(len(rows.skipped), 3)

    def test_many_files_and_bounded_text(self):
        rows = materials.Batch().collect(
            self.root, [], [upload(f"{i}.md", b"x" * 18000) for i in range(36)]
        )
        self.assertEqual(len(rows.files), 32)
        self.assertEqual(len(rows.skipped), 4)
        state = {}
        rows.attach(state, True)
        self.assertEqual(sum(len(f["text"]) for f in state["material_context"]), 16000)
        self.assertTrue(all(f["truncated"] for f in state["material_context"]))
        self.assertEqual(sum(f["share_chars"] for f in rows.preview()["files"]), 16000)

    def test_sources_never_become_writable_files(self):
        self.call("init", "--host", "none")
        (self.root / "docs").mkdir()
        name = "docs/billing.html"
        (self.root / name).write_text("<h1>billing</h1>")
        self.call("start", "billing", "--source", name, "--path", name, code=2)
        s = self.call("start", "billing", "--source", name)
        self.assertNotIn(name, s["project"]["impact"])
        self.assertIn("只读需求资料", self.call("plan", "--paths", name, code=2))
        self.assertIn("只读需求资料", self.call("plan", "--file", self._plan(name), code=2))

    def _plan(self, name):
        manual = self.root / "plan.json"
        manual.write_text(
            json.dumps(
                [
                    {
                        "id": "test",
                        "title": "test",
                        "role": "engineering-backend-architect",
                        "paths": [name],
                        "depends": [],
                    }
                ]
            )
        )
        return str(manual)

    def test_sensitive_source_stays_local(self):
        self.call("init", "--host", "none")
        (self.root / "private").mkdir()
        (self.root / "private" / "details.md").write_text(PRD)
        self.call("start", "goal", "--source", "private/details.md")
        s = iteration.load(self.root)
        cfg = {**scheduling.policy(self.root), "sensitive_paths": ["private/"]}
        self.assertTrue(scheduling._sensitive(cfg, s, iteration.plan(self.root, s)))


class Loopback(ProjectCase):
    session = http.Workbench.session
    request = http.Workbench.request
    post = http.Workbench.post

    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.address, self.headers = self.session()

    def test_authenticated_previews_stale_file_and_consent(self):
        (self.root / "source-notes.md").write_text(PRD)
        body = {"action": "add", "paths": ["source-notes.md"]}
        self.request("/intake", body, headers={}, status=403)
        self.request("/intake", body, headers={**self.headers, "Origin": "https://example.org"}, status=403)
        got = self.request("/intake", body)
        draft = got["draft"]
        download = {"action": "download", "id": got["files"][0]["id"]}
        copy = self.request("/intake", {**download, "draft": draft})
        self.assertEqual(base64.b64decode(copy["data"]), PRD.encode())
        self.assertEqual(copy["name"], "source-notes.md")
        self.assertIn(SECRET, got["files"][0]["text"])
        plan = {"request": "goal", "paths": ["source.py"], "materials": draft}
        key = self.post("preview", **plan)["preview"]
        self.assertFalse((self.root / materials.DIRECTORY).exists())
        plan["share_materials"] = True
        self.post("create", **plan, preview=key, status=409)
        key2 = self.post("preview", **plan)["preview"]
        self.assertNotEqual(key, key2)
        (self.root / "source-notes.md").write_text("changed")
        self.assertIn("重新添加", self.post("create", **plan, preview=key2, status=409)["error"])
        self.assertFalse((self.root / iteration.ACTIVE).exists())
        (self.root / "source-notes.md").write_text(PRD)
        result = self.post("create", **plan, preview=key2)
        self.request("/intake", {"action": "resume", "draft": draft}, status=409)
        self.assertEqual(copy, self.request("/intake", {**download, "iteration": result["iteration"]}))
        state = self.request("/state")
        self.assertTrue(state["current"]["summary"]["share_materials"])
        self.assertNotIn(SECRET, str(state))
        self.assertNotIn(
            "source-notes.md", str(dashboard.model(self.root)["current"]["summary"].get("materials"))
        )
        self.assertNotIn(json.dumps(SECRET)[1:-1].encode(), dashboard.render(self.root))
        got = self.request("/intake", {"action": "read", "iteration": result["iteration"]})
        self.assertIn(SECRET, got["files"][0]["text"])
        s = iteration.load(self.root)
        self.assertIn(SECRET, team.brief(self.root, s, iteration.plan(self.root, s), s["tasks"][0]["id"]))

    def test_editing_backlog_and_discard(self):
        payload = {"action": "add", "files": [upload("外部文档.md", PRD.encode())]}
        got = self.request("/intake", payload)

        def save(action, **data):
            revision = self.request("/studio/backlog")["revision"]
            return self.request("/studio/backlog", {"action": action, "data": data, "revision": revision})[
                "items"
            ][0]

        row = save("add", request="goal", materials=got["draft"], share_materials=True)
        self.assertNotIn(SECRET, str(row))
        self.assertEqual(row["materials"], save("edit", id=row["id"], priority=5)["materials"])
        read = self.request("/intake", {"action": "read", "item": row["id"]})
        self.assertTrue(read["share_materials"])
        update = self.request(
            "/intake", {"action": "remove", "draft": read["draft"], "id": read["files"][0]["id"]}
        )
        self.assertEqual(save("edit", id=row["id"], materials=update["draft"])["materials"], [])
        for _ in range(2):
            self.request("/intake", {"action": "discard", "draft": read["draft"]})

    def test_chat_prefill_one_time_no_data_in_url(self):
        self.addCleanup(self.call, "workbench", "stop")
        name = "private-source.md"
        (self.root / name).write_text(PRD)
        response = self.call("workbench", "--no-open", "--source", name)
        self.assertNotIn(name, str(response))
        self.assertNotIn(SECRET, str(response))
        url, key = response["url"].split("/#draft=")
        self.address = url.removeprefix("http://")
        token = re.search(r'\btoken\s*=\s*"([0-9a-f]{64})"', self.request("/"))[1]
        self.headers.update({"X-Agency-Token": token, "Origin": url})
        act = {"action": "resume", "draft": key}
        filled = self.request("/intake", act)
        self.assertNotEqual(key, filled["draft"])
        self.assertEqual(filled["title"], "改进结算")
        self.assertFalse(filled["share_materials"])
        self.request("/intake", act, status=409)
        self.assertFalse((self.root / iteration.ACTIVE).exists())


@unittest.skipUnless(shutil.which("git"), "requires Git")
class Worktree(unittest.TestCase):
    setUp = git_tests.GitPoolTests.setUp
    git = git_tests.GitPoolTests.git
    call = git_tests.GitPoolTests.call
    accept = git_tests.GitPoolTests.accept

    def test_lost_material_keeps_backlog_queued(self):
        drafts = materials.Drafts()
        added = drafts.handle(self.root, {"action": "add", "files": [upload("spec.md")]})
        message = {
            "action": "add",
            "data": {"request": "edit", "paths": ["source.py"], "materials": added["draft"]},
            "revision": studio.envelope(self.root, "backlog")["revision"],
        }
        key = studio.web(self.root, "backlog", message, drafts=drafts)["id"]
        next((self.root / materials.DIRECTORY).glob("*/original.md")).unlink()
        with self.assertRaisesRegex(ValueError, "副本"):
            self.call("start", key)
        self.assertEqual(studio.envelope(self.root, "backlog")["data"]["items"][0]["status"], "queued")

    def test_requirement_follows_child_but_does_not_ship(self):
        drafts = materials.Drafts()
        added = drafts.handle(self.root, {"action": "add", "files": [upload("spec.md", PRD.encode())]})
        message = {
            "action": "add",
            "data": {
                "request": "edit",
                "paths": ["source.py"],
                "materials": added["draft"],
                "share_materials": True,
            },
            "revision": studio.envelope(self.root, "backlog")["revision"],
        }
        key = studio.web(self.root, "backlog", message, drafts=drafts)["id"]
        row = self.call("start", key)
        child = Path(row["workspace"])
        state = iteration.load(child)
        self.assertIn(SECRET, materials.restore(child, state).files[0]["text"])
        self.assertNotIn(SECRET, str(row))
        (child / "source.py").write_text("x = 4\n")
        self.accept(row)
        self.call("deliver", key)
        self.call("merge", key)
        self.assertEqual(self.git("diff", "--name-only", self.initial, "HEAD"), "source.py")
