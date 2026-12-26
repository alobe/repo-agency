"""Decision evidence at manual, automated, task, gate and verification boundaries."""

import json
import shutil
import subprocess
import unittest
import sys
from unittest.mock import patch

from repo_agency import dispatch, evidence, iteration, workflow
from tests.test_workflow import ProjectCase


class EvidenceTests(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")

    def build(self, **opts):
        state = iteration.start(self.root, "edit", [], [], [], **opts)
        p = iteration.plan(self.root, state)
        self.role = next(iter(p["reviews"]))
        self.candidate = p["candidate"]
        self.call("record", "build", "--by", "Dev", "--note", "updated source.py")

    def review(self, note, *args, actor="reader", code=0):
        return self.call(
            "record", self.role, "--at", self.candidate, "--by", actor, "--note=" + note, *args, code=code
        )

    def test_manual_record_respects_negative_verdict_without_flag(self):
        self.build()
        result = self.review("Refund still duplicated at source.py:4\nVERDICT: CHANGES")
        self.assertEqual(result["reviews"][self.role], "changes")
        self.assertEqual(result["phase"], "build")
        self.assertIn("Refund still duplicated", self.call("handoff", raw=True))
        self.review("checked source.py", code=2)

    def test_manual_record_rejects_conflicts_or_no_evidence(self):
        self.build()
        self.review("checked source.py\nVERDICT: PASS", "--changes", code=2)
        for note in (
            "VERDICT: PASS",
            "VERDICT: CHANGES",
            "PASS",
            "---",
            "\u200b",
            "未验证",
            "无证据，也没测试",
            "测试全部跳过\nVERDICT: PASS",
            "not tested",
            "bug\nVERDICT: CHANGES\nVERDICT: PASS",
            "VERDICT: CHANGES\nplease fix",
            "VERDICT： CHANGES\nVERDICT: PASS",
            "N/A\nVERDICT: PASS",
        ):
            with self.subTest(note=note):
                self.review(note, code=2)
        self.assertEqual(self.call("status")["reviews"][self.role], "pending")
        self.assertEqual(self.review("source.py line 3 inspected\nVERDICT: PASS")["phase"], "verify")

    def test_automatic_requires_one_terminal_verdict_and_evidence(self):
        for text in (
            "未验证",
            "not tested.",
            "无证据，也没测试",
            "没有依据，也没有运行测试。",
            "未测试\n未验证",
            "所有测试用例均被跳过",
            "测试全都略过",
            "no evidence; not tested",
            "Not reviewed and not verified.",
            "All tests were skipped",
            "0 tests ran",
            "\u200b",
            "---",
            "VERDICT : CHANGES",
            "bad\nVe\u200brdiCt：CHANGES",
            "VERDICT: CHANGES",
            "VERDICT: PASS",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                dispatch.verdict(text + "\nVERDICT: PASS")
        self.assertEqual(dispatch.verdict("checked line 13\r\nVERDICT: PASS"), ("checked line 13", False))
        self.assertEqual(dispatch.verdict("无法验证\nVERDICT: CHANGES"), ("无法验证", True))
        for note in (
            "无证据表明存在错误",
            "No evidence of regressions",
            "checked line 9, browser not tested",
            "未测试，已核对 source.py 的回退逻辑。",
        ):
            with self.subTest(note=note):
                self.assertEqual(dispatch.verdict(note + "\nVERDICT: PASS"), (note, False))
        note = "无证据，也没测试"
        self.assertEqual(dispatch.verdict(note + "\nVERDICT: CHANGES"), (note, True))

    def test_automatic_writer_and_review_block_checks_on_bad_evidence(self):
        self.config(checks={"unit": [sys.executable, "-c", "assert 1"]})
        self.call("start", "edit")
        args = ("run", "all", "--runtime", "native", "--allow-write", "--run-checks", "--finish")
        with patch("repo_agency.native.delegate", return_value="\u200b"):
            self.call(*args, code=2)
        self.assertEqual(self.call("status")["build"], "pending")
        with patch(
            "repo_agency.native.delegate", side_effect=["updated source.py", "not tested\nVERDICT: PASS"]
        ):
            self.call(*args, code=2)
        state = iteration.load(self.root)
        self.assertEqual([e["kind"] for e in state["events"]], ["build"])
        self.assertEqual(self.call("status")["phase"], "review")
        self.assertEqual(self.call("history"), [])
        self.assertEqual(self.call("schedule")["usage"]["failures"], 2)

    def test_task_record_blocks_blank_implementation_evidence(self):
        self.call("start", "edit", "--path", "source.py")
        plan = self.call("plan")
        for actor, note in (("\u200b", "updated"), ("dev", "..."), ("dev", "failed\nVERDICT: CHANGES")):
            self.call(
                "task-record", "t1", "--by", actor, "--at", plan["candidate"], "--note=" + note, code=2
            )
        self.assertEqual(self.call("status")["tasks"], {"t1": "ready"})
        self.assertEqual(iteration.load(self.root)["events"], [])

    @unittest.skipUnless(shutil.which("git"), "requires Git")
    def test_false_report_does_not_integrate_worker_changes(self):
        def git(*args):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=Local",
                    "-c",
                    "user.email=test@example.invalid",
                    "-c",
                    "commit.gpgSign=false",
                    *args,
                ],
                cwd=self.root,
                check=True,
            )

        git("init", "-q")
        git("add", "source.py")
        git("commit", "-qm", "init")
        original = self.path.read_bytes()
        self.call("start", "edit", "--path", "source.py")
        self.call("plan")

        def invalid(runtime, prompt, cwd, **kwargs):
            self.assertNotEqual(cwd, self.root)
            (cwd / "source.py").write_text("pending")
            return "not tested"

        with patch("repo_agency.runtimes.run", side_effect=invalid) as worker:
            self.call("run", "all", "--runtime", "codex", "--allow-write", code=2)
        worker.assert_called_once()
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.call("status")["tasks"], {"t1": "ready"})

    def test_signoff_and_reviews_compare_normalized_contributors(self):
        workflow.manage(
            self.root,
            "save",
            {"id": "sign", "name": "Sign", "after": [{"name": "Release", "goal": "check"}]},
        )
        self.build(workflow="sign")
        aliases = ("ＤＥＶ", "d\u200bev", "Dev\ufe0f", "d\nev")
        for alias in aliases:
            self.review("line 2 checked", actor=alias, code=2)
        self.review("line 2 checked")
        self.call("verify", "--", sys.executable, "-B", "-c", "assert 1")
        gate = self.call("workflow", "brief")["at"]
        for alias in aliases:
            self.call("workflow", "approve", "--by", alias, "--note", "checked files", "--at", gate, code=2)
        for note in ("---", "pending\nVERDICT: CHANGES"):
            self.call("workflow", "approve", "--by", "reviewer", "--note=" + note, "--at", gate, code=2)
        self.assertEqual(self.call("status")["phase"], "approval")

    def test_all_skipped_or_empty_unittest_cannot_close(self):
        self.build()
        self.review("line 1 checked")

        def run(code):
            return self.call("verify", "--", sys.executable, "-B", "-m", "unittest", "discover", code=code)

        def update(source):
            (self.root / "test_example.py").write_text(source)
            self.candidate = self.call("record", "build", "--by", "Dev", "--note", "edited test")[
                "candidate"
            ]
            self.review("checked test contents")

        empty = run(1)
        self.assertEqual(empty["tests_run"], 0)
        source = "import unittest\nclass T(unittest.TestCase):\n @unittest.skip('private detail')\n def test_one(self):pass\n"
        update(source)
        skipped = run(1)
        self.assertEqual((skipped["exit"], skipped["tests_run"], skipped["tests_skipped"]), (0, 1, 1))
        self.assertEqual(skipped["outcome"], "fail")
        self.call("finish", code=2)
        for flags in (["-munittest"], ["-Bm", "unittest"], ["-Bmunittest"], ["-m", "unittest.__main__"]):
            with self.subTest(flags=flags):
                event = {}
                evidence.check([sys.executable, "-B", *flags], self.root, 15, event)
                self.assertEqual((event["exit"], event["tests_skipped"]), (0, 1))
                self.assertIn("note", event)
        update(source + " def test_two(self):self.assertTrue(True)\n")
        success = run(0)
        self.assertEqual((success["tests_run"], success["tests_skipped"]), (2, 1))
        self.assertNotIn("private detail", json.dumps(iteration.load(self.root)["events"]))
        self.assertEqual(self.call("finish")["phase"], "finished")

    def test_unittest_command_does_not_match_script_arguments(self):
        for prefix in (["script.py"], ["-B", "-c", "pass"], ["-cpass"], ["-m", "another"], ["--"]):
            with self.subTest(prefix=prefix):
                self.assertFalse(evidence._unittest([sys.executable, *prefix, "-m", "unittest"]))
