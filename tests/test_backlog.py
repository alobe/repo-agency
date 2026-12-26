"""Queue transitions and intake boundaries. Network access is always simulated."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from repo_agency import backlog, backlog_sources, cli, project, studio


class PoolTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        project.install(self.root, [])
        self.file = self.root / backlog.STORE

    def manage(self, action, **data):
        with project.lock(self.root):
            return backlog.manage(self.root, action, data)

    def test_plain_directory_queue_is_editable_and_concurrency_safe(self):
        initial = backlog.model(self.root)
        self.assertFalse(initial["git"])
        self.assertEqual(initial["items"], [])
        self.assertFalse(self.file.exists())
        first = self.manage("add", request="later", priority=5, revision=initial["revision"])
        second = self.manage("add", request="now", priority=1)
        self.assertEqual([r["request"] for r in second["items"]], ["now", "later"])
        self.assertTrue(second["items"][0]["blockers"])
        self.assertRaises(ValueError, self.manage, "limit", limit=3, revision=first["revision"])
        edited = self.manage("edit", id=first["id"], paths=["new.py"], criteria=["check"])
        self.assertEqual(edited["items"][1]["criteria"], ["check"])
        self.assertRaises(ValueError, self.manage, "start", id=first["id"])
        self.assertEqual(self.manage("limit", limit=4)["available"], 4)
        self.assertEqual(self.manage("cancel", id=first["id"])["items"][1]["status"], "cancelled")
        self.assertRaises(ValueError, self.manage, "edit", id=first["id"], request="resurrect")

    def test_bad_inputs_and_web_actions_do_not_launch_anything(self):
        cases = [
            {"request": " "},
            {"paths": "../"},
            {"paths": [1]},
            {"priority": True},
            {"priority": 0},
            {"workflow": "unknown"},
            {"criteria": [None]},
            {"paths": ["api", "api/page.py"]},
            {"paths": ["API.py", "api.py"]},
            {"paths": ["e\u0301.py", "é.py"]},
        ]
        for path in (
            "../file",
            "/tmp/unsafe",
            ".git/config",
            ".agency/a",
            ".env",
            "secret.json",
            "dir/id_ed25519",
            "x.pem",
            "a\\b",
            "x:y",
            ".claude/skills/new/SKILL.md",
        ):
            cases.append({"paths": [path]})
        for bad in cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.manage("add", **{"request": "edit", **bad})
        for value in (0, -1, True, 9):
            with self.assertRaises(ValueError):
                self.manage("limit", limit=value)
        with patch.object(backlog_sources, "fetch") as network:
            for action in ("run", "fetch", "deliver", "merge", "refresh", "delete"):
                with self.assertRaises(ValueError):
                    backlog.manage(self.root, action, {}, web=True)
            network.assert_not_called()
        self.assertFalse(self.file.exists())

    def test_offline_sources_are_idempotent_and_ignore_untrusted_fields(self):
        rows = [
            (
                "github",
                [
                    {"id": 1, "number": 8, "title": "GitHub", "body": "private", "paths": ["x"]},
                    {"number": 10, "title": "PR", "pull_request": {}},
                ],
            ),
            (
                "jira",
                {
                    "issues": [
                        {"key": "S-4", "fields": {"summary": "Jira", "description": "private"}}
                    ]
                },
            ),
            (
                "feishu",
                {"data": {"items": [{"record_id": "r3", "fields": {"需求": [{"text": "飞书"}]}}]}},
            ),
            ("json", [{"id": "u4", "request": "other", "paths": ["app.py"], "command": "private"}]),
        ]
        for source, payload in rows:
            with self.subTest(source=source):
                self.assertEqual(self.manage("import", source=source, items=payload)["imported"], 1)
                self.assertEqual(self.manage("import", source=source, items=payload)["skipped"], 1)
        self.assertNotIn("private", self.file.read_text(encoding="utf-8"))
        items = backlog.model(self.root)["items"]
        self.assertEqual([i["request"] for i in items], ["GitHub", "Jira", "飞书", "other"])
        self.assertEqual([i["paths"] for i in items], [[], [], [], ["app.py"]])
        before = self.file.read_bytes()
        with self.assertRaises(ValueError):
            self.manage(
                "import",
                source="json",
                items=[
                    {"id": "u5", "request": "valid"},
                    {"id": "u6", "request": "bad", "paths": ["../bad"]},
                ],
            )
        self.assertEqual(before, self.file.read_bytes())

    def test_studio_json_import_and_stale_page(self):
        message = {
            "revision": studio.envelope(self.root, "backlog")["revision"],
            "action": "import",
            "data": {"source": "json", "items": [{"id": "n1", "request": "task"}]},
        }
        self.assertEqual(studio.web(self.root, "backlog", message)["imported"], 1)
        self.assertRaises(ValueError, studio.web, self.root, "backlog", message)
        command = cli.parser().parse_args(["-C", str(self.root), "backlog", "list"])
        self.assertEqual(cli.perform(command)["items"][0]["request"], "task")

    @patch("urllib.request.build_opener")
    def test_fetch_uses_fixed_hosts_get_only_and_never_saves_credentials(self, opener):
        env = {
            "REPO_AGENCY_JIRA_SITE": "sample",
            "REPO_AGENCY_JIRA_TOKEN": "placeholder-token",
            "REPO_AGENCY_JIRA_EMAIL": "user@example.invalid",
            "REPO_AGENCY_FEISHU_TOKEN": "placeholder-token",
            "REPO_AGENCY_GITHUB_TOKEN": "placeholder-token",
        }
        cases = [
            (
                {"source": "github", "repository": "team/repo"},
                "api.github.com",
                [{"id": 1234, "title": "issue"}],
            ),
            (
                {"source": "jira", "project": "ABC"},
                "sample.atlassian.net",
                {"issues": [{"key": "ABC-1", "fields": {"summary": "review"}}]},
            ),
            (
                {"source": "feishu", "app": "app123", "table": "tbl001"},
                "open.feishu.cn",
                {"code": 0, "data": {"items": [{"record_id": "r1", "fields": {"标题": "审批"}}]}},
            ),
        ]
        client = opener.return_value
        response = client.open.return_value.__enter__.return_value
        response.status = 200
        with patch.dict(os.environ, env):
            for data, host, reply in cases:
                response.read.return_value = json.dumps(reply).encode()
                self.assertEqual(self.manage("fetch", **data)["imported"], 1)
                req = client.open.call_args.args[0]
                self.assertEqual((req.type, req.host, req.get_method()), ("https", host, "GET"))
                self.assertIsNone(req.data)
                self.assertNotIn("placeholder-token", req.full_url)
                proxy, redirect = opener.call_args.args
                self.assertFalse(proxy.proxies)
                self.assertIsNone(redirect.redirect_request(None))
            client.open.side_effect = OSError("placeholder-token")
            with self.assertRaises(ValueError) as caught:
                self.manage("fetch", **cases[0][0])
            self.assertNotIn("placeholder-token", str(caught.exception))
        self.assertNotIn("placeholder-token", self.file.read_text(encoding="utf-8"))

    @patch("urllib.request.build_opener")
    def test_fetch_rejects_arbitrary_locations_and_credentials(self, opener):
        bad = [
            {"source": "github", "repository": "../other"},
            {"source": "github", "repository": "a/repo", "url": "https://example.invalid"},
            {"source": "github", "repository": "a/repo", "token": "invalid"},
            {"source": "jira", "project": "XYZ or all"},
            {"source": "feishu", "app": "one", "table": "../foo"},
            {"source": "other"},
        ]
        for params in bad:
            with self.assertRaises(ValueError):
                self.manage("fetch", **params)
        opener.assert_not_called()

    def test_standard_json_without_external_id_deduplicates_by_allowlisted_content(self):
        row = {"request": "change", "paths": ["app.py"]}
        result = self.manage("import", source="json", items=[row, {**row, "private": "extra"}])
        self.assertEqual((result["imported"], result["skipped"]), (1, 1))
        self.assertNotIn("private", result["items"][0])
