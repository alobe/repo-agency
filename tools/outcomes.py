"""Release gate for the seven delivery journeys and their concrete counterexamples."""

import argparse
import ast
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import check_upgrade, comparison, iteration, regression  # noqa: E402

REPORT = ROOT / "build/outcomes.json"
SCHEMA = 4
LIMITS = [
    "Controlled local workers, no live model quality measurement",
    "Native smoke in this report covers Linux x64 only",
    "Synthetic projects and user identities",
    "N01–N06 use fixtures for implementation and review. N05R, N07 and N07T use local adapters.",
    "The Linux desktop trial uses Git on PATH and the bundled interpreter. It makes no network model calls.",
    "N08 controls API timing in Node and verifies delayed and interrupted reads in a real browser.",
    "Passing means the listed scenarios held, not that all customer journeys are certified.",
]
TRIAL_RESULT = dict(entry="desktop", unapproved_run=False, preview=[27, 0], checked=[27, 0], phase="finished")
# A full run must enter these workflows with their own evidence checks.
UI_PATHS = {
    "check_hub": {
        "create_members",
        "decide",
        "review_design",
        "accept",
        "publish",
        "respond",
        "verify_cost_display",
        "verify_refresh",
        "verify_archive",
        "transfer_ticket",
        "revise_manual",
    },
    "check_workbench": {"check", "verify_brief", "verify_removal"},
}
# Test identities, never counts or a wildcard. A new test cannot replace a deleted case.
MATRIX = {
    "F01": [
        "requirements.Billing.test_two_source_conflict_requires_resolution_before_any_task",
        "requirements.Decisions.test_numeric_incompatibility_and_explicit_replacements",
        "hub.SharedDelivery.test_stale_view_and_unapproved_cannot_launch_or_reuse_old_plan",
        "check_requirements",
    ],
    "F02": [
        "harness.ReliableReceiver.test_dead_receiver_does_not_acknowledge_and_new_session_can_immediately_connect",
        "harness.ReliableReceiver.test_unresponsive_receiver_needs_actual_ack",
        "harness.ReliableReceiver.test_missing_commit_never_delivers_a_ticket",
        "harness.HarnessTests.test_timeout_never_executes_and_old_grant_cannot_be_replayed",
        "harness.HarnessTests.test_waiter_rejects_plan_changed_before_confirmation",
        "harness.HarnessTests.test_native_review_failed_attempt_and_resume_require_a_new_grant",
        "harness.HarnessTests.test_failed_check_resumes_only_missing_checks",
        "check_harness",
    ],
    "F03": [
        "requirements.Billing.test_smoke_check_and_manual_pass_cannot_substitute_for_measurement",
        "requirements.Billing.test_both_decisions_and_customer_claims_and_superseded_evidence",
        "requirements.Billing.test_wrong_rule_and_stale_preview_cannot_pass",
        "requirements.Decisions.test_measurement_file_is_bounded_and_unambiguous",
        "check_requirements",
    ],
    "F04": [
        "customer_gate.GateQueueTests.test_historical_return_in_queue_cannot_lose_acceptance",
        "customer_gate.GateQueueTests.test_json_edit_and_refresh_retain_customer_requirement_and_decisions",
        "customer_gate.GateQueueTests.test_failed_decision_keeps_slot_free_and_policy_valid",
        "check_customer_gate",
    ],
    "F05": [
        "customer_gate.CustomerGateTests.test_online_ticket_rejects_offline_import_and_wrong_customer",
        "customer_gate.CustomerGateTests.test_rule_revision_must_not_send_identical_rejected_content",
        "customer_gate.CustomerGateTests.test_missing_partial_duplicate_and_late_customer_replies",
        "customer_gate.CustomerGateTests.test_rejected_snapshot_requires_changed_content_and_fresh_confirmation",
        "customer_gate.CustomerGateTests.test_customer_confirmation_is_a_separate_irreversible_opt_in",
        "delivery.DeliveryTests.test_customer_has_no_signoff_authority_and_local_recheck_invalidates_signature",
        "check_customer_gate",
    ],
    "F06": [
        "intake_site.IntakeSiteTests.test_all_questions_reach_workbench_and_duplicate_sources_remain_traceable",
        "requirements.Decisions.test_open_and_required_questions_distinct_no_truncation_no_source_leak",
        "check_requirements",
    ],
    "F07": [
        "hub.SharedDelivery.test_restart_preserves_assignments_without_reusing_sessions",
        "hub.SharedDelivery.test_project_scope_single_use_renew_revoke_and_expiry",
        "hub.SharedDelivery.test_targeted_work_and_unknown_cost_not_zero",
        "check_hub",
    ],
    "G01": [
        "portable.PortableTests.test_runtime_links_are_never_extracted_and_missing_tk_prevents_build",
        "desktop.DesktopTests.test_open_reuse_remove_and_stop",
        "desktop.DesktopTests.test_upgrade_requires_exact_confirmation_and_preserves_user_files",
        "materials.Loopback.test_authenticated_previews_stale_file_and_consent",
        "workbench.Workbench.test_preview_creates_exact_graph_once_without_running_workers",
        "hub.SharedDelivery.test_stale_view_and_unapproved_cannot_launch_or_reuse_old_plan",
        "portable",
        "check_workbench",
        "check_hub",
    ],
    "G02": [
        "F01",
        "F06",
        "intake_site.IntakeSiteTests.test_extracts_billing_statements_without_turning_questions_into_rules",
        "hub.SharedDelivery.test_customer_preview_dispute_rule_revision_and_confirmation",
        "check_hub",
    ],
    "G03": [
        "F02",
        "harness.HarnessTests.test_no_unbounded_writer_even_with_explicit_write_authorization",
        "harness.HarnessTests.test_changed_budget_checks_or_evidence_require_fresh_approval",
        "harness.HarnessTests.test_requires_reviewed_scope_and_respects_preflight",
        "harness.HarnessTests.test_no_external_route_when_local_only",
        "parallel.ParallelCLI.test_failed_dependency_blocks_downstream_and_discards_sibling_edits",
        "parallel.ParallelCLI.test_retry_downstream_only_after_restoring_task_state_from_disk",
        "check_hub",
    ],
    "G04": [
        "hub.SharedDelivery.test_qa_rerun_whitelist_recheck_and_dev_rework",
        "F03",
        "F04",
        "delivery.DeliveryTests.test_task_implementer_cannot_accept_their_changes",
        "delivery.DeliveryTests.test_records_cannot_precede_real_checks_and_stale_results_block_archive",
        "check_delivery",
        "check_hub",
    ],
    "G05": [
        "hub.SharedDelivery.test_design_review_tracks_candidate_and_survives_new_rule",
        "check_compare",
        "check_hub",
    ],
    "G06": ["F07", "progress.Progress.test_pending_workers_and_cli_activity_during_run", "check_hub"],
    "G07": [
        "F05",
        "hub.SharedDelivery.test_customer_preview_dispute_rule_revision_and_confirmation",
        "delivery.DeliveryTests.test_customer_copy_is_allowlisted_and_unissued_invalid_or_repeated_input_is_rejected",
        "check_delivery",
        "check_hub",
    ],
}
IDS = {f"{group}{i:02d}" for group in "GF" for i in range(1, 8)}
FULL_ONLY = {
    "portable",
    "check_workbench",
    "check_requirements",
    "check_compare",
    "check_hub",
    "check_customer_gate",
    "check_delivery",
}
# Minimum distinct assertion lines in a normal run. The optional screenshot hook is excluded.
MINIMUM_CHECKS = {
    "check_compare": 18,
    "check_customer_gate": 21,
    "check_delivery": 18,
    "check_harness": 20,
    "check_hub": 78,
    "check_requirements": 31,
    "check_workbench": 29,
}
LOCK = "5012a9fa6eee14ff9777dce5153fd314d557d4f987d8aaa733e8c95fdeb6fb38"


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def baseline():
    rows = re.findall(r"(?m)^\| ([GF]\d+) \| (.*)$", (ROOT / "docs/outcomes.md").read_text(encoding="utf-8"))
    if len(rows) != len(IDS) or set(dict(rows)) != IDS or set(MATRIX) != IDS:
        raise ValueError("Missing, duplicated or unexpected delivery goal or counterexample")
    return digest([dict(rows), MATRIX, sorted(FULL_ONLY), MINIMUM_CHECKS])


