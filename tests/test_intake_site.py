"""Exercise the same browser code that builds briefs, then import them into the workbench."""

import base64
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from repo_agency import materials, roles

SITE = Path(__file__).resolve().parents[1] / "website"
NODE = shutil.which("node")
DRIVER = """
const fs = require("fs"), vm = require("vm");
const ctx = vm.createContext({}, {codeGeneration: {strings: false, wasm: false}});
for (const name of ["rules.js","router.js","intake.js"])
  vm.runInContext(fs.readFileSync(name,"utf8"),ctx,{filename:name});
const brief = vm.runInContext("requestBrief",ctx);
const inputs = JSON.parse(fs.readFileSync(0,"utf8"));
const results = inputs.map(function(row) {
  const file = brief.build(row, row.english);
  if (!file.markdown) return file;
  const route = ctx.previewRoute(row.goal);
  const reviews = ctx.previewReviews(route.hits,brief.rows(row.checks));
  return { ...file, reviews, writers: ctx.suggestTasks(route.hits), fields: brief.suggest(file.markdown),
           fromNotes: brief.suggest(row.source) };
});
process.stdout.write(JSON.stringify(results));
"""


@unittest.skipUnless(NODE, "browser brief tests require Node.js")
class IntakeSiteTests(unittest.TestCase):
    @staticmethod
    def build(*entries):
        default = dict(goal="调整结果", checks="显示金额", questions="", source="", include=False)
        result = subprocess.run(
            [NODE, "-e", DRIVER],
            cwd=SITE,
            input=json.dumps([{**default, **entry} for entry in entries]).encode(),
            timeout=20,
            check=True,
            stdout=subprocess.PIPE,
        )
        return json.loads(result.stdout)

    def test_notes_require_opt_in_and_never_add_criteria(self):
        source = "private-34\n~~~\n# 标题\n- [x] 不应进入条件\n```\n## 验收条件\n- 不应自动采纳"
        questions = "[x] 要退款吗？\n- 换行测试"
        checks = ["月差价 90 元，6 月 21 日应补 30 元。", "6 月 30 日应补 3 元。"]
        records = self.build(
            *(
                dict(
                    source=source, questions=questions, checks="\n".join(checks), english=en, include=share
                )
                for en in [False, True]
                for share in [False, True]
            )
        )
        with tempfile.TemporaryDirectory() as directory:
            for i, result in enumerate(records):
                text = result["markdown"]
                self.assertEqual("private-34" in text, bool(i % 2))
                self.assertIn("要退款吗", text)
                self.assertEqual(result["fields"]["questions"], questions.splitlines())
                self.assertEqual(result["fields"]["checks"], checks)
                upload = {"name": "requirement.md", "data": base64.b64encode(text.encode()).decode()}
                batch = materials.Batch().collect(Path(directory), [], [upload])
                self.assertEqual(batch.suggest(), {"title": "调整结果", "criteria": checks})
                self.assertFalse(batch.files[0]["truncated"])

    def test_extraction_keeps_questions_separate(self):
        source = "备注\n## 目标\n订单导出\n## 验收条件\n- 脱敏\n- 脱敏\n- 已禁用？\n- [ ] 可下载\n## 其他\n- 私人备忘"
        result = self.build(dict(source=source))[0]
        self.assertEqual(
            result["fromNotes"], dict(goal="订单导出", checks=["脱敏", "可下载"], questions=["已禁用？"])
        )

    def test_extracts_billing_statements_without_turning_questions_into_rules(self):
        notes = "小林：订阅升级按剩余天数补差价。\n客户：6 月 21 日升级按十天，算 30 元；30 号只算一天，收 3 元。\n产品：降级能退吗？"
        answers = self.build(
            dict(source=notes),
            dict(
                source="Product: Adjust billing\nClient: A June 21 upgrade costs $30; a June 30 upgrade costs $3\nQA: Refund $3?"
            ),
            dict(
                source="调整计费\n客服：可能 6 月 21 日补 40 元。\n用户：月末升级应收 30 元吗？\n~~~\n6月21日应补99元。\n~~~"
            ),
        )
        self.assertEqual(
            answers[0]["fromNotes"],
            {
                "goal": "订阅升级按剩余天数补差价。",
                "checks": ["6 月 21 日升级按十天，算 30 元", "6 月 30 号只算一天，收 3 元"],
                "questions": ["降级能退吗？"],
            },
        )
        self.assertEqual(
            answers[1]["fromNotes"]["checks"], ["A June 21 upgrade costs $30", "a June 30 upgrade costs $3"]
        )
        self.assertEqual(answers[2]["fromNotes"]["checks"], [])

    def test_all_questions_reach_workbench_and_duplicate_sources_remain_traceable(self):
        from repo_agency import requirements

        results = self.build(
            *(dict(questions="\n".join(f"是否允许第 {i} 项？" for i in range(n))) for n in (12, 13, 257))
        )
        for n, result in zip((12, 13), results):
            source = result["markdown"]
            files = [
                {"name": "brief.md", "text": source},
                {"name": "notes.md", "text": "问：是否允许第 0 项？"},
            ]
            questions = requirements.suggest("调整结果", ["显示金额"], files)
            self.assertEqual(len(questions), n)
            self.assertEqual(len(questions[0]["sources"]), 2)
            self.assertEqual(questions[-1]["question"], f"是否允许第 {n - 1} 项？")
        self.assertEqual(results[2]["field"], "questions")

    def test_rejects_truncation_and_unsafe_markup(self):
        bad = [
            dict(goal="字" * 121),
            dict(goal="# 标题"),
            dict(checks="\n".join(map(str, range(13)))),
            dict(checks="同一行\n同一行"),
            dict(checks="字" * 601),
            dict(checks="[ ] 已测试"),
            dict(questions="<img src=x>"),
            dict(checks="![img](https://example.org)"),
            dict(source="a" * 16000, include=True),
            dict(questions="q\n" * 50000),
        ]
        for result in self.build(*bad):
            self.assertIn("reason", result)
            self.assertNotIn("markdown", result)

    def test_linked_preview_routes_criteria_to_reviewers_without_more_writers(self):
        checks = ["其他租户无法读取退款记录", "键盘焦点可见", "退款按分计算", "API", "key"]
        result = self.build(dict(checks="\n".join(checks), questions="模型评测？", source="发布流水线"))[0]
        found = {r["id"]: r["indices"] for r in result["reviews"]}
        reference = roles.route("调整结果", [], roles.default_rules(), criteria=checks)
        self.assertEqual(found, {r["id"]: r["criteria"] for r in reference})
        self.assertEqual(found["billing"], [1, 3])
        self.assertNotIn("model-quality", found)
        self.assertEqual([t["role"] for t in result["writers"]], ["engineering-minimal-change-engineer"])
