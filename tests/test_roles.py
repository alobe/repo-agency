"""Tests exercise the actual vendored catalog, without Git, YAML or network."""

import json
import subprocess
import sys
import tempfile
import unittest
from importlib.resources import files
from pathlib import Path

from repo_agency import roles
from repo_agency.project import bundle


class CatalogTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.local = self.root / ".agency" / "roles"
        self.local.mkdir(parents=True)

    def test_offline_source_license_and_every_body(self):
        data = files("repo_agency").joinpath("data")
        index = json.loads(data.joinpath("catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(index["commit"], "da7d0e86cf249f9912e9352c0e882ad52b7d8b54")
        self.assertIn(
            "AgentLand Contributors",
            data.joinpath("LICENSE-agency-agents.txt").read_text(encoding="utf-8"),
        )
        catalog = roles.load_catalog(self.root)
        self.assertEqual(len(catalog), 284)
        self.assertEqual({*catalog}, {*index["roles"]})
        self.assertEqual(catalog["unity-architect"]["division"], "game-development")
        for key, value in catalog.items():
            with self.subTest(role=key):
                self.assertEqual(set(value), {"name", "description", "division"})
                body = roles.role_body(self.root, key)
                self.assertTrue(body.strip())
                self.assertFalse(body.startswith("---\nname:"))

    def test_redistribution_includes_both_license_notices(self):
        from zipfile import ZipFile

        archive = self.root / "release.pyz"
        archive.write_bytes(bundle())
        with ZipFile(archive) as package:
            self.assertEqual(
                package.read("repo_agency/data/LICENSE-repo-agency.txt"),
                (Path(__file__).resolve().parents[1] / "LICENSE").read_bytes(),
            )
            self.assertIn(
                b"AgentLand Contributors",
                package.read("repo_agency/data/LICENSE-agency-agents.txt"),
            )

    def test_import_from_zip_without_site_packages(self):
        archive = self.root / "offline.pyz"
        archive.write_bytes(bundle())
        code = """
import sys
from pathlib import Path
sys.path.insert(0, "offline.pyz")
from repo_agency import roles
assert len(roles.load_catalog(Path.cwd())) == 284
assert "Backend Architect" in roles.role_body(Path.cwd(), "engineering-backend-architect")
assert roles.default_rules()
"""
        subprocess.run([sys.executable, "-I", "-S", "-c", code], cwd=self.root, check=True)

    def test_search_metadata_and_chinese_hints(self):
        for query, expected in (
            ("engineering-api-platform-engineer", "engineering-api-platform-engineer"),
            ("Code Reviewer", "engineering-code-reviewer"),
            ("多租户权限", "engineering-identity-access-engineer"),
            ("subscription billing", "engineering-payments-billing-engineer"),
            ("数据库迁移", "engineering-database-reliability-engineer"),
            ("SSO", "engineering-identity-access-engineer"),
        ):
            with self.subTest(query=query):
                matches = roles.search(self.root, query, limit=1)
                self.assertEqual([r["id"] for r in matches], [expected])
        self.assertEqual(roles.search(self.root, "unmatchedqxyz"), [])
        self.assertEqual(len(roles.search(self.root, "", limit=300)), 284)
        with self.assertRaises(ValueError):
            roles.search(self.root, "", limit=0)

    def test_custom_role_uses_first_body_line_and_stays_local(self):
        text = "# 台账专家\n\n核对冲销记录。\n\n不应参与元数据检索的正文"
        role = self.local / "ledger-auditor.md"
        role.write_text(text, encoding="utf-8")
        (hit,) = roles.search(self.root, "冲销")
        self.assertEqual(
            hit,
            {
                "id": "ledger-auditor",
                "name": "台账专家",
                "description": "核对冲销记录。",
                "division": "project",
            },
        )
        self.assertEqual(roles.search(self.root, "不应参与元数据检索的正文"), [])
        self.assertEqual(roles.role_body(self.root, hit["id"]), text)
        role.unlink()
        self.assertNotIn(hit["id"], roles.load_catalog(self.root))

    def test_custom_roles_reject_ambiguous_ids_and_empty_bodies(self):
        for filename, text in (
            ("engineering-code-reviewer.md", "# Shadow\nRole"),
            ("build.md", "# Reserved\nRole"),
            ("a_bad_id.md", "# Invalid\nRole"),
            ("empty.md", "# Missing body\n   "),
            ("malformed.md", "Missing title\nDescription"),
        ):
            with self.subTest(filename=filename):
                path = self.local / filename
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    roles.load_catalog(self.root)
                with self.assertRaises(ValueError):
                    roles.role_body(self.root, path.stem)
                path.unlink()
        for key in ("../outside", "/abs", "a/b", ".hidden", "", "no-such-role"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                roles.role_body(self.root, key)

    def test_project_role_links_are_refused(self):
        outside = self.root / "elsewhere.md"
        outside.write_text("# Unexpected\nNot a project role", encoding="utf-8")
        link = self.local / "linked.md"
        try:
            link.symlink_to(outside)
        except OSError as error:
            self.skipTest(f"Symlink creation unavailable: {error}")
        with self.assertRaises(ValueError):
            roles.load_catalog(self.root)
        with self.assertRaises(ValueError):
            roles.role_body(self.root, "linked")
        link.unlink()
        self.local.rmdir()
        self.local.symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            roles.load_catalog(self.root)


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.rules = roles.default_rules()

    def test_default_rule_targets_and_independent_copies(self):
        with tempfile.TemporaryDirectory() as root:
            roles.validate_rules(self.rules, roles.load_catalog(Path(root)))
        self.rules[0]["keywords"].clear()
        self.assertNotEqual(self.rules, roles.default_rules())

    def test_tenant_billing_hits_are_explained_and_deduplicated(self):
        hits = roles.route(
            "多租户 SaaS 查询已使用席位", ["billing.py", "apps/a/billing/models.py"], self.rules
        )
        self.assertEqual([r["id"] for r in hits], ["identity", "billing"])
        self.assertIn("租户", hits[0]["reason"])
        self.assertIn("billing.py", hits[1]["reason"])
        self.assertIn("席位", hits[1]["reason"])
        self.assertTrue(all(hit["acceptance"].strip() for hit in hits))

    def test_tokens_do_not_match_substrings_or_regexes(self):
        self.assertEqual(roles.route("Build a rapid prototype by author", ["author.py"], self.rules), [])
        self.assertEqual(roles.route("修复一处错字", ["teams.py"], self.rules), [])
        hits = roles.route("为SSO添加 single-sign-on，排查 N+1", [], self.rules)
        self.assertEqual([hit["id"] for hit in hits], ["identity", "performance"])

    def test_paths_can_independently_activate_review(self):
        for path, risk in (
            ("auth.py", "identity"),
            ("./migrations/01.sql", "migration"),
            ("apps/storage/db/migrations/001.sql", "migration"),
            (r"ui\Form.TSX", "frontend"),
            ("server/api/list.py", "api"),
            (".github/workflows/test.yml", "delivery"),
        ):
            with self.subTest(path=path):
                (hit,) = roles.route("tidy up", [path], self.rules)
                self.assertEqual(hit["id"], risk)
                self.assertIn(path, hit["reason"])

    def test_custom_rules_preserve_separate_criteria_for_one_role(self):
        rules = [
            {
                "id": "layout",
                "role": "ledger",
                "paths": ["src/ledger/*"],
                "acceptance": "Verify layout.",
            },
            {
                "id": "round",
                "role": "ledger",
                "keywords": ["rounding"],
                "acceptance": "Verify rounding.",
            },
        ]
        roles.validate_rules(rules, {"ledger": {}})
        hits = roles.route("Correct rounding", ["src/ledger/amount.py"], rules)
        self.assertEqual([r["id"] for r in hits], ["layout", "round"])
        self.assertEqual(roles.route("Correct rounding", ["src/ledger/amount.py"], []), [])

    def test_invalid_config_is_reported_before_routing(self):
        valid = {"id": "custom", "role": "ledger", "keywords": ["ledger"], "acceptance": "Verify."}
        for bad in (
            None,
            {},
            [None],
            [valid, valid],
            [dict(valid, role="unknown")],
            [dict(valid, keywords=[])],
            [dict(valid, keywords=[""])],
            [dict(valid, paths="src/**")],
            [dict(valid, acceptance="  ")],
            [dict(valid, id="bad id")],
            [dict(valid, keyword=["typo"])],
            [dict(valid, role=["ledger"])],
            [dict(valid, keywords=["-"])],
        ):
            with self.subTest(rules=bad), self.assertRaises(ValueError):
                roles.validate_rules(bad, {"ledger": {}})
