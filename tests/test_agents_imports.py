"""The importer is offline by default and returns untrusted role data only."""

from importlib.resources import files
import io
import json
import unittest
from unittest.mock import patch

from repo_agency import agent_imports, agents, project
from tests.test_workflow import ProjectCase

CLAUDE = """---
name: 'billing-guard'
description: "Check a ledger: no double entries"
model: opus
tools: [Read, Bash]
permissionMode: acceptEdits
---
Check payment boundaries.
"""
CODEX = """name = "billing-guard"
description = 'Review reversals'
model = 'review-model'
sandbox_mode = "workspace-write"
developer_instructions = '''
Check "ledger".
# A heading
'''
"""
DSH = {
    "id": "billing-guard",
    "name": "Billing Guard",
    "plugins": [
        {"name": "@deepseek-ai/dsh-persona", "config": {"prefix": "Check.", "suffix": "Report."}}
    ],
    "tools": ["reader"],
    "permissionMode": "workspace-write",
}


class Imports(ProjectCase):
    def preview(self, **payload):
        return agents.manage(self.root, "preview", payload)

    def test_strips_external_modes_and_runtime_fields(self):
        for fmt, text, body in (
            ("claude", CLAUDE, "Check payment boundaries."),
            ("codex", CODEX, 'Check "ledger".\n# A heading'),
            ("dsh", json.dumps(DSH), "Check.\nReport."),
            ("dsh", '{"id":"billing-guard","model":"x","systemPrompt":"Check."}', "Check."),
        ):
            with self.subTest(fmt=fmt):
                result = self.preview(format=fmt, text=text)
                row = result["role"]
                self.assertEqual(row["id"], "billing-guard")
                self.assertEqual(row["mode"], "review")
                self.assertEqual(row["body"], body)
                self.assertEqual(row["runtime"], "")
                self.assertEqual(row["model"], "")
                self.assertFalse(row["tools"] or row["skills"] or row["knowledge"])
                self.assertGreaterEqual(len(result["warnings"]), 2)
        self.assertFalse((self.root / ".agency").exists())

    def test_toml_basic_multiline_and_plain_markdown(self):
        text = 'name = "audit"\ndeveloper_instructions = """\nInspect the "drift".\nReport."""'
        row = self.preview(text=text)["role"]
        self.assertEqual(row["body"], 'Inspect the "drift".\nReport.')
        row = self.preview(text="# 审计员\n复核账本。", id="auditor")["role"]
        self.assertEqual((row["name"], row["body"]), ("审计员", "复核账本。"))

    def test_pinned_agency_sources_have_supported_frontmatter(self):
        data = files("repo_agency").joinpath("data")
        for entry in data.iterdir():
            if entry.name.endswith(".md"):
                with self.subTest(filename=entry.name):
                    attrs, body, _ = agent_imports._parse(entry.read_text(encoding="utf-8"), "agency")
                    self.assertTrue(attrs["name"] and attrs["description"] and body.strip())
                    view = self.preview(format="agency", text=entry.read_text(encoding="utf-8"))
                    self.assertEqual(view["role"]["mode"], "review")
                    self.assertNotIn("\x04", view["role"]["body"])

    def test_unknown_executable_fields_or_ambiguous_syntax_rejected(self):
        for fmt, text in (
            ("claude", CLAUDE.replace("model:", "hooks:")),
            ("claude", CLAUDE.replace("tools:", "model:")),
            ("agency", "---\nname: &anchor agent\ndescription: *anchor\n---\nBody"),
            ("agency", "---\nname: a\ndescription: inspect\n   hooks: no\n---\nBody"),
            ("agency", "---\nname: a\nservices:\n  - name: x\n    exec: dangerous\n---\nBody"),
            ("codex", CODEX + "\n[mcp_servers.demo]\ncommand = 'run'"),
            ("codex", CODEX + "\nname = 'second'"),
            ("codex", CODEX.rstrip()[:-3]),
            ("dsh", '{"id":"a","prompt":"one","prompt":"two"}'),
            ("dsh", '{"id":"a","prompt":"one","instructions":"two"}'),
            ("dsh", '{"id":"a","prompt":"one","hooks":[]}'),
            ("dsh", json.dumps({**DSH, "plugins": [{"name": "exec", "config": {}}]})),
            ("markdown", "# Title\n"),
            ("unknown", "# Title\nContent"),
        ):
            with self.subTest(fmt=fmt, text=text), self.assertRaises(ValueError):
                self.preview(format=fmt, text=text)

    def test_discovery_only_reads_project_files_on_request(self):
        for path, text in (
            (".claude/agents/test.md", CLAUDE),
            (".codex/agents/test.toml", CODEX),
            (".dsh/presets/test.json", json.dumps(DSH)),
        ):
            project.write(self.root, path, text.encode())
        seen = agents.model(self.root)["discovered"]
        self.assertEqual({x["format"] for x in seen}, {"claude", "codex", "dsh"})
        for source in seen:
            self.assertEqual(self.preview(**source)["role"]["id"], "billing-guard")
        for path in (".env", "../outside", self.path.name, str(self.path)):
            with self.assertRaises(ValueError):
                self.preview(path=path)
        with self.assertRaises(ValueError):
            self.preview(path=seen[0]["path"], text=CLAUDE)

    def test_discovery_never_follows_links(self):
        link = self.root / ".claude/agents/test.md"
        link.parent.mkdir(parents=True)
        try:
            link.symlink_to(self.path)
        except OSError as exc:
            raise unittest.SkipTest(str(exc))
        self.assertEqual(agents.model(self.root)["discovered"], [])
        with self.assertRaises(ValueError):
            self.preview(path=".claude/agents/test.md")

    @patch.object(agent_imports.request, "build_opener")
    def test_only_explicit_cli_can_preview_one_pinned_github_file(self, opener):
        sha = "b" * 40
        raw = f"https://raw.githubusercontent.com/org/project/{sha}/agents/billing.md"
        for bad in (
            raw.replace(sha, "main"),
            raw.replace(".com/", ".com.bad/"),
            raw.replace("https", "http"),
            raw + "?token=x",
            raw + "#fragment",
            raw.replace("/agents/", "/../"),
            raw.replace("/agents/", "/%2e%2e/"),
            raw.replace("org/project", "org/proj@x"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.preview(github=bad)
        with self.assertRaises(ValueError):
            agents.manage(self.root, "preview", {"github": raw}, web=True)
        opener.assert_not_called()
        opener.return_value.open.return_value = io.BytesIO(CLAUDE.encode())
        url = f"https://github.com/org/project/blob/{sha}/agents/billing.md"
        self.assertEqual(self.preview(github=url)["role"]["id"], "billing-guard")
        opener.return_value.open.assert_called_once_with(raw, timeout=10)
        with self.assertRaises(ValueError):
            opener.call_args.args[0].redirect_request()
        opener.return_value.open.return_value = io.BytesIO(b"x" * 131073)
        with self.assertRaises(ValueError):
            self.preview(github=raw)
        self.assertFalse((self.root / ".agency").exists())
