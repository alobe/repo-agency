"""Cross-domain behavior through real CLI and loopback entry points."""

import json
import sys
from unittest import mock

from repo_agency import dashboard, project, studio, workflow
from tests.test_workflow import ProjectCase
from tests import test_workbench


class Studio(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")

    def request(self, group, action, code=0, **params):
        return self.call(group, action, "--data", json.dumps(params), code=code)

    def approve(self, at=None, by="operator", code=0):
        token = at or self.call("workflow", "brief")["at"]
        return self.call(
            "workflow", "approve", "--at", token, "--by", by, "--note", "verified evidence", code=code
        )

    def build(self):
        return self.call("record", "build", "--by", "dev", "--note", "implemented")

    def review(self, res, changes=False):
        for rid in res["reviews"]:
            out = self.call(
                "record",
                rid,
                "--by",
                "independent",
                "--note",
                "checked",
                "--at",
                res["candidate"],
                *(["--changes"] if changes else []),
            )
            if changes:
                return out
        return out

    def verify(self):
        self.call("verify", "--", sys.executable, "-c", "assert 1")
        return self.call("status")

    def test_readonly_by_default_and_scoped_knowledge(self):
        source = "计费检查，检查「席位折扣」与 billing/*.py 的实现"
        role = self.request("agent", "suggest", text=source)["role"]
        self.assertIn("席位折扣", role["keywords"])
        self.assertIn("billing/*.py", role["paths"])
        self.assertEqual(role["mode"], "review")
        self.request("library", "save", kind="skills", id="fee", text="unique skill")
        self.request("library", "save", kind="knowledge", id="tenant", text="unique knowledge")
        self.request("agent", "save", **role, knowledge=["tenant"], skills=["fee"])
        s = self.call("start", "核对席位折扣")
        self.assertIn(role["id"], s["reviews"])
        self.assertNotIn("unique skill", self.call("brief", "build", raw=True))
        self.assertNotIn("unique knowledge", self.call("brief", "engineering-code-reviewer", raw=True))
        brief = self.call("brief", role["id"], raw=True)
        self.assertIn("unique knowledge", brief)
        self.assertIn("unique skill", brief)
        self.assertNotIn(b"unique knowledge", dashboard.render(self.root))
        self.request("library", "delete", kind="skills", id="fee", code=2)
        self.build()
        self.request("library", "save", kind="skills", id="fee", text="updated")
        self.assertEqual(self.call("status")["build"], "stale")

    def test_missing_binding_fails_closed_and_can_be_restored(self):
        self.request("library", "save", kind="knowledge", id="fee", text="first")
        self.request("agent", "save", id="engineering-code-reviewer", knowledge=["fee"])
        self.call("start", "small change")
        self.review(self.build())
        self.verify()
        (self.root / ".agency/knowledge/fee.md").unlink()
        self.call("finish", code=2)
        self.request("library", "save", kind="knowledge", id="fee", text="second")
        self.assertEqual(self.call("status")["build"], "stale")

    def test_library_constraints_and_project_skill_discovery(self):
        path = ".agents/skills/ledger/SKILL.md"
        project.write(self.root, path, b"# Ledger\nRules")
        self.assertIn(path, self.call("library")["discovered"])
        self.assertEqual(self.request("library", "preview", path=path)["text"], "# Ledger\nRules")
        self.request("library", "preview", path="source.py", code=2)
        self.request("library", "save", kind="skills", id="../abc", text="x", code=2)
        self.request("library", "save", kind="skills", id="huge", text="x" * 32769, code=2)
        for key in ["a", "b", "c", "d"]:
            self.request("library", "save", kind="knowledge", id=key, text="x" * 32768)
        self.request("agent", "save", id="engineering-code-reviewer", knowledge=list("abcd"), code=2)

    def test_workflow_closure_and_stale_signoff(self):
        phase = self.call("start", "small change", "--workflow", "saas")
        self.assertEqual(phase["phase"], "preflight")
        self.assertIn("testing-reality-checker", phase["reviews"])
        self.call("brief", "build", code=2)
        self.call("record", "build", "--by", "dev", "--note", "bypass", code=2)
        first = self.call("workflow", "brief")
        self.path.write_text("x=2")
        self.approve(first["at"], code=2)
        second = self.approve()
        self.assertEqual(second["workflow"]["gate"]["step"], "before-1")
        self.assertIn("verified evidence", self.call("workflow", "brief")["brief"])
        self.assertEqual(self.approve()["phase"], "build")
        self.path.write_text("x=3")
        self.review(self.build())
        done = self.verify()
        self.assertEqual(done["phase"], "approval")
        self.assertIn("workflow", self.call("progress", raw=True))
        self.call("finish", code=2)
        self.approve(by="DEV", code=2)
        self.assertEqual(self.approve()["phase"], "ready")
        # Even a second successful check requires a new final signoff.
        self.assertEqual(self.verify()["phase"], "approval")
        self.approve(done["workflow"]["gate"]["at"], code=2)
        self.approve()
        self.call("finish")
        self.assertIn("上线前签核", self.call("handoff", raw=True))

    def test_workflow_templates_freeze_and_plan_replacement(self):
        cfg = dict(id="team", name="Team review", before=[dict(name="Plan", goal="Explain")])
        self.request("workflow", "save", **cfg)
        self.call("start", "small change", "--workflow", "team", "--path", "source.py")
        self.call("workflow", "delete", "--id", "team")
        self.assertEqual(self.call("workflow")["active"]["gate"]["name"], "Plan")
        self.call("plan")
        self.call("task-brief", "t1", code=2)
        self.approve()
        self.assertIn("verified evidence", self.call("task-brief", "t1", raw=True))
        self.call("plan", "--replace")
        self.assertEqual(self.call("status")["phase"], "preflight")
        self.call("abandon", "reset")
        self.call("start", "change", "--workflow", "team", code=2)

    def test_escalation_bound_to_scope(self):
        self.request("workflow", "save", id="team", name="Team review", max_reworks=1)
        self.call("start", "small change", "--workflow", "team")
        for _ in range(2):
            self.review(self.build(), changes=True)
        self.assertTrue(self.call("status")["workflow"]["gate"]["step"].startswith("escalation-"))
        self.call("brief", "build", code=2)
        self.approve()
        self.call("plan", "--paths", "other.py")
        self.call("task-brief", "t1", code=2)
        self.approve()
        self.call("task-brief", "t1", raw=True)

    def test_reserved_template_and_invalid_workflows(self):
        for cfg in [
            dict(id="saas"),
            dict(id="bad", max_reworks=True),
            dict(id="bad", before=[{"goal": "Goal"}]),
            dict(id="bad", reviewers=["absent"]),
            dict(id="bad", after=[{"goal": "x", "name": "x", "command": "x"}]),
        ]:
            self.request("workflow", "save", name="x", code=2, **cfg)
        self.assertFalse((self.root / workflow.FILE).exists())

    def test_site_role_file_and_explicit_team_install(self):
        role = {
            "id": "refund-auditor",
            "name": "退款审计员",
            "keywords": ["退款"],
            "body": "核对退款",
            "acceptance": "核对流水",
        }
        pack = {"schema": "repo-agency/team-v1", "roles": [role]}
        path = self.root / "role.json"
        path.write_text(json.dumps(pack))
        preview = self.call("agent", "preview", "--text-file", str(path))
        self.assertEqual(preview["role"]["mode"], "review")
        self.assertEqual(self.call("agent")["team"], [])
        self.assertFalse(self.call("agent", "import", "--file", str(path))["applied"])
        self.assertFalse(self.request("agent", "import", pack=pack, apply=True)["applied"])
        self.assertTrue(self.call("agent", "import", "--file", str(path), "--apply")["applied"])
        self.assertEqual(self.call("agent")["team"], ["refund-auditor"])
        pack["roles"][0]["runtime"] = "adapter"
        self.request("agent", "preview", text=json.dumps(pack), code=2)

    def test_template_change_invalidates_queue_confirmation(self):
        self.request(
            "workflow",
            "save",
            id="company",
            name="Team review",
            after=[dict(name="Review", goal="Explain")],
        )
        item = self.request("backlog", "add", request="Change", workflow="company", paths=["source.py"])
        revision = studio.envelope(self.root, "backlog")["revision"]
        self.request("workflow", "save", id="company", name="Team review")
        with self.assertRaisesRegex(ValueError, "刷新"):
            studio.web(
                self.root, "backlog", dict(action="start", revision=revision, data={"id": item["id"]})
            )

    def test_studio_wrong_revisions(self):
        for group in studio.DOMAINS:
            with self.assertRaisesRegex(ValueError, "刷新"):
                studio.web(self.root, group, dict(revision="bad", action="delete", data={}))

    session = test_workbench.Workbench.session
    http = test_workbench.Workbench.request

    def test_loopback_only_non_networked_and_session_bound(self):
        # Reuse the workbench fixture's HTTP session helper.
        self.request = self.http
        self.address, self.headers = self.session()
        for group in studio.DOMAINS:
            path = "/studio/" + group
            self.http(path, headers={}, status=403)
            rsp = self.http(path)
            self.assertIn("data", rsp)
            self.http(path, {}, headers={**self.headers, "Origin": "https://example.com"}, status=403)
            self.http(path, dict(action="save", data={}, revision="stale"), status=409)
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError):
            for group, action, payload in [
                ("backlog", "fetch", {"source": "github", "repository": "alobe/abc"}),
                ("agent", "preview", {"github": "https://example.com"}),
            ]:
                path = "/studio/" + group
                self.http(
                    path,
                    dict(action=action, data=payload, revision=self.http(path)["revision"]),
                    status=409,
                )
        path = "/studio/library"
        change = dict(
            action="save",
            data=dict(id="a", text="private-library", kind="skills"),
            revision=self.http(path)["revision"],
        )
        self.http(path, change)
        self.http(path, change, status=409)
        self.assertNotIn("private-library", self.http("/"))
        self.assertNotIn("private-library", json.dumps(self.http("/state")))
