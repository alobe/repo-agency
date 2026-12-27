"""Repo Agency's own iteration harness. No model, user repository or service is required."""

import argparse
import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DIRECTORY = "quality/iterations"
BRANCHES = ("allow", "deny", "recover")
DEFAULT_SEED = 92731
PROBE = ROOT / "tools/probe.py"
TRIAL = ROOT / "build/iteration.json"
# The first iteration protects all seven audiences, even in a source export without Git.
REQUIRED = {
    "N01",
    "N02",
    "N03",
    "N04",
    "N05",
    "N05C",
    "N05R",
    "N06",
    "N07",
    "N07T",
    "N08",
    "N01D",
    "N02M",
    "U01",
    "U02",
}
PROTECTED = {f"G{i:02d}" for i in range(1, 8)}
IDS = PROTECTED | {f"F{i:02d}" for i in range(1, 8)}


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("重复的字段或案例编号")
    return row


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def contracts():
    return {p.name: read(p) for p in sorted((ROOT / DIRECTORY).glob("*.json"))}


def catalog(documents):
    cases = {}
    for name, doc in documents.items():
        if not re.fullmatch(r"\d{4}-[a-z0-9-]+\.json", name) or not doc.get("cases"):
            raise ValueError(f"无效的迭代记录 {name}")
        if not all(isinstance(doc.get(k), str) and doc[k].strip() for k in ("intent", "source")):
            raise ValueError(f"{name} 缺少原始目标或来源")
        for key, row in doc["cases"].items():
            if key in cases or key in IDS or not re.fullmatch(r"[A-Z]+\d+[A-Z]?", key):
                raise ValueError(f"重复或无效的反例 {key}")
            if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("actor", "goal")):
                raise ValueError(f"{key} 缺少角色或完成条件")
            if set(row) - {"actor", "goal", "priority", "protects", "paths", "expect", "preserve"}:
                raise ValueError(f"{key} 有无法执行的字段")
            if "preserve" in row and (not isinstance(row["preserve"], str) or not row["preserve"].strip()):
                raise ValueError(f"{key} 需说明为何保持行为和复核依据")
            if not all(isinstance(row.get(k), list) and row[k] for k in ("protects", "paths")):
                raise ValueError(f"{key} 需要目标清单和文件清单")
            links = set(row["protects"])
            if not links <= IDS or not links & PROTECTED or row["priority"] not in ("P0", "P1", "P2"):
                raise ValueError(f"{key} 须指向用户目标并声明优先级")
            if any(
                not isinstance(p, str)
                or not p
                or p.startswith("/")
                or Path(p).as_posix() != p
                or "\\" in p
                or ".." in Path(p).parts
                or any(c in p for c in "*?[]")
                for p in row["paths"]
            ):
                raise ValueError(f"{key} 请逐个声明影响的文件")
            oracle = row["expect"]
            if set(oracle) != set(BRANCHES) or not all(isinstance(v, dict) and v for v in oracle.values()):
                raise ValueError(f"{key} 须分别核对正常路径、拒绝及恢复后的可观察结果")
            if any(not any(x is not None for x in branch.values()) for branch in oracle.values()):
                raise ValueError(f"{key} 每个分支需要可验证的结果")
            cases[key] = row
    if not REQUIRED <= cases.keys() or not PROTECTED <= {g for c in cases.values() for g in c["protects"]}:
        raise ValueError("丢失历史反例或用户目标")
    return cases


def witnesses(cases):
    """A planning document cannot stand in for a runnable observation."""
    tree = ast.parse(PROBE.read_text(encoding="utf-8"))
    funcs = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
    for key in cases:
        fn = funcs.get(key.lower())
        if not fn or not any(isinstance(node, ast.Return) and node.value for node in ast.walk(fn)):
            raise ValueError(f"{key} 缺少 tools/probe.py 中可执行的观测")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode()