def matrix():
    if baseline() != LOCK:
        raise ValueError("Outcome baseline changed. Review the requirement and evidence changes first.")
    result = {}
    for key, items in MATRIX.items():
        expanded = [v for item in items for v in (MATRIX[item] if item in IDS else [item])]
        if not expanded or any(v in IDS for v in expanded):
            raise ValueError("Empty or recursive mapping " + key)
        result[key] = sorted({"tests.test_" + v if "." in v else "tools/" + v + ".py" for v in expanded})
    # Preserve the original G/F obligations. Each finding also gates its affected journeys.
    probes = iteration.catalog(iteration.contracts())
    iteration.witnesses(probes)
    for key, case in probes.items():
        evidence = "probe:" + key
        result[key] = [evidence]
        for target in case["protects"]:
            result[target].append(evidence)
    # The portable, user-operated path is mandatory even when direct API probes pass.
    for key in ("N07", "N07T", "G03"):
        result[key].append("tools/portable.py")
    for key in ("N03", "N04", "N05", "N05C", "N06"):
        result[key].append("tools/check_hub.py")
    result["N01D"].append("tools/check_workbench.py")
    result["N08"].extend(["tools/check_hub.py", "tools/portable.py"])
    return result


def source():
    paths = [ROOT / "AGENTS.md", ROOT / "docs/outcomes.md", ROOT / "pyproject.toml"]
    paths.extend(
        p
        for p in (ROOT / "CLAUDE.md", ROOT / "docs/iteration-harness.md", ROOT / "CONTRIBUTING.md")
        if p.exists()
    )
    for directory in [
        "repo_agency",
        "tests",
        "tools",
        "website",
        "examples",
        "quality",
        ".github/workflows",
        ".agents/skills",
    ]:
        paths.extend(
            x
            for x in (ROOT / directory).rglob("*")
            if x.is_file() and "__pycache__" not in x.parts and x.suffix not in (".pyc", ".pyo")
        )
    tree = {str(p.relative_to(ROOT).as_posix()): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    version = re.search(r'(?m)^__version__ = "([^"]+)"', (ROOT / "repo_agency/__init__.py").read_text())[1]
    if not re.search(r'(?m)^version = "' + re.escape(version) + '"$', (ROOT / "pyproject.toml").read_text()):
        raise ValueError("Project and package versions differ")
    info = {"version": version, "tree_sha256": digest(tree), "commit": None, "dirty": None}
    if (ROOT / ".git").exists():

        def git(*args):
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

        info.update(commit=git("rev-parse", "HEAD"), dirty=bool(git("status", "--porcelain")))
    return info


class StrictResult(unittest.TextTestResult):
    """Only explicit successes count. A skipped subtest invalidates its containing test."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = set()

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.add(test.id())

    def wasSuccessful(self):
        return (
            super().wasSuccessful()
            and not self.skipped
            and not self.expectedFailures
            and self.testsRun > 0
            and len(self.passed) == self.testsRun
        )


def validate_cases(required):
    """Refuse deleted or hollow named test methods, even in the full discovery run."""
    modules = {}
    for ident in required:
        package, module, cls, method = ident.split(".")
        if module not in modules:
            file = ROOT / package / (module + ".py")
            tree = ast.parse(file.read_text(encoding="utf-8"))
            modules[module] = {
                (c.name, f.name): f
                for c in tree.body
                if isinstance(c, ast.ClassDef)
                for f in c.body
                if isinstance(f, ast.FunctionDef)
            }
        fn = modules[module].get((cls, method))
        if not fn or not any(
            isinstance(n, ast.Assert)
            or (
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr.startswith("assert")
            )
            for n in ast.walk(fn)
        ):
            raise ValueError("Required case is missing or has no assertions " + ident)


def discovered():
    return unittest.TestLoader().discover(str(ROOT / "tests"), top_level_dir=str(ROOT))


def identities(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from identities(item)
        else:
            yield item.id()


def run_tests(required, all_tests):
    validate_cases(required)
    loader = unittest.TestLoader()
    suite = discovered() if all_tests else loader.loadTestsFromNames(required)
    result = unittest.TextTestRunner(resultclass=StrictResult, verbosity=1).run(suite)
    passed = result.passed
    tests = {
        "total": result.testsRun,
        "passed": len(passed),
        "passed_ids": sorted(passed),
        "all_tests": all_tests,
        "skipped": [t.id() for t, _ in result.skipped],
        "expected_failures": [t.id() for t, _ in result.expectedFailures],
        "failed": [t.id() for t, _ in result.errors + result.failures]
        + [t.id() for t in result.unexpectedSuccesses],
        "missing_or_not_passed": sorted(set(required) - passed),
    }
    tests["ok"] = bool(required) and not tests["missing_or_not_passed"] and result.wasSuccessful()
    return tests, passed


def exercise(script):
    """A subprocess must reach real checks and return normally, not just exit zero."""
    file = str((ROOT / script).resolve())
    tree = ast.parse(Path(file).read_text(encoding="utf-8"))
    lines = {
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Assert)
        or (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "expect")
    }
    visited = set()
    workflows = set()

    def local(frame, event, arg):
        if event == "line" and frame.f_lineno in lines:
            visited.add(frame.f_lineno)
            workflows.add(frame.f_code.co_name)
        return local

    def trace(frame, event, arg):
        return local if frame.f_code.co_filename == file else None

    sys.settrace(trace)
    try:
        runpy.run_path(file, run_name="__main__")
    finally:
        sys.settrace(None)
    if len(visited) < MINIMUM_CHECKS.get(Path(script).stem, 2) or (
        script != "tools/check_harness.py"
        and not any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "expect"
            and n.lineno in visited
            for n in ast.walk(tree)
        )
    ):
        raise ValueError(f"{script} reached only {len(visited)} required assertion lines")
    expected = UI_PATHS.get(Path(script).stem, set())
    if missing := expected - workflows:
        raise ValueError(f"{script} skipped browser workflows {sorted(missing)}")
    print("OUTCOME_WORKFLOWS", json.dumps(sorted(expected & workflows)))
    print("OUTCOME_CHECKS", len(visited))


@contextmanager
def screen():
    if os.environ.get("DISPLAY"):
        yield os.environ.copy()
        return
    # The portable test starts a real Tk window even on a headless Linux runner.
    with tempfile.TemporaryFile() as display:
        server = subprocess.Popen(
            [
                "Xvfb",
                "-displayfd",
                str(display.fileno()),
                "-screen",
                "0",
                "1280x850x24",
                "-nolisten",
                "tcp",
            ],
            pass_fds=(display.fileno(),),
        )
        try:
            deadline = time.monotonic() + 15
            while not display.tell():
                if server.poll() is not None or time.monotonic() > deadline:
                    raise ValueError("Xvfb could not start")
                time.sleep(0.1)
            display.seek(0)
            yield dict(os.environ, DISPLAY=":" + str(int(display.read())))
        finally:
            server.terminate()
            server.wait(timeout=10)


def run_script(name, cache):
    if not (ROOT / name).is_file():
        raise ValueError("Required verification script is missing")
    print("Checking", name, flush=True)
    if name == "tools/portable.py":
        with tempfile.TemporaryDirectory() as tmp, screen() as env:
            cmd = [sys.executable, "-B", name, "--target", "linux-x64", "--smoke", "--output", tmp]
            if cache:
                cmd.extend(("--cache", cache))
            out = subprocess.check_output(cmd, env=env, text=True, cwd=ROOT, timeout=300)
            package = Path(tmp) / "repo-agency-linux-x64.zip"
            with zipfile.ZipFile(package) as z:
                if z.read("Repo Agency/repo-agency.pyz") != (ROOT / "dist/repo-agency.pyz").read_bytes():
                    raise ValueError("Smoke-tested application does not match the zipapp")
            if "desktop opened" not in out or "Relocated kit started" not in out:
                raise ValueError("Missing desktop or workbench evidence")
            command = [sys.executable, "-B", "tools/check_trial.py", package]
            trial = json.loads(subprocess.check_output(command, env=env, cwd=ROOT, timeout=200))
            if iteration.encoded(trial) != iteration.encoded(TRIAL_RESULT):
                raise ValueError("Unexpected desktop trial measurements")
            return {
                "platform": "linux-x64",
                "sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
                "trial": trial,
            }
    program = "from tools.outcomes import exercise; exercise(" + repr(name) + ")"
    out = subprocess.check_output([sys.executable, "-B", "-c", program], cwd=ROOT, text=True, timeout=360)
    match = re.search(r"(?m)^OUTCOME_CHECKS (\d+)$", out)
    if not match:
        raise ValueError("Verification skipped or did not return normally")
    names = re.search(r"(?m)^OUTCOME_WORKFLOWS (.+)$", out)
    if not names:
        raise ValueError("Missing workflow observations")
    return {"assertions_reached": int(match[1]), "workflows": json.loads(names[1])}


def save(report):
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=REPORT.parent, delete=False) as out:
        json.dump(report, out, ensure_ascii=False, indent=2, sort_keys=True)
        out.write("\n")
    Path(out.name).replace(REPORT)


def summarize(mapping, results):
    summary = {}
    for key, names in mapping.items():
        observed = {results.get(n, {}).get("state", "missing") for n in names}
        state = (
            "passed"
            if observed == {"passed"}
            else "partial"
            if observed <= {"passed", "not_run"}
            else "failed"
        )
        summary[key] = {"state": state, "evidence": names}
    return summary


def verify(report, *, core=False, all_tests=False, artifact=None, base=None):
    mapping = matrix()
    if (
        report.get("schema") != SCHEMA
        or report.get("baseline") != LOCK
        or report.get("limits") != LIMITS
        or report.get("ok") is not True
        or report.get("source") != source()
        or report["tests"]["ok"] is not True
        or (all_tests and report["tests"]["all_tests"] is not True)
        or (not core and report.get("mode") != "full")
    ):
        raise ValueError("Report failed, incomplete or out of date")
    app = iteration.bundle()
    if artifact and (app != artifact.read_bytes() or report.get("artifact_sha256") != iteration.digest(app)):
        raise ValueError("Requested build differs from the tested application")
    iteration.verify(report["challenge"], app)
    if artifact and (
        not report.get("comparison")
        or report["source"]["dirty"] is not False
        or not report["source"]["commit"]
        or core
        or not all_tests
    ):
        raise ValueError("Artifact approval requires a clean commit, scoped comparison and full test run")
    if report.get("comparison") or base:
        if not report.get("comparison"):
            raise ValueError("Missing comparison for the requested base")
        against = base or report["comparison"]["commit"]
        comparison.verify(report["comparison"], report["challenge"], against)
        if before := report["comparison"].get("before"):
            check_upgrade.verify(
                report["upgrade"],
                before["application"],
                report["challenge"]["application"],
                report["source"]["version"],
                report["comparison"]["commit"],
            )
        if artifact and report["source"]["commit"] == report["comparison"]["commit"]:
            raise ValueError("A release cannot be compared to itself")
    required = set().union(*mapping.values())
    unit_count = sum(n.startswith("tests.") for n in required)
    tests = report["tests"]
    expected_ids = (
        sorted(identities(discovered()))
        if tests["all_tests"]
        else sorted(n for n in required if n.startswith("tests."))
    )
    if tests["all_tests"]:
        regression.require_discovery(regression.declared(ROOT), expected_ids)
    if tests["passed_ids"] != expected_ids or tests["total"] != len(set(expected_ids)):
        raise ValueError("Passed test identities differ from the actual suite")
    if (
        set(report["results"]) != required
        or tests["total"] != tests["passed"]
        or tests["passed"] < unit_count
        or any(tests[k] for k in ("skipped", "failed", "expected_failures", "missing_or_not_passed"))
        or report.get("mode") not in ("core", "full")
    ):
        raise ValueError("Required evidence is missing or invalid")
    outcomes = summarize(mapping, report["results"])
    if report["outcomes"] != outcomes:
        raise ValueError("Report evidence and summary differ")
    for name, item in report["results"].items():
        if report["mode"] == "core" and Path(name).stem in FULL_ONLY and name.startswith("tools/"):
            if item["state"] != "not_run":
                raise ValueError("Core run cannot claim full evidence")
            continue
        if item["state"] != "passed":
            raise ValueError("Some required checks were not run")
        if (
            name.startswith("tools/")
            and Path(name).stem in UI_PATHS
            and item.get("workflows") != sorted(UI_PATHS[Path(name).stem])
        ):
            raise ValueError("Missing browser workflows")
        if name == "tools/portable.py":
            if iteration.encoded(item.get("trial")) != iteration.encoded(TRIAL_RESULT):
                raise ValueError("Missing desktop trial observations")
            if item.get("platform") != "linux-x64" or not re.fullmatch(
                "[a-f0-9]{64}", item.get("sha256", "")
            ):
                raise ValueError("Missing portable smoke result")
        elif (
            name.startswith("tools/") and item.get("assertions_reached", 0) < MINIMUM_CHECKS[Path(name).stem]
        ):
            raise ValueError("Missing script assertions")
    if any(row["state"] == "failed" or (not core and row["state"] != "passed") for row in outcomes.values()):
        raise ValueError("Missing outcome evidence")


def execute(report, args):
    mapping = matrix()
    report.update(baseline=LOCK, source=source())
    names = sorted(set().union(*mapping.values()))
    required = [n for n in names if n.startswith("tests.")]
    report.update(results={name: {"state": "missing"} for name in names})
    report["outcomes"] = summarize(mapping, report["results"])
    if args.base:
        report["comparison"] = comparison.observe(args.base)
        save(report)
    print("当前程序 · 所有历史场景和新增场景", flush=True)
    # Run independently against the distributable before discovery can import the product.
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / "repo-agency.pyz"
        app.write_bytes(iteration.bundle())
        report["challenge"] = iteration.run(app)
    probes = {
        "probe:" + k: {"state": "failed" if v["failures"] else "passed"}
        for k, v in report["challenge"]["observations"].items()
    }
    report["results"].update(probes)
    report["outcomes"] = summarize(mapping, report["results"])
    save(report)
    if args.base and report["comparison"]["cases"]:
        print("使用原程序安装项目，核对自定义文件、升级预览、进行中的需求与客户要求。", flush=True)
        old = comparison.base_program(report["comparison"]["commit"])
        report["upgrade"] = check_upgrade.exercise(old, iteration.bundle())
        save(report)
    tests, passed = run_tests(required, args.all_tests)
    results = {name: {"state": "passed" if name in passed else "failed"} for name in required}
    results.update(probes)
    report.update(tests=tests, results=results)
    for name in (n for n in names if n.startswith("tools/")):
        if args.core and Path(name).stem in FULL_ONLY:
            results[name] = {"state": "not_run"}
            continue
        begin = time.monotonic()
        try:
            results[name] = {"state": "passed", **run_script(name, args.portable_cache)}
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"{name} failed. {exc}", file=sys.stderr)
            results[name] = {"state": "failed", "reason": type(exc).__name__}
        results[name]["seconds"] = round(time.monotonic() - begin, 2)
    report["outcomes"] = summarize(mapping, results)
    report["ok"] = tests["ok"] and not any(row["state"] == "failed" for row in results.values())
    # Only a completed, clean full run can bind a report to the real distributed file.
    artifact = None
    if report["ok"] and args.base and args.all_tests and not args.core and report["source"]["dirty"] is False:
        subprocess.run([sys.executable, "-B", "tools/build.py"], check=True, cwd=ROOT)
        artifact = ROOT / "dist/repo-agency.pyz"
        report["artifact_sha256"] = iteration.digest(artifact.read_bytes())
    verify(report, core=args.core, all_tests=args.all_tests, base=args.base, artifact=artifact)


def write_summary(report):
    """Keep partial runs visibly separate from a complete test run."""
    from tools import review

    earlier = report.get("comparison")
    source = report.get("source", {})
    automatic = (
        report.get("ok")
        and report.get("mode") == "full"
        and report.get("artifact_sha256")
        and report["tests"]["all_tests"]
        and earlier
        and source.get("dirty") is False
        and source["commit"] != earlier["commit"]
    )
    title = "全量自动检查通过" if automatic else "未取得完整交付证据"
    summary = [
        "## " + title,
        "",
        "提交 `" + str(report.get("source", {}).get("commit")) + "`",
        "程序 `" + str(report.get("challenge", {}).get("application", "未运行")) + "`",
        "",
        "|目标或反例|样例检查|未通过的检查|",
        "|---|---|---|",
    ]
    for key, item in sorted(report.get("outcomes", {}).items()):
        unavailable = [n for n in item["evidence"] if report["results"].get(n, {}).get("state") != "passed"]
        details = report.get("challenge", {}).get("observations", {}).get(key, {}).get("failures")
        summary.append(f"|{key}|{item['state']}|{', '.join(details or unavailable) or '—'}|")
    if earlier and earlier["cases"]:
        summary.extend(
            [
                "",
                "### 同输入对照",
                "",
                "基准提交 `" + earlier["commit"] + "`",
                "",
                "|编号|用户可以完成的操作|基准差异|当前差异|",
                "|---|---|---|---|",
            ]
        )
        catalog = iteration.catalog(iteration.contracts())
        for key, before in earlier["before"]["observations"].items():
            now = report.get("challenge", {}).get("observations", {}).get(key, {})
            old = "、".join(before["failures"]) or "符合"
            new = "、".join(now.get("failures", ["未运行"])) or "符合"
            goal = catalog[key]["goal"].replace("|", " / ").replace("\n", " ")
            if catalog[key].get("preserve"):
                goal = "保持原行为 · " + goal
            summary.append(f"|{key}|{goal}|{old}|{new}|")
    if upgrade := report.get("upgrade"):
        summary.extend(
            [
                "",
                "### 已有项目升级",
                "",
                f"版本 {upgrade['source']} → {upgrade['destination']}。",
                f"保留活跃需求 `{upgrade['same_request']}`，保留资料 `{upgrade['preserved']}`，"
                f"保留客户签回要求 `{upgrade['confirmation_required']}`，金额要求 `{upgrade['price']}`。",
            ]
        )
    summary.extend(["", "### 实测范围", ""] + ["- " + label for label in report["limits"]])
    REPORT.with_suffix(".md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    REPORT.with_suffix(".html").write_text(review.render(report, automatic), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", action="store_true", help="Run mapped unit cases and native harness only")
    parser.add_argument("--all-tests", action="store_true", help="Discover the entire unittest suite once")
    parser.add_argument("--base", help="Replay new cases on a trusted ancestor SHA using identical inputs")
    parser.add_argument("--portable-cache", type=Path, help="Directory of SHA-256 pinned runtime downloads")
    parser.add_argument(
        "--verify-report", action="store_true", help="Check build/outcomes.json against this checkout"
    )
    parser.add_argument("--artifact", type=Path, help="Verify a built zipapp against the evidence")
    args = parser.parse_args()
    if args.artifact and (not args.verify_report or args.core or not args.all_tests):
        parser.error("Artifact verification requires --all-tests --verify-report")
    if sys.flags.optimize:
        parser.error("Optimized Python would omit assertions")
    if args.verify_report:
        try:
            verify(
                iteration.read(REPORT),
                core=args.core,
                all_tests=args.all_tests,
                artifact=args.artifact,
                base=args.base,
            )
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
            print("Invalid delivery report.", exc, file=sys.stderr)
            return 1
        print("Verified", REPORT)
        return 0
    report = {
        "schema": SCHEMA,
        "mode": "core" if args.core else "full",
        "ok": False,
        "python": platform.python_version(),
        "platform": platform.system(),
        "started": datetime.now(timezone.utc).isoformat(),
        "limits": list(LIMITS),
    }
    save(report)
    for suffix in (".md", ".html"):
        REPORT.with_suffix(suffix).unlink(missing_ok=True)
    try:
        execute(report, args)
    except Exception as exc:
        report.update(ok=False, error=type(exc).__name__)
        print("Delivery gate failed.", exc, file=sys.stderr)
    finally:
        report["ended"] = datetime.now(timezone.utc).isoformat()
        save(report)
        write_summary(report)
    print(" ".join(f"{k}={row['state']}" for k, row in report.get("outcomes", {}).items()))
    print(("Core checks" if args.core else "Delivery checks"), "passed" if report["ok"] else "failed", REPORT)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
