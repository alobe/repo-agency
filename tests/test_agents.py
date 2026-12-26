"""Project roles, team packs, policy signatures and all three writing paths."""

from copy import deepcopy
import json
from unittest.mock import patch

from repo_agency import agents, iteration, planner, project, roles, scheduling
from tests.test_workflow import ProjectCase

AUDITOR = {
    "id": "ledger-auditor",
    "name": "台账审计员",
    "description": "检查凭证",
    "body": "复核余额与明细，逐项给出证据。",
    "keywords": ["冲销"],
    "paths": ["**/ledger/*"],
    "acceptance": "重复冲销只执行一次。",
}


class Agents(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.store = self.root / agents.STORE

    def manage(self, action, **data):
        with project.lock(self.root):
            return agents.manage(self.root, action, data)

    def test_save_search_route_and_revision(self):
        before = agents.model(self.root)
        self.assertFalse(self.store.exists())
        result = agents.manage(self.root, "save", {**AUDITOR, "revision": before["revision"]}, web=True)
        self.assertEqual(result["version"], 1)
        self.assertNotEqual(before["revision"], agents.signature(self.root))
        for revision in (None, before["revision"]):
            with self.assertRaises(ValueError):
                agents.manage(self.root, "disable", {"id": AUDITOR["id"], "revision": revision}, web=True)
        self.assertEqual(self.call("roles", "冲销")[0]["id"], AUDITOR["id"])
        self.assertIn(AUDITOR["body"], self.call("role", AUDITOR["id"], raw=True))
        original = project.read(self.root, project.CONFIG)
        cfg = agents.routes(self.root, original)
        self.assertEqual(project.read(self.root, project.CONFIG), original)
        self.assertTrue(cfg["rules"][-1]["review_only"])
        self.assertEqual(self.call("doctor")["roles"], 285)
        summary = self.call("start", "修复冲销", "--path", "ledger/fix.py")
        self.assertIn(AUDITOR["id"], summary["reviews"])
        self.assertEqual(summary["risks"][-1]["acceptance"], AUDITOR["acceptance"])
        self.assertEqual(self.call("plan")["tasks"][0]["role"], "engineering-backend-architect")

    def test_history_rolls_forward_and_enabled_catalog_is_fresh(self):
        rid = AUDITOR["id"]
        self.manage("save", **AUDITOR)
        self.manage("save", id=rid, name="新名称")
        self.manage("team", roles=[rid])
        self.manage("disable", id=rid)
        self.assertEqual(agents.team(self.root), [])
        self.assertNotIn(rid, roles.load_catalog(self.root))
        self.call("role", rid, code=2)
        self.assertEqual(agents.profile(self.root, rid)["enabled"], False)
        self.manage("enable", id=rid)
        self.assertEqual(roles.load_catalog(self.root)[rid]["name"], "新名称")
        self.assertEqual(self.manage("rollback", id=rid, version=1)["version"], 5)
        self.assertEqual(roles.load_catalog(self.root)[rid]["name"], AUDITOR["name"])
        history = self.manage("history", id=rid)["versions"]
        self.assertEqual([v["version"] for v in history], [5, 4, 3, 2, 1])
        self.assertFalse(history[2]["enabled"])
        with self.assertRaises(ValueError):
            self.manage("rollback", id=rid, version=True)
        with self.assertRaises(ValueError):
            self.manage("rollback", id=rid, version=999)

    def test_builtin_bindings_and_legacy_markdown(self):
        text = "# 旧角色\n旧版原文"
        project.write(self.root, ".agency/roles/legacy.md", text.encode())
        for rid in ("legacy", "engineering-code-reviewer", "engineering-backend-architect"):
            default = "both" if rid == "engineering-backend-architect" else "review"
            self.assertEqual(agents.profile(self.root, rid)["mode"], default)
            before = roles.role_body(self.root, rid)
            self.manage("save", id=rid, mode="review", tools=["read_files"])
            self.assertEqual(roles.role_body(self.root, rid), before)
            with self.assertRaises(ValueError):
                self.manage("save", id=rid, body="override")
            self.manage("rollback", id=rid, version=0)
            self.assertEqual(agents.profile(self.root, rid)["mode"], default)
        self.assertEqual(roles.role_body(self.root, "legacy"), text)
        self.manage("save", **AUDITOR)
        project.write(self.root, ".agency/roles/ledger-auditor.md", text.encode())
        with self.assertRaises(ValueError):
            roles.load_catalog(self.root)

    def test_resource_binding_and_policy(self):
        self.call("start", "simple change")
        first = self.call("record", "build", "--by", "writer", "--note", "ok")
        with self.assertRaises(ValueError):
            self.manage("save", **AUDITOR, skills=["check"])
        self.assertFalse(self.store.exists())
        project.write(self.root, ".agency/skills/check.md", b"check applied")
        project.write(self.root, ".agency/knowledge/ledger.md", b"ledger facts")
        self.manage(
            "save",
            **AUDITOR,
            skills=["check"],
            knowledge=["ledger"],
            tools=["read_files"],
            model="sample-1",
            runtime="adapter",
        )
        summary = self.call("status")
        self.assertNotEqual(first["candidate"], summary["candidate"])
        self.assertEqual(summary["build"], "stale")
        self.call("invite", AUDITOR["id"])
        brief = self.call("brief", AUDITOR["id"], raw=True)
        for token in ("ledger facts", "check applied", "read_files"):
            self.assertIn(token, brief)

    def test_invalid_fields_and_team_rejection_are_atomic(self):
        for fields in (
            {"id": "build"},
            {"id": "../../role"},
            {"mode": "admin"},
            {"enabled": 1},
            {"runtime": "shell"},
            {"runtime": "native", "model": "fake-model"},
            {"runtime": "dsh", "model": "fake-model"},
            {"model": "--config"},
            {"skills": ["../../x"]},
            {"tools": ["bash -c test"]},
            {"command": "run"},
            {"paths": "foo"},
            {"acceptance": ""},
            {"body": " "},
            {"name": "a\nb"},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.manage("save", **{**AUDITOR, **fields})
            self.assertFalse(self.store.exists())
        for rid in ("engineering-code-reviewer", "engineering-minimal-change-engineer"):
            with self.assertRaises(ValueError):
                self.manage("disable", id=rid)
        self.assertFalse(self.store.exists())
        self.manage("save", **AUDITOR, mode="build")
        with self.assertRaises(ValueError):
            self.manage("team", roles=[AUDITOR["id"]])
        self.assertEqual(agents.team(self.root), [])

    def test_graph_and_model_respect_build_and_review_permissions(self):
        rid = AUDITOR["id"]
        self.manage("save", **AUDITOR)
        self.manage("save", **{**AUDITOR, "id": "ledger-dev", "mode": "build"})
        self.manage("save", **{**AUDITOR, "id": "ledger-old", "enabled": False})
        state = self.call("start", "冲销", "--path", "ledger/fix.py")
        self.assertIn(rid, state["reviews"])
        self.assertNotIn("ledger-dev", state["reviews"])
        self.assertNotIn("ledger-old", state["reviews"])
        self.call("invite", "ledger-dev", code=2)
        task = self.call("plan", "--preview")["tasks"][0]
        self.assertEqual(task["role"], "ledger-dev")
        spec = {k: task[k] for k in ("id", "title", "role", "paths", "depends")}
        for banned in (rid, "ledger-old"):
            with self.assertRaises(ValueError):
                planner.validate(self.root, [{**spec, "role": banned}])
            with patch.object(
                scheduling, "plan", return_value=json.dumps([{**spec, "role": banned}])
            ) as model:
                self.call("plan", "--runtime", "codex", code=2)
                payload = json.loads(model.call_args.args[3].split("\n", 1)[1])
                self.assertNotIn(banned, payload["roles"])
                self.assertNotIn(banned, payload["role_descriptions"])
                self.assertEqual(payload["role_descriptions"]["ledger-dev"]["name"], AUDITOR["name"])
                self.assertEqual(model.call_args.kwargs["roles"], payload["roles"])

    def test_explicit_review_only_also_applies_to_legacy_and_model_paths(self):
        project.write(self.root, ".agency/roles/legacy.md", b"# Legacy\nAudit")
        rule = {
            "id": "legacy",
            "role": "legacy",
            "paths": ["ledger/*"],
            "acceptance": "Audit",
            "review_only": True,
        }
        self.config(rules=[rule])
        summary = self.call("start", "edit", "--path", "ledger/tester.py")
        self.assertIn("legacy", summary["reviews"])
        task = self.call("plan", "--preview")["tasks"][0]
        self.assertNotEqual(task["role"], "legacy")
        with self.assertRaises(ValueError):
            agents.guard(self.root, "legacy", True)
        with patch.object(scheduling, "plan", return_value="[]") as model:
            self.call("plan", "--runtime", "codex", code=2)
            self.assertNotIn("legacy", model.call_args.kwargs["roles"])
        with self.assertRaises(ValueError):
            roles.validate_rules([{**rule, "review_only": "yes"}], None)

    def test_running_iteration_protects_all_assignments(self):
        self.manage("save", **AUDITOR)
        self.manage("save", **{**AUDITOR, "id": "ledger-dev", "mode": "build"})
        self.call(
            "start",
            "冲销",
            "--path",
            "ledger/fix.py",
            "--role",
            "testing-api-tester",
            "--workflow",
            "saas",
        )
        self.call("plan")
        active = iteration.load(self.root)
        active["adaptive"] = ["engineering-privacy-engineer"]
        active["workflow"]["after"][0]["role"] = "testing-evidence-collector"
        iteration.save(self.root, active)
        before = self.store.read_bytes()
        for rid in (
            "ledger-auditor",
            "ledger-dev",
            "testing-api-tester",
            "engineering-privacy-engineer",
            "product-manager",
            "testing-reality-checker",
            "testing-evidence-collector",
        ):
            with self.subTest(role=rid), self.assertRaises(ValueError):
                self.manage("disable", id=rid)
        with self.assertRaises(ValueError):
            self.manage("save", id="ledger-dev", mode="review")
        self.assertEqual(before, self.store.read_bytes())
        self.call("abandon", "done")
        self.manage("disable", id="ledger-dev")

    def test_real_templates_and_portable_team_reject_partial_or_privileged_imports(self):
        for template in agents.model(self.root)["templates"]:
            self.manage("template", id=template["id"])
            self.assertEqual(agents.team(self.root), template["roles"])
        self.manage("save", **AUDITOR, runtime="codex", model="example", tools=["reader"])
        members = ["engineering-code-reviewer", AUDITOR["id"]]
        pack = self.manage("export", roles=members)
        self.assertNotIn("runtime", str(pack))
        self.assertNotIn("tools", str(pack))
        self.assertNotIn("history", str(pack))
        other = self.root / "other"
        other.mkdir()
        project.install(other, [])
        sample = agents.manage(other, "import", pack)
        self.assertFalse(sample["applied"])
        self.assertFalse((other / agents.STORE).exists())
        for bad in ({"runtime": "codex"}, {"mode": "build"}, {"skills": ["x"]}, {"commands": []}):
            changed = deepcopy(pack)
            changed["roles"].append({**AUDITOR, **bad, "id": "another"})
            with self.assertRaises(ValueError):
                agents.manage(other, "import", {"pack": changed, "apply": True})
            self.assertFalse((other / agents.STORE).exists())
        agents.manage(other, "import", {"pack": pack, "apply": True})
        self.assertEqual(agents.team(other), members)
        self.assertEqual(agents.profile(other, AUDITOR["id"])["mode"], "review")
        with self.assertRaises(ValueError):
            agents.manage(other, "import", {"pack": pack, "apply": True})
