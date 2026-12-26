"""Offline scheduling, usage and privacy integration tests with simulated local workers."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from repo_agency import cli, dispatch, iteration, project, runtimes, scheduling, team
from tests.test_workflow import ProjectCase

REVIEW = "engineering-code-reviewer"
WRITER = "engineering-minimal-change-engineer"
BACKEND = "engineering-backend-architect"


# Only the subprocess boundary is simulated. Never resolve tools from the host PATH.
_FAKE = r"""
import json, os, sys
from pathlib import Path

if "CHECK_IMPORT_ENV" in os.environ:
    assert all(k not in os.environ for k in os.environ["CHECK_IMPORT_ENV"].split(","))
mode = sys.argv[1] if len(sys.argv) > 1 else "adapter"
prompt = sys.stdin.buffer.read().decode()
args = sys.argv[2:]
model = args[args.index("--model") + 1] if "--model" in args else ""
if mode == "adapter":
    request = json.loads(prompt)
    assert request["version"] == 1
    assert request["task"] and request["role"]
    model = request["model"]
    prompt = request["prompt"]
    assert request["writable"] == prompt.startswith("Repo Agency / build")
with open(os.environ["RUNS"], "a", encoding="utf-8") as log:
    print(json.dumps([mode,model]),file=log)
text = "inspected files\nVERDICT: PASS"
if prompt.startswith("只读规划"):
    text = json.dumps([{"id":"a","role":"engineering-backend-architect",
                        "title":"edit","paths":["source.py"]}])
elif prompt.startswith("Repo Agency / build"):
    Path("source.py").write_text("x = 42")
    text = "changed value"
usage = {"input_tokens":17, "output_tokens":3}
def event(**data):
    print(json.dumps(data))
if mode == "codex":
    event(type="thread.started",thread_id="t")
    event(type="turn.started")
    event(type="item.completed",item={"type":"agent_message","text": text})
    event(type="turn.completed",usage=dict(usage,cached_input_tokens=7))
elif mode == "claude":
    event(type="result", subtype="success", is_error=False, result=text,
          usage=dict(usage, cache_read_input_tokens=6, cache_creation_input_tokens=4),
          total_cost_usd=0.02)
elif mode == "dsh":
    event(type="session",sessionId="s")
    event(type="final",sessionId="s",reason={"kind":"completed"},text=text)
else:
    event(ok=True,result=text,usage=usage,cost_usd=0.003)
