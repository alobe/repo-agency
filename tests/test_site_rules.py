"""Keep the public, offline planner in sync with the bundled CLI data."""

import json
from pathlib import Path
import tempfile
import unittest

from repo_agency import agents, planner, project, roles
from tools import export_site_rules


class SiteRulesTests(unittest.TestCase):
    def test_committed_file_matches_exporter(self):
        expected = export_site_rules.render().encode("utf-8")
        self.assertEqual(
            export_site_rules.OUTPUT.read_bytes(),
            expected,
            "Run python3 tools/export_site_rules.py to update website/rules.js",
        )

    def test_only_public_fields_match_a_new_project_in_rule_order(self):
        script = export_site_rules.OUTPUT.read_text(encoding="utf-8")
        self.assertTrue(script.startswith("const agencyRules = ["))
        self.assertTrue(script.endswith("};\n"))
        raw_rules, raw_defaults = script.split(";\nconst agencyDefaults = ")
        rules = json.loads(raw_rules.removeprefix("const agencyRules = "))
        defaults = json.loads(raw_defaults.removesuffix(";\n"))

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project.install(root, [])
            config = project.read(root, project.CONFIG)
            catalog = roles.load_catalog(root)
            writers = agents.writable_roles(root, config)
            backend = planner.automatic(root, "edit", config, {"dependencies": []}, ["source.py"])

        expected = []
        for rule in config["rules"]:
            expected.append(
                {
                    "id": rule["id"],
                    "role": rule["role"],
                    "keywords": rule.get("keywords", []),
                    "paths": rule.get("paths", []),
                    "acceptance": rule["acceptance"],
                    "name": catalog[rule["role"]]["name"],
                    "writable": rule["role"] in writers,
                }
            )
        self.assertEqual(rules, expected)
        ids = {
            "writer": config["implementer"],
            "reviewer": config["reviewer"],
            "backend": backend[0]["role"],
        }
        self.assertEqual(
            defaults,
            {key: {"role": role, "name": catalog[role]["name"]} for key, role in ids.items()},
        )
