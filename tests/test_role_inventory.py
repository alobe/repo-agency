"""Keep the shipped role inventory complete and reproducible, without PyYAML or a model."""

import json
from pathlib import Path
import tempfile
import unittest

from tools import audit_roles


class RoleInventoryTests(unittest.TestCase):
    def test_report_matches_bundled_guides_and_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            source, rows = audit_roles.inspect(Path(directory))
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertEqual(len(rows), 284)
        self.assertEqual(len({r["部门"] for r in rows}), 18)
        self.assertEqual(sum(bool(r["工具"]) for r in rows), 17)
        self.assertEqual(sum(bool(r["服务"]) for r in rows), 4)
        self.assertEqual(audit_roles.render(source, rows), audit_roles.REPORT.read_text("utf-8"))
        entries = {r["ID"]: r for r in rows}
        self.assertIn("禁止付款", entries["accounts-payable-agent"]["核对依据"])
        self.assertEqual(entries["agents-orchestrator"]["默认分工"], "只读")
        self.assertEqual(entries["engineering-backend-architect"]["默认分工"], "可开发")
        self.assertIn("Gemini API", entries["marketing-carousel-growth-engine"]["服务"])
        self.assertIn("Bash", entries["paid-media-auditor"]["工具"])

    def test_line_hints_skip_code_and_preserve_source_positions(self):
        example = "---\nname: Example\ndescription: Split\n  over lines.\n---\n# Mission\n```\ninput\n```\nOutput\nVerify\n"
        meta = {"name": "Example", "description": "Split over lines."}
        fields, tools, services = audit_roles.describe(example, "example", meta)
        self.assertEqual(fields, {"职责": 6, "输入": None, "交付": 10, "验证": 11})
        self.assertEqual((tools, services), ("", ""))
        with self.assertRaisesRegex(ValueError, "description"):
            audit_roles.describe(example, "example", dict(meta, description="Changed"))

    def test_missing_guards_and_duplicate_json_keys_fail(self):
        for guide in (
            {"label": "看板"},
            {"label": "看板", "evidence": " "},
            {"label": "看板", "evidence": "核对", "tools": "Write"},
        ):
            with self.assertRaises(ValueError):
                audit_roles.check_guide("example", guide)
        with self.assertRaisesRegex(ValueError, "Duplicate key"):
            json.loads('{"id":1,"id":2}', object_pairs_hook=audit_roles.unique)


if __name__ == "__main__":
    unittest.main()