"""


class SchedulingTests(ProjectCase):
    def setUp(self):
        super().setUp()
        self.call("init", "--host", "none")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.bin = Path(temp.name).resolve()
        self.log = self.bin / "calls.jsonl"
        self.adapter = self.bin / "company agent.py"
        self.adapter.write_text(_FAKE, encoding="utf-8")
        env = patch.dict(
            os.environ,
            PATH=str(self.bin),
            RUNS=str(self.log),
            FAKE_PYTHON=sys.executable,
            FAKE_PROGRAM=str(self.adapter),
        )
        env.start()
        self.addCleanup(env.stop)

    def fake(self, *names):
        for runtime in names:
            if os.name == "nt":
                (self.bin / (runtime + ".cmd")).write_text(
                    f'@echo off\n"%FAKE_PYTHON%" -I -B "%FAKE_PROGRAM%" {runtime} %*\n',
                    encoding="ascii",
                )
            else:
                path = self.bin / runtime
                path.write_text(
                    f'#!/bin/sh\nexec "$FAKE_PYTHON" -I -B "$FAKE_PROGRAM" {runtime} "$@"\n',
                    encoding="ascii",
                )
                path.chmod(0o700)

    def invocations(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def budget(self, **values):
        return self.call("schedule", "budget", "--data", json.dumps(values))

    def ready_for_review(self, *args):
        self.call("start", "edit", *args)
        return self.call("record", "build", "--by", "person", "--note", "implemented")

    def test_model_selection_usage_and_history_without_private_text(self):
        self.fake("codex", "claude")
        self.budget(usd_per_million=10)
        self.call("start", "private request")
        self.call(
            "run",
            "all",
            "--runtime",
            "codex",
            "--model",
            "writer-v2",
            "--review-runtime",
            "claude",
            "--review-model",
            "reader-v3",
            "--allow-write",
        )
        self.assertEqual(self.invocations(), [["codex", "writer-v2"], ["claude", "reader-v3"]])
        report = self.call("schedule")
        self.assertEqual(report["usage"]["calls"], 2)
        self.assertEqual(report["usage"]["tokens"], 50)
        self.assertAlmostEqual(report["usage"]["cost_usd"], 0.0202)
        self.assertEqual(report["usage"]["estimated_cost_calls"], 1)
        self.assertEqual(report["usage"]["estimated_calls"], 0)
        self.assertEqual(len(report["performance"]), 2)
        self.assertEqual(len(report["recommendations"]), 2)
        for secret in ("private request", "changed value", "inspected files", str(self.adapter)):
            self.assertNotIn(secret, json.dumps(report))
        self.call("abandon", "test")
        self.call("start", "other")
        new = self.call("schedule")
        self.assertEqual(new["usage"]["calls"], 0)
        self.assertEqual(new["performance"], report["performance"])

    def test_import_secrets_are_not_forwarded_to_workers_or_checks(self):
        self.fake("codex", "claude", "dsh")
        keys = [
            "REPO_AGENCY_" + key
            for key in ("GITHUB_TOKEN", "JIRA_SITE", "JIRA_EMAIL", "JIRA_TOKEN", "FEISHU_TOKEN")
        ]
        with patch.dict(
            os.environ, dict.fromkeys(keys, "test-only"), CHECK_IMPORT_ENV=",".join(keys)
        ):
            for runtime in ("codex", "claude", "dsh"):
                runtimes.run(runtime, "check", self.root)
            self.ready_for_review()
            self.call("run", "reviews", "--runtime", "adapter", "--adapter", str(self.adapter))
            self.call(
                "verify",
                "--",
                sys.executable,
                "-B",
                "-c",
                "import os; assert all(k not in os.environ for k in os.environ['CHECK_IMPORT_ENV'].split(','))",
            )
            self.assertTrue(all(os.environ[k] == "test-only" for k in keys))

    def test_no_usage_is_estimated_and_unknown_cost_is_not_zero(self):
        self.fake("dsh")
        self.ready_for_review()
        self.call("run", "reviews", "--runtime", "dsh", "--model", "custom", code=2)
        self.assertFalse(self.log.exists())
        self.call("run", "reviews", "--runtime", "dsh")
        report = self.call("schedule")
        self.assertTrue(report["recent"][0]["estimated"])
        self.assertGreater(report["usage"]["tokens"], 0)
        self.assertEqual(report["usage"]["unknown_cost_calls"], 1)
        self.assertIsNone(report["usage"]["cost_usd"])

    def test_role_settings_need_exact_grants_and_task_overrides_role(self):
        self.call(
            "agent",
            "save",
            "--data",
            json.dumps({"id": BACKEND, "runtime": "claude", "model": "expert"}),
        )
        self.call("start", "edit")
        self.call("plan", "--paths", "source.py")
        s = iteration.load(self.root)
        p = iteration.plan(self.root, s)

        def choose(*options):
            args = cli.parser().parse_args(["run", "all", "--runtime", "codex", *options])
            return scheduling.Schedule(self.root, s, p, args).resolve("t1", BACKEND, True)

        self.assertEqual(choose(), ("codex", ""))
        self.assertEqual(choose("--allow-route", "claude"), ("codex", ""))
        self.assertEqual(choose("--allow-route", "claude:expert"), ("claude", "expert"))
        self.assertEqual(
            choose("--allow-route", "claude:expert", "--role-runtime", BACKEND + "=native"),
            ("native", ""),
        )
        self.assertEqual(
            choose("--role-runtime", BACKEND + "=native", "--assign", "t1=codex:project"),
            ("codex", "project"),
        )
        self.assertFalse(self.log.exists())

    def test_role_permission_and_materials_reach_the_current_task(self):
        self.call(
            "library",
            "save",
            "--data",
            json.dumps(
                {"id": "guide", "kind": "knowledge", "text": "Include independent examples."}
            ),
        )
        self.call(
            "agent",
            "save",
            "--data",
            json.dumps(
                {
                    "id": BACKEND,
                    "knowledge": ["guide"],
                    "tools": ["project-docs"],
                    "acceptance": "Explicitly verify empty input.",
                }
            ),
        )
        self.call("start", "edit", "--path", self.path.name, "--workflow", "quality")
        graph = self.call("plan")
        self.assertEqual(graph["phase"], "preflight")
        for note in ["Check outside role", "Review the examples"]:
            stage = self.call("workflow", "brief")
            self.call("workflow", "approve", "--by", "owner", "--at", stage["at"], "--note", note)
        brief = self.call("task-brief", "t1", raw=True)
        for text in [
            "Include independent examples.",
            "project-docs",
            "Check outside role",
            "Review the examples",
        ]:
            self.assertIn(text, brief)
        self.assertIn("工具清单不授予权限", brief)
        self.assertIn('"role_acceptance": "Explicitly verify empty input."', brief)

    def test_profile_is_not_a_grant_to_change_provider(self):
        self.fake("codex", "claude")
        self.call(
            "agent",
            "save",
            "--data",
            json.dumps({"id": REVIEW, "runtime": "claude", "model": "configured"}),
        )
        self.ready_for_review()
        self.call("run", "reviews", "--runtime", "codex")
        self.call("record", "build", "--by", "person", "--note", "new revision")
        self.call("run", "reviews", "--runtime", "codex", "--allow-route", "claude:configured")
        self.assertEqual(self.invocations(), [["codex", ""], ["claude", "configured"]])

    def test_independent_reviewer_routes_honor_job_limit(self):
        self.fake("codex", "claude")
        self.budget(max_jobs=1)
        self.ready_for_review("--role", "testing-api-tester")
        self.call(
            "run",
            "reviews",
            "--jobs",
            "4",
            "--runtime",
            "codex",
            "--role-runtime",
            REVIEW + "=claude:expert",
        )
        self.assertCountEqual(self.invocations(), [["codex", ""], ["claude", "expert"]])
        self.assertEqual(self.call("schedule")["usage"]["peak_jobs"], 1)

    def test_sensitive_path_blocks_planner_remote_worker_and_fallback(self):
        self.fake("codex")
        self.budget(sensitive_paths=["**/secret/**"])
        self.call("start", "edit")
        self.call("plan", "--paths", "secret/f.py", "--runtime", "codex", code=2)
        self.call("abandon", "other")
        self.ready_for_review("--path", "secret/f.py")
        self.call("run", "reviews", "--runtime", "codex", code=2)
        self.call("run", "reviews", "--runtime", "native", "--fallback", "codex", code=2)
        self.assertEqual(self.call("schedule")["usage"]["calls"], 0)
        self.assertFalse(self.log.exists())
        with patch.object(scheduling.native, "delegate", return_value="checked\nVERDICT: PASS"):
            self.call("run", "reviews", "--runtime", "native")
        self.assertEqual(self.call("schedule")["recent"][0]["runtime"], "native")

    def test_sensitive_bindings_survive_unbinding_and_removing_files(self):
        self.fake("codex")
        for kind in ("skills", "knowledge"):
            self.call(
                "library",
                "save",
                "--data",
                json.dumps({"kind": kind, "id": "tax", "text": "private fact"}),
            )
        self.call(
            "agent",
            "save",
            "--data",
            json.dumps({"id": WRITER, "knowledge": ["tax"], "skills": ["tax"]}),
        )
        path = ".agency/knowledge/tax.md"
        self.budget(sensitive_paths=[path])
        self.call("start", "edit", "--path", "source.py")
        self.assertTrue(self.call("schedule")["restricted"])
        self.assertIn("private fact", self.call("brief", "build", raw=True))
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.call("record", "build", "--by", "person", "--note", "private result")
        self.call(
            "agent",
            "save",
            "--data",
            json.dumps({"id": WRITER, "knowledge": [], "skills": []}),
        )
        for kind in ("skills", "knowledge"):
            self.call("library", "delete", "--data", json.dumps({"kind": kind, "id": "tax"}))
        self.assertIn(path, iteration.load(self.root)["material_paths"])
        self.assertNotIn("private fact", self.call("brief", "build", raw=True))
        for source in (path, ".agency/skills/tax.md", ".agency/agents.json"):
            self.assertTrue(self.budget(sensitive_paths=[source])["restricted"])
            self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertFalse(self.log.exists())

    def test_retired_reviewer_report_keeps_iteration_restricted(self):
        self.fake("codex")
        rid = "product-manager"
        self.budget(sensitive_roles=[rid])
        info = self.ready_for_review("--role", rid)
        self.call(
            "record", rid, "--by", "reader", "--at", info["candidate"], "--note", "private result"
        )
        self.assertNotIn(rid, self.call("retire", rid, "--reason", "complete")["reviews"])
        self.assertIn("private result", self.call("brief", "build", raw=True))
        self.assertTrue(self.call("schedule")["restricted"])
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertFalse(self.log.exists())

    def test_sensitive_context_and_role_sources(self):
        self.fake("codex")
        path = ".agency/roles/expert.md"
        project.write(self.root, path, b"# Expert\nRestricted")
        self.call("start", "edit", "--role", "expert")
        for source in (path, ".agency/context.md", ".agency/agency.pyz", project.CONFIG):
            self.assertTrue(self.budget(sensitive_paths=[source])["restricted"])
            self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertFalse(self.budget(sensitive_paths=[".agency/roles/unrelated.md"])["restricted"])
        self.assertFalse(self.log.exists())

    def test_prior_approval_role_restricts_even_if_no_longer_required(self):
        cfg = {**scheduling.DEFAULTS, "sensitive_roles": ["product-manager"]}
        s = {"paths": [], "approvals": [{"role": "product-manager"}]}
        self.assertTrue(scheduling._sensitive(cfg, s, {"writer": WRITER, "reviews": {}}))

    def test_recalled_lessons_retain_provenance_after_history_cleanup(self):
        self.fake("codex")
        source = "20260101-000000-abcdef"
        path = f".agency/local/history/{source}.json"
        prior = {
            "id": source,
            "closed": "finished",
            "tags": ["ext:.py"],
            "lessons": ["private lesson"],
            "events": [{"role": "product-manager"}],
            "paths": ["private/topic.py"],
            "material_paths": [".agency/knowledge/tax.md"],
        }
        project.write(self.root, path, project.encode(prior))
        self.call("start", "edit", "--path", "source.py")
        (self.root / path).unlink()
        self.assertIn("private lesson", self.call("brief", "build", raw=True))
        for name in (path, "private/topic.py", ".agency/knowledge/tax.md"):
            self.assertTrue(self.budget(sensitive_paths=[name])["restricted"])
        self.assertTrue(
            self.budget(sensitive_paths=[], sensitive_roles=["product-manager"])["restricted"]
        )
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertFalse(self.log.exists())

    def test_sensitive_role_applies_to_full_scope_and_offline_planning(self):
        self.fake("codex")
        self.budget(sensitive_roles=[REVIEW])
        self.call("start", "edit", "--path", "source.py")
        self.call("plan", "--runtime", "codex", code=2)
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertFalse(self.log.exists())
        self.assertTrue(self.call("plan")["tasks"])

    def test_brackets_in_sensitive_route_patterns_match_literal_directories(self):
        self.fake("codex")
        self.budget(sensitive_paths=["app/[tenant]/**"])
        self.call("start", "edit", "--path", "app/[tenant]/page.tsx")
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertFalse(self.log.exists())

    def test_sensitive_dependencies_in_prompt_also_restrict_recommendations(self):
        self.fake("codex")
        self.ready_for_review()
        self.call("run", "reviews", "--runtime", "codex")
        self.call("abandon", "test")
        self.budget(sensitive_paths=["private/**"])
        (self.root / "private").mkdir()
        (self.root / "private/terms.py").write_text("value = 1")
        self.path.write_text("from private.terms import value")
        self.call("start", "edit source.py", "--path", "source.py")
        report = self.call("schedule")
        self.assertTrue(report["restricted"])
        self.assertEqual(report["recommendations"], [])
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertEqual(len(self.invocations()), 1)

    def test_automatic_review_requests_escalation_as_failed_run(self):
        self.call(
            "workflow",
            "save",
            "--data",
            json.dumps({"id": "one", "name": "one rework", "max_reworks": 1}),
        )
        self.ready_for_review("--workflow", "one")
        with patch.object(runtimes, "run", return_value="fix it\nVERDICT: CHANGES"):
            self.call("run", "reviews", "--runtime", "codex", code=2)
            self.call("record", "build", "--by", "person", "--note", "another")
            self.call("run", "reviews", "--runtime", "codex", code=2)
        self.assertEqual(self.call("status")["phase"], "preflight")

    def test_adapter_only_runs_from_explicit_trusted_path(self):
        self.budget(local_only=True)
        self.call("start", "edit")
        bad = self.root / "attempt.py"
        bad.write_text(_FAKE, encoding="utf-8")
        run = ["run", "all", "--runtime", "adapter", "--allow-write"]
        for extra in ([], ["--adapter", "attempt.py"], ["--adapter", str(bad)]):
            self.call(*run, *extra, code=2)
        self.assertFalse(self.log.exists())
        self.call(*run, "--adapter", str(self.adapter), "--model", "internal")
        self.assertEqual(self.invocations(), [["adapter", "internal"], ["adapter", "internal"]])
        self.assertEqual(self.path.read_text(), "x = 42")
        usage = self.call("schedule")["usage"]
        self.assertEqual(usage["tokens"], 40)
        self.assertAlmostEqual(usage["cost_usd"], 0.006)

    def test_fallback_only_on_transport_failure_and_after_budget_check(self):
        self.fake("claude")
        self.budget(max_calls=1)
        self.ready_for_review()
        args = ["run", "reviews", "--runtime", "codex", "--fallback", "claude:safe"]
        self.call(*args, code=2)
        self.assertEqual(self.call("schedule")["usage"]["failures"], 1)
        self.assertFalse(self.log.exists())
        self.budget(max_calls=3)
        self.call(*args)
        self.assertEqual(self.invocations(), [["claude", "safe"]])
        report = self.call("schedule")
        self.assertEqual(report["usage"]["calls"], 3)
        self.assertTrue(report["recent"][0]["fallback"])
        self.assertEqual(report["recommendations"][0]["runtime"], "claude")
        self.assertIn("claude/" + REVIEW, self.call("handoff", raw=True))

    def test_charged_but_failed_adapter_response_does_not_pass(self):
        self.ready_for_review()
        self.adapter.write_text(_FAKE + "\nsys.exit(1)\n", encoding="utf-8")
        self.call("run", "reviews", "--runtime", "adapter", "--adapter", str(self.adapter), code=2)
        usage = self.call("schedule")["usage"]
        self.assertEqual(usage["failures"], 1)
        self.assertEqual(usage["tokens"], 20)
        self.assertEqual(usage["cost_usd"], 0.003)
        self.assertEqual(self.call("status")["reviews"][REVIEW], "pending")

    def test_no_fallback_for_writer_denial_or_review_changes(self):
        self.fake("claude")
        self.call("start", "edit")
        args = ["--runtime", "codex", "--fallback", "claude"]
        self.call("run", "build", *args, "--allow-write", code=2)
        self.call("record", "build", "--by", "author", "--note", "done")
        with patch.object(runtimes, "run", side_effect=ValueError("permission denied")) as run:
            self.call("run", "reviews", *args, code=2)
            self.assertEqual(run.call_count, 1)
        with patch.object(runtimes, "run", return_value="fix it\nVERDICT: CHANGES") as run:
            self.call("run", "reviews", *args, code=2)
            self.assertEqual(run.call_count, 1)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.call("status")["reviews"][REVIEW], "changes")

    def test_planning_budget_shared_across_commands_and_cost_preflight(self):
        self.fake("codex")
        self.call("start", "edit", "--path", "source.py")
        self.budget(max_tokens=1)
        self.call("plan", "--runtime", "codex", code=2)
        self.budget(max_tokens=0, max_cost_usd=0.001, usd_per_million=1000)
        self.call("plan", "--runtime", "codex", code=2)
        self.assertFalse(self.log.exists())
        self.budget(max_cost_usd=0, max_calls=1)
        self.call("plan", "--runtime", "codex")
        self.assertEqual(self.call("schedule")["usage"]["calls"], 1)
        self.call("run", "build", "--runtime", "codex", "--allow-write", code=2)
        self.assertEqual(self.invocations(), [["codex", ""]])

    def test_concurrent_call_reservations_prevent_overspend(self):
        self.fake("codex")
        self.budget(max_calls=1)
        info = self.call("start", "edit")
        ledger = scheduling._Ledger(self.root, info["iteration"])

        def launch(_):
            try:
                ledger.call(("codex", ""), "task", REVIEW, "check", self.root, False, 5)
                return "success"
            except ValueError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(launch, [1, 2]))
        self.assertEqual(result.count("success"), 1)
        self.assertIn("预算不足", "".join(result))
        self.assertEqual(len(self.invocations()), 1)

    def test_no_script_or_malformed_value_allowed_in_budget(self):
        before = scheduling.model(self.root)
        for invalid in (
            {"adapter": str(self.adapter)},
            {"max_cost_usd": 2},
            {"max_jobs": 0},
            {"usd_per_million": float("nan")},
            {"sensitive_paths": ["../outside"]},
            {"sensitive_roles": ["-invalid"]},
            {"max_tokens": True},
            {"local_only": 1},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                scheduling.manage(self.root, "budget", invalid, web=True)
        self.assertEqual(scheduling.model(self.root), before)

    def test_before_gate_applies_to_brief_record_and_dispatch(self):
        self.call("start", "edit", "--workflow", "saas", "--path", self.path.name)
        self.call("plan")
        state = iteration.load(self.root)
        current = iteration.plan(self.root, state)
        before = project.encode(state)
        args = cli.parser().parse_args(["run", "all", "--runtime", "codex", "--allow-write"])
        for method, params in (
            (team.brief, (self.root, state, current, "t1")),
            (team.record, (state, current, "t1", "worker", "done", current["candidate"])),
            (dispatch.execute, (self.root, state, current, args)),
        ):
            with self.assertRaisesRegex(ValueError, "工作流"):
                method(*params)
        self.assertEqual(project.encode(state), before)
        self.assertFalse(self.log.exists())
