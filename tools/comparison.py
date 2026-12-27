"""Replay a trusted ancestor with today's witnesses and inputs, independently of today's implementation."""

from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools import iteration as gate


def base_program(sha):
    # Export tracked sources. Do not switch branches, install dependencies or run an old verifier.
    source = subprocess.check_output(
        ["git", "archive", "--format=zip", sha, "--", "repo_agency", "examples"], cwd=gate.ROOT
    )
    with TemporaryDirectory() as path, ZipFile(BytesIO(source)) as archive:
        archive.extractall(path)
        code = "import sys;sys.path.insert(0,'.');from repo_agency.project import bundle;sys.stdout.buffer.write(bundle())"
        return subprocess.check_output([sys.executable, "-I", "-S", "-B", "-c", code], cwd=path, timeout=60)


def scope(base):
    sha = gate.revision(base)
    documents = gate.contracts()
    added = gate.changes(documents, sha)
    keys = sorted(k for f in added for k in documents[f]["cases"])
    return {"commit": sha, "contracts": added, "cases": keys}


def observe(base, seed=gate.DEFAULT_SEED):
    diff = scope(base)
    if not diff["cases"]:
        return {**diff, "before": None}
    print("对照提交", diff["commit"], "· 复用本轮输入和检查程序", flush=True)
    with TemporaryDirectory() as folder:
        old = Path(folder) / "before.pyz"
        old.write_bytes(base_program(diff["commit"]))
        before = gate.run(old, seed=seed, selected=set(diff["cases"]))
    return {**diff, "before": before}


def verify_observations(cases, before, after, keys):
    """A crash, missing field, changed input or already-green control proves no improvement."""
    if set(before) != set(keys):
        raise ValueError("旧版反例不完整")
    for key in keys:
        case = cases[key]
        row = before[key]
        if (
            set(row) != {"input", "actual", "failures"}
            or not row["input"]
            or gate.encoded(row["input"]) != gate.encoded(after[key]["input"])
        ):
            raise ValueError(f"{key} 对照运行中止、缺少实测或两个版本输入不同")
        wrong = gate.difference(case, row["actual"])
        if (
            wrong != row["failures"]
            or "missing observations" in wrong
            or any(f.endswith(".fields") for f in wrong)
        ):
            raise ValueError(f"{key} 对照缺少观测字段或结论与观测不符")
        if case.get("preserve"):
            if wrong:
                raise ValueError(f"{key} 声明为保持行为，基准却未通过")
        elif not wrong:
            raise ValueError(f"{key} 在改动前已经满足，请提供能复现差距的反例")
        if after[key]["failures"] or gate.difference(case, after[key]["actual"]):
            raise ValueError(f"{key} 当前版本仍不符合预期")


def verify(comparison, after, base):
    expected = scope(base)
    if set(comparison) != {*expected, "before"} or any(comparison[k] != v for k, v in expected.items()):
        raise ValueError("基准提交或新增承诺不匹配")
    before = comparison["before"]
    if not comparison["cases"]:
        if before is not None:
            raise ValueError("未声明新证据却提供对照结论")
        return
    if (
        before["contract"] != after["contract"]
        or before["seed"] != after["seed"]
        or before["application"] != gate.digest(base_program(expected["commit"]))
    ):
        raise ValueError("对照包、输入种子或判据不一致")
    verify_observations(
        gate.catalog(gate.contracts()), before["observations"], after["observations"], expected["cases"]
    )
