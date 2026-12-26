"""Cross-language fixtures are data only, and need no language toolchains."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from repo_agency import insight


class InsightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def put(self, path, text=""):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        return path

    @staticmethod
    def edges(report):
        return {(d["source"], d["target"]) for d in report["dependencies"]}

    def test_python_relative_imports_absolute_src_layout_and_tests(self):
        self.put("pyproject.toml", '[project]\ndependencies=["fastapi>=0.1", "pytest"]')
        self.put("src/app/__init__.py")
        db = self.put("src/app/data/store.py")
        billing = self.put("src/app/billing/usage.py", "from ..data.store import query\n")
        api = self.put("src/app/api/routes.py", "from app.billing import usage\n")
        test = self.put("tests/test_routes.py", "from app.api.routes import handler\n")
        report = insight.analyze(self.root)
        self.assertEqual(report["languages"], {"Python": 5})
        self.assertEqual(report["frameworks"], ["FastAPI", "pytest"])
        self.assertIn(["python3", "-B", "-m", "pytest"], report["checks"])
        self.assertEqual(self.edges(report), {(billing, db), (api, billing), (test, api)})
        self.assertIn({"source": "billing", "target": "data"}, report["module_dependencies"])
        # Dependencies and consumers expand one hop only.
        selected = insight.impact(report, "调整逻辑", [billing])
        self.assertEqual(selected[0], billing)
        self.assertEqual(set(selected), {billing, db, api})
        self.assertIn(billing, insight.impact(report, "修复席位计费", []))
        self.assertEqual(report, json.loads(json.dumps(report)))

    def test_node_typescript_imports_scripts_and_consumer(self):
        self.put(
            "package.json",
            json.dumps(
                {
                    "scripts": {
                        "test": "do-not-copy-secret",
                        "lint": "my-lint",
                        "install": "do-not-run",
                    },
                    "dependencies": {"next": "latest", "react": "latest"},
                    "devDependencies": {"vitest": "latest"},
                }
            ),
        )
        self.put("pnpm-lock.yaml")
        component = self.put("src/ui/Page.tsx", 'import {count} from "@/lib/pages.js";\n')
        pages = self.put("src/lib/pages.ts", 'export {count} from "./utils";')
        utils = self.put("src/lib/utils/index.ts")
        test = self.put("tests/pages.test.js", 'const {count} = require("../src/lib/pages")')
        entry = self.put("src/main.ts", 'import("./ui/Page")')
        report = insight.analyze(self.root)
        self.assertEqual(report["languages"], {"JavaScript": 1, "TypeScript": 4})
        self.assertEqual(report["frameworks"], ["Next.js", "React", "Vitest"])
        self.assertEqual(report["checks"], [["pnpm", "run", "lint"], ["pnpm", "test"]])
        self.assertEqual(report["entrypoints"], [entry])
        self.assertEqual(report["tests"], [test])
        self.assertEqual(
            self.edges(report), {(component, pages), (pages, utils), (test, pages), (entry, component)}
        )
        self.assertNotIn("do-not-", json.dumps(report))
        self.assertIn(test, insight.impact(report, "分页", []))

    def test_java_cross_package_imports_and_go_module_imports(self):
        self.put("pom.xml", "<artifactId>spring-boot-starter-web</artifactId>")
        app = self.put(
            "src/main/java/com/acme/App.java",
            "package com.acme; import com.acme.account.Member;\nclass App {}",
        )
        member = self.put(
            "src/main/java/com/acme/account/Member.java", "package com.acme.account;\nclass Member {}"
        )
        self.put("service/go.mod", "module company.internal/saas\n")
        main = self.put(
            "service/main.go",
            """package main
import (
    "github.com/gin-gonic/gin"
    m "company.internal/saas/internal/ledger"
)
""",
        )
        ledger = self.put("service/internal/ledger/amount.go", "package ledger")
        self.put("service/internal/ledger/amount_test.go", "package ledger")
        report = insight.analyze(self.root)
        self.assertEqual(report["frameworks"], ["Gin", "Spring Boot"])
        self.assertIn(["mvn", "test"], report["checks"])
        self.assertIn(["go", "-C", "service", "test", "./..."], report["checks"])
        self.assertEqual(self.edges(report), {(app, member), (main, ledger)})
        self.assertNotIn("company.internal", json.dumps(report))

    def test_supplied_inventory_is_authoritative_and_never_executes_project_code(self):
        selected = self.put("billing.py", "raise RuntimeError('secret-source-content')")
        self.put("server.py", "import fastapi")
        nested = self.put("apps/client/package.json", '{"scripts":{"test":"never-run"}}')
        with patch.object(insight.snapshot, "capture", side_effect=AssertionError("rescanned")):
            empty = insight.analyze(self.root, [])
            report = insight.analyze(self.root, [selected, selected, nested])
        self.assertEqual(empty["modules"], [])
        self.assertEqual(report["languages"], {"Python": 1})
        self.assertEqual(report["frameworks"], [])
        self.assertEqual(report["checks"], [["npm", "--prefix", "apps/client", "test"]])
        self.assertNotIn("secret-source-content", json.dumps(report))
        self.assertNotIn("never-run", json.dumps(report))

    def test_hidden_files_traversal_links_and_sensitive_paths_are_excluded(self):
        private = self.put(".agency/local/state.py", "import fastapi")
        keys = self.put("secrets/db.py", "import django")
        config = self.put(".env.js", "import 'react'")
        normal = self.put("src/pages.js")
        paths = [private, keys, config, normal, "../outside.py", "/root/app.py"]
        try:
            (self.root / "linked.py").symlink_to(self.root / private)
            (self.root / "dir").symlink_to(self.root / "secrets", target_is_directory=True)
        except OSError:
            pass
        paths += ["linked.py", "dir/db.py"]
        report = insight.analyze(self.root, paths)
        self.assertEqual(report["languages"], {"JavaScript": 1})
        self.assertEqual(report["frameworks"], [])
        self.assertEqual(insight.impact(report, "分页", paths), [normal])
        self.assertNotIn("secrets", json.dumps(report))

    def test_partial_coverage_is_visible_and_invalid_input_does_not_leak(self):
        self.put("package.json", "private-invalid-json")
        self.put("module.py", "def broken(: private-error")
        self.put("huge.py", "import django\n" + "x" * 200)
        with patch.object(insight, "_MAX_FILE_BYTES", 60):
            report = insight.analyze(self.root)
        self.assertTrue(report["coverage"]["truncated"])
        self.assertEqual(report["coverage"]["errors"], 2)
        self.assertEqual(report["frameworks"], [])
        self.assertNotIn("private", json.dumps(report))
        self.assertEqual(insight.impact(report, "unrelated", []), [])

    def test_standalone_projects_and_matching_english_words(self):
        self.put("pages.js")
        self.put("pages.test.js", "const pages = require('./pages')")
        self.put("ui.js")
        self.put("test_tools.py", "import unittest")
        report = insight.analyze(self.root)
        self.assertIn(["node", "--test"], report["checks"])
        self.assertIn(["python3", "-B", "-m", "unittest", "discover", "-v"], report["checks"])
        self.assertEqual(insight.impact(report, "fix pagination", []), ["pages.js", "pages.test.js"])
        self.assertEqual(insight.impact(report, "build", []), [])
