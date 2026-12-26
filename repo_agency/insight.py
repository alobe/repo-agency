"""Bounded, offline project discovery. No project imports or build tools."""

import ast
from collections import Counter, defaultdict
import json
from pathlib import Path
import posixpath as posix
import re

from . import snapshot
from .project import safe


_MAX_FILES = 5000
_MAX_FILE_BYTES = 192 * 1024
_MAX_TOTAL_BYTES = 16 * 1024 * 1024
_MAX_EDGES = 12000
_JS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte")
_LANGUAGES = {
    **dict.fromkeys((".js", ".jsx", ".mjs", ".cjs"), "JavaScript"),
    **dict.fromkeys((".ts", ".tsx", ".mts", ".cts"), "TypeScript"),
    ".py": "Python",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".cs": "C#",
    ".c": "C",
    ".cpp": "C++",
    ".swift": "Swift",
    ".dart": "Dart",
    ".sql": "SQL",
    ".graphql": "GraphQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sh": "Shell",
}
_MANIFESTS = {
    "package.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "package-lock.json",
    "pyproject.toml",
    "Pipfile",
    "setup.cfg",
    "pytest.ini",
    "requirements.txt",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "go.mod",
    "Cargo.toml",
    "composer.json",
}
_PACKAGES = {
    "react": "React",
    "react-native": "React Native",
    "next": "Next.js",
    "vue": "Vue",
    "nuxt": "Nuxt",
    "@angular/core": "Angular",
    "svelte": "Svelte",
    "@sveltejs/kit": "SvelteKit",
    "express": "Express",
    "fastify": "Fastify",
    "@nestjs/core": "NestJS",
    "koa": "Koa",
    "vite": "Vite",
    "jest": "Jest",
    "vitest": "Vitest",
    "@playwright/test": "Playwright",
    "cypress": "Cypress",
    "django": "Django",
    "flask": "Flask",
    "fastapi": "FastAPI",
    "sqlalchemy": "SQLAlchemy",
    "starlette": "Starlette",
    "celery": "Celery",
    "pytest": "pytest",
    "github.com/gin-gonic/gin": "Gin",
    "github.com/labstack/echo": "Echo",
    "github.com/gofiber/fiber": "Fiber",
    "org.springframework.boot": "Spring Boot",
    "spring-boot": "Spring Boot",
    "laravel/framework": "Laravel",
    "symfony/framework-bundle": "Symfony",
}
_SKIP_DIRS = {"node_modules", "dist", "build", "venv", "vendor", "coverage", "target", "__pycache__"}
_SENSITIVE = re.compile(
    r"(^|[._/-])(secrets?|credentials?|(?:private|api)[-_]?keys?|access[-_]?token|passwords?|id_rsa)([._/-]|$)",
    re.I,
)
_TEST = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|(^|/)test_|[._](spec|test)\.|Tests?\.(java|kt)$")
_ENTRY = re.compile(
    r"(^|/)(main|app|server|manage|__main__|[^/]+Application|src/index)\.[^.]+$|^index\.[^.]+$"
)
_JS_IMPORT = re.compile(r"""\b(?:from\s*|import\s*(?:\(\s*)?|require\s*\(\s*)['"]([^'"\n]{1,400})['"]""")


def _eligible(root: Path, name: str) -> bool:
    parts = name.split("/")
    if any(not p or p.startswith(".") or p in _SKIP_DIRS for p in parts):
        return False
    if "\\" in name or ":" in name or not name.isprintable() or _SENSITIVE.search(name):
        return False
    if name.endswith((".min.js", ".min.css", ".d.ts", ".generated.ts")):
        return False
    if parts[-1] not in _MANIFESTS and posix.splitext(name)[1] not in _LANGUAGES:
        return False
    try:
        return safe(root, name).is_file()
    except (OSError, ValueError):
        return False


def _words(text: str) -> set[str]:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return set(re.findall("[a-z][a-z0-9]+|[一-鿿]+", text.lower()))


def _module(name: str) -> str:
    # Use real directory names whenever possible, dropping common layer names.
    layers = {
        "src",
        "app",
        "lib",
        "main",
        "tests",
        "test",
        "__tests__",
        "internal",
        "pkg",
        "api",
        "routes",
        "controllers",
        "services",
        "models",
        "views",
        "components",
        "features",
        "modules",
        "pages",
        "java",
        "kotlin",
        "python",
        "com",
        "org",
        "io",
        "net",
        "packages",
        "apps",
    }
    for segment in reversed(name.split("/")[:-1]):
        if segment.lower() not in layers:
            return segment
    stem = re.split(r"\.", posix.basename(name))[0]
    stem = re.sub(r"^test_|_test$|Tests?$", "", stem)
    return "root" if stem in {"", "app", "main", "index", "__init__"} else stem


