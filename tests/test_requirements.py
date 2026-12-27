"""Decision and measurement counterexamples from the v2.5.0 release review."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from repo_agency import dashboard, delivery, iteration as it, materials, project, requirements as req, team
from tests.test_workflow import ProjectCase

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "subscription"


class Decisions(unittest.TestCase):
    def test_open_and_required_questions_distinct_no_truncation_no_source_leak(self):
        f = {
            "name": "orders.md",
            "text": "## Open questions\n"
            + "\n".join(f"- Q: What about {i}?" for i in range(1, 14))
            + "\n~~~text\n- Q: private\n~~~",
        }
        extra = {
            "name": "note.md",
            "text": "- 问：What about 2?\n- 问：[关键][替换:1] 采用什么登录？ | 邮箱登录 | 手机登录",
        }
        questions = req.suggest("登录", ["旧版"], [f, extra])
        self.assertEqual(len(questions), 14)
        self.assertEqual(len(questions[1]["sources"]), 2)
        self.assertEqual(questions[12]["question"], "What about 13?")
        last = questions[-1]
        self.assertTrue(last["required"])
        for response in (
            [],
            [dict(id=last["id"], optional=True)],
            [dict(id=last["id"], answer="自定义")],
            [dict(id=last["id"], answer="手机登录", replaces=[])],
        ):
            with self.subTest(response=response), self.assertRaises(ValueError):
                req.resolve("登录", ["旧版"], response, [f, extra])
        resolved, c = req.resolve("登录", ["旧版"], [dict(id=last["id"], answer="手机登录")], [f, extra])
        self.assertEqual(resolved, ["手机登录"])
        self.assertEqual(c["original"], ["旧版"])
        self.assertTrue(c["decisions"][0]["optional"])
        self.assertNotIn("private", str(c))
        self.assertEqual(req.resolve("登录", ["旧版"], c["decisions"], [f, extra]), (resolved, c))

    def test_numeric_incompatibility_and_explicit_replacements(self):
        criteria = ["金额 27 元", "金额 30 元", "展示小数"]
        (q,) = req.suggest("报价", criteria)
        self.assertEqual(q["replaces"], [1, 2])
        with self.assertRaises(ValueError):
            req.resolve("报价", criteria)
        result, _ = req.resolve("报价", criteria, [{"id": q["id"], "answer": "1"}])
        self.assertEqual(result, ["展示小数", "金额 27 元"])
        d = dict(id="manual:1", question="导出渠道", replaces=[1])
        with self.assertRaises(ValueError):
            req.resolve("导出", ["导出为 PDF"], [d])
        updated = {**d, "answer": "导出为 CSV"}
        self.assertEqual(req.resolve("导出", ["导出为 PDF"], [updated])[0], ["导出为 CSV"])
        self.assertEqual(req.resolve("导出", ["导出为 PDF"], [{**d, "optional": True}])[0], ["导出为 PDF"])
        for items in (
            [d, d],
            [{**d, "replaces": [True]}],
            [dict(id="q:deleted", answer="x")],
            [{**d, "question": "\n"}],
            [dict(id="manual:1", question="x", optional=1)],
        ):
            with self.subTest(items=items), self.assertRaises(ValueError):
                req.resolve("导出", ["导出为 PDF"], items)

    def test_english_calendar_amounts_are_derived_not_constants(self):
        items = ["July 17 same day charge $60", "Display explanatory tooltip"]
        files = [{"name": "spec.md", "text": "Monthly difference $124, next day billing."}]
        c, contract = req.resolve(
            "Subscription upgrade", items, [dict(id="billing-start", answer="next_day")], files
        )
        self.assertEqual(c[0], items[1])
        self.assertIn("July 17", c[1])
        self.assertIn("July 31", c[2])
        self.assertEqual(
            [(s["value"], s["unit"]) for s in contract["specs"]], [("56", "USD"), ("0", "USD")]
        )

    def test_legacy_ledger_and_updated_customer_copy(self):
        s = {"criteria": ["6 月 21 日升级应收 30 元"]}
        current = {"rows": [{"actual": "实收 30 元"}]}
        with self.assertRaises(ValueError):
            req.check_record(s, dict(index=1, outcome="pass", actual="实际收取 27 元"), current)
        with self.assertRaises(ValueError):
            req.check_packet(s, dict(items=[dict(index=1, result="27 元")]), current)

    def test_measurement_file_is_bounded_and_unambiguous(self):
        specs = req.resolve("性能", ["请求 p95 <= 200 ms"])[1]["specs"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "metrics"
            row = {"index": 1, "value": 200, "unit": "ms"}
            for bad in [
                "[]",
                "{}",
                json.dumps([row] * 2),
                json.dumps([{**row, "index": True}]),
                json.dumps([{**row, "value": "NaN"}]),
                json.dumps([{**row, "comment": "never store"}]),
                '[{"index":1,"value":99,"value":102,"unit":"ms"}]',
                "x" * 65537,
            ]:
                path.write_text(bad)
                with self.assertRaises(ValueError):
                    req._metrics(path, specs)
            for data, expected in [
                (row, True),
                ({**row, "unit": "s"}, False),
                ({**row, "value": "200.01"}, False),
            ]:
                path.write_text(json.dumps([data]))
                self.assertEqual(req._metrics(path, specs)[0]["ok"], expected)
            if os.name != "nt":
                link = path.with_suffix(".link")
                link.symlink_to(path)
                with self.assertRaises(ValueError):
                    req._metrics(link, specs)


class Billing(ProjectCase):
    def setUp(self):
        super().setUp()
        shutil.copytree(SAMPLE, self.root, dirs_exist_ok=True)
        project.install(self.root, [])
        self.files = ["需求单.md", "报价表.csv"]
        self.batch = materials.Batch().collect(self.root, self.files, [])
        self.data = self.batch.suggest()
        self.criteria = self.data["criteria"]
        self.title = self.data["title"]

    def test_two_source_conflict_requires_resolution_before_any_task(self):
        dr = materials.Drafts()
        draft = dr.handle(self.root, dict(action="add", paths=self.files))
        source = dict(
            action="preview",
            request=self.title,
            criteria=self.criteria,
            materials=draft["draft"],
            paths=["billing.py"],
        )
        with self.assertRaisesRegex(ValueError, "关键问题"):
            dashboard.work_request(self.root, source, dr)
        self.assertFalse((self.root / it.ACTIVE).exists())
        with self.assertRaises(ValueError):
            it.start(
                self.root,
                self.title,
                [],
                [],
                self.criteria,
                attachments=self.batch,
                decisions=[dict(id="billing-start", optional=True)],
            )
        self.assertFalse((self.root / it.ACTIVE).exists())
        same, other = (
            {"decisions": [dict(id="billing-start", answer=a)]} for a in ["same_day", "next_day"]
        )
        original = dashboard.work_request(self.root, {**source, **same}, dr)
        data = {**source, **other, "action": "create"}
        with self.assertRaisesRegex(ValueError, "重新预览"):
            dashboard.work_request(self.root, {**data, "preview": original["preview"]}, dr)
        revised = dashboard.work_request(self.root, {**source, **other}, dr)
        self.assertTrue(revised["acceptance"])
        self.assertNotEqual(revised["preview"], original["preview"])
        dashboard.work_request(self.root, {**data, "preview": revised["preview"]}, dr)
        state = it.load(self.root)
        self.assertEqual(state["criteria"], revised["criteria"])
        self.assertEqual(len(state["criteria"]), 2)
        brief = team.brief(self.root, state, it.plan(self.root, state), state["tasks"][0]["id"])
        self.assertIn("27 元", brief)
        self.assertNotIn("收 30 元", brief)
        self.assertNotIn("升级当天收差价吗", brief)

    def _build(self, choice):
        s = it.start(
            self.root,
            self.title,
            [],
            [],
            self.criteria,
            attachments=self.batch,
            decisions=[dict(id="billing-start", answer=choice)],
        )
        p = it.plan(self.root, s)
        it.record(s, p, "build", "writer", "设置升级计费规则")
        for r in p["reviews"]:
            it.record(s, p, r, "reviewer", "核对了升级日和月底的边界", p["candidate"])
        return s

    def _act(self, action, **data):
        with project.lock(self.root):
            now = delivery.manage(self.root, "show", {})
            return delivery.manage(self.root, action, {"at": now["at"], **data})

    def _record(self, i, actual):
        return self._act("record", index=i, actual=actual, by="QA", evidence="核对日费明细", outcome="pass")

    def test_smoke_check_and_manual_pass_cannot_substitute_for_measurement(self):
        (self.root / "billing.py").write_text("def charge(day): return 3*(30-day)\n")
        s = it.start(self.root, "订阅升级", [], [], ["6 月 21 日升级应收 30 元"])
        p = it.plan(self.root, s)
        it.record(s, p, "build", "dev", "实现 charge 函数")
        for role in p["reviews"]:
            it.record(s, p, role, "review", "复核了函数调用", p["candidate"])
        cmd = [sys.executable, "-B", "-c", "from billing import charge; assert isinstance(charge(21),int)"]
        self.assertEqual(it.verify(self.root, s, "smoke", cmd, 10)["outcome"], "pass")
        before = (self.root / it.ACTIVE).read_bytes()
        for value in ("页面收取 27 元", "页面收取 30 元"):
            with self.assertRaisesRegex(ValueError, "实测"):
                self._record(1, value)
        self.assertEqual((self.root / it.ACTIVE).read_bytes(), before)
        with self.assertRaises(ValueError):
            it.close(self.root, s, p)
        probe = cmd[:-1] + [
            cmd[-1]
            + "; import os,json; json.dump([dict(index=1,unit='CNY',value=charge(21))],open(os.environ['REPO_AGENCY_RESULTS'],'w'))"
        ]
        event = it.verify(self.root, s, "charge", probe, 10)
        self.assertEqual(event["exit"], 0)
        self.assertEqual(event["outcome"], "fail")
        self.assertEqual(event["measurements"], [dict(index=1, unit="CNY", value="27", ok=False)])
        with self.assertRaises(ValueError):
            self._record(1, "30 元")

    def test_both_decisions_and_customer_claims_and_superseded_evidence(self):
        for answer, expected in [("same_day", ["30", "3"]), ("next_day", ["27", "0"])]:
            with self.subTest(answer=answer):
                subprocess.run([sys.executable, "-B", "set_policy.py", answer], cwd=self.root, check=True)
                s = self._build(answer)
                event = it.verify(self.root, s, "billing", [sys.executable, "-B", "verify.py"], 10)
                self.assertEqual(event["outcome"], "pass")
                state = it.overview(s, it.plan(self.root, s))
                rows = state["delivery"]["rows"]
                self.assertEqual([x["spec"]["value"] for x in rows], expected)
                self.assertEqual([x["measurement"]["value"] for x in rows], expected)
                self.assertEqual(rows[0]["measurement"]["candidate"], state["candidate"])
                self.assertEqual(rows[0]["measurement"]["command_digest"], event["command_digest"])
                for report in ("42 元", "10 USD", "确认差价", expected[0] + " 元，实收 29 元"):
                    with self.assertRaises(ValueError):
                        self._record(1, report)
                for i, amount in enumerate(expected, 1):
                    self._record(i, f"实收 {amount}.00 元")
                item = dict(index=1, text="月中升级", result="42 元")
                with self.assertRaises(ValueError):
                    self._act("share", title="订阅变更", items=[item])
                self._act("share", title="订阅变更", items=[{**item, "result": expected[0] + " CNY"}])
                state = it.load(self.root)
                it.verify(
                    self.root,
                    state,
                    "billing",
                    [sys.executable, "-B", "-c", "assert True"],
                    10,
                    replace=True,
                )
                with self.assertRaises(ValueError):
                    self._record(1, expected[0] + " 元")
                it.close(self.root, state, it.plan(self.root, state), "结束隔离样例")

    def test_wrong_rule_and_stale_preview_cannot_pass(self):
        s = self._build("next_day")
        event = it.verify(self.root, s, "billing", [sys.executable, "-B", "verify.py"], 10)
        self.assertEqual(event["exit"], 0)
        self.assertEqual(event["outcome"], "fail")
        self.assertEqual([r["value"] for r in event["measurements"]], ["30", "3"])
        (self.root / "index.html").write_text("stale")
        self.assertNotEqual(
            subprocess.run([sys.executable, "-B", "verify.py"], cwd=self.root).returncode, 0
        )
        row = it.overview(s, it.plan(self.root, s))["delivery"]["rows"][0]
        self.assertIsNone(row["measurement"])
