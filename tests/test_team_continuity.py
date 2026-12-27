"""Separate identity, assignment, evidence and actual ticket ownership."""

import unittest
from repo_agency import collaboration, hub, iteration as it
from tests import test_hub


class TeamContinuity(unittest.TestCase):
    def setUp(self):
        self.t = test_hub.SharedDelivery()
        self.t.setUp()
        self.addCleanup(self.t.doCleanups)

    def test_required_manual_questions_survive_prepare_save_restart_and_second_revision(self):
        t = self.t
        question = dict(id="manual:login", question="登录方式？", answer="验证码", replaces=[1])
        data = dict(request="登录", criteria=["密码", "保留昵称"], decisions=[question])
        key = t.act(t.product, "decide", **data)["id"]
        for answer in ("通行密钥", "其他凭证"):
            t.begin(key, t.act(t.dev, "plan", id=key, paths=["policy.txt", "index.html"]))
            t.act(t.product, "revise", body="修改按钮文字")
            row = collaboration.board(t.root)["drafts"][0]
            key = row["id"]
            fields = dict(data, id=key, decisions=[])
            expected = [dict(question, answer="", optional=False)]
            self.assertEqual(row["decisions"], expected)
            self.assertEqual(t.act(t.product, "prepare", **fields)["decisions"], expected)
            t.act(t.product, "draft", **fields)
            for forged in (
                [],
                [dict(question, optional=True)],
                [dict(question, replaces=[2])],
                [dict(question, question="另一个问题")],
            ):
                with self.assertRaises(ValueError):
                    t.act(t.product, "decide", **dict(fields, decisions=forged))
                self.assertFalse(collaboration.board(t.root)["drafts"][0]["approved"])
            # A fresh server must derive the same requirement from disk.
            old_product, old_dev = t.who(t.product), t.who(t.dev)
            t.hub = hub.Hub([t.root])
            t.product = t.connect(t.hub.invite(old_product))
            t.dev = t.connect(t.hub.invite(old_dev))
            t.act(t.product, "decide", **dict(fields, decisions=[dict(question, answer=answer)]))
            self.assertEqual(collaboration.board(t.root)["drafts"][0]["resolved"], ["保留昵称", answer])

    def publish(self):
        t = self.t
        key = t.draft()
        t.begin(key, t.approve(key, "same_day"))
        t.implement("same_day")
        t.accept([30, 3])
        return t.publish([30, 3])

    def test_explicit_withdrawal_then_reissue_and_no_stale_customer_access(self):
        t = self.t
        old = self.publish()
        key = old["packet"]["share_id"]
        with self.assertRaises(PermissionError):
            t.act(t.dev, "withdraw", id=key)
        for destination in ("", t.who(t.second)):
            with self.assertRaisesRegex(ValueError, "撤回"):
                t.act(t.owner, "assign", lane="client", to=destination)
        self.assertEqual(t.api(t.owner, "view")["signer"], "客户甲")
        t.act(t.owner, "withdraw", id=key)
        self.assertIsNone(t.api(t.client, "view")["delivery"])
        with self.assertRaises(ValueError):
            t.reply(old)
        with self.assertRaises(ValueError):
            t.act(t.owner, "finish")
        who = t.who(t.second)
        t.act(t.owner, "assign", lane="client", to=who)
        t.act(t.owner, "publish", title=old["packet"]["title"], items=old["packet"]["items"], to=who)
        current = t.api(t.second, "view")["delivery"]
        self.assertNotEqual(current["packet"]["share_id"], key)
        t.reply(current, user=t.second)
        with self.assertRaisesRegex(ValueError, "未签回"):
            t.act(t.owner, "withdraw", id=current["packet"]["share_id"])
        t.act(t.owner, "finish")
        self.assertTrue(t.info()["delivery"]["customer_approved"])
        self.assertTrue(it.load(t.root)["delivery"]["shares"][key]["revoked"])

    def test_revoked_recipient_cannot_sign_and_revocation_does_not_clear_an_objection(self):
        t = self.t
        doc = self.publish()
        t.reply(doc, reject=True)
        t.api(t.owner, "revoke", id=t.who(t.client))
        with self.assertRaises(PermissionError):
            t.api(t.client, "view")
        t.accept([30, 3])
        self.assertTrue(t.info()["delivery"]["same_version_rejected"])
        with self.assertRaises(ValueError):
            t.act(t.owner, "finish")

    def test_unassigned_peer_cannot_override_via_draft_and_receives_no_actionable_work(self):
        t = self.t
        peer = t.invite("product", "另一位产品")
        t.act(t.owner, "assign", lane="product", to=t.who(t.product))
        key = t.draft()
        self.assertFalse(t.api(peer, "home")["projects"][0]["mine"])
        t.approve(key, "next_day")
        before = collaboration.board(t.root)
        for operation in ("draft", "decide"):
            with self.assertRaises(PermissionError):
                t.act(peer, operation, id=key, request="改写", criteria=["其他需求"])
        self.assertEqual(before, collaboration.board(t.root))
        t.act(t.owner, "assign", lane="product", to=t.who(peer))
        t.act(peer, "draft", id=key, request="修改", criteria=["需要补充资料"])
        self.assertTrue(t.api(peer, "home")["projects"][0]["mine"])
        self.assertFalse(t.api(t.product, "home")["projects"][0]["mine"])