def _python_imports(path: str, text: str):
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.replace(".", "/"), False
        elif isinstance(node, ast.ImportFrom):
            base = (node.module or "").replace(".", "/")
            if node.level:
                base = posix.normpath(posix.join(posix.dirname(path), "../" * (node.level - 1), base))
            if base:
                yield base, bool(node.level)
            for alias in node.names:
                if alias.name != "*":
                    yield posix.normpath(posix.join(base, alias.name)), bool(node.level)


def _js_target(source: str, spec: str, known: set[str]) -> str | None:
    if spec.startswith(("./", "../")):
        base = posix.normpath(posix.join(posix.dirname(source), spec))
    elif spec.startswith("@/"):
        root = source.partition("/src/")[0] + "/" if "/src/" in source else ""
        base = posix.normpath(root + "src/" + spec[2:])
    else:
        return None
    if base in known:
        return base
    if base.endswith(".js"):
        base = base[:-3]  # TypeScript projects using Node-style ESM specifiers
    for stem in (base, base + "/index"):
        for suffix in _JS:
            if stem + suffix in known:
                return stem + suffix
    return None


def _go_imports(text: str):
    block = False
    for raw in text.splitlines():
        line = raw.partition("//")[0].strip()
        if line.startswith(("import ", "import\t", "import(")):
            line = line[6:].strip()
            block = line.startswith("(")
        elif not block:
            continue
        yield from re.findall(r'["`]([^"`\n]{1,400})["`]', line)
        if ")" in line:
            block = False


def _node_manifest(text: str, folder: str, known: set[str], checks: set) -> set[str]:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("invalid package.json")
    locks = {
        "pnpm-lock.yaml": "pnpm",
        "yarn.lock": "yarn",
        "bun.lock": "bun",
        "package-lock.json": "npm",
    }
    declared = str(data.get("packageManager", "")).split("@")[0]
    manager = (
        declared
        if declared in locks.values()
        else next(
            (
                tool
                for prefix in (folder, "")
                for lock, tool in locks.items()
                if posix.join(prefix, lock) in known
            ),
            "npm",
        )
    )
    prefix = [manager]
    if folder:
        prefix += [{"npm": "--prefix", "pnpm": "--dir"}.get(manager, "--cwd"), folder]
    scripts = data.get("scripts")
    if isinstance(scripts, dict):
        for name in ("test", "lint", "typecheck", "type-check", "check"):
            script = scripts.get(name)
            if isinstance(script, str) and script.strip() and "no test specified" not in script.lower():
                checks.add((*prefix, *(["run"] if name != "test" or manager == "bun" else []), name))
    packages = set()
    for field in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
        if isinstance(data.get(field), dict):
            packages.update(data[field])
    return packages


def _manifest_packages(path: str, text: str, known: set[str], checks: set) -> set[str]:
    folder, name = posix.split(path)
    if name == "package.json":
        return _node_manifest(text, folder, known, checks)
    if name == "go.mod":
        checks.add(("go", *(["-C", folder] if folder else []), "test", "./..."))
        candidates = ("github.com/gin-gonic/gin", "github.com/labstack/echo", "github.com/gofiber/fiber")
    elif name == "pom.xml":
        checks.add(("mvn", *(["-f", path] if folder else []), "test"))
        candidates = ("org.springframework.boot", "spring-boot")
    elif name.startswith("build.gradle"):
        checks.add(("gradle", *(["-p", folder] if folder else []), "test"))
        candidates = ("org.springframework.boot", "spring-boot")
    elif name == "Cargo.toml":
        checks.add(("cargo", "test", *(["--manifest-path", path] if folder else [])))
        return set()
    elif name == "pytest.ini":
        return {"pytest"}
    elif name == "composer.json":
        candidates = ("laravel/framework", "symfony/framework-bundle")
    else:
        candidates = ("django", "flask", "fastapi", "sqlalchemy", "starlette", "celery", "pytest")
    # Only emit predefined labels. Never carry script bodies, URLs or versions into the report.
    text = re.sub(r"(?m)#.*$", "", text.casefold())
    return {k for k in candidates if re.search(r"(?<![\w-])" + re.escape(k) + r"(?!\w)", text)}


def _edges(pairs: set) -> list[dict]:
    return [{"source": source, "target": target} for source, target in sorted(pairs)]


