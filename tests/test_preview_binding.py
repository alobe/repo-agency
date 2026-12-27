"""Keep the exact tested bytes associated with design, QA and recipients."""

import hashlib
import json
import sys
import unittest

from repo_agency import delivery, iteration as it, preview, project
from tests import test_hub


class PreviewBinding(unittest.TestCase):
    def setUp(self):
        t = self.t = test_hub.SharedDelivery()
        t.setUp()
        self.addCleanup(t.doCleanups)
        (t.root / "other.html").write_text("<p>Other</p>", encoding="utf-8")

    def design(self):
        t = self.t
        if not t.api(t.design, "view")["design"]:
            t.act(
                t.design,
                "design",
                point=[1, 1],
                body="对比",
                images=[dict(name=n + ".png", data=test_hub.PIXEL) for n in ("a", "b")],
            )
        note = t.api(t.design, "view")["design"][0]
        t.act(t.design, "resolve", id=note["id"], body="复核当前预览")

    def verified(self):
        t = self.t
        key = t.draft()
        t.begin(key, t.approve(key, "same_day"))
        t.implement("same_day")
        t.accept([30, 3])
        return it.load(t.root)

    def test_receipt_is_checked_before_first_bind_and_again_at_publication(self):
        state = self.verified()
        t = self.t
        for source in ("other.html", "https://example.org/"):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, "index.html"):
                t.act(t.owner, "preview", source=source)
        self.assertEqual(it.load(t.root), state)
        self.assertIsNone(t.api(t.client, "view")["delivery"])
        t.act(t.owner, "preview", source="index.html")
        state = it.load(t.root)
        self.assertTrue(preview.current(state, t.info()["candidate"]))
        with self.assertRaises(ValueError):
            delivery.manage(
                t.root,
                "share",
                dict(
                    at=t.info()["delivery"]["at"],
                    title="Title",
                    items=[
                        dict(index=i, text=f"Day {day}", result=f"{amount} 元")
                        for i, (day, amount) in enumerate(((21, 30), (30, 3)), 1)
                    ],
                ),
                recipient=t.who(t.client),
                preview={"html": "<p>Other</p>"},
            )
        self.assertEqual(it.load(t.root), state)
        packet = t.publish([30, 3])
        self.assertEqual(packet["preview"]["html"].encode(), (t.root / "index.html").read_bytes())
        self.assertNotIn("sha256", str(packet))
        self.assertNotIn("path", packet["preview"])

    def test_missing_wrong_or_conflicting_receipts_cannot_inherit_prior_success(self):
        state = self.verified()
        t = self.t
        check = [sys.executable, "-B", "-c", "print('smoke')"]
        for replace in (True, False):
            result = it.verify(t.root, state, "billing", check, 20, replace=replace)
            self.assertEqual(result["outcome"], "fail")
            self.assertIn("预览回执", result["note"])
        self.assertEqual(t.info()["phase"], "verify")
        result = it.verify(t.root, state, "billing", [sys.executable, "-B", "verify.py"], 20, replace=True)
        self.assertEqual(result["outcome"], "pass")
        self.assertEqual(t.info()["delivery"]["passed"], 0)
        for index, declared in enumerate(
            (
                {"path": "index.html", "sha256": "0" * 64},
                {"path": "../not-in-project.html", "sha256": "0" * 64},
                {"url": "https://example.org"},
                {
                    "path": "other.html",
                    "sha256": hashlib.sha256((t.root / "other.html").read_bytes()).hexdigest(),
                },
            )
        ):
            code = (
                "import os;open(os.environ['REPO_AGENCY_PREVIEW'],'w').write("
                + repr(json.dumps(declared))
                + ")"
            )
            result = it.verify(t.root, state, "page", [sys.executable, "-B", "-c", code], 20, replace=True)
            self.assertEqual(result["outcome"], "pass" if index == 3 else "fail")
        self.assertTrue(preview.checked(state, t.info()["candidate"])["conflict"])
        with self.assertRaisesRegex(ValueError, "不同预览"):
            t.act(t.owner, "preview", source="index.html")
        self.assertIsNone(t.api(t.client, "view")["delivery"])

    def test_manual_switch_invalidates_design_and_qa_reselecting_same_bytes_does_not(self):
        t = self.t
        state = it.start(t.root, "项目说明", [], [], ["显示标题"], acceptance=True, require_customer=True)
        plan = it.plan(t.root, state)
        it.record(state, plan, "build", "dev", "编写独立页面")
        for reviewer in plan["reviews"]:
            it.record(state, plan, reviewer, "reviewer", "核对标题", plan["candidate"])
        it.verify(t.root, state, "smoke", [sys.executable, "-c", "print('smoke')"], 20)

        def accept():
            t.act(t.qa, "verify", index=1, outcome="pass", actual="已显示", evidence="目视核对了页面")

        self.design()
        accept()
        for source in ("index.html", "other.html", "https://example.org/snapshot/3"):
            t.act(t.owner, "preview", source=source)
            self.assertEqual(t.info()["design_pending"], 1)
            self.assertEqual(t.info()["delivery"]["passed"], 0)
            self.assertFalse(t.info()["delivery"]["can_share"])
            self.design()
            accept()
            t.act(t.owner, "preview", source=source)
            self.assertEqual(t.info()["delivery"]["passed"], 1)
            self.assertEqual(t.info()["design_pending"], 0)

    def test_legacy_active_selection_requires_rebinding_and_fresh_acceptance(self):
        t = self.t
        state = it.start(t.root, "交付", [], [], ["看标题"], acceptance=True)
        state["preview"] = {"candidate": it.plan(t.root, state)["candidate"], "asset": {"html": "legacy"}}
        it.save(t.root, state)
        self.assertNotIn("preview", t.api(t.owner, "view"))
        self.assertFalse(preview.current(state, state["preview"]["candidate"]))
        self.assertNotEqual(
            delivery._binding(state, state["preview"]["candidate"]),
            project.digest(project.encode([state["preview"]["candidate"], state["events"]])),
        )
