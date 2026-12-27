"""A GitHub test merge still includes the earlier promises of the open PR."""

import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools import iteration as gate
from tools import regression


class IterationHistory(unittest.TestCase):
    def git(self, *args):
        command = [
            "git",
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
        ]
        return subprocess.check_output([*command, *args], cwd=self.root, text=True).strip()

    def commit(self, note):
        self.git("add", ".")
        self.git("commit", "-qm", note)

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q", "-b", "stable")
        (self.root / "tests").mkdir()
        (self.root / "tests/__init__.py").touch()
        self.commit("Base with no new obligations")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-qb", "candidate")
        self.doc = self.root / gate.DIRECTORY / "0001-trial.json"
        self.proof = self.root / "quality/evidence/first.json"
        self.hub = self.root / "tools/outcomes.py"
        self.check = self.root / "tests/test_archive.py"
        for path in (self.doc, self.proof, self.hub):
            path.parent.mkdir(parents=True)
        self.input = {"cases": {"U02": {"recover": {"unchanged": True}, "priority": "P0"}}}
        self.doc.write_text(json.dumps(self.input))
        self.proof.write_text('{"observed": false}')
        self.hub.write_text('raise RuntimeError()\nUI_PATHS = {"hub": {"archive"}}\n')
        self.check.write_text("class Archive:\n    def test_archive(self):\n        self.assertTrue(same)\n")
        self.commit("Promise to preserve archives")
        self.candidate = self.git("rev-parse", "HEAD")

    def verify(self, ui=None):
        workflows = {"hub": {"archive"}} if ui is None else ui
        with patch.object(gate, "ROOT", self.root):
            tests = gate.in_flight(self.base, gate.contracts(), workflows)
            regression.compare(self.root, self.base, "", workflows, tests)

    def test_scope_is_pinned_on_the_topic_branch_and_its_merge_then_can_be_restored(self):
        self.verify()
        self.doc.write_text(json.dumps(self.input, indent=4))
        self.verify()
        self.doc.write_text('{"cases":{"U02":{"priority":"P2"}}}')
        with self.assertRaisesRegex(ValueError, "0001-trial"):
            self.verify()
        self.commit("Drop the recovery condition")
        with self.assertRaisesRegex(ValueError, "0001-trial"):
            self.verify()
        self.git("checkout", "-q", "stable")
        self.git("merge", "-q", "--no-ff", "candidate", "-m", "Pull request test merge")
        with self.assertRaisesRegex(ValueError, "0001-trial"):
            self.verify()
        self.doc.write_text(json.dumps(self.input))
        self.doc.with_name("0002-more.json").write_text('{"cases":{"U03":{}}}')
        self.commit("Restore the initial obligation and append another one")
        self.verify()
        self.doc.unlink()
        with self.assertRaisesRegex(ValueError, "0001-trial"):
            self.verify()

    def test_all_committed_measurements_survive_an_extended_run(self):
        original = self.proof.read_bytes()
        self.proof.unlink()
        with self.assertRaisesRegex(ValueError, "first.json"):
            self.verify()
        self.proof.write_text('{"observed": true}')
        self.commit("Record more observations")
        with self.assertRaisesRegex(ValueError, "first.json"):
            self.verify()
        self.proof.with_name("initial.json").write_bytes(original)
        self.commit("Preserve the initial run alongside the new one")
        self.verify()
        self.proof.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "first.json"):
            self.verify()

    def test_new_browser_steps_and_assertions_are_protected_before_merge(self):
        self.hub.write_text("UI_PATHS = {}\n")
        self.commit("Remove a browser workflow")
        with self.assertRaisesRegex(ValueError, "archive"):
            self.verify({})
        self.git("checkout", self.candidate, "--", "tools/outcomes.py")
        self.check.write_text("class Archive:\n    def test_archive(self):\n        pass\n")
        with self.assertRaisesRegex(ValueError, "test_archive"):
            self.verify()
        self.check.unlink()
        self.commit("Drop the archive test")
        with self.assertRaisesRegex(ValueError, "test_archive"):
            self.verify()
        self.git("checkout", self.candidate, "--", "tests")
        self.verify({"hub": {"archive", "new"}})