def analyze(root: Path, paths: list[str] | None = None) -> dict:
    """Discover file-level imports and checks from a complete inventory."""
    root = Path(root)
    inventory = set(paths if paths is not None else snapshot.capture(root)["files"])
    names = sorted(inventory, key=lambda p: (posix.basename(p) not in _MANIFESTS, p))
    selected = []
    truncated = False
    for path in names:
        if _eligible(root, path):
            if len(selected) >= _MAX_FILES:
                truncated = True
                break
            selected.append(path)
    known = set(selected)
    manifests = [p for p in selected if posix.basename(p) in _MANIFESTS]
    sources = sorted(known.difference(manifests))
    languages = Counter(_LANGUAGES[posix.splitext(p)[1]] for p in sources)
    modules = defaultdict(list)
    owners = {p: _module(p) for p in sources}
    py_index = {}
    go_packages = defaultdict(list)
    for path in sources:
        modules[owners[path]].append(path)
        if path.endswith(".py"):
            module = path[:-3].removesuffix("/__init__")
            # Accommodate src/ and monorepo layouts. Ambiguous suffixes are not guessed.
            parts = module.split("/")
            for i in range(max(0, len(parts) - 10), len(parts)):
                key = "/".join(parts[i:])
                py_index[key] = path if key not in py_index else None
        elif path.endswith(".go") and not path.endswith("_test.go"):
            go_packages[posix.dirname(path)].append(path)

    evidence = defaultdict(set)
    links = set()
    checks = set()
    go_roots = {}
    java_types = {}
    java_refs = []
    reads = failures = 0
    remaining = _MAX_TOTAL_BYTES

    def link(source, target):
        nonlocal truncated
        if target and source != target:
            if len(links) < _MAX_EDGES:
                links.add((source, target))
            else:
                truncated = True

    for path in manifests + sources:
        filename = posix.basename(path)
        if filename.endswith((".lock", "-lock.yaml", "-lock.json")):
            continue
        if filename not in _MANIFESTS and not path.endswith((*_JS, ".py", ".go", ".java", ".kt")):
            continue
        try:
            local = safe(root, path)
            limit = min(remaining, _MAX_FILE_BYTES)
            if not limit or local.stat().st_size > limit:
                truncated = True
                continue
            with local.open("rb") as stream:
                raw = stream.read(limit + 1)
            remaining -= len(raw)
            if len(raw) > limit:
                truncated = True
                remaining = max(0, remaining)
                continue
            text = raw.decode("utf-8-sig")
            reads += 1
            packages = set()
            if filename in _MANIFESTS:
                packages = _manifest_packages(path, text, known, checks)
                if filename == "go.mod":
                    match = re.search(r"(?m)^[ \t]*module\s+(\S+)", text)
                    if match:
                        go_roots[match[1]] = posix.dirname(path)
            elif path.endswith(".py"):
                for spec, relative in _python_imports(path, text):
                    if not relative:
                        packages.add(spec.partition("/")[0].lower())
                    target = next((p for p in (spec + ".py", spec + "/__init__.py") if p in known), None)
                    link(path, target or (None if relative else py_index.get(spec)))
            elif path.endswith(_JS):
                for spec in _JS_IMPORT.findall(text):
                    if spec.startswith((".", "@/")):
                        link(path, _js_target(path, spec, known))
                    else:
                        packages.add("/".join(spec.split("/")[: 2 if spec.startswith("@") else 1]))
                if path.endswith((".vue", ".svelte")):
                    packages.add(posix.splitext(path)[1][1:])
            elif path.endswith(".go"):
                for spec in sorted(set(_go_imports(text))):
                    packages.add(re.sub(r"/v\d+$", "", spec))
                    prefix = spec
                    while prefix:
                        if prefix in go_roots:
                            folder = posix.join(
                                go_roots[prefix], spec[len(prefix) :].lstrip("/")
                            ).rstrip("/")
                            for target in go_packages.get(folder, []):
                                link(path, target)
                                if len(links) >= _MAX_EDGES:
                                    truncated = True
                                    break
                            break
                        prefix = prefix.rpartition("/")[0]
            else:
                package = re.search(r"(?m)^[ \t]*package\s+([\w.]+)", text)
                if package:
                    key = package[1] + "." + posix.splitext(filename)[0]
                    java_types[key] = path if key not in java_types else None
                for spec in re.findall(r"(?m)(?:^|;)[ \t]*import\s+(?:static\s+)?([\w.]{1,400})", text):
                    if spec.startswith("org.springframework.boot."):
                        packages.add("org.springframework.boot")
                    if len(java_refs) < _MAX_EDGES:
                        java_refs.append((path, spec))
                    else:
                        truncated = True
            for package in packages:
                if package in _PACKAGES:
                    evidence[_PACKAGES[package]].add(path)
        except (OSError, ValueError, SyntaxError, RecursionError):
            failures += 1
    for path, spec in java_refs:
        while spec and spec not in java_types:
            spec = spec.rpartition(".")[0]
        link(path, java_types.get(spec))

    tests = [p for p in sources if _TEST.search(p)]
    if "pytest" in evidence:
        checks.add(("python3", "-B", "-m", "pytest"))
    elif any(p.endswith(".py") for p in tests):
        start = ["-s", "tests"] if any(p.startswith("tests/") for p in tests) else []
        checks.add(("python3", "-B", "-m", "unittest", "discover", *start, "-v"))
    if any(p.endswith((".test.js", ".test.cjs", ".test.mjs")) for p in tests) and not any(
        cmd[0] in {"npm", "pnpm", "bun", "yarn"} and cmd[-1] == "test" for cmd in checks
    ):
        checks.add(("node", "--test"))

    module_links = {(owners[a], owners[b]) for a, b in links if b in owners and owners[a] != owners[b]}
    return {
        "languages": dict(sorted(languages.items())),
        "frameworks": sorted(evidence),
        "framework_evidence": {key: sorted(evidence[key]) for key in sorted(evidence)},
        "manifests": manifests,
        "entrypoints": [p for p in sources if _ENTRY.search(p)],
        "tests": tests,
        "modules": [{"name": name, "paths": values} for name, values in sorted(modules.items())],
        "dependencies": _edges(links),
        "module_dependencies": _edges(module_links),
        "checks": [list(command) for command in sorted(checks)],
        "coverage": {
            "files": len(selected),
            "read": reads,
            "skipped": len(names) - reads,
            "errors": failures,
            "truncated": truncated,
        },
    }


