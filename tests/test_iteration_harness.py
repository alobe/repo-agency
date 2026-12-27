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
