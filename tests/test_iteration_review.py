"""A readable review must expose failures and missing evidence without executing sample input."""

import base64
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import iteration, outcomes, review


class ReviewView(unittest.TestCase):
    def test_an_interrupted_run_never_hides_unobserved_cases(self):
        page = review.render({}, False)
        self.assertIn("尚未取得完整证据", page)
        self.assertNotIn("自动验收通过", page)
        self.assertEqual(page.count('data-issue="1">'), len(iteration.catalog(iteration.contracts())))
        self.assertEqual(page.count('class="obligation"'), 14)
        self.assertIn("未运行", page)
        self.assertIn("待核对", page)

    def test_script_is_offline_and_samples_cannot_become_markup(self):
        bad = "</pre><script>bad()</script>"
        unsent = {"input": {"new": bad}, "failures": ["error"]}
        item = {"challenge": {"observations": {"N01": unsent}}, "tests": {"failed": [bad]}}
        page = review.render(item, False)
        self.assertIn("&lt;/pre&gt;&lt;script&gt;bad()", page)
        self.assertNotIn(bad, page)
        self.assertEqual(page.count("<script>"), 1)
        code = re.search("<script>(.*?)</script>", page, re.DOTALL)[1]
        self.assertIn("'sha256-" + base64.b64encode(sha256(code.encode()).digest()).decode() + "'", page)
        self.assertNotIn('src="http', page)
        self.assertIn("default-src 'none'", page)

    def test_old_observed_discrepancies_appear_next_to_new_results_and_expectations(self):
        case = iteration.catalog(iteration.contracts())["N01"]
        old = iteration.read(iteration.ROOT / "quality/evidence/v3.0.0.json")["observations"]
        current = {"N01": dict(input=old["N01"]["input"], actual=case["expect"], failures=[])}
        run = {"outcomes": {"N01": {"state": "passed"}}}
        page = review.record("N01", case, run, old, current, True)
        self.assertIn('data-issue="0"', page)
        self.assertIn("错价仍可归档</th><td>是</td><td>否</td><td>否</td>", page)
        self.assertIn("使用微信或支付宝支付", page)
        run["outcomes"]["N01"].update(state="failed", evidence=["tools/check_hub.py"])
        page = review.record("N01", case, run, old, current, True)
        self.assertIn('data-issue="1"', page)
        self.assertIn("tools/check_hub.py", page)
        current["N01"]["input"] = {"other": True}
        self.assertIn("缺少同输入对照", review.record("N01", case, run, old, current, True))

    def test_summary_without_artifact_verification_is_never_marked_complete(self):
        data = {
            "mode": "full",
            "ok": True,
            "source": {"commit": "abc", "dirty": False},
            "comparison": {"commit": "def", "cases": []},
            "tests": {"all_tests": True},
            "limits": outcomes.LIMITS,
        }
        with TemporaryDirectory() as tmp, patch.object(outcomes, "REPORT", Path(tmp) / "outcomes.json"):
            outcomes.write_summary(data)
            self.assertIn(
                "尚未取得完整证据", outcomes.REPORT.with_suffix(".html").read_text(encoding="utf-8")
            )
            self.assertIn(
                "未取得完整交付证据", outcomes.REPORT.with_suffix(".md").read_text(encoding="utf-8")
            )
