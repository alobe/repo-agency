"""Repo Agency's own iteration harness. No model, user repository or service is required."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DIRECTORY = "quality/iterations"
BRANCHES = ("allow", "deny", "recover")
DEFAULT_SEED = 92731
PROBE = ROOT / "tools/probe.py"
TRIAL = ROOT / "build/iteration.json"
# The first iteration protects all seven audiences, even in a source export without Git.
REQUIRED = {"N01", "N02", "N03", "N04", "N05", "N05C", "N06", "N07"}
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
            if key in cases or not re.fullmatch(r"[A-Z]+\d+[A-Z]?", key):
                raise ValueError(f"重复或无效的反例 {key}")
            if not all(isinstance(row.get(k), str) and row[k].strip() for k in ("actor", "goal")):
                raise ValueError(f"{key} 缺少角色或完成条件")
            links = set(row["protects"])
            if not links <= IDS or not links & PROTECTED or row["priority"] not in ("P0", "P1", "P2"):
                raise ValueError(f"{key} 须指向用户目标并声明优先级")
            if not row["paths"] or any(
                not isinstance(p, str)
                or not p
                or p.startswith("/")
                or ".." in Path(p).parts
                or any(c in p for c in "*?[]")
                for p in row["paths"]
            ):
                raise ValueError(f"{key} 请逐个声明影响的文件")
            oracle = row["expect"]
            if set(oracle) != set(BRANCHES) or not all(isinstance(v, dict) and v for v in oracle.values()):
                raise ValueError(f"{key} 须分别核对正常路径、拒绝及恢复后的可观察结果")
            cases[key] = row
    if not REQUIRED <= cases.keys() or not PROTECTED <= {g for c in cases.values() for g in c["protects"]}:
        raise ValueError("丢失历史反例或用户目标")
    return cases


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
    product = {p for p in changed if p.startswith(("repo_agency/", "website/", "examples/subscription/"))}
    missing = sorted(product - covered)
    if missing:
        raise ValueError("改动没有本轮用户结果与反例 " + ", ".join(missing))
    return sorted(new)


def changes(documents, base):
    if not re.fullmatch(r"[0-9a-f]{7,40}", base):
        raise ValueError("需要基准提交 SHA")
    sha = git("rev-parse", "--verify", base + "^{commit}").strip()
    old = git("ls-tree", "-rz", "--name-only", sha, "--", DIRECTORY).split("\0")
    previous = {
        Path(p).name: json.loads(git("show", f"{sha}:{p}"), object_pairs_hook=unique)
        for p in old
        if p.endswith(".json")
    }
    changed = set(git("diff", "--name-only", "--no-renames", "-z", sha, "--").split("\0"))
    changed.update(git("ls-files", "--others", "--exclude-standard", "-z").split("\0"))
    return check_diff(documents, previous, changed)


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


def run(app, *, seed=DEFAULT_SEED, only=None):
    documents = contracts()
    cases = catalog(documents)
    if only and only not in cases:
        raise ValueError(f"未知反例 {only}")
    stamp = digest(app.read_bytes())
    report = {"contract": digest(encoded(documents)), "application": stamp, "seed": seed, "observations": {}}
    for key, case in cases.items():
        if only and key != only:
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "observation.json"
                command = [sys.executable, "-I", "-B", str(PROBE), str(app), key, str(seed), str(path)]
                p = subprocess.run(command, capture_output=True, text=True, cwd=ROOT, timeout=150)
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
    from tools import outcomes

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("plan", "check", "status"))
    parser.add_argument(
        "--base", help="Require a new immutable iteration contract covering changed product files"
    )
    parser.add_argument("--app", type=Path, help="Replay against a trusted historical zipapp instead")
    parser.add_argument("--case", help="Focus on one case during development, never release evidence")
    parser.add_argument("--seed", default=DEFAULT_SEED, type=int)
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error("不可使用优化模式")
    if args.action != "check" and (args.app or args.case or args.seed != DEFAULT_SEED):
        parser.error("复现参数仅用于 check")
    outcomes.matrix()
    documents = contracts()
    cases = catalog(documents)
    if args.base:
        print("本轮新增", changes(documents, args.base) or "无产品变更")
    if args.action == "plan":
        for name, doc in documents.items():
            print(name, doc["intent"], "\n依据", doc["source"])
            for k, c in doc["cases"].items():
                print(k, c["priority"], "/".join(c["protects"]), c["actor"], c["goal"])
        print(
            f"既有 {len(IDS)} 项验收与反例，新增观测共 {len(cases)} 组。先跑 check，完整交付须运行 outcomes.py --all-tests。"
        )
        return 0
    if args.action == "status":
        data = read(outcomes.REPORT)
        outcomes.verify(data, all_tests=True)
        print("当前提交的全量自动验证通过，限已记录的环境和样例。")
        for limit in data["limits"]:
            print("-", limit)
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
