"""Shared subscription journey with separate project-scoped principals.

Native worker reports are submitted by the fixture. The files, billing functions,
version snapshots, checks, approval transactions and customer views are real.
"""

import base64
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from repo_agency import hub, iteration as it, project, scheduling, team

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "subscription"
# Two opaque PNGs are retained as actual attachment bytes. The live browser scenario
# exercises interactive design review against a rendered preview.
PIXEL = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR5UAAAAASUVORK5CYII="


class SharedDelivery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "订阅服务"
        shutil.copytree(SAMPLE, self.root)
        other = self.root.with_name("另一个项目")
        other.mkdir()
        for path in (self.root, other):
            project.install(path, [])
        self.hub = hub.Hub([self.root, other])
        self.pid, self.other = self.hub.roots
        self.owner = self.connect(self.hub.invite("owner"))
        self.product = self.invite("product", "乔言")
        self.dev = self.invite("dev", "胡锋")
        self.qa = self.invite("qa", "张慧")
        self.design = self.invite("design", "于冉")
        self.client = self.invite("client", "客户甲")
        self.second = self.invite("client", "客户乙")

    def connect(self, url):
        return self.hub.route("", dict(op="join", code=url.split("#join=")[1]))["session"]

    def invite(self, role, name):
        return self.connect(self.api(self.owner, "invite", role=role, name=name)["link"])

    def api(self, user, op, **fields):
        return self.hub.route(user, dict(op=op, project=self.pid) | fields)

    def who(self, user):
        return self.api(user, "home")["me"]["id"]

    def act(self, user, op, **fields):
        return self.api(user, op, stamp=self.api(user, "view")["stamp"], **fields)

    def info(self):
        return self.api(self.owner, "view")["info"]

    def upload(self):
        return [
            dict(name=f, data=base64.b64encode((self.root / f).read_bytes()).decode())
            for f in ["需求单.md", "报价表.csv"]
        ]

    def draft(self):
        return self.act(self.product, "draft", files=self.upload(), require_customer=True)["id"]

    def approve(self, key, answer):
        draft = next(d for d in self.api(self.product, "view")["board"]["drafts"] if d["id"] == key)
        self.act(
            self.product,
            "decide",
            id=key,
            request=draft["request"],
            criteria=draft["criteria"],
            decisions=[dict(id="billing-start", answer=answer)],
        )
        return self.act(self.dev, "plan", id=key, paths=["policy.txt", "index.html"])

    def begin(self, key, plan):
        return self.act(self.dev, "start", id=key, paths=["policy.txt", "index.html"], at=plan["at"])["id"]

    def implement(self, policy):
        subprocess.run([sys.executable, "-B", "set_policy.py", policy], cwd=self.root, check=True)
        s = it.load(self.root)
        while True:
            p = it.plan(self.root, s)
            tasks = [k for k, v in p["task_status"].items() if v in ("ready", "stale")]
            if not tasks:
                break
            team.record(s, p, tasks[0], "胡锋", "已重算天数并更新日期试算", p["candidate"])
        team.finalize(self.root, s)
        p = it.plan(self.root, s)
        self.assertEqual(it.overview(s, p)["phase"], "review")
        for role in p["reviews"]:
            it.record(s, p, role, "外部评审员", "核对自然日和月末边界", p["candidate"])
        result = it.verify(self.root, s, "billing", [sys.executable, "-B", "verify.py"], 20)
        self.assertEqual(result["outcome"], "pass")
        return self.info()["candidate"]

    def accept(self, values):
        for index, value in enumerate(values, 1):
            self.act(
                self.qa,
                "verify",
                index=index,
                actual=f"账单收取 {value} 元",
                outcome="pass",
                evidence="内部样例核查记录",
            )

    def publish(self, values):
        self.act(self.owner, "preview", source="index.html")
        to = self.who(self.client)
        items = [
            dict(index=i, text=f"升级试算 {i}", result=f"收取 {v} 元") for i, v in enumerate(values, 1)
        ]
        self.act(self.owner, "publish", title="账单试算", to=to, items=items)
        return self.api(self.client, "view")["delivery"]

    def reply(self, doc, reject=False, user=None):
        self.api(
            user or self.client,
            "reply",
            share_id=doc["packet"]["share_id"],
            items=[
                dict(
                    index=i,
                    outcome="changes" if reject and i == 1 else "pass",
                    note="请调整规则" if reject else "",
                )
                for i in (1, 2)
            ],
        )

    def test_stale_view_and_unapproved_cannot_launch_or_reuse_old_plan(self):
        view = self.api(self.dev, "view")
        key = self.draft()
        for op in ("plan", "start"):
            with self.assertRaises(ValueError):
                self.act(self.dev, op, id=key)
        with self.assertRaises(ValueError):
            self.api(self.dev, "plan", id=key, stamp=view["stamp"])
        with self.assertRaises(ValueError):
            self.act(self.product, "decide", id=key, decisions=[])
        with self.assertRaises(PermissionError):
            self.act(self.dev, "decide", id=key)
        self.assertFalse((self.root / it.ACTIVE).exists())
        old = self.approve(key, "same_day")
        plan = self.approve(key, "next_day")
        self.assertNotEqual(old["at"], plan["at"])
        with self.assertRaises(ValueError):
            self.begin(key, old)
        with self.assertRaises(PermissionError):
            self.act(self.product, "start", id=key, at=plan["at"])
        self.assertFalse((self.root / it.ACTIVE).exists())
        self.begin(key, plan)
        self.assertEqual(self.info()["criteria"], plan["criteria"])
        self.assertTrue(all("次日" in c for c in plan["criteria"]))

    def test_customer_preview_dispute_rule_revision_and_confirmation(self):
        key = self.draft()
        self.begin(key, self.approve(key, "same_day"))
        original = self.implement("same_day")
        with self.assertRaises(ValueError):
            self.act(
                self.qa, "verify", index=1, actual="账单收取 27 元", outcome="pass", evidence="日期核查"
            )
        self.assertEqual(self.info()["delivery"]["passed"], 0)
        self.accept([30, 3])
        self.assertEqual(self.info()["phase"], "customer")
        with self.assertRaises(ValueError):
            self.act(self.owner, "finish")
        old = self.publish([30, 3])
        self.assertIn("30 元", old["preview"]["html"])
        self.assertNotIn("内部样例核查记录", str(old))
        self.assertNotIn("报价表.csv", str(old))
        self.assertNotIn("乔言", str(old))
        self.assertIsNone(self.api(self.second, "view")["delivery"])
        with self.assertRaises(ValueError):
            self.reply(old, user=self.second)
        self.reply(old, reject=True)
        self.assertEqual(self.info()["phase"], "acceptance")
        self.accept([30, 3])
        with self.assertRaises(ValueError):
            self.act(self.owner, "finish")
        self.act(self.product, "revise", body="核对报价表，采用次日起算。")
        self.assertIsNone(self.api(self.client, "view")["delivery"])
        b = self.api(self.product, "view")["board"]
        self.assertEqual(b["editions"][-1]["candidate"], original)
        key = b["drafts"][0]["id"]
        self.begin(key, self.approve(key, "next_day"))
        self.assertEqual(self.info()["delivery"]["passed"], 0)
        self.assertNotIn("preview", self.api(self.owner, "view"))
        updated = self.implement("next_day")
        self.assertNotEqual(updated, original)
        self.accept([27, 0])
        new = self.publish([27, 0])
        self.assertEqual(new["packet"]["candidate"], updated)
        self.assertIn("27 元", new["preview"]["html"])
        self.assertNotEqual(old["preview"], new["preview"])
        with self.assertRaises(ValueError):
            self.reply(old)
        self.assertFalse(self.info()["delivery"]["customer_approved"])
        self.reply(new)
        self.assertTrue(self.info()["delivery"]["customer_approved"])
        with self.assertRaises(ValueError):
            self.reply(new)
        self.act(self.owner, "finish")
        self.assertEqual(self.info()["phase"], "finished")
        self.assertTrue(self.api(self.client, "view")["delivery"]["archived"])

    def test_design_review_tracks_candidate_and_survives_new_rule(self):
        key = self.draft()
        self.begin(key, self.approve(key, "same_day"))
        images = [dict(name=n, data=PIXEL) for n in ("design.png", "actual.png")]
        change = dict(images=images, point=[35.2, 41], body="调整试算行距")
        with self.assertRaises(PermissionError):
            self.act(self.dev, "design", **change)
        with self.assertRaises(ValueError):
            self.act(self.design, "design", **{**change, "point": [-7, 1]})
        self.act(self.design, "design", **change)
        row = self.api(self.design, "view")["design"][0]
        self.assertEqual(row["point"], change["point"])
        self.assertEqual(len(self.act(self.design, "images", id=row["id"])["images"]), 2)
        with self.assertRaises(PermissionError):
            self.api(self.client, "images", id=row["id"])
        self.implement("same_day")
        self.assertEqual(self.info()["phase"], "design")
        with self.assertRaises(PermissionError):
            self.act(self.qa, "resolve", id=row["id"], body="代为复核")
        self.act(self.design, "resolve", id=row["id"], body="确认 360px 和桌面版试算行距")
        self.assertEqual(self.info()["phase"], "acceptance")
        self.act(self.product, "revise", body="改选计费规则")
        new = self.api(self.product, "view")["board"]["drafts"][0]["id"]
        self.begin(new, self.approve(new, "next_day"))
        self.implement("next_day")
        self.assertEqual(self.info()["phase"], "design")
        revised = self.api(self.design, "view")["design"][0]
        self.assertEqual(revised["body"], row["body"])
        self.act(self.design, "resolve", id=revised["id"], body="新版本界面复核")
        self.assertEqual(self.info()["phase"], "acceptance")

    def test_project_scope_single_use_renew_revoke_and_expiry(self):
        self.assertEqual(len(self.api(self.owner, "home")["projects"]), 2)
        for user in (self.product, self.dev, self.client, self.qa):
            self.assertEqual(len(self.api(user, "home")["projects"]), 1)
            with self.assertRaises(PermissionError):
                self.api(user, "view", project=self.other)
            with self.assertRaises(PermissionError):
                self.api(user, "invite", name="x", role="lead")
        with self.assertRaises(PermissionError):
            self.api(self.client, "materials")
        link = self.api(self.owner, "invite", role="qa", name="临时验收员")["link"]
        with (
            patch("repo_agency.hub.time.time", return_value=time.time() + 1801),
            self.assertRaises(PermissionError),
        ):
            self.connect(link)
        mid = self.who(self.qa)
        link = self.api(self.owner, "renew", id=mid)["link"]
        with self.assertRaises(PermissionError):
            self.api(self.qa, "view")
        new = self.connect(link)
        with self.assertRaises(PermissionError):
            self.connect(link)
        self.api(self.owner, "revoke", id=mid)
        with self.assertRaises(PermissionError):
            self.api(new, "view")
        with (
            patch("repo_agency.hub.time.time", return_value=time.time() + hub.ABSOLUTE_LIFETIME + 1),
            self.assertRaises(PermissionError),
        ):
            self.api(self.dev, "home")

    def test_targeted_work_and_unknown_cost_not_zero(self):
        self.act(self.owner, "assign", lane="qa", to=self.who(self.qa))
        key = self.draft()
        self.begin(key, self.approve(key, "same_day"))
        self.implement("same_day")
        backup = self.invite("qa", "其他验收员")
        self.assertFalse(self.api(backup, "home")["projects"][0]["mine"])
        self.assertTrue(self.api(self.qa, "home")["projects"][0]["mine"])
        with self.assertRaises(PermissionError):
            self.act(backup, "verify", index=1, actual="30 元", outcome="pass", evidence="核查实测金额")
        self.act(self.owner, "comment", to=self.who(self.qa), body="请检查特殊账期")
        self.assertTrue(self.api(self.qa, "home")["projects"][0]["alerts"])
        self.assertFalse(self.api(backup, "home")["projects"][0]["alerts"])
        self.act(self.qa, "seen")
        self.assertFalse(self.api(self.qa, "home")["projects"][0]["alerts"])
        row = dict(
            role="tester",
            runtime="native",
            model="",
            status="success",
            tokens=20,
            estimated=True,
            cost_usd=None,
            cost_estimated=False,
            duration_ms=14,
            jobs=1,
        )
        project.write(
            self.root, f"{scheduling.USAGE}/{self.info()['iteration']}.json", project.encode([row])
        )
        usage = self.api(self.owner, "home")["projects"][0]["usage"]
        self.assertIsNone(usage["cost_usd"])
        self.assertEqual(usage["unknown_cost_calls"], 1)
        self.assertIsNone(self.api(self.qa, "home")["projects"][0]["usage"])

    def test_restart_preserves_assignments_without_reusing_sessions(self):
        mid = self.who(self.qa)
        self.act(self.owner, "assign", lane="qa", to=mid)
        old = self.hub
        self.hub = hub.Hub([self.root])
        owner = self.connect(self.hub.invite("owner"))
        with self.assertRaises(PermissionError):
            self.api(self.qa, "home")
        link = self.api(owner, "renew", id=mid)["link"]
        replacement = self.connect(link)
        self.assertEqual(self.api(replacement, "view")["board"]["assigned"]["qa"]["id"], mid)
        with self.assertRaises(PermissionError):
            old.route(self.qa, dict(op="home"))
        self.api(owner, "revoke", id=mid)
        self.assertNotIn("qa", self.api(owner, "view")["board"]["assigned"])
        for secret in (link.split("=")[1], self.qa, replacement):
            self.assertNotIn(secret, project.safe(self.root, hub.MEMBERS).read_text())

    def test_qa_rerun_whitelist_recheck_and_dev_rework(self):
        checks = {"billing": [sys.executable, "-B", "verify.py"]}
        settings = project.read(self.root, project.CONFIG)
        settings["checks"] = checks
        project.write(self.root, project.CONFIG, project.encode(settings))
        key = self.draft()
        self.begin(key, self.approve(key, "same_day"))
        self.implement("same_day")
        self.accept([30, 3])
        with self.assertRaises(PermissionError):
            self.act(self.qa, "rerun", name="billing")
        self.hub.execution = {"qa_checks": True, "checks": checks}
        self.assertEqual(self.api(self.qa, "view")["rerun"], ["billing"])
        with self.assertRaises(ValueError):
            self.act(self.qa, "rerun", name="arbitrary")
        with self.assertRaises(PermissionError):
            self.act(self.dev, "rerun", name="billing")
        self.hub.execution["checks"] = {}
        with self.assertRaises(ValueError):
            self.act(self.qa, "rerun", name="billing")
        self.hub.execution["checks"] = checks
        self.act(self.qa, "rerun", name="billing")
        until = time.monotonic() + 30
        while time.monotonic() < until:
            events = self.api(self.qa, "view")["board"]["events"]
            if events[-1]["body"] == "复验 billing · 通过":
                break
            time.sleep(0.05)
        else:
            self.fail(str(events[-1]))
        self.assertEqual(self.info()["delivery"]["passed"], 0)
        self.accept([30, 3])
        doc = self.publish([30, 3])
        tid = next(iter(self.info()["tasks"]))
        with self.assertRaises(PermissionError):
            self.act(self.qa, "reopen", id=tid, body="越权重开")
        self.act(self.dev, "reopen", id=tid, body="更正日期")
        self.assertEqual(self.info()["phase"], "build")
        self.assertIsNone(self.api(self.client, "view")["delivery"])
        with self.assertRaises(ValueError):
            self.reply(doc)