def check_diff(current, previous, changed):
    """Only newly added contracts can account for the current behavioral diff."""
    catalog(current)
    for name, doc in previous.items():
        if name not in current or encoded(doc) != encoded(current[name]):
            raise ValueError(f"历史目标被删除或改写 {name}，保留原件并单列决策差异")
    new = {k: v for k, v in current.items() if k not in previous}
    covered = {path for doc in new.values() for c in doc["cases"].values() for path in c["paths"]}
    product = {
        p
        for p in changed
        if p.startswith(("repo_agency/", "website/", "examples/"))
        or p in {"tools/portable.py", "tools/build_desktop.py", "tools/build.py", "pyproject.toml"}
    }
    missing = sorted(product - covered)
    if missing:
        raise ValueError("改动没有本轮用户结果与反例 " + ", ".join(missing))
    return sorted(new)


def revision(base):
    if not re.fullmatch(r"[0-9a-f]{7,40}", base):
        raise ValueError("需要基准提交 SHA")
    sha = git("rev-parse", "--verify", base + "^{commit}").strip()
    git("merge-base", "--is-ancestor", sha, "HEAD")
    return sha


def in_flight(sha, documents, workflows):
    """The target branch cannot tell us what this PR promised in an earlier commit."""
    from tools import regression

    # Keep side branches of GitHub's test merge. Never check out or run an intermediate commit.
    entries = git(
        "log",
        "-z",
        "--format=",
        "--raw",
        "--reverse",
        "--topo-order",
        "--full-history",
        "--diff-merges=first-parent",
        "--diff-filter=AM",
        "--no-renames",
        "--no-abbrev",
        f"{sha}..HEAD",
        "--",
        DIRECTORY,
        "quality/evidence",
        "tests",
        "tools/outcomes.py",
    ).split("\0")
    promises, evidence, tests = {}, {}, {}
    visited = set()
    for header, path in zip(entries[::2], entries[1::2]):
        blob = header.split()[3]
        if (path, blob) in visited:
            continue
        visited.add((path, blob))
        if path.startswith(DIRECTORY + "/") and path.endswith(".json"):
            # A later, incorrect edit can be repaired by restoring the first definition.
            promises.setdefault(Path(path).name, blob)
        elif path.startswith("quality/evidence/"):
            evidence.setdefault(path, set()).add(blob)
        elif path == "tools/outcomes.py":
            regression.guard_workflows(git("cat-file", "blob", blob), workflows)
        elif path.startswith("tests/") and Path(path).match("test*.py"):
            rows = regression.inventory([(path, git("cat-file", "blob", blob))])
            for key, checked in rows.items():
                tests[key] = checked or tests.get(key, False)

    for name, blob in promises.items():
        original = json.loads(git("cat-file", "blob", blob), object_pairs_hook=unique)
        if name not in documents or encoded(documents[name]) != encoded(original):
            raise ValueError(f"本轮已提交的承诺被删改 {name}，恢复原件，新增要求请另存一份")
    if evidence:
        # An expanded run may have a new digest. Keep the original bytes under a separate name.
        files = [
            p.relative_to(ROOT).as_posix()
            for p in (ROOT / "quality/evidence").rglob("*")
            if p.is_file() and not p.is_symlink()
        ]
        retained = set(git("hash-object", "--no-filters", "--", *files).splitlines()) if files else set()
        for path, versions in evidence.items():
            if path not in files or not versions <= retained:
                raise ValueError(f"本轮复核证据缺失 {path}，须保留已提交的原始记录")
    return tests


