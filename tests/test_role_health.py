"""Exercise the shipped roles, prompts, rule migration and routing in a disposable project."""

import json

from repo_agency import agents, expertise, iteration as it, materials, planner, project, roles, team
from tests.test_workflow import ProjectCase


CODE = "engineering-code-reviewer"
BILLING = "engineering-payments-billing-engineer"
IDENTITY = "engineering-identity-access-engineer"
FRONTEND = "engineering-frontend-developer"
NEW = {
    "accessibility": ("testing-accessibility-auditor", "键盘焦点按顺序移动"),
    "reliability": ("engineering-sre", "错误预算耗尽时发送告警"),
    "idempotency": ("engineering-backend-architect", "重复投递只写一次"),
    "model-quality": ("specialized-model-qa", "模型评测包含无答案样例"),
}


def payload(prompt):
    return json.JSONDecoder().raw_decode(prompt[prompt.index("\n{") + 1 :])[0]


class RoleHealth(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")

    def test_every_review_brief_and_every_writer_boundary(self):
        catalog = roles.load_catalog(self.root)
        self.assertEqual(len(catalog), 284)
        # Use the actual in-memory planning path without invoking any model.
        s = it.start(self.root, "核对字段", [], list(catalog), ["空值保留"], persist=False)
        plan = it.plan(self.root, s)
        self.assertEqual(set(plan["reviews"]), set(catalog))
        tasks = []
        for index, rid in enumerate(catalog):
            with self.subTest(role=rid):
                guide = expertise.guide(rid)
                agents.guard(self.root, rid, False)
                message = it.brief(self.root, s, plan, rid)
                self.assertIn(guide["evidence"], message)
                self.assertIn(guide["label"], message)
                self.assertIn("只读评审", message)
                self.assertNotIn(roles.role_body(self.root, rid), message)
                self.assertEqual(payload(message)["role"], rid)
                self.assertEqual(payload(message)["candidate"], plan["candidate"])
                task = {
                    "id": f"t{index}",
                    "role": rid,
                    "paths": [f"f{index}.py"],
                    "title": "核对字段",
                    "depends": [],
                }
                if rid in expertise.WRITERS:
                    agents.guard(self.root, rid, True)
                    tasks.append(task)
                else:
                    with self.assertRaisesRegex(ValueError, "只读"):
                        agents.guard(self.root, rid, True)
                    with self.assertRaisesRegex(ValueError, "可开发"):
                        planner.validate(self.root, [task])
        self.assertEqual(len(tasks), 17)
        self.assertEqual(len(catalog) - len(tasks), 267)
        team.apply(self.root, s, tasks)
        plan = it.plan(self.root, s)
        for task in tasks:
            rid = task["role"]
            with self.subTest(writer=rid):
                text = team.brief(self.root, s, plan, task["id"])
                self.assertEqual(payload(text)["task"], task)
                self.assertIn(expertise.guide(rid)["evidence"], text)
                self.assertIn(expertise.WRITERS[rid], text)
                self.assertNotIn(roles.role_body(self.root, rid), text)
        self.assertFalse((self.root / it.ACTIVE).exists())

    def test_doctor_reports_actual_writers_and_fails_on_invalid_implementer(self):
        result = self.call("doctor", "--roles")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["enabled"], 284)
        self.assertEqual(result["review_only"], 267)
        self.assertEqual(set(result["writable"]), set(expertise.WRITERS))
        self.assertEqual(result["missing_rules"], [])
        self.config(implementer="agents-orchestrator")
        result = self.call("doctor", "--roles", code=1)
        self.assertFalse(result["ok"])
        self.assertIn("agents-orchestrator", str(result["failures"]))

    def test_sync_preserves_overrides_order_and_intentional_removals(self):
        path = self.root / project.CONFIG
        old = project.read(self.root, project.CONFIG)
        custom = {"id": "my-rule", "role": CODE, "keywords": ["按次收费"], "acceptance": "按单价复算"}
        override = dict(custom, id="accessibility", keywords=["项目内的焦点规范"])
        old["rules"] = [custom, override]
        old["checks"] = {"example": ["python", "-m", "unittest"]}
        project.write(self.root, project.CONFIG, project.encode(old))
        before = path.read_bytes()
        preview = self.call("sync-rules")
        expected = set(NEW) - {"accessibility"}
        self.assertEqual({r["id"] for r in preview["add"]}, expected)
        self.assertFalse(preview["applied"])
        self.assertEqual(set(self.call("doctor", "--roles")["missing_rules"]), expected)
        self.assertEqual(path.read_bytes(), before)
        applied = self.call("sync-rules", "--apply")
        self.assertTrue(applied["applied"])
        self.assertEqual(
            project.read(self.root, project.CONFIG), {**old, "rules": old["rules"] + preview["add"]}
        )
        saved = path.read_bytes()
        again = self.call("sync-rules", "--apply")
        self.assertFalse(again["applied"])
        self.assertEqual(again["add"], [])
        self.assertEqual(path.read_bytes(), saved)
        self.assertEqual(self.call("doctor", "--roles")["missing_rules"], [])

    def test_each_acceptance_line_has_its_own_reviewers(self):
        criteria = [
            "跨租户退款必须拒绝",
            "退款金额保留两位",
            *[text for _, text in NEW.values()],
            "原值不变",
        ]
        expected = [
            [CODE, IDENTITY, BILLING],
            [CODE, BILLING],
            *[[CODE, rid] for rid, _ in NEW.values()],
            [CODE],
        ]
        s = it.start(self.root, "核对变更", ["source.py"], [], criteria, persist=False)
        p = it.plan(self.root, s)
        self.assertEqual(p["acceptance_reviewers"], expected)
        self.assertEqual(it.overview(s, p)["acceptance_reviewers"], expected)
        self.assertEqual(payload(it.brief(self.root, s, p, BILLING))["acceptance_reviewers"], expected)
        self.assertEqual(payload(it.brief(self.root, s, p, "build"))["acceptance"], criteria)
        hit = {x["id"]: x for x in p["risks"]}
        self.assertEqual(hit["billing"]["criteria"], [1, 2])
        self.assertEqual(hit["identity"]["criteria"], [1])
        self.assertEqual(set(hit), {"billing", "identity", *NEW})
        handoff = it.handoff(s, p)
        for i, (line, owners) in enumerate(zip(criteria, expected), 1):
            self.assertIn(f"{i}. {line} · {', '.join(owners)}", handoff)

    def test_materials_trigger_review_only_with_consent(self):
        source = self.root / "spec.md"
        source.write_text(
            "\n".join(["跨租户退款必须拒绝", *[text for _, text in NEW.values()]]), encoding="utf-8"
        )
        batch = materials.Batch().collect(self.root, [str(source)], [])
        for shared in (False, True):
            s = it.start(
                self.root,
                "核对变更",
                [],
                [],
                ["原值不变"],
                persist=False,
                attachments=batch,
                share_materials=shared,
            )
            p = it.plan(self.root, s)
            self.assertEqual(
                {h["id"] for h in p["risks"]}, {"identity", "billing", *NEW} if shared else set()
            )
            self.assertTrue(all("资料" in h["reason"] for h in p["risks"]))
            self.assertEqual(p["acceptance_reviewers"], [[CODE]])
            self.assertEqual("reference_materials" in payload(it.brief(self.root, s, p, CODE)), shared)
        # Two excerpts cannot accidentally form a third trigger across the file boundary.
        self.assertNotIn(
            "security",
            {h["id"] for h in roles.route("", [], roles.default_rules(), excerpts=["API", "key"])},
        )

    def test_billing_component_keeps_domain_review_without_giving_it_the_ui(self):
        result = self.call("start", "调整布局", "--path", "billing/Checkout.tsx")
        self.assertTrue({BILLING, FRONTEND}.issubset(result["reviews"]))
        graph = self.call("plan")
        self.assertEqual([t["role"] for t in graph["tasks"]], [FRONTEND])
        self.assertIn("只读评审", self.call("brief", BILLING, raw=True))
        self.assertIn("billing/Checkout.tsx", self.call("task-brief", graph["tasks"][0]["id"], raw=True))

    def test_read_only_specialists_cannot_own_the_files_that_triggered_them(self):
        paths = ["a11y/foo.py", "alerts/foo.py", "evals/foo.py", "security/foo.py"]
        s = it.start(self.root, "调整逻辑", paths, [], [], persist=False)
        p = it.plan(self.root, s)
        experts = {NEW[key][0] for key in ("accessibility", "reliability", "model-quality")} | {
            "security-appsec-engineer"
        }
        self.assertTrue(experts.issubset(p["reviews"]))
        assigned = planner.propose(self.root, s, it.config(self.root), paths)
        self.assertEqual({t["role"] for t in assigned}, {"engineering-backend-architect"})
        self.assertEqual({f for t in assigned for f in t["paths"]}, set(paths))

    def test_peer_verdicts_are_kept_out_of_independent_reviews(self):
        s = it.start(self.root, "计费", [], [], ["退款准确"], persist=False)
        p = it.plan(self.root, s)
        it.record(s, p, "build", "Dev", "Updated source.py")
        it.record(s, p, CODE, "Alex", "Checked source line 35", p["candidate"])
        self.assertNotIn("Checked source line 35", it.brief(self.root, s, p, BILLING))
        it.record(s, p, BILLING, "Sam", "Incorrect cent value", p["candidate"], changes=True)
        self.assertIn("Incorrect cent value", it.brief(self.root, s, p, "build"))
        self.assertIn("Incorrect cent value", it.brief(self.root, s, p, BILLING))
        self.assertNotIn("Incorrect cent value", it.brief(self.root, s, p, CODE))

    def test_replaying_webhooks_checks_duplicate_side_effects(self):
        result = self.call("start", "Webhook 重放不得重复发货")
        self.assertTrue({"api", "idempotency"}.issubset({hit["id"] for hit in result["risks"]}))
        separate = roles.route("adjust", [], roles.default_rules(), criteria=["API", "key"])
        self.assertNotIn("security", {hit["id"] for hit in separate})
