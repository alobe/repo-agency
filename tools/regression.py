"""Compare test declarations with the trusted parent before running the candidate."""

import ast
import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile


def inventory(files):
    """Map a unittest identity to whether it previously contained explicit assertions."""
    result = {}
    for name, data in files:
        if not Path(name).match("test*.py"):
            continue
        module = name.removesuffix(".py").replace("/", ".")
        for cls in ast.parse(data, filename=name).body:
            if not isinstance(cls, ast.ClassDef):
                continue
            for node in cls.body:
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or not node.name.startswith(
                    "test"
                ):
                    continue
                key = f"{module}.{cls.name}.{node.name}"
                if key in result:
                    raise ValueError("测试重复定义 " + key)
                result[key] = any(
                    isinstance(n, ast.Assert)
                    or (
                        isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and n.func.attr.startswith("assert")
                    )
                    for n in ast.walk(node)
                )
    return result


def declared(root):
    return inventory(
        (p.relative_to(root).as_posix(), p.read_bytes()) for p in (root / "tests").rglob("test*.py")
    )


def guard(previous, current, baseline, workflows):
    missing = previous.keys() - current.keys()
    hollow = {key for key, checked in previous.items() if checked and key in current and not current[key]}
    if missing or hollow:
        raise ValueError("原有测试被删除、替换或失去断言 " + ", ".join(sorted(missing | hollow)))
    guard_workflows(baseline, workflows)


def guard_workflows(baseline, workflows):
    # The v3.0.0 verifier predates named UI journeys. Preserve all subsequent additions.
    for node in ast.parse(baseline).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(v, ast.Name) and v.id == "UI_PATHS" for v in node.targets
        ):
            for script, paths in ast.literal_eval(node.value).items():
                if lost := paths - workflows.get(script, set()):
                    raise ValueError(f"删减原有浏览器流程 {script} " + ", ".join(sorted(lost)))


def compare(root, sha, baseline, workflows, committed=None):
    raw = subprocess.check_output(["git", "archive", "--format=zip", sha, "--", "tests"], cwd=root)
    with ZipFile(BytesIO(raw)) as files:
        previous = inventory((name, files.read(name)) for name in files.namelist() if name.endswith(".py"))
    for key, checked in (committed or {}).items():
        previous[key] = checked or previous.get(key, False)
    guard(previous, declared(root), baseline, workflows)


def require_discovery(declarations, passed):
    if missing := declarations.keys() - set(passed):
        raise ValueError("已定义的测试没有通过执行 " + ", ".join(sorted(missing)))
