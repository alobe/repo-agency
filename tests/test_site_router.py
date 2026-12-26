"""Compare the public browser preview with the CLI, without reading a user repo."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from repo_agency import agents, planner, project, roles


SITE = Path(__file__).resolve().parents[1] / "website"
NODE = shutil.which("node")
# Load the same two classic scripts in order. All visitor input travels as JSON.
DRIVER = """
const fs = require("fs");
const vm = require("vm");
const context = vm.createContext({}, {codeGeneration: {strings: false, wasm: false}});
for (const name of ["rules.js", "router.js"]) {
  vm.runInContext(fs.readFileSync(name, "utf8"), context, {filename: name});
}
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
const results = cases.map(([request, paths]) => {
  const route = context.previewRoute(request, Object.freeze(paths));
  const suggestions = paths.length ? [] : context.suggestTasks(route.hits);
  return {route, suggestions};
});
process.stdout.write(JSON.stringify(results));
"""


@unittest.skipUnless(NODE, "browser routing comparison requires Node.js")
class SiteRouterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name).resolve()
        project.install(cls.root, [])
        cls.config = project.read(cls.root, project.CONFIG)
        cls.writers = agents.writable_roles(cls.root, cls.config)

    def compare(self, cases):
        output = subprocess.run(
            [NODE, "-e", DRIVER],
            cwd=SITE,
            input=json.dumps(cases).encode(),
            stdout=subprocess.PIPE,
            timeout=20,
            check=True,
        )
        results = json.loads(output.stdout)
        self.assertEqual(len(results), len(cases))
        for (request, paths), response in zip(cases, results):
            with self.subTest(request=request, paths=paths):
                result = response["route"]
                self.assertEqual(set(result), {"hits", "tasks"})
                hits = roles.route(request, paths, self.config["rules"])
                if not paths:
                    owners = [hit["role"] for hit in hits if hit["role"] in self.writers]
                    self.assertEqual(
                        [task["role"] for task in response["suggestions"]],
                        owners or [self.config["implementer"]],
                    )
                self.assertEqual(len(result["hits"]), len(hits))
                for actual, expected in zip(result["hits"], hits):
                    self.assertEqual(set(actual), {"id", "role", "term", "path"})
                    self.assertEqual(actual["id"], expected["id"])
                    self.assertEqual(actual["role"], expected["role"])
                    term, path = actual["term"], actual["path"]
                    self.assertIsInstance(term, str)
                    self.assertIsInstance(path, str)
                    evidence = []
                    if term:
                        evidence.append(f"关键词「{term}」")
                    if path:
                        evidence.append(f"路径「{path}」")
                    self.assertEqual("，".join(evidence), expected["reason"])
                tasks = (
                    planner.automatic(self.root, request, self.config, {"dependencies": []}, paths)
                    if paths
                    else []
                )
                self.assertEqual(
                    result["tasks"],
                    [{k: t[k] for k in ("id", "role", "paths", "depends")} for t in tasks],
                )

    def test_all_bundled_terms_and_literal_keyword_boundaries(self):
        cases = [
            ("", []),
            ("build terraformers rapid oauth20 api2 foreseats", []),
            ("rapid API2 接口和api，创建UI表单", []),
            ("single_SIGN--on 和 Data\tEXPORT，n+1 与 end_to-end test", []),
            ("security\u0085review SIGN\u001cin ſubſcriptions staﬃng", []),
            ("</script> (.+) [ui] $1; neverCallMe()", []),
        ]
        for rule in self.config["rules"]:
            cases.extend((word.upper(), []) for word in rule["keywords"])
        self.compare(cases)

    def test_all_default_globs_at_root_and_in_nested_directories(self):
        cases = []
        for rule in self.config["rules"]:
            for glob in rule["paths"]:
                # The preview's linear matcher supports the bundled star patterns only.
                self.assertFalse(set(glob) & {"[", "?"})
                sample = glob.removeprefix("**/").replace("*", "sample")
                cases.append(("", [sample]))
                cases.append(("", ["pkg/v2/" + sample.upper()]))
        self.compare(cases)

    def test_role_precedence_grouping_and_dependencies(self):
        self.compare(
            [
                ("租户计费与席位", ["access.py", "billing.py", "test_service.py"]),
                ("invoice 退款 计费", ["billing.tsx", "billing/a.tsx", "billing/b.tsx"]),
                ("数据导出接口，只允许有权限的用户下载，个人信息必须脱敏", []),
                ("告警与无障碍、密钥、性能、模型评估、个人信息", []),
                ("事件重放和幂等", ["src/consumers/order.py", "app.py"]),
                ("键盘焦点", ["a11y/billing.tsx", "tests/billing.test.tsx", "privacy/user.py"]),
                ("模型评测与告警", ["evals/check.py", "alerts/limits.json", "llm/ask.ts"]),
                ("auth API", ["src/api/auth.ts", "src/pages/modal.vue", "src/api/v2/routes.ts"]),
                ("", ["app/[tenant]/page.tsx", "api/user.py", "docs/guide.md", "test_page.tsx"]),
                ("", ["a.py", "b.rs", "src/a.go", "a.py", "package.json", ".py", "info.rst"]),
                ("", ["teſt.jsx", "ſtripe.py", "file.rſt", "TEST.MD"]),
                ("", ["test/README.md", "__tests__/a.tsx", "playwright.config.js", "cypress/a.js"]),
                ("", ["a/billing/other/file.py", "api/v2/deep/service.go", "README.md"]),
                ("", ["__proto__/constructor.py", "constructor/__proto__.html", "guide.rst"]),
                ("", [f"folder{i}/work.py" for i in range(10)] + ["x.spec.ts", "docs/guide.md"]),
            ]
        )
