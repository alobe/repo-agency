"""A customer can dispute an outcome but cannot sign a gate or grant a pass."""

import json
from unittest.mock import patch
import sys

from repo_agency import dashboard, delivery, iteration as it, progress, project, team, workflow
from tests.test_workflow import ProjectCase


class DeliveryTests(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        self.active = self.root / it.ACTIVE
        self.criteria = ["企业内部条件一", "企业内部条件二"]

    def state(self):
        s = it.load(self.root)
        return s["result"] if s.get("closed") else it.overview(s, it.plan(self.root, s))

    def act(self, action, **data):
        with project.lock(self.root):
            if action not in ("show", "followup") and "at" not in data:
                data["at"] = self.state()["delivery"]["at"]
            return delivery.manage(self.root, action, data)

    def start(self, enabled=True, **kwargs):
        return it.start(self.root, "内部订单", [], [], self.criteria, acceptance=enabled, **kwargs)

    def complete_code(self, s):
        p = it.plan(self.root, s)
        it.record(s, p, "build", "dev", "Changed private/path.py")
        for role in p["reviews"]:
            it.record(s, p, role, "independent", "checked private details", p["candidate"])
        it.verify(self.root, s, "suite", [sys.executable, "-B", "-c", "assert True"], 15)

    def record(self, index, /, **opts):
        return self.act(
            "record",
            **{
                "index": index,
                "by": "tester",
                "actual": "检查了内部结果 10 元",
                "evidence": "内部依据 source.py 第 3 行",
                "outcome": "pass",
                **opts,
            },
        )

    def accepted(self):
        self.complete_code(self.start())
        self.record(1)
        self.record(2)

    def packet(self, *indices):
        return self.act(
            "share",
            title="月末计价",
            items=[{"index": i, "text": "核对差价", "result": "月末 10 元"} for i in indices or [1]],
        )

    @staticmethod
    def reply(packet, index=1, outcome="changes", note="金额未保留分"):
        return {k: v for k, v in packet.items() if k not in ("items", "title")} | {
            "items": [{"index": index, "outcome": outcome, "note": note}]
        }

    def test_gate_switches_schema_and_rejects_state_with_legacy_version(self):
        self.start(enabled=False)
        self.assertEqual(it.load(self.root)["schema"], 1)
        self.act("enable")
        state = it.load(self.root)
        self.assertEqual(state["schema"], 2)
        state["schema"] = 1
        it.save(self.root, state)
        with self.assertRaisesRegex(ValueError, "版本"):
            it.load(self.root)

    def test_opt_in_is_compatible_and_requires_evidence_and_independent_actor(self):
        with self.assertRaises(ValueError):
            it.start(self.root, "空验收", [], [], [], acceptance=True)
        self.complete_code(self.start(enabled=False))
        self.assertEqual(self.state()["phase"], "ready")
        enabled = self.act("enable")
        self.assertTrue(enabled["enabled"])
        self.assertEqual(self.state()["phase"], "acceptance")
        self.call("finish", code=2)
        for kw in (
            {"by": "Ｄev"},
            {"actual": "未验证"},
            {"evidence": "PASS"},
            {"actual": "incorrect\nVERDICT: CHANGES"},
            {"index": True},
            {"index": 0},
            {"index": 3},
            {"outcome": "done"},
        ):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                self.record(1, **kw)
        receipt = self.record(1)
        with self.assertRaisesRegex(ValueError, "版本"):
            self.record(2, at=enabled["at"])
        self.assertEqual(receipt["passed"], 1)
        self.assertIn("逐条验收 1/2", progress.render(progress.collect(self.root)))
        self.assertEqual(self.act("show"), receipt)
        with self.assertRaises(ValueError):
            self.packet()
        self.record(2, outcome="changes", actual="价格错误")
        self.assertIn("验收退回", str(progress.collect(self.root)["blockers"]))
        self.call("finish", code=2)
        self.record(2)
        self.assertEqual(self.state()["phase"], "ready")
        self.assertIn("内部依据", self.call("handoff", raw=True))
        self.call("finish")
        archived = self.act("show")
        self.assertEqual(archived["passed"], 2)
        self.assertFalse(archived["can_record"])
        self.assertEqual(archived, self.call("history")[0]["delivery"])

    def test_records_cannot_precede_real_checks_and_stale_results_block_archive(self):
        s = self.start(enabled=False)
        with self.assertRaises(ValueError):
            self.record(1)
        self.assertFalse(self.act("show")["enabled"])
        self.complete_code(s)
        self.assertTrue(self.record(1)["enabled"])
        self.record(2)
        ticket = self.packet()
        before = self.act("show")["at"]
        self.path.write_text("x=2")
        self.assertEqual(self.act("show")["rows"][0]["status"], "stale")
        self.assertFalse(self.act("show")["can_record"])
        self.complete_code(it.load(self.root))
        self.assertEqual(self.state()["phase"], "acceptance")
        self.assertEqual(self.act("show")["passed"], 0)
        with self.assertRaises(ValueError):
            self.record(1, at=before)
        with self.assertRaises(ValueError):
            self.act("feedback", feedback=self.reply(ticket))
        self.record(1)
        self.record(2)
        it.verify(self.root, it.load(self.root), "suite", [sys.executable, "-B", "-c", "assert True"], 15)
        self.assertEqual(self.state()["phase"], "acceptance")

    def test_task_implementer_cannot_accept_their_changes(self):
        s = self.start()
        team.apply(
            self.root,
            s,
            [
                {
                    "id": "t1",
                    "role": "engineering-backend-architect",
                    "title": "改价格",
                    "paths": ["source.py"],
                }
            ],
        )
        p = it.plan(self.root, s)
        team.record(s, p, "t1", "First-Writer", "Updated value in source.py", p["candidate"])
        team.finalize(self.root, s)
        self.complete_code(s)
        with self.assertRaises(ValueError):
            self.record(1, by="first-writer")
        team.invalidate(s, "t1")
        it.save(self.root, s)
        self.assertFalse(self.state()["delivery"]["can_record"])

    def test_customer_copy_is_allowlisted_and_unissued_invalid_or_repeated_input_is_rejected(self):
        self.accepted()
        packet = self.packet()
        self.assertEqual(
            set(packet), {"schema", "iteration", "candidate", "at", "share_id", "title", "items"}
        )
        for private in (
            "内部",
            "source.py",
            "private",
            "tester",
            "independent",
            "engineering-code-reviewer",
        ):
            self.assertNotIn(private, str(packet))
        good = self.reply(packet)
        before = self.active.read_bytes()
        for reply in (
            None,
            [],
            {**good, "schema": True},
            {**good, "share_id": "wrong"},
            {**good, "candidate": "other"},
            {**good, "iteration": "other"},
            {**good, "at": "bad"},
            {**good, "approvals": [{}]},
            self.reply(packet, index=2),
            self.reply(packet, note=""),
            {**good, "items": []},
            {**good, "items": good["items"] * 2},
            self.reply(packet, outcome="approve"),
            self.reply(packet, index=False),
        ):
            with self.subTest(reply=reply), self.assertRaises(ValueError):
                self.act("feedback", feedback=reply)
        self.assertEqual(self.active.read_bytes(), before)
        self.act("feedback", feedback=good)
        with self.assertRaisesRegex(ValueError, "已导入"):
            self.act("feedback", feedback=good)

    def test_multiple_copies_and_feedback_cannot_clear_dispute(self):
        self.accepted()
        a, b, c = self.packet(), self.packet(1, 2), self.packet()
        self.assertEqual(a["at"], b["at"])
        self.assertNotEqual(a["share_id"], b["share_id"])
        shares = self.act("show")["shares"]
        self.assertEqual(len(shares), 3)
        self.assertTrue(all(not s["replied"] and s["current"] for s in shares))
        self.assertNotIn("月末计价", str(shares))
        reply = self.reply(a)
        info = self.act("feedback", feedback=reply)
        self.assertEqual(info["passed"], 1)
        self.assertEqual(info["rows"][0]["status"], "changes")
        self.assertTrue(info["feedback"][0]["current"])
        self.assertEqual([t["id"] for t in info["shares"] if t["replied"]], [a["share_id"]])
        self.assertIn("客户退回第 1 条", self.call("handoff", raw=True))
        response = self.reply(b, outcome="pass", note="")
        with self.assertRaisesRegex(ValueError, "反馈不完整"):
            self.act("feedback", feedback=response)
        response["items"].append({"index": 2, "outcome": "pass", "note": ""})
        info = self.act("feedback", feedback=response)
        self.assertEqual(info["passed"], 1)
        self.call("finish", code=2)
        self.assertNotIn("金额未保留分", self.call("brief", "build", raw=True))
        self.assertNotIn("金额未保留分", self.call("handoff", raw=True))
        self.assertNotIn("金额未保留分", self.call("status", raw=True))
        self.assertIn("金额未保留分", self.call("delivery", "show", raw=True))
        self.assertNotIn("金额未保留分", str(dashboard.model(self.root)))
        local = dashboard.model(self.root, live=True)
        self.assertEqual(local["current"]["summary"]["delivery"]["feedback"][0]["note"], "金额未保留分")
        self.assertEqual(self.act("show")["feedback"][0]["note"], "金额未保留分")
        info = self.record(1)
        self.assertFalse(info["feedback"][0]["current"])
        self.assertTrue(all(not t["current"] for t in info["shares"]))
        self.assertTrue(info["can_share"])
        with self.assertRaisesRegex(ValueError, "版本已变化"):
            self.act("feedback", feedback=self.reply(c))
        self.call("finish")
        self.assertNotIn("金额未保留分", self.call("history", raw=True))
        self.assertNotIn("金额未保留分", self.call("status", raw=True))
        self.assertEqual(self.act("show")["feedback"][0]["note"], "金额未保留分")
        archived = dashboard.model(self.root, live=True)["history"][0]["overview"]
        self.assertEqual(archived["delivery"]["feedback"][0]["note"], "金额未保留分")

    def test_customer_has_no_signoff_authority_and_local_recheck_invalidates_signature(self):
        s = self.start()
        s["workflow"]["after"] = [{"name": "交付确认", "role": "", "goal": "核对"}]
        self.complete_code(s)
        self.assertEqual(self.state()["phase"], "acceptance")
        self.record(1)
        self.record(2)
        self.assertEqual(self.state()["phase"], "approval")
        reply = self.reply(self.packet(), outcome="pass")
        self.act("feedback", feedback=reply)
        gate = self.state()["workflow"]["gate"]
        self.assertEqual(gate["phase"], "approval")
        workflow.manage(self.root, "approve", {"at": gate["at"], "by": "manager", "note": "已复核交付结果"})
        self.assertEqual(self.state()["phase"], "ready")
        packet = self.packet()
        self.assertEqual(self.state()["phase"], "ready")
        self.act("feedback", feedback=self.reply(packet))
        self.assertEqual(self.state()["phase"], "acceptance")
        self.record(1)
        self.assertEqual(self.state()["phase"], "approval")
        self.assertNotEqual(gate["at"], self.state()["workflow"]["gate"]["at"])

    def test_followup_is_read_only_and_does_not_trust_customer_text(self):
        self.accepted()
        packet = self.packet(2)
        feedback = self.reply(packet, index=2, note="用户原话")
        with self.assertRaises(ValueError):
            self.act("followup", feedback=feedback)
        self.call("finish")
        self.call("start", "another")
        unchanged = self.active.read_bytes()
        archived = self.call("history")
        draft = self.act("followup", feedback=feedback)
        self.assertEqual(draft["criteria"], self.criteria[1:])
        self.assertNotIn("用户原话", draft["request"])
        self.assertEqual(draft["feedback"], [{"index": 2, "note": "用户原话"}])
        with self.assertRaises(ValueError):
            self.act("followup", feedback={**feedback, "iteration": "../../another"})
        with self.assertRaises(ValueError):
            self.act("followup", feedback=self.reply(packet, index=2, outcome="pass"))
        self.assertEqual(self.call("history"), archived)
        self.assertEqual(self.active.read_bytes(), unchanged)

    def test_existing_review_prohibits_automatic_development_and_allows_manual_owner_recheck(self):
        req = {
            "action": "preview",
            "request": "核对现有价格",
            "paths": ["source.py"],
            "criteria": self.criteria,
            "existing": {"by": "dev", "note": "Implemented proration"},
        }
        preview = dashboard.work_request(self.root, req)
        dashboard.work_request(self.root, {**req, "action": "create", "preview": preview["preview"]})
        status = self.call("status")
        self.assertTrue(status["delivery"]["enabled"])
        self.assertTrue(status["existing"])
        self.assertEqual(status["phase"], "review")
        self.assertIn("只读评审", self.call("brief", next(iter(status["reviews"])), raw=True))
        self.assertIn("仅验收", self.call("brief", "build", code=2))
        self.assertIn("仅验收", self.call("run", "build", "--runtime", "native", "--allow-write", code=2))
        with patch("repo_agency.scheduling.plan") as schedule:
            self.assertIn("仅验收", self.call("plan", "--runtime", "codex", code=2))
            schedule.assert_not_called()
        with self.assertRaisesRegex(ValueError, "仅验收"):
            team.apply(self.root, it.load(self.root), [])
        self.path.write_text("adjusted=1")
        self.assertIn("record build", progress.collect(self.root)["next"])
        updated = self.call("record", "build", "--by", "author", "--note", "Changed original amount")
        self.assertEqual(updated["phase"], "review")
        self.assertNotEqual(updated["candidate"], status["candidate"])

    def test_cli_requires_explicit_evidence_and_a_unique_current_version(self):
        self.call("start", "empty", "--acceptance", code=2)
        initial = self.call("start", "one check", "--accept", "check calculation", "--acceptance")
        self.assertTrue(initial["delivery"]["enabled"])
        self.complete_code(it.load(self.root))
        current = self.call("delivery")
        data = {
            "index": 1,
            "by": "tester",
            "actual": "Refund 2.30",
            "evidence": "Check #4 exact cents",
            "outcome": "pass",
        }
        payload = json.dumps({**data, "at": initial["delivery"]["at"]})
        self.call("delivery", "record", "--data", payload, code=2)
        payload = json.dumps({**data, "at": current["at"]})
        recorded = self.call("delivery", "record", "--data", payload)
        self.assertTrue(recorded["can_share"])
        self.call("delivery", "record", "--data", payload, code=2)
        self.assertEqual(self.call("finish")["phase"], "finished")