def changes(documents, base):
    sha = revision(base)
    from tools import outcomes, regression

    baseline = git("show", f"{sha}:tools/outcomes.py")
    locked = re.search(r'^LOCK = "([a-f0-9]{64})"$', baseline, re.MULTILINE)
    if not locked or locked[1] != outcomes.LOCK or outcomes.baseline() != outcomes.LOCK:
        raise ValueError("七类目标、历史反例或原有证据发生变化，请先核对用户决策")
    old = git("ls-tree", "-rz", "--name-only", sha, "--", DIRECTORY).split("\0")
    previous = {
        Path(p).name: json.loads(git("show", f"{sha}:{p}"), object_pairs_hook=unique)
        for p in old
        if p.endswith(".json")
    }
    changed = set(git("diff", "--name-only", "--no-renames", "-z", sha, "--").split("\0"))
    changed.update(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    historical = set(git("ls-tree", "-rz", "--name-only", sha, "--", "quality/evidence").split("\0")) - {""}
    if historical & changed:
        raise ValueError("请保留原始复核证据，新增另一份报告")
    added = check_diff(documents, previous, changed)
    tests = in_flight(sha, documents, outcomes.UI_PATHS)
    regression.compare(ROOT, sha, baseline, outcomes.UI_PATHS, tests)
    return added


def difference(case, result):
    """Derive failures from measurements. Never accept a worker's verdict."""
    if not isinstance(result, dict) or set(result) != set(BRANCHES):
        return ["missing observations"]
    failed = []
    for stage, expected in case["expect"].items():
        values = result[stage]
        if not isinstance(values, dict) or set(values) != set(expected):
            failed.append(stage + ".fields")
            continue
        failed.extend(f"{stage}.{k}" for k, v in expected.items() if encoded(values[k]) != encoded(v))
    return failed


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
    Path(stream.name).replace(path)


def run(app, *, seed=DEFAULT_SEED, only=None, selected=None):
    documents = contracts()
    cases = catalog(documents)
    if only and only not in cases:
        raise ValueError(f"未知反例 {only}")
    stamp = digest(app.read_bytes())
    report = {"contract": digest(encoded(documents)), "application": stamp, "seed": seed, "observations": {}}
    for key, case in cases.items():
        if (only and key != only) or (selected is not None and key not in selected):
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "observation.json"
                command = [sys.executable, "-I", "-B", str(PROBE), str(app), key, str(seed), str(path)]
                p = subprocess.run(
                    command, check=False, capture_output=True, text=True, cwd=ROOT, timeout=150
                )
                if p.returncode:
                    print(p.stderr[-1500:], file=sys.stderr)
                    raise ValueError(f"{key} 运行中止")
                result = read(path)
            if set(result) != {"application", "actual", "input"} or result["application"] != stamp:
                raise ValueError("执行产物与指定版本不一致")
            actual = result["actual"]
            failed = difference(case, actual)
            record = {"input": result["input"], "actual": actual, "failures": failed}
        except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
            record = {"failures": [type(exc).__name__], "error": "no verified observation"}
        report["observations"][key] = record
        print(key, case["actor"], "、".join(record["failures"]) or "实测符合", flush=True)
    if digest(app.read_bytes()) != stamp:
        raise ValueError("核对过程中程序已变化")
    return report


def failed_cases(report):
    return [k for k, row in report["observations"].items() if row["failures"]]


def verify(report, app_bytes, *, seed=DEFAULT_SEED):
    documents = contracts()
    cases = catalog(documents)
    if (
        report.get("contract") != digest(encoded(documents))
        or report.get("application") != digest(app_bytes)
        or type(report.get("seed")) is not int
        or report["seed"] != seed
        or set(report["observations"]) != set(cases)
    ):
        raise ValueError("反例、种子、打包程序或验收条件已变化")
    for key, row in report["observations"].items():
        if (
            set(row) != {"input", "actual", "failures"}
            or not isinstance(row["input"], dict)
            or not row["input"]
            or row["failures"] != []
            or difference(cases[key], row["actual"])
        ):
            raise ValueError(f"{key} 缺少可信的正常、拒绝或恢复观测")


def bundle():
    from repo_agency.project import bundle as package

    return package()


def main():
    from tools import comparison, outcomes

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "check", "compare", "finish", "status"))
    parser.add_argument(
        "--base", help="Require a new immutable iteration contract covering changed product files"
    )
    parser.add_argument("--app", type=Path, help="Replay against a trusted historical zipapp instead")
    parser.add_argument("--case", help="Focus on one case during development, never release evidence")
    parser.add_argument("--seed", default=DEFAULT_SEED, type=int)
    parser.add_argument("--portable-cache", type=Path, help="Runtime cache for finish")
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error("不可使用优化模式")
    if args.action in ("compare", "finish") and not args.base:
        parser.error("compare 和 finish 需要 --base 指向可信的基准提交")
    if args.portable_cache and args.action != "finish":
        parser.error("--portable-cache 仅用于 finish")
    if args.action != "check" and (args.app or args.case or args.seed != DEFAULT_SEED):
        parser.error("复现参数仅用于 check")
    outcomes.matrix()
    documents = contracts()
    cases = catalog(documents)
    if args.base:
        print("本轮新增", changes(documents, args.base) or "无产品变更")
    if args.action == "plan":
        if args.base:
            committed = set(git("ls-tree", "-rz", "--name-only", "HEAD", "--", DIRECTORY).split("\0"))
            pending = sorted(name for name in documents if f"{DIRECTORY}/{name}" not in committed)
            if pending:
                print("尚未提交的承诺", "、".join(pending), "。先提交原始范围，后续才能识别本轮删减。")
        for name, doc in documents.items():
            print(name, doc["intent"], "\n依据", doc["source"])
            for k, c in doc["cases"].items():
                print(k, c["priority"], "/".join(c["protects"]), c["actor"], c["goal"])
        print(
            f"既有 {len(IDS)} 项验收与反例，受检观测共 {len(cases)} 组。先跑 check，在干净提交上用 finish --base <SHA> 核对交付。"
        )
        return 0
    if args.action == "finish":
        if git("status", "--porcelain").strip() or revision(args.base) == git("rev-parse", "HEAD").strip():
            raise ValueError("需在干净的候选提交上与改动前版本对照。工作区开发时请使用 compare。")
        cmd = [sys.executable, "-B", "tools/outcomes.py", "--all-tests", "--base", args.base]
        cache = ["--portable-cache", str(args.portable_cache.resolve())] if args.portable_cache else []
        subprocess.run(cmd + cache, cwd=ROOT, check=True)
        subprocess.run(cmd + ["--verify-report", "--artifact", "dist/repo-agency.pyz"], cwd=ROOT, check=True)
        print("已核对交付物。打开 build/outcomes.html 查看逐项对照。原始记录在 build/outcomes.json。")
        return 0
    if args.action == "status":
        if not outcomes.REPORT.is_file():
            print("缺少完整验收。先执行 python3 -B tools/iteration.py finish --base <提交 SHA>。")
            return 1
        data = read(outcomes.REPORT)
        failed = [k for k, v in data.get("outcomes", {}).items() if v.get("state") != "passed"]
        if failed:
            print("尚未通过", "、".join(failed))
        outcomes.verify(data, all_tests=True, base=args.base, artifact=ROOT / "dist/repo-agency.pyz")
        print("当前提交的全量自动验证通过，限已记录的环境和样例。")
        for limit in data["limits"]:
            print("-", limit)
        return 0
    if args.action == "compare":
        earlier = comparison.observe(args.base)
        print("当前程序 · 所有历史场景和新增场景", flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "after.pyz"
            app.write_bytes(bundle())
            latest = run(app)
            save(TRIAL.with_name("comparison.json"), {"comparison": earlier, "challenge": latest})
            verify(latest, app.read_bytes())
        comparison.verify(earlier, latest, args.base)
        print("新旧实测对照通过。仍须完整验收。")
        return 0
    # Diagnostic replays never write the release report or replace a previous candidate run.
    path = TRIAL if not args.app and not args.case else TRIAL.with_name("replay.json")
    with tempfile.TemporaryDirectory() as tmp:
        app = args.app.resolve() if args.app else Path(tmp) / "candidate.pyz"
        if not args.app:
            app.write_bytes(bundle())
        result = run(app, seed=args.seed, only=args.case)
        save(path, result)
        print("诊断记录", path, "· 不作为完整交付证据")
        if failed_cases(result):
            return 1
        if not args.case:
            verify(result, app.read_bytes(), seed=args.seed)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, TypeError, AttributeError, subprocess.SubprocessError) as e:
        sys.exit(f"无法确认迭代结果 {e}")
