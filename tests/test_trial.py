"""Exercise first-run boundaries without writing to any caller's checkout."""

import io
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from repo_agency import harness, hub, project, trial
from tools import portable
from tests import test_hub


class IsolatedTrial(unittest.TestCase):
    def test_no_git_no_files_and_no_auto_setup_in_real_project(self):
        with TemporaryDirectory() as temp:
            parent = Path(temp) / "trials"
            with (
                patch.object(trial.shutil, "which", return_value=None),
                self.assertRaisesRegex(ValueError, "Git"),
            ):
                trial.create(parent)
            self.assertFalse(parent.exists())
        fixture = test_hub.SharedDelivery()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        key = fixture.draft()
        plan = fixture.approve(key, "next_day")
        self.assertEqual(plan["blockers"], ["git", "checks"])
        fixture.begin(key, plan)
        fixture.hub.execution = {"runtime": "native", "run_checks": False, "allow_write": True, "checks": {}}
        with self.assertRaisesRegex(ValueError, "Git"):
            fixture.act(fixture.owner, "run")
        with self.assertRaisesRegex(ValueError, "Git"):
            harness.run_plan(fixture.root, harness.inspect_plan(fixture.root)["at"], allow_write=True)
        self.assertIsNone(harness.status(fixture.root))
        self.assertFalse((fixture.root / ".git").exists())

    def test_template_allowlist_and_repository_identity_are_isolated(self):
        with TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            original = parent / "project"
            original.mkdir()
            (original / "local.secret").write_text("private", encoding="utf-8")
            with patch.dict(
                os.environ,
                GIT_DIR=str(original / ".git"),
                GIT_WORK_TREE=str(original),
                GIT_INDEX_FILE=str(original / "caller-index"),
            ):
                root = trial.create(parent)
            self.assertEqual([p.name for p in original.iterdir()], ["local.secret"])
            self.assertEqual(root.parent, parent)
            self.assertCountEqual(project.TRIAL_FILES, portable.SAMPLE_FILES)
            files = (
                subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().strip("\0").split("\0")
            )
            self.assertCountEqual(files, project.TRIAL_FILES)
            with zipfile.ZipFile(io.BytesIO((root / ".agency/agency.pyz").read_bytes())) as z:
                sample = {n.split("/")[-1] for n in z.namelist() if n.startswith("repo_agency/subscription/")}
                self.assertEqual(sample, set(project.TRIAL_FILES))
            # Reopening a directory through the ordinary hub confers no execution authority.
            room = hub.Hub([root])
            pid = next(iter(room.roots))
            session = room.connect(room.invite("owner").split("#join=")[1])["session"]
            view = room.route(session, dict(op="view", project=pid))
            self.assertIsNone(view["runtime"])
            self.assertNotIn("trial_paths", view)
            draft = view["board"]["drafts"][0]
            self.assertFalse(draft["approved"])

            def act(op, **data):
                stamp = room.route(session, dict(op="view", project=pid))["stamp"]
                return room.route(session, dict(op=op, project=pid, stamp=stamp, **data))

            act(
                "decide",
                id=draft["id"],
                request=draft["request"],
                criteria=draft["criteria"],
                decisions=[dict(id="billing-start", answer="next_day")],
            )
            fields = dict(id=draft["id"], paths=trial.PATHS)
            plan = act("plan", **fields)
            act("start", at=plan["at"], **fields)
            with self.assertRaises(PermissionError):
                act("run", runtime="trial", allow_write=True, run_checks=True)
            self.assertIsNone(harness.status(root))
