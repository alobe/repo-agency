import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from repo_agency import cli, project


class ProjectCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "source.py"
        self.path.write_text("x = 1")

    def call(self, *args, code=0, raw=False):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            actual = cli.main(["-C", str(self.root), *args])
        self.assertEqual(actual, code, (args, out.getvalue(), err.getvalue()))
        if code == 2:
            return err.getvalue()
        if raw:
            return out.getvalue()
        return json.loads(out.getvalue())

    def config(self, **kwargs):
        conf = project.read(self.root, project.CONFIG)
        conf.update(kwargs)
        project.write(self.root, project.CONFIG, project.encode(conf))


class InstallTest(ProjectCase):
    def test_conflict_preflight(self):
        path = self.root / project.skill_path("claude")
        path.parent.mkdir(parents=True)
        path.write_text("mine")
        self.call("init", code=2)
        self.assertFalse((self.root / ".agency").exists())
        self.assertFalse((self.root / ".agents").exists())
        self.assertEqual(path.read_text(), "mine")

    def test_existing_project_unchanged(self):
        (self.root / "AGENTS.md").write_text("original")
        result = self.call("init", "--dry-run")
        self.assertTrue(result["files"])
        self.assertFalse((self.root / ".agency").exists())
        self.call("init")
        self.config(rules=[])
        self.assertEqual(self.call("init")["files"], [])
        self.assertEqual(self.call("doctor")["rules"], 0)
        self.assertEqual((self.root / "AGENTS.md").read_text(), "original")
        skill = self.root / project.skill_path("claude")
        skill.write_text("edited")
        self.call("init", "--upgrade", code=2)
        self.assertIn(project.skill_path("claude"), self.call("uninstall")["modified_kept"])
        self.assertEqual(skill.read_text(), "edited")
        self.assertTrue((self.root / project.CONFIG).is_file())
        self.assertFalse((self.root / ".agency/agency.pyz").exists())

    def test_non_directory_collision_is_detected_before_install(self):
        (self.root / ".claude").write_text("old file")
        self.call("init", code=2)
        self.assertFalse((self.root / ".agents").exists())
        self.assertFalse((self.root / ".agency").exists())

    def test_unknown_existing_directory(self):
        path = self.root / ".agency"
        path.mkdir()
        (path / "README").write_text("other")
        self.call("init", code=2)

    @unittest.skipIf(os.name == "nt", "symlinks may require developer mode")
    def test_install_refuses_symlink(self):
        (self.root / ".claude").symlink_to(self.root)
        self.call("init", code=2)
        self.assertFalse((self.root / "skills").exists())


