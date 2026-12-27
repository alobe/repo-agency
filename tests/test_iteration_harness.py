"""Exercise the acceptance harness independently of the product's verdict."""

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import iteration as gate, outcomes


class GateTests(unittest.TestCase):
    def setUp(self):
        self.documents = gate.contracts()
        self.cases = gate.catalog(self.documents)
        self.first = self.documents["0001-delivery.json"]["cases"]

    def test_scope_is_additive_and_old_checks_cannot_cover_new_work_alone(self):
        self.assertTrue(gate.check_diff(self.documents, {}, ["repo_agency/requirements.py"]))
        self.assertEqual(gate.check_diff(self.documents, self.documents, ["docs/guide.md"]), [])
        for path in ("website/app.js", "repo_agency/delivery.py", "examples/subscription/new.html"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                gate.check_diff(self.documents, self.documents, [path])
        old = deepcopy(self.documents)
        self.first["N01"]["expect"]["deny"]["passed"] = 1
        with self.assertRaises(ValueError):
            gate.check_diff(self.documents, old, [])

    def test_no_missing_case_empty_branch_duplicate_key_or_unknown_goal(self):
        for mutate in (
            lambda rows: rows.pop("N04"),
            lambda rows: rows["N03"]["expect"].pop("recover"),
            lambda rows: rows["N01"]["expect"].update(deny={}),
            lambda rows: rows["N05"].update(protects=["G44"]),
            lambda rows: rows["N06"].update(protects=["F05"]),
            lambda rows: rows["N06"].update(paths=["repo_agency/*"]),
        ):
            doc = deepcopy(self.documents)
            mutate(doc["0001-delivery.json"]["cases"])
            with self.assertRaises(ValueError):
                gate.catalog(doc)
        with self.assertRaises(ValueError):
            json.loads('{"N01":1,"N01":2}', object_pairs_hook=gate.unique)
        with self.assertRaises(ValueError):
            gate.catalog(dict(self.documents, **{"9999-duplicate.json": next(iter(self.documents.values()))}))

    def test_every_observation_is_checked_and_a_failure_propagates(self):
        mapping = outcomes.matrix()
        for key, case in self.cases.items():
            good = case["expect"]
            self.assertEqual(gate.difference(case, good), [])
            for stage, fields in good.items():
                for field, value in fields.items():
                    broken = deepcopy(good)
                    broken[stage][field] = "unobserved" if type(value) is not bool else int(value)
                    self.assertEqual(gate.difference(case, broken), [f"{stage}.{field}"])
            results = {name: {"state": "passed"} for row in mapping.values() for name in row}
            results["probe:" + key] = {"state": "failed"}
            summary = outcomes.summarize(mapping, results)
            for target in [key, *case["protects"]]:
                self.assertEqual(summary[target]["state"], "failed", (key, target))

    def test_false_pass_input_loss_partial_replay_and_stale_artifact_rejected(self):
        # This is a constructed receipt used only to test the reader, never release evidence.
        app = b"candidate"
        fixture = {
            "contract": gate.digest(gate.encoded(self.documents)),
            "application": gate.digest(app),
            "seed": gate.DEFAULT_SEED,
            "observations": {
                k: {"input": {"fixture": True}, "actual": row["expect"], "failures": []}
                for k, row in self.cases.items()
            },
        }
        gate.verify(fixture, app)
        with self.assertRaises(ValueError):
            gate.verify(fixture, b"different candidate")
        for mutate in (
            lambda d: d.update(seed=False),
            lambda d: d.update(contract="old"),
            lambda d: d["observations"].pop("N01"),
            lambda d: d["observations"]["N02"].update(input={}),
            lambda d: d["observations"]["N03"]["actual"]["deny"].update(wrong_tickets=1),
            lambda d: d["observations"]["N04"].update(failures=["error"]),
            lambda d: d["observations"]["N07"].update(actual={"passed": True}),
        ):
            broken = deepcopy(fixture)
            mutate(broken)
            with self.assertRaises(ValueError):
                gate.verify(broken, app)

    def test_silent_subprocess_does_not_count_as_a_probe(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(gate, "PROBE", Path(folder) / "empty.py"):
            gate.PROBE.write_text("raise SystemExit(0)", encoding="utf-8")
            pyz = Path(folder) / "stub.pyz"
            pyz.write_bytes(b"fixture")
            result = gate.run(pyz, only="N02")
            self.assertEqual(gate.failed_cases(result), ["N02"])
            self.assertIn("error", result["observations"]["N02"])

    def test_old_release_actually_failed_the_recorded_branches(self):
        from tools import comparison

        original = gate.read(gate.ROOT / "quality/evidence/v3.0.0.json")
        frozen = {
            k: self.documents[k] for k in ("0001-delivery.json", "0002-handoff.json", "0003-trial.json")
        }
        self.assertEqual(original["contract"], gate.digest(gate.encoded(frozen)))
        self.assertEqual(
            original["application"], "ad8d9017673a431f5673f545e492f5e0c78469ebc836204982b785a802a80e52"
        )
        old = original["observations"]
        cases = {k: case for doc in frozen.values() for k, case in doc["cases"].items()}
        self.assertEqual(set(old), set(cases))
        for key, row in old.items():
            self.assertNotIn("error", row)
            self.assertTrue(row["failures"], key)
            self.assertEqual(gate.difference(cases[key], row["actual"]), row["failures"])
        # The reference must expose the original failures, not just missing support or an exception.
        self.assertTrue(old["N01"]["actual"]["deny"]["archive"])
        self.assertTrue(old["N02"]["actual"]["deny"]["active"])
        self.assertEqual(old["N03"]["actual"]["deny"]["wrong_tickets"], 2)
        self.assertEqual(old["N05R"]["actual"]["recover"]["attributed_calls"], 0)
        good = {k: dict(input=v["input"], actual=cases[k]["expect"], failures=[]) for k, v in old.items()}
        comparison.verify_observations(cases, old, good, cases)
        for change in (
            lambda d: d.pop("N01"),
            lambda d: d["N02"].update(input={"question_number": 1}),
            lambda d: d["N03"].update(error="crash"),
            lambda d: d["N04"].update(failures=["artificial failure"]),
            lambda d: d.update(N05=good["N05"]),
            lambda d: d["N06"]["actual"].pop("recover"),
            lambda d: d["N07"].update(actual={}, failures=["missing observations"]),
        ):
            altered = deepcopy(old)
            change(altered)
            with self.assertRaises(ValueError):
                comparison.verify_observations(cases, altered, good, cases)
        preserved = {k: dict(v, preserve="原有流程，保留同一判据") for k, v in cases.items()}
        comparison.verify_observations(preserved, good, good, cases)
        with self.assertRaises(ValueError):
            comparison.verify_observations(preserved, old, good, cases)

    def test_delayed_refresh_keeps_the_original_failure_and_both_live_user_paths(self):
        prior = gate.read(gate.ROOT / "quality/evidence/f838db9.json")
        observed = prior["observations"]["N08"]
        self.assertEqual(
            prior["application"], "4fae66764b07d2477a2e5c7ecd5f4e6b3d3ca885a1f7b6ad390c45bce2de942b"
        )
        self.assertEqual(gate.difference(self.cases["N08"], observed["actual"]), observed["failures"])
        self.assertIn("deny.waiting_for_view", observed["failures"])
        self.assertIn("recover.saved_explained", observed["failures"])
        self.assertTrue(observed["actual"]["allow"]["saved_once"])
        self.assertTrue(observed["actual"]["deny"]["input_retained"])
        self.assertEqual(
            set(outcomes.matrix()["N08"]), {"probe:N08", "tools/check_hub.py", "tools/portable.py"}
        )
        self.assertLessEqual({"verify_refresh", "verify_archive"}, outcomes.UI_PATHS["check_hub"])

    def test_protected_evidence_and_release_scope_cannot_be_substituted(self):
        from tools import comparison

        for path in ("pyproject.toml", "tools/build_desktop.py", "tools/portable.py", "tools/build.py"):
            with self.assertRaises(ValueError):
                gate.check_diff(self.documents, self.documents, [path])
        scope = {"commit": "a" * 40, "contracts": ["0001-delivery.json"], "cases": ["N01"]}
        before = gate.read(gate.ROOT / "quality/evidence/v3.0.0.json")
        before["observations"] = {"N01": before["observations"]["N01"]}
        before["application"] = gate.digest(b"old")
        after = deepcopy(before)
        after["observations"]["N01"].update(actual=self.first["N01"]["expect"], failures=[])
        tested = {**scope, "before": before}
        with (
            patch.object(comparison, "scope", return_value=scope),
            patch.object(comparison, "base_program", return_value=b"old"),
        ):
            comparison.verify(tested, after, scope["commit"])
            for mutate in (
                lambda d: d.update(commit="b" * 40),
                lambda d: d.update(cases=[]),
                lambda d: d["before"].update(seed=1),
                lambda d: d["before"].update(application=gate.digest(b"replaced")),
                lambda d: d["before"].update(contract="unrelated"),
            ):
                bad = deepcopy(tested)
                mutate(bad)
                with self.assertRaises(ValueError):
                    comparison.verify(bad, after, scope["commit"])

    def test_missing_required_probe_and_invalid_preservation_declaration_are_rejected(self):
        for key in gate.REQUIRED:
            copy = deepcopy(self.documents)
            for doc in copy.values():
                doc["cases"].pop(key, None)
            with self.assertRaises(ValueError):
                gate.catalog(copy)
        for override in (dict(preserve=True), dict(preserve=" "), dict(goal=""), dict(passed=True)):
            copy = deepcopy(self.documents)
            copy["0001-delivery.json"]["cases"]["N01"].update(override)
            with self.assertRaises(ValueError):
                gate.catalog(copy)

    def test_changed_program_unscoped_report_and_missing_desktop_proof_cannot_release(self):
        required = set().union(*outcomes.matrix().values())
        ids = sorted(outcomes.identities(outcomes.discovered()))
        results = {k: {"state": "passed", "assertions_reached": 1000} for k in required}
        for key, paths in outcomes.UI_PATHS.items():
            results[f"tools/{key}.py"]["workflows"] = sorted(paths)
        results["tools/portable.py"].update(
            platform="linux-x64", sha256="c" * 64, trial=outcomes.TRIAL_RESULT
        )
        source = {"dirty": False, "commit": "c" * 40}
        receipt = dict(
            schema=outcomes.SCHEMA,
            limits=outcomes.LIMITS,
            artifact_sha256=gate.digest(b"measured"),
            baseline=outcomes.LOCK,
            ok=True,
            mode="full",
            source=source,
            tests=dict(
                ok=True,
                all_tests=True,
                passed=len(ids),
                total=len(ids),
                passed_ids=ids,
                skipped=[],
                failed=[],
                expected_failures=[],
                missing_or_not_passed=[],
            ),
            comparison={"commit": "a" * 40},
            challenge={},
            results=results,
            outcomes=outcomes.summarize(outcomes.matrix(), results),
        )
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(outcomes, "source", return_value=source),
            patch.object(gate, "bundle", return_value=b"measured"),
            patch.object(gate, "verify"),
            patch.object(outcomes.comparison, "verify"),
            patch.object(outcomes, "discovered", return_value=[]),
            patch.object(outcomes, "identities", return_value=ids),
        ):
            artifact = Path(folder) / "candidate.pyz"
            artifact.write_bytes(b"measured")
            outcomes.verify(receipt, all_tests=True, artifact=artifact)
            for change in (
                lambda d: d.pop("comparison"),
                lambda d: d.update(limits=[]),
                lambda d: d.pop("artifact_sha256"),
                lambda d: d["comparison"].update(commit=source["commit"]),
                lambda d: d["source"].update(dirty=True),
                lambda d: d["tests"]["passed_ids"].pop(),
                lambda d: d["tests"].update(all_tests=False),
                lambda d: d["results"]["tools/portable.py"].pop("trial"),
                lambda d: d["results"]["tools/check_hub.py"]["workflows"].remove("transfer_ticket"),
                lambda d: d["results"]["tools/portable.py"]["trial"].update(preview=[30, 3]),
                lambda d: d["results"]["tools/portable.py"]["trial"].update(unapproved_run=0),
                lambda d: d["results"]["probe:N03"].update(state="not_run"),
            ):
                bad = deepcopy(receipt)
                change(bad)
                with self.assertRaises(ValueError):
                    outcomes.verify(bad, all_tests=True, artifact=artifact)
            artifact.write_bytes(b"different build")
            with self.assertRaises(ValueError):
                outcomes.verify(receipt, all_tests=True, artifact=artifact)
