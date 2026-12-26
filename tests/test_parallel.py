"""Real CLI, Git worktrees and verification commands. Only model execution is mocked."""

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from repo_agency import cli, project, runtimes


RUN = (
    "run",
    "all",
    "--runtime",
    "codex",
    "--assign",
    "t2=claude",
    "--review-runtime",
    "dsh",
    "--jobs",
    "2",
    "--allow-write",
)
FINISH = ("--run-checks", "--finish")
ORIGINAL = {
    "auth.py": "AUTHORIZED = False\n",
    "billing.py": "SEATS = 0\n",
    "test_service.py": "from auth import AUTHORIZED\nfrom billing import SEATS\n",
}
OUTPUTS = {
    "t1": ("auth.py", "AUTHORIZED = True\n"),
    "t2": ("billing.py", "SEATS = 2\n"),
    "t3": ("test_service.py", ORIGINAL["test_service.py"] + "assert AUTHORIZED and SEATS == 2\n"),
}


@unittest.skipUnless(shutil.which("git"), "Git required for parallel tasks")
class ParallelCLI(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.invalid",
                "-c",
                "commit.gpgSign=false",
                *args,
            ],
            cwd=self.root,
        )

    def call(self, *args, code=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            actual = cli.main(["-C", str(self.root), *args])
        self.assertEqual(actual, code, (args, out.getvalue(), err.getvalue()))
        return err.getvalue() if code else json.loads(out.getvalue())

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "app"
        self.root.mkdir()
        self.check_log = self.root.parent / "checks"
        self.fail_check = self.root.parent / "fail-check"
        self.writers = []
        self.reviewers = []
        self.barrier = Barrier(2, timeout=10)
        self.fail_task = None
        runner = patch.object(runtimes, "run", side_effect=self.worker)
        self.mock_run = runner.start()
        self.addCleanup(runner.stop)

        self.git("init", "-q")
        for name, contents in ORIGINAL.items():
            (self.root / name).write_text(contents, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "baseline")
        self.head = self.git("rev-parse", "HEAD")
        self.call("init", "--host", "none")
        cfg = project.read(self.root, project.CONFIG)
        # A real subprocess runs the integrated test, leaving evidence outside the repo.
        cfg["checks"] = {
            "unit": [
                sys.executable,
                "-B",
                "-S",
                "-c",
                "import sys, runpy\n"
                "from pathlib import Path\n"
                "runpy.run_path('test_service.py')\n"
                "with open(sys.argv[1], 'a') as fp: fp.write('ran\\n')\n"
                "sys.exit(7 if Path(sys.argv[2]).exists() else 0)",
                str(self.check_log),
                str(self.fail_check),
            ]
        }
        project.write(self.root, project.CONFIG, project.encode(cfg))
        self.call("start", "修复租户权限及席位计费")
        self.plan = self.call(
            "plan", "--paths", "auth.py", "--paths", "billing.py", "--paths", "test_service.py"
        )

    def worker(self, runtime, prompt, root, *, writable, timeout):
        label = prompt.splitlines()[0].removeprefix("Repo Agency / ")
        if not writable:
            self.assertEqual(root, self.root)
            self.assertEqual(runtime, "dsh")
            for name, expected in OUTPUTS.values():
                self.assertEqual((root / name).read_text(encoding="utf-8"), expected)
            self.reviewers.append(label)
            return "Inspected integrated files.\nVERDICT: PASS"

        task = label.removeprefix("task ")
        self.assertNotEqual(root, self.root)
        self.assertTrue((root / ".git").is_file())
        self.writers.append((task, runtime, root))
        name, code = OUTPUTS[task]
        (root / name).write_text(code, encoding="utf-8")
        if task in ("t1", "t2") and self.barrier:
            # A sequential scheduler would time out here. Neither edit is visible to its sibling.
            self.barrier.wait()
            other = "billing.py" if task == "t1" else "auth.py"
            self.assertEqual((root / other).read_text(encoding="utf-8"), ORIGINAL[other])
        if task == "t3":
            for key in ("t1", "t2"):
                path, expected = OUTPUTS[key]
                self.assertEqual((root / path).read_text(encoding="utf-8"), expected)
                self.assertIn(f"completed {key}", prompt)
        if task == self.fail_task:
            raise ValueError(f"failure in {task}")
        return f"completed {task}"

    def test_mixed_runtimes_parallel_worktrees_then_checks_and_archive(self):
        self.assertEqual(self.plan["waves"], [["t1", "t2"], ["t3"]])
        self.assertEqual([n["status"] for n in self.plan["tasks"]], ["ready", "ready", "blocked"])
        result = self.call(*RUN, *FINISH)
        self.assertCountEqual(
            [(task, runtime) for task, runtime, _ in self.writers],
            [("t1", "codex"), ("t2", "claude"), ("t3", "codex")],
        )
        self.assertEqual(self.writers[-1][0], "t3")
        self.assertEqual(len({path for _, _, path in self.writers}), 3)
        self.assertTrue(all(not path.exists() for _, _, path in self.writers))
        self.assertCountEqual(
            self.reviewers,
            [
                "engineering-code-reviewer",
                "engineering-identity-access-engineer",
                "engineering-payments-billing-engineer",
            ],
        )
        self.assertEqual(result["phase"], "finished")
        self.assertEqual(result["checks"], {"unit": "pass"})
        self.assertEqual(self.check_log.read_text(), "ran\n")
        self.assertEqual(self.call("history"), [result])
        self.assertEqual(
            [n["by"] for n in self.call("graph")["tasks"]], ["codex/t1", "claude/t2", "codex/t3"]
        )
        self.assertEqual(self.git("rev-parse", "HEAD"), self.head)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), b"")
        self.assertEqual(sorted(self.git("diff", "--name-only").decode().splitlines()), sorted(ORIGINAL))

    def test_failed_dependency_blocks_downstream_and_discards_sibling_edits(self):
        self.fail_task = "t2"
        self.assertIn("failure in t2", self.call(*RUN, *FINISH, code=2))
        status = self.call("status")
        self.assertEqual(status["tasks"], {"t1": "ready", "t2": "ready", "t3": "blocked"})
        self.assertCountEqual(status["last_error"]["tasks"], ["t1", "t2"])
        self.assertEqual(status["changed"], [])
        self.assertNotIn("t3", [task for task, _, _ in self.writers])
        self.assertFalse(self.reviewers)
        self.assertFalse(self.check_log.exists())
        self.assertEqual(self.call("history"), [])
        self.fail_task = None
        self.assertEqual(self.call(*RUN, *FINISH)["phase"], "finished")
        self.assertCountEqual([task for task, _, _ in self.writers], ["t1", "t2", "t1", "t2", "t3"])

    def test_retry_downstream_only_after_restoring_task_state_from_disk(self):
        self.fail_task = "t3"
        self.call(*RUN, *FINISH, code=2)
        status = self.call("status")
        self.assertEqual(status["tasks"], {"t1": "done", "t2": "done", "t3": "ready"})
        self.assertEqual(status["last_error"]["tasks"], ["t3"])
        self.assertEqual(status["changed"], ["auth.py", "billing.py"])
        self.assertFalse(self.reviewers)
        self.call("finish", code=2)
        self.fail_task = None
        self.writers.clear()
        result = self.call(*RUN, *FINISH)
        self.assertEqual([task for task, _, _ in self.writers], ["t3"])
        self.assertIsNone(result["last_error"])
        self.assertEqual(result["phase"], "finished")

    def test_check_failure_prevents_archive_then_retries_only_checks(self):
        self.fail_check.touch()
        self.call(*RUN, *FINISH, code=2)
        status = self.call("status")
        self.assertEqual(status["phase"], "verify")
        self.assertEqual(status["checks"], {"unit": "fail"})
        self.assertEqual(self.call("history"), [])
        self.call("finish", code=2)
        self.fail_check.unlink()
        self.mock_run.reset_mock()
        self.assertEqual(self.call(*RUN, *FINISH)["phase"], "finished")
        self.mock_run.assert_not_called()
        self.assertEqual(self.check_log.read_text(), "ran\nran\n")

    def test_reopen_invalidates_downstream_and_prior_acceptance(self):
        old = self.call(*RUN, "--run-checks")
        self.assertEqual(old["phase"], "ready")
        graph = self.call("reopen", "t1")
        self.assertNotEqual(old["candidate"], graph["candidate"])
        self.assertEqual([n["status"] for n in graph["tasks"]], ["ready", "done", "blocked"])
        self.call("finish", code=2)
        self.writers.clear()
        self.barrier = None
        self.assertEqual(self.call(*RUN, *FINISH)["phase"], "finished")
        self.assertEqual([task for task, _, _ in self.writers], ["t1", "t3"])
        self.assertEqual(self.check_log.read_text(), "ran\nran\n")

    def test_invalid_runtime_assignments_refuse_before_launch(self):
        for value in ("missing=claude", "t1=unknown", "t2=codex", "t1"):
            with self.subTest(value=value):
                self.call(*RUN, "--assign", value, code=2)
        self.call("run", "all", "--runtime", "codex", code=2)
        self.mock_run.assert_not_called()