class WorkflowTest(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")

    def build(self, by="author"):
        return self.call("record", "build", "--by", by, "--note", "changed source")

    def review(self, state, *args, by="reviewer", code=0):
        for rid in state["reviews"]:
            last = self.call(
                "record",
                rid,
                "--by",
                by,
                "--note",
                "inspected file",
                "--at",
                state["candidate"],
                *args,
                code=code,
            )
        return last

    def verify(self, name="default", source="assert True", code=0):
        return self.call("verify", "--name", name, "--", sys.executable, "-c", source, code=code)

    def test_active_iteration_exclusive_and_abandon(self):
        self.call("start", "new")
        self.call("start", "other", code=2)
        self.call("abandon", "out of scope")
        self.assertEqual(self.call("history")[0]["phase"], "abandoned")
        self.call("start", "other")
        self.assertIn("other", self.call("handoff", raw=True))

    def test_concurrent_operations(self):
        with project.lock(self.root):
            self.call("start", "new", code=2)

    def test_code_changed_and_candidate_check(self):
        state = self.call("start", "多租户席位功能", "--accept", "One seat per user")
        self.assertEqual(len(state["reviews"]), 3)
        self.assertIn("One seat per user", self.call("brief", "build", raw=True))
        self.call("finish", code=2)
        built = self.build()
        self.review(built)
        self.verify()
        self.assertEqual(self.call("status")["phase"], "ready")
        (self.root / "schema.sql").touch()
        new = self.call("status")
        self.assertIn("engineering-database-reliability-engineer", new["reviews"])
        self.assertEqual(new["build"], "stale")
        self.assertEqual(new["checks"]["default"], "stale")
        self.call("finish", code=2)
        self.review(state, code=2)
        built = self.build()
        self.review(built)
        self.verify()
        self.assertEqual(self.call("finish")["phase"], "finished")
        self.path.write_text("other")
        self.assertEqual(self.call("status")["phase"], "finished")
        self.assertIn("finished", self.call("handoff", raw=True))
        self.call("record", "build", "--by", "a", "--note", "b", code=2)

    def test_review_rejection(self):
        self.call("start", "one")
        built = self.build()
        self.review(built, by="AUTHOR", code=2)
        self.assertEqual(self.review(built, "--changes")["phase"], "build")
        self.review(built, code=2)
        self.assertEqual(self.review(self.build())["phase"], "verify")

    def test_required_commands_and_failure(self):
        self.config(checks={"unit": [sys.executable, "-c", "assert True"]})
        self.call("start", "one")
        self.review(self.build())
        self.verify("unit", "assert False", code=2)
        self.verify("other")
        self.call("finish", code=2)
        self.verify("unit")
        self.call(
            "verify",
            "--name",
            "other",
            "--replace-command",
            "--",
            sys.executable,
            "-c",
            "raise SystemExit(7)",
            code=1,
        )
        self.call("finish", code=2)
        self.verify("other", code=2)
        self.call(
            "verify", "--name", "other", "--replace-command", "--", sys.executable, "-c", "assert True"
        )
        self.assertEqual(self.call("status")["phase"], "ready")
        self.config(rules=[])
        self.assertEqual(self.call("status")["build"], "stale")

    def test_command_that_edits_code(self):
        self.call("start", "one")
        self.review(self.build())
        result = self.verify(
            source="from pathlib import Path; Path('source.py').touch(); Path('source.py').write_text('new')",
            code=1,
        )
        self.assertEqual(result["exit"], 0)
        self.call("finish", code=2)

    def test_custom_role_context_and_handoff(self):
        custom = self.root / ".agency/roles/qa.md"
        custom.write_text("# Tester\nStudy sample checkout")
        self.call("start", "one", "--role", "qa")
        self.assertIn("Study sample checkout", self.call("brief", "qa", raw=True))
        self.build()
        custom.write_text("# Tester\nOther")
        self.assertEqual(self.call("status")["phase"], "build")
        self.build()
        (self.root / ".agency/context.md").write_text("constraints")
        self.assertIn("constraints", self.call("brief", "build", raw=True))
        self.assertEqual(self.call("status")["build"], "stale")

    @patch("repo_agency.dispatch.runtimes.run")
    def test_mixed_dispatch(self, run):
        requests = []

        def worker(runtime, prompt, root, writable, timeout):
            requests.append((runtime, writable))
            if writable:
                (root / "auth.py").write_text("new")
                return "updated"
            self.assertIn("updated", prompt)
            return "checked\nVERDICT: PASS"

        run.side_effect = worker
        self.call("start", "small")
        args = ["run", "all", "--runtime", "codex", "--review-runtime", "claude"]
        self.call(*args, code=2)
        self.assertFalse(run.called)
        end = self.call(*args, "--allow-write")
        self.assertEqual(end["phase"], "verify")
        self.assertEqual(requests, [("codex", True), ("claude", False), ("claude", False)])
        self.call(*args, "--allow-write")
        self.assertEqual(len(requests), 3)

    @patch("repo_agency.dispatch.runtimes.run")
    def test_unstructured_review_is_not_approval(self, run):
        self.call("start", "small")
        self.build()
        run.return_value = "VERDICT: CHANGES\nVERDICT: PASS"
        self.call("run", "reviews", "--runtime", "dsh", code=2)
        run.return_value = "looks good"
        self.call("run", "reviews", "--runtime", "dsh", code=2)
        self.assertEqual(self.call("status")["phase"], "review")
        run.return_value = "fix this\nVERDICT: CHANGES"
        self.call("run", "reviews", "--runtime", "dsh", code=2)
        self.assertIn("fix this", self.call("handoff", raw=True))

    @patch("repo_agency.dispatch.runtimes.run")
    def test_forbidden_policy_edit(self, run):
        def worker(*args, **kwargs):
            self.config(rules=[])
            return "claimed done"

        run.side_effect = worker
        self.call("start", "计费")
        self.call("run", "all", "--allow-write", "--runtime", "codex", code=2)
        self.assertEqual(self.call("status")["build"], "pending")

    def test_invite_role_mid_iteration(self):
        self.call("start", "small")
        old = self.build()
        self.call("invite", "missing-role", code=2)
        self.assertEqual(self.call("status")["candidate"], old["candidate"])
        new = self.call("invite", "testing-api-tester")
        self.assertIn("testing-api-tester", new["reviews"])
        self.assertEqual(new["build"], "stale")
        self.assertEqual(self.call("invite", "testing-api-tester"), new)
