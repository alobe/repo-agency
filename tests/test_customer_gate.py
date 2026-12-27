"""Delivery requires the selected policy across direct, queue, refresh and feedback paths."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from repo_agency import backlog, delivery, iteration as it, project
from tests import test_backlog_git


def act(root, action, **payload):
    with project.lock(root):
        if action not in ("show", "followup"):
            payload["at"] = delivery.manage(root, "show", {})["at"]
        return delivery.manage(root, action, payload)


def complete(root):
    s = it.load(root)
    plan = it.plan(root, s)
    it.record(s, plan, "build", "dev", "Updated source")
    for role in plan["reviews"]:
        it.record(s, plan, role, "independent", "Checked source", plan["candidate"])
    it.verify(root, s, "source", [sys.executable, "-B", "-c", "from source import x; assert x >= 1"], 15)


def close(root):
    s = it.load(root)
    it.close(root, s, it.plan(root, s))


def record(root, i=1):
    return act(
        root,
        "record",
        index=i,
        by="tester",
        outcome="pass",
        actual="Displayed",
        evidence="Read test page and compared with receipt",
    )


def share(root, *items):
    return act(
        root,
        "share",
        title="Receipt",
        items=[{"index": i, "text": "Line " + str(i), "result": "Displayed"} for i in items],
    )


def reply(packet, outcome="pass"):
    return {k: v for k, v in packet.items() if k not in ("items", "title")} | {
        "items": [
            dict(index=r["index"], outcome=outcome, note="Change placement" if outcome == "changes" else "")
            for r in packet["items"]
        ]
    }


class CustomerGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "source.py"
        self.file.write_text("x=1")
        project.install(self.root, [])

    def start(self, *criteria, required=True):
        it.start(
            self.root, "Show receipt", [], [], list(criteria), acceptance=True, require_customer=required
        )
        complete(self.root)
        for i in range(1, len(criteria) + 1):
            record(self.root, i)

    def test_missing_partial_duplicate_and_late_customer_replies(self):
        self.start("Title", "Badge")
        info = act(self.root, "show")
        self.assertFalse(info["customer_approved"])
        self.assertEqual(info["outstanding"], [1, 2])
        with self.assertRaisesRegex(ValueError, "客户"):
            close(self.root)
        first = share(self.root, 1)
        info = act(self.root, "feedback", feedback=reply(first))
        self.assertEqual(info["outstanding"], [2])
        second = share(self.root, 2)
        extra = share(self.root, 1)
        act(self.root, "feedback", feedback=reply(second))
        with self.assertRaisesRegex(ValueError, "客户"):
            close(self.root)
        info = act(self.root, "feedback", feedback=reply(extra))
        self.assertTrue(info["customer_approved"])
        self.assertEqual(info["customer_status"], "approved")
        with self.assertRaisesRegex(ValueError, "已导入"):
            act(self.root, "feedback", feedback=reply(first))
        stale = share(self.root, 1)
        record(self.root)
        with self.assertRaisesRegex(ValueError, "版本"):
            act(self.root, "feedback", feedback=reply(stale))
        self.assertFalse(act(self.root, "show")["customer_approved"])
        with self.assertRaisesRegex(ValueError, "客户"):
            close(self.root)
        act(self.root, "feedback", feedback=reply(share(self.root, 1, 2)))
        close(self.root)
        self.assertTrue(act(self.root, "show")["customer_approved"])

    def test_rejected_snapshot_requires_changed_content_and_fresh_confirmation(self):
        self.start("Title")
        packet = share(self.root, 1)
        rejected = act(self.root, "feedback", feedback=reply(packet, "changes"))
        self.assertEqual(rejected["customer_status"], "changes")
        self.assertEqual(rejected["issues"][0]["status"], "changes")
        self.assertFalse(record(self.root)["can_share"])
        with self.assertRaisesRegex(ValueError, "客户"):
            close(self.root)
        # Re-registering the same build increments its generation but is still the same content.
        complete(self.root)
        info = record(self.root)
        self.assertTrue(info["same_version_rejected"])
        with self.assertRaisesRegex(ValueError, "退回"):
            share(self.root, 1)
        self.file.write_text("x=2")
        self.assertEqual(act(self.root, "show")["issues"][0]["status"], "recheck")
        complete(self.root)
        info = record(self.root)
        self.assertEqual(info["issues"][0]["status"], "awaiting")
        with self.assertRaisesRegex(ValueError, "客户"):
            close(self.root)
        updated = share(self.root, 1)
        self.assertNotEqual(packet["candidate"], updated["candidate"])
        accepted = act(self.root, "feedback", feedback=reply(updated))
        self.assertEqual(accepted["issues"][0]["id"], rejected["issues"][0]["id"])
        self.assertEqual(accepted["issues"][0]["status"], "resolved")
        close(self.root)

    def test_online_ticket_rejects_offline_import_and_wrong_customer(self):
        self.start("Title")
        who = "client-a"
        preview = {"html": "<main>Client preview</main>"}
        outgoing = dict(
            at=act(self.root, "show")["at"],
            title="Receipt",
            items=[dict(index=1, text="Title", result="Displayed")],
        )
        with project.lock(self.root):
            with self.assertRaisesRegex(ValueError, "客户"):
                delivery.manage(self.root, "share", outgoing, recipient=who)
            self.assertNotIn("shares", it.load(self.root)["delivery"])
            packet = delivery.manage(self.root, "share", outgoing, recipient=who, preview=preview)
        self.assertNotIn("recipient", packet)
        self.assertNotIn("preview", packet)
        before = it.load(self.root)
        ticket = before["delivery"]["shares"][packet["share_id"]]
        self.assertEqual(ticket["recipient"], who)
        self.assertEqual(ticket["preview"], preview)
        # A caller with the JSON and all of the local workbench's parameters
        # still cannot set its own identity. Only the team session can supply it.
        forged = {"feedback": reply(packet), "recipient": who}
        with self.assertRaisesRegex(ValueError, "收件人"):
            act(self.root, "feedback", **forged)
        self.assertEqual(it.load(self.root), before)
        payload = {**forged, "at": act(self.root, "show")["at"]}
        with project.lock(self.root):
            with self.assertRaisesRegex(ValueError, "收件人"):
                delivery.manage(self.root, "feedback", payload, recipient="client-b")
            self.assertEqual(it.load(self.root), before)
            result = delivery.manage(self.root, "feedback", payload, recipient=who)
        self.assertTrue(result["customer_approved"])
        close(self.root)

    def test_rule_revision_must_not_send_identical_rejected_content(self):
        self.start("Title")
        packet = share(self.root, 1)
        act(self.root, "feedback", feedback=reply(packet, "changes"))
        previous = it.load(self.root)
        rejected = delivery.rejected_snapshots(previous)
        self.assertEqual(rejected, [previous["delivery"]["shares"][packet["share_id"]]["snapshot"]])
        it.close(self.root, previous, it.plan(self.root, previous), "Change rule")
        updated = it.start(
            self.root, "Revised receipt", [], [], ["Title", "Subtitle"], require_customer=True
        )
        updated["delivery"]["rejected_snapshots"] = rejected
        it.save(self.root, updated)
        self.assertNotIn("Change placement", str(updated))
        complete(self.root)
        record(self.root)
        info = record(self.root, 2)
        self.assertTrue(info["same_version_rejected"])
        self.assertFalse(info["can_share"])
        self.assertEqual(info["outstanding"], [1, 2])
        with self.assertRaisesRegex(ValueError, "退回"):
            share(self.root, 1, 2)
        self.file.write_text("x=2")
        complete(self.root)
        record(self.root)
        self.assertTrue(record(self.root, 2)["can_share"])
        act(self.root, "feedback", feedback=reply(share(self.root, 1, 2)))
        close(self.root)

    def test_customer_confirmation_is_a_separate_irreversible_opt_in(self):
        self.start("Title", required=False)
        previous = share(self.root, 1)
        with self.assertRaises(ValueError):
            act(self.root, "enable", require_customer="yes")
        act(self.root, "enable", require_customer=True)
        self.assertEqual(it.load(self.root)["schema"], 3)
        with self.assertRaisesRegex(ValueError, "关闭"):
            act(self.root, "enable", require_customer=False)
        with self.assertRaisesRegex(ValueError, "版本"):
            act(self.root, "feedback", feedback=reply(previous))
        self.assertFalse(act(self.root, "show")["customer_approved"])
        with self.assertRaisesRegex(ValueError, "客户"):
            close(self.root)

    def test_plain_exchange_remains_optional_and_supplies_protected_draft(self):
        self.start("Title", required=False)
        unanswered = share(self.root, 1)
        close(self.root)
        self.assertFalse(act(self.root, "show")["customer_approved"])
        draft = act(self.root, "followup", feedback=reply(unanswered, "changes"))
        self.assertTrue(draft["acceptance"])
        self.assertFalse(draft["require_customer"])
        it.start(self.root, draft["request"], [], [], draft["criteria"], acceptance=draft["acceptance"])
        complete(self.root)
        with self.assertRaisesRegex(ValueError, "逐条"):
            close(self.root)


@unittest.skipUnless(shutil.which("git"), "requires Git")
class GateQueueTests(unittest.TestCase):
    def setUp(self):
        self.g = test_backlog_git.GitPoolTests()
        self.g.setUp()
        self.addCleanup(self.g.doCleanups)

    def test_historical_return_in_queue_cannot_lose_acceptance(self):
        root = self.g.root
        it.start(root, "Receipt", [], [], ["Title"], acceptance=True)
        complete(root)
        record(root)
        packet = share(root, 1)
        close(root)
        it.start(root, "Unrelated", [], [], [])
        draft = act(root, "followup", feedback=reply(packet, "changes"))
        entry = self.g.call(
            "add", request=draft["request"], criteria=draft["criteria"], wantAcceptance=True
        )
        key = entry["id"]
        self.g.call("edit", key, paths=["source.py"], priority=4)
        self.assertEqual(backlog._read(root)["schema"], 2)
        with self.assertRaisesRegex(ValueError, "不能"):
            self.g.call("edit", key, acceptance=False)
        child = Path(self.g.call("start", key)["workspace"])
        complete(child)
        with self.assertRaisesRegex(ValueError, "逐条"):
            close(child)
        record(child)
        close(child)

    def test_json_edit_and_refresh_retain_customer_requirement_and_decisions(self):
        root = self.g.root
        ticket = dict(
            id="line",
            request="Receipt",
            paths=["source.py"],
            require_customer=True,
            criteria=["Title"],
            decisions=[
                {"id": "manual:title", "question": "Use capitals?", "answer": "Lower case", "replaces": [1]}
            ],
        )
        imported = self.g.call("import", source="json", items=[ticket])["items"][0]
        key = imported["id"]
        self.assertTrue(imported["acceptance"] and imported["require_customer"])
        self.g.call("edit", key, priority=2)
        first = Path(self.g.call("start", key)["workspace"])
        (first / "source.py").write_text("x=3")
        complete(first)
        self.assertEqual(it.load(first)["criteria"], ["Lower case"])
        record(first)
        with self.assertRaisesRegex(ValueError, "客户"):
            close(first)
        act(first, "feedback", feedback=reply(share(first, 1)))
        close(first)
        self.g.call("deliver", key)
        (root / "other.py").write_text("y=4")
        self.g.git("commit", "-qam", "update main")
        child = Path(self.g.call("refresh", key)["workspace"])
        self.assertNotEqual(first, child)
        complete(child)
        info = act(child, "show")
        self.assertEqual(info["rows"][0]["expected"], "Lower case")
        self.assertTrue(info["require_customer"])
        self.assertEqual(info["passed"], 0)
        self.assertFalse(info["customer_approved"])
        with self.assertRaisesRegex(ValueError, "逐条"):
            close(child)

    def test_deliver_rejects_a_decision_mismatch(self):
        root = self.g.root
        key = self.g.queue(
            "source.py",
            criteria=["Title"],
            decisions=[{"id": "manual:title", "question": "Use capitals?", "answer": "Lower case"}],
        )
        item = self.g.call("start", key)
        (Path(item["workspace"]) / "source.py").write_text("x=3")
        self.g.accept(item)
        board = backlog._read(root)
        board["items"][0]["decisions"][0]["answer"] = "Upper case"
        backlog._write(root, board)
        with self.assertRaisesRegex(ValueError, "不匹配"):
            self.g.call("deliver", key)

    def test_failed_decision_keeps_slot_free_and_policy_valid(self):
        root = self.g.root
        for k in ("acceptance", "wantAcceptance", "require_customer"):
            with self.assertRaises(ValueError):
                self.g.queue("source.py", criteria=["a"], **{k: "false"})
        key = self.g.queue(
            "source.py", criteria=["Title"], decisions=[{"id": "manual:title", "question": "Case?"}]
        )
        with self.assertRaisesRegex(ValueError, "关键"):
            self.g.call("start", key)
        self.assertEqual(backlog.model(root)["active"], 0)
        self.assertEqual(backlog.model(root)["items"][0]["status"], "queued")
