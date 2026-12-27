"""Render a local, self-contained view of a measured run. It cannot approve a build."""

import base64
import hashlib
from html import escape
import json
from pathlib import Path
import re
from string import Template

from tools import iteration

ROOT = Path(__file__).resolve().parents[1]
LABELS = iteration.read(Path(__file__).with_suffix(".json"))
ROLES = ("首次使用者", "产品经理", "开发者", "测试人员", "设计人员", "负责人", "客户")
STAGES = {"allow": "正常操作", "deny": "拒绝错误操作", "recover": "纠正后继续"}
EMPTY = object()


def value(item):
    if item is EMPTY:
        return "未运行"
    if item is None:
        return "未记录"
    if type(item) is bool:
        return "是" if item else "否"
    if isinstance(item, list):
        return "、".join(value(x) for x in item) or "无"
    if isinstance(item, dict):
        return escape(json.dumps(item, ensure_ascii=False))
    return escape(LABELS["values"].get(str(item), str(item)) or "空白")


def measurements(case, first, last):
    rows = []
    before = first.get("actual", {})
    after = last.get("actual", {})
    for stage, title in STAGES.items():
        rows.append(f'<tr class="step"><th colspan="4">{title}</th></tr>')
        for field, expected in case["expect"][stage].items():
            old = before.get(stage, {}).get(field, EMPTY)
            new = after.get(stage, {}).get(field, EMPTY)
            mismatch = new is EMPTY or iteration.encoded(new) != iteration.encoded(expected)
            changed = (
                old is not EMPTY and new is not EMPTY and iteration.encoded(old) != iteration.encoded(new)
            )
            flag = "problem" if mismatch else "change" if changed else ""
            label = escape(LABELS["fields"].get(field, field))
            warning = " · 待核对" if mismatch else ""
            rows.append(
                f'<tr class="{flag}"><th scope="row" title="{escape(field)}">{label}{warning}</th>'
                f"<td>{value(old)}</td><td>{value(new)}</td><td>{value(expected)}</td></tr>"
            )
    return (
        "<table><thead><tr><th>核对项</th><th>基准</th><th>当前</th><th>预期</th></tr></thead>"
        "<tbody>" + "".join(rows) + "</tbody></table>"
    )


def record(key, case, report, before, after, new):
    first, last = before.get(key, {}), after.get(key, {})
    item = report.get("outcomes", {}).get(key, {})
    ready = item.get("state") == "passed" and last.get("failures") == []
    concern = []
    if new:
        if (
            "input" not in first
            or "input" not in last
            or iteration.encoded(first["input"]) != iteration.encoded(last["input"])
        ):
            concern.append("缺少同输入对照")
        elif not first.get("failures") and not case.get("preserve"):
            concern.append("基准未复现差距")
        elif first.get("failures") and case.get("preserve"):
            concern.append("基准不符合原有约定")
    concern += [
        name
        for name in item.get("evidence", [])
        if report.get("results", {}).get(name, {}).get("state") != "passed"
    ]
    concern.extend(last.get("failures", []))
    done = ready and not concern
    sources = escape(" · ".join(case["protects"]))
    group = escape(" ".join(case["protects"]))
    state = "保持原行为" if case.get("preserve") else "符合"
    state = state if done else "待核对"
    count = len(first.get("failures", []))
    reference = f"基准有 {count} 项差异" if count else "基准符合" if "actual" in first else "历史回归"
    if new and "actual" not in first:
        reference = "缺少基准"
    fields = escape(json.dumps(last.get("input", {}), indent=2, ensure_ascii=False))
    errors = f'<p class="alert">{escape("、".join(concern))}</p>' if concern else ""
    return (
        f'<details class="case" data-goals="{group}" data-new="{int(new)}" data-issue="{int(not done)}">'
        f"<summary><code>{escape(key)}</code><span><small>{escape(case['actor'])}</small>"
        f'{escape(case["goal"])}</span><span class="answer">{state}<small>{reference}</small></span></summary>'
        f'<section><p class="context">{escape(case["priority"])}　{sources}</p>{errors}'
        + measurements(case, first, last)
        + f'<details class="extra"><summary>本次输入</summary><pre>{fields}</pre></details></section></details>'
    )