# A path hint, not a security classifier. The project rules still control reviews.
_TOPICS = (
    (
        ("租户", "工作区", "团队", "成员"),
        "tenant tenants org workspace workspaces team teams member membership",
    ),
    (
        ("登录", "认证", "权限", "授权", "鉴权"),
        "auth authentication login identity access permission permissions rbac oauth sso",
    ),
    (
        ("支付", "计费", "席位", "账单", "订阅", "退款"),
        "bill billing payment payments stripe seat seats invoice invoices subscription subscriptions refund checkout",
    ),
    (("订单", "购物车"), "order orders cart"),
    (("用户", "账户", "个人资料"), "user users account accounts profile"),
    (("分页", "页码"), "pagination paginate pager page pages"),
    (("搜索", "检索"), "search query"),
    (("通知", "消息", "邮件"), "notification notifications message messaging email mail"),
    (("隐私", "脱敏"), "privacy pii redact redaction"),
    (("迁移", "表结构"), "migration migrations schema"),
    (("翻译", "多语言", "国际化"), "locale locales translations i18n"),
)


def impact(report: dict, request: str, paths: list[str]) -> list[str]:
    """Order explicit files, matching source files and one-hop neighbors."""
    files = {p for module in report["modules"] for p in module["paths"]}
    known = files | set(report["manifests"])
    explicit = list(dict.fromkeys(p for p in paths if p in known))
    terms = _words(request) - {
        "add",
        "fix",
        "update",
        "test",
        "tests",
        "src",
        "the",
        "for",
        "and",
        "to",
        "in",
    }
    related = set()
    for hints, keywords in _TOPICS:
        words = set(keywords.split())
        if words & terms or any(h in request for h in hints):
            related.update(words)
    tests = set(report["tests"])

    def score(path: str) -> int:
        stem = posix.basename(path).split(".")[0]
        base = _words(stem) - {"test", "tests"}
        dirs = _words(posix.dirname(path))
        return (
            12 * (path in request)
            + 6 * len(terms & base)
            + 4 * len(terms & dirs)
            + 3 * len(related & base)
            + 2 * len(related & dirs)
            + 3 * (len(stem) > 1 and not stem.isascii() and stem in request)
        )

    matches = [(score(p), p) for p in files if p not in explicit]
    matches.sort(key=lambda item: (item[1] in tests, -item[0], item[1]))
    seeds = explicit + [p for points, p in matches if points][:6]
    focus = set(seeds)
    consumers, required = set(), set()
    for edge in report["dependencies"]:
        source, target = edge["source"], edge["target"]
        if source in focus:
            required.add(target)
        if target in focus:
            consumers.add(source)
    neighbors = sorted((consumers | required) - focus, key=lambda p: (p not in tests, p))
    return seeds + neighbors[:18]
