"""The next iteration has to keep this iteration's checks, even outside the original matrix."""

from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from tools import regression


TEST = """class Case:
    def test_amount(self):
        self.assertEqual(30, value)
"""
UI = 'UI_PATHS = {"hub": {"accept", "transfer"}}'
BROWSER = {"hub": {"accept", "transfer"}}


class RegressionGuard(unittest.TestCase):
    def test_planning_reads_the_previous_commit_without_importing_test_code(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "tests/test_costs.py"
            path.parent.mkdir()
            original = "raise RuntimeError('must never be imported')\n" + TEST
            path.write_text(original, encoding="utf-8")

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

            git("init", "-q")
            git("add", "tests")
            git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                "commit",
                "-qm",
                "baseline",
            )
            base = git("rev-parse", "HEAD")

            regression.compare(root, base, UI, BROWSER)
            for change in (
                "",
                TEST.replace("test_amount", "test_another"),
                TEST.replace("self.assertEqual(30, value)", "pass"),
                TEST + TEST,
            ):
                path.write_text(change, encoding="utf-8")
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "test_amount"):
                    regression.compare(root, base, UI, BROWSER)

            path.write_text(TEST + TEST.replace("test_amount", "test_detail"), encoding="utf-8")
            regression.compare(root, base, UI, BROWSER)
            with self.assertRaisesRegex(ValueError, "transfer"):
                regression.compare(root, base, UI, {"hub": {"accept", "other"}})
            with self.assertRaisesRegex(ValueError, "transfer"):
                regression.compare(root, base, UI, {})
            regression.compare(root, base, UI, {"hub": {"accept", "transfer", "other"}})
            regression.compare(root, base, "# earlier version", BROWSER)

    def test_dropping_methods_at_discovery_or_replacing_them_keeps_the_gate_closed(self):
        expected = regression.inventory([("tests/test_costs.py", TEST)])
        self.assertEqual(expected, {"tests.test_costs.Case.test_amount": True})
        for found in ([], ["tests.test_costs.Case.test_new"]):
            with self.assertRaisesRegex(ValueError, "test_amount"):
                regression.require_discovery(expected, found)
        regression.require_discovery(expected, [*expected, "tests.test_costs.Case.test_new"])

    def test_existing_helpers_without_inline_asserts_remain_required(self):
        code = TEST.replace("self.assertEqual(30, value)", "self.compare()")
        for method in ("def", "async def"):
            rows = regression.inventory([("tests/test_costs.py", code.replace("def ", method + " "))])
            self.assertEqual(rows, {"tests.test_costs.Case.test_amount": False})
            regression.guard(rows, rows, UI, BROWSER)
            with self.assertRaisesRegex(ValueError, "test_amount"):
                regression.guard(rows, {}, UI, BROWSER)
