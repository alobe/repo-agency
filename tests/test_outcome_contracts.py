"""Behavioral regressions found while exercising the v3.0.0 package."""

import unittest

from repo_agency import requirements as rules


class AmountContract(unittest.TestCase):
    def test_sentence_context_and_amount_bounds_have_distinct_meanings(self):
        for label in [
            "使用微信或支付宝支付，6 月 21 日升级应收 30 元",
            "截至6月21日，升级应收30元",
            "应补 30 元，汇总至月末账单",
            "6 月 21 日至 30 日，应付 ￥３０",
            "方案 A 或 B，选择 1 至 4 人时应收 30 元",
            "付款后 3 至 5 天，退回 30 元",
            "From June 1 to June 12, charge CNY 30",
            "发至财务或人事，金额等于 30 元",
        ]:
            with self.subTest(label=label):
                _, contract = rules.resolve("试算", [label])
                (spec,) = contract["specs"]
                self.assertEqual((spec["value"], spec["op"], spec["unit"]), ("30", "=", "CNY"))
                for actual in ("27 元", "30 USD", "30 元或 27 元"):
                    with self.assertRaisesRegex(ValueError, "一致"):
                        rules.check_record(
                            {"criteria": [label]},
                            dict(outcome="pass", index=1, actual=actual),
                            {"rows": [{}]},
                        )

    def test_never_certify_an_ambiguous_price_as_an_equality(self):
        for item in ("20 至 30 元", "20元或30元", "USD 10 to 15", "应付 10~15 元", "退 10 元，另收 20 元"):
            with self.subTest(item=item):
                with self.assertRaisesRegex(ValueError, "区间"):
                    rules.resolve("报价", [item])
        for label, op in (("应收 30 元以上", ">="), ("不得超过 30 元以内", "<="), ("应补至多 30 元", "<=")):
            self.assertEqual(rules.resolve("账单", [label])[1]["specs"][0]["op"], op)


class ScopeContract(unittest.TestCase):
    def test_replacement_keeps_independent_terms_and_questions(self):
        for timing in ("当天", "次日"):
            for topic in ("发送账单通知", "同步外部系统", "计费失败告警", "回写积分"):
                term = f"升级{timing}必须{topic}"
                question = f"升级{timing}{topic}失败应重试吗？"
                docs = [
                    dict(
                        name="plan.md",
                        text=f"月差价 90 元，次日计费\n- 问：[关键] {question} | 重试 | 不重试",
                    ),
                    dict(name="notes.txt", text=f"- 问：{question} | 重试 | 不重试"),
                ]
                criteria = ["升级当天计费，6 月 21 日收 30 元", term]
                with self.subTest(term=term):
                    billing, separate = rules.suggest("试算", criteria, docs)
                    self.assertEqual(billing["replaces"], [1])
                    self.assertEqual(separate["sources"], ["plan.md · 2", "notes.txt · 1"])
                    self.assertTrue(separate["required"])
                    decision = dict(id="billing-start", answer="next_day")
                    with self.assertRaisesRegex(ValueError, "重试"):
                        rules.resolve("试算", criteria, [decision], docs)
                    answer = dict(id=separate["id"], answer="重试")
                    resolved, contract = rules.resolve("试算", criteria, [decision, answer], docs)
                    self.assertIn(term, resolved)
                    self.assertIn("重试", resolved)
                    self.assertEqual([s["value"] for s in contract["specs"]], ["27", "0"])

    def test_same_day_event_does_not_create_a_billing_conflict(self):
        for title in ("升级当天发送账单通知", "同日发送邮件", "Same day billing notification failed"):
            conditions = [title, "升级次日开始计费"]
            self.assertEqual(rules.suggest("账单", conditions), [])

    def test_automatic_billing_replacement_requires_a_single_assertion(self):
        decision = [dict(id="billing-start", answer="next_day")]
        docs = [dict(name="quote", text="月差价 90 元，次日计费")]
        charge = "6 月 21 日升级当天应收 30 元"
        for extra in ("，另外发票当天寄出", "并通知客户", "（试用期除外）", "，前提是年付"):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "第 1 条.*分行"):
                rules.resolve("升级", [charge + extra], decision, docs)
        for text in ("6 月 21 日升级当天收 30 元", "6月21日升级当日收取30元", "6 月 21 日升级当天补缴 30 元"):
            values, rule = rules.resolve("升级", [text, "付款成功后开票"], decision, docs)
            self.assertIn("付款成功后开票", values)
            self.assertNotIn(text, values)
            self.assertEqual([s["value"] for s in rule["specs"]], ["27", "0"])