def obligations(report):
    rows = []
    text = (ROOT / "docs/outcomes.md").read_text(encoding="utf-8")
    for key, who, what in re.findall(r"(?m)^\| ([GF]\d+) \| (.*?) \| (.*?) \|$", text):
        row = report.get("outcomes", {}).get(key, {})
        ok = row.get("state") == "passed"
        status = "已覆盖" if ok else "待核对"
        checks = []
        for name in row.get("evidence", []):
            state = report.get("results", {}).get(name, {}).get("state")
            checks.append(("通过" if state == "passed" else "待核对") + "  " + name)
        rows.append(
            f'<details class="obligation"><summary><code>{key}</code><span>{escape(who)}</span>'
            f'<span class="answer">{status}</span></summary><section><p>{escape(what)}</p>'
            "<pre>" + escape("\n".join(checks)) + "</pre></section></details>"
        )
    return "".join(rows)


def render(report, complete):
    source = report.get("source", {})
    comparison = report.get("comparison", {})
    before = (comparison.get("before") or {}).get("observations", {})
    after = report.get("challenge", {}).get("observations", {})
    added = set(comparison.get("cases", []))
    tests = report.get("tests", {})
    outcomes = report.get("outcomes", {})
    cases = iteration.catalog(iteration.contracts())
    order = sorted(
        cases,
        key=lambda k: (outcomes.get(k, {}).get("state") == "passed", k not in added, cases[k]["priority"], k),
    )
    details = "".join(record(k, cases[k], report, before, after, k in added) for k in order)
    options = "".join(f'<option value="G{i:02}">{name}</option>' for i, name in enumerate(ROLES, 1))
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    script = template.split("<script>")[1].split("</script>")[0]
    script_hash = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    values = {
        "title": "自动验收通过" if complete else "尚未取得完整证据",
        "version": source.get("version") or "未知版本",
        "commit": source.get("commit") or "未提交",
        "base": comparison.get("commit") or "未对照",
        "date": report.get("ended", "")[:10],
        "platform": report.get("platform", "—"),
        "python": report.get("python", "—"),
        "artifact": report.get("artifact_sha256") if complete else "未核对",
        "testcount": f"{tests.get('passed', 0)} / {tests.get('total', 0)}",
        "goals": sum(outcomes.get(f"G{i:02}", {}).get("state") == "passed" for i in range(1, 8)),
        "historic": sum(outcomes.get(f"F{i:02}", {}).get("state") == "passed" for i in range(1, 8)),
        "observed": sum(outcomes.get(k, {}).get("state") == "passed" for k in cases),
        "count": len(cases),
        "limits": "\n".join(report.get("limits", [])),
    }
    blocked = [k for k, item in report.get("results", {}).items() if item.get("state") == "failed"]
    for field in ("failed", "skipped", "expected_failures", "missing_or_not_passed"):
        blocked.extend(tests.get(field, []))
    if not blocked and report.get("error"):
        blocked.append(report["error"])
    warning = ""
    if not complete:
        message = (
            "未通过或未执行　" + "、".join(sorted(set(blocked)))
            if blocked
            else "需要在干净提交上运行完整验收并核对实际交付文件。"
        )
        warning = f'<p class="alert">{escape(message)}</p>'
    return Template(template).substitute(
        problems=warning,
        **{key: escape(str(v)) for key, v in values.items()},
        logo=base64.b64encode((ROOT / "website/mark.svg").read_bytes()).decode(),
        options=options,
        cases=details,
        goals_list=obligations(report),
        hash=script_hash,
    )
