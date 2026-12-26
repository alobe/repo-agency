"""Regenerate the role inventory from the immutable snapshot and reviewed local guides."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from repo_agency import agents, expertise, roles  # noqa: E402

DATA = ROOT / "repo_agency/data"
REPORT = ROOT / "docs/role-inventory.md"
# Confirmed against tools/build_catalog.py --check. A change requires re-review.
FINGERPRINT = "2dca4b17d0b864835b2c6a88c69bec0d0800d655831d2554e014621f9299433c"

# These are navigational hints, not pass/fail criteria. Skip fenced examples.
CUES = {
    "职责": r"mission|role|identity|responsibilit\w*|purpose|you are|expertise|what you do|objective",
    "输入": r"inputs?|data sources?|prerequisites?|requirements?|constraints?|context|brief|evidence|source materials?|provided|gather|collect|intake|ask",
    "交付": r"outputs?|artifacts?|deliverables?|template|handoff|report|checklist|playbook|dashboard|specification|roadmap|documentation",
    "验证": r"success|metrics?|evidence|validat\w*|verif\w*|checks?|test\w*|pass|criteria|quality gates?",
}
PATTERNS = {key: re.compile(r"\b(?:" + terms + r")\b", re.I) for key, terms in CUES.items()}


def fingerprint(directory):
    result = sha256()
    for p in sorted(
        [directory / "catalog.json", directory / "LICENSE-agency-agents.txt", *directory.glob("*.md")]
    ):
        if p.is_symlink():
            raise ValueError(f"Unexpected symlink: {p}")
        result.update(p.name.encode() + b"\0" + sha256(p.read_bytes()).digest())
    return result.hexdigest()


def unique(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError(f"Duplicate key: {key}")
        data[key] = value
    return data


def clues(body, start):
    result = dict.fromkeys(CUES)
    fence = ""
    for i, line in enumerate(body.splitlines(), start):
        marker = line.lstrip()[:3]
        if marker in ("```", "~~~"):
            if not fence:
                fence = marker
            elif fence == marker:
                fence = ""
            continue
        if fence:
            continue
        for k, pattern in PATTERNS.items():
            if not result[k] and pattern.search(line):
                result[k] = i
    return result


def describe(raw, rid, meta):
    # This exact pinned snapshot uses simple and indented continuation fields.
    # build_catalog.py remains the canonical YAML parser for upstream changes.
    header, sep, body = raw.partition("\n---\n")
    if not header.startswith("---\n") or not sep or not body.strip():
        raise ValueError(f"Invalid Markdown: {rid}")
    for k in ("name", "description"):
        field = re.search(rf"^{k}:(.*(?:\n[ \t].*)*)", header, re.M)
        if not field or " ".join(field[1].split()).strip('"') != meta[k]:
            raise ValueError(f"Front matter mismatch: {rid} {k}")
    match = re.search(r"^tools:\s*(.+)$", header, re.M)
    tools = match[1].strip() if match else ""
    services = ", ".join(re.findall(r"^  - name:\s*(.+)$", header, re.M))
    return clues(body, header.count("\n") + 3), tools, services


def check_guide(rid, guide):
    if set(guide) != {"label", "evidence"} or any(
        not isinstance(v, str) or not v.strip() or v.strip() != v or re.search(r"[\x00-\x1f|<>]", v)
        for v in guide.values()
    ):
        raise ValueError(f"Malformed role guide: {rid}")


def inspect(root, search=False):
    source = json.loads((DATA / "catalog.json").read_text("utf-8"), object_pairs_hook=unique)
    guides = json.loads((DATA / "role-guides.json").read_text("utf-8"), object_pairs_hook=unique)
    catalog = source["roles"]
    if set(catalog) != set(guides) or set(catalog) != {p.stem for p in DATA.glob("*.md")}:
        raise ValueError("Catalog, local guide and Markdown IDs disagree.")
    if fingerprint(DATA) != FINGERPRINT:
        raise ValueError(
            "Snapshot changed. Run tools/build_catalog.py --check with the pinned upstream and review."
        )
    if set(roles.load_catalog(root)) != set(catalog):
        raise ValueError("The bundled snapshot is not fully discoverable.")
    if (expertise.WRITERS.keys() | expertise.CHECKS.keys()) - catalog.keys():
        raise ValueError("Unknown role in reviewed work methods.")
    rules = roles.default_rules()
    roles.validate_rules(rules, catalog)
    writers = agents.writable_roles(root)
    rows = []
    for rid, meta in catalog.items():
        check_guide(rid, guides[rid])
        guide = guides[rid]
        raw = (DATA / (rid + ".md")).read_text("utf-8")
        points, tools, services = describe(raw, rid, meta)
        text = roles.role_body(root, rid)
        if not text or text != raw.partition("\n---\n")[2].lstrip("\n"):
            raise ValueError(f"Role body mismatch: {rid}")
        if guide["evidence"] not in expertise.brief(root, rid):
            raise ValueError(f"Evidence missing from role brief: {rid}")
        agents.guard(root, rid, False)
        if rid in writers:
            agents.guard(root, rid, True)
        targets = ", ".join(r["id"] for r in rules if r["role"] == rid)
        if search:
            for term in (rid, meta["name"], guide["label"]):
                found = roles.search(root, term, 1)
                if not found or found[0]["id"] != rid:
                    raise ValueError(f"Exact search failed: {term} → {rid}")
        rows.append(
            {
                "ID": rid,
                "中文名": guide["label"],
                "上游名称": meta["name"],
                "部门": meta["division"],
                "默认分工": "可开发" if rid in writers else "只读",
                "评审规则": targets,
                "核对依据": guide["evidence"],
                **points,
                "工具": tools,
                "服务": services,
                "原文": source["repository"] + "/blob/" + source["commit"] + "/" + meta["source"],
                "正文摘要值": sha256(text.encode()).hexdigest(),
            }
        )
    for key in ("中文名", "核对依据", "上游名称", "原文", "正文摘要值"):
        if len({r[key] for r in rows}) != len(catalog):
            raise ValueError(f"Duplicate {key}")
    return source, rows


def render(source, rows):
    counts = Counter(r["默认分工"] for r in rows)
    tools = sum(bool(r["工具"]) for r in rows)
    services = sum(bool(r["服务"]) for r in rows)
    divisions = Counter(r["部门"] for r in rows)
    routed = sum(bool(r["评审规则"]) for r in rows)
    repository = source["repository"]
    commit = source["commit"]
    lines = [
        f"""# 内置角色逐项核对

{len(rows)} 份角色分属 {len(divisions)} 个部门。默认有 {counts["可开发"]} 位可以承担开发任务，{counts["只读"]} 位只读。{routed} 位出现在内置风险评审规则里。规则之外还可由工作流、团队、历史建议或用户点名参与。工作台展示实际项目的授权和启用状态。

每个角色都要回答一个问题。交付时，别人能凭什么检查它的结论？下表给出项目内置的中文职责和核对依据。任务书只引用本地整理的角色指引，原始文档留作检索和追溯。需要外部系统、特定设备或专业审批时，缺少依据须报告未验证。

## 怎样读表

- **分工**。只读角色可以检查和给出建议。可开发角色还需分配实际文件并获准执行。项目可以进一步调整。表中不声称模型已经胜任，未度量各宿主的专业正确率。
- **评审规则**。列出新项目默认的风险规则 ID。空白不影响按 ID 邀请，也不代表该角色能自行发起任务。
- **原文行号**。依次为职责、输入、交付、验证。数字指向该角色原始 Markdown 中首次出现相关英文词的行，跳过代码围栏。破折号只表示词表未命中。例子、否定句和宽泛描述也可能命中，不能据此给角色打分。
- **外部声明**。{tools} 份原文在文件头列出工具，{services} 份列出服务。此栏不包括正文提到的第三方依赖。无论有无声明，均不授予工具或账户权限。

## 需要特别留意的原文

| 原文位置 | 冲突或缺口 | 本地处理 |
| --- | --- | --- |
| [应付账款](../repo_agency/data/accounts-payable-agent.md#L21) | 要求自主付款 | 只对脱敏凭证与审批记录做差异核对 |
| [多智能体编排](../repo_agency/data/agents-orchestrator.md#L21) | 要求控制整个流程并自动重试 | 只查漏项、依赖与停止条件，派工权留给协调者 |
| [报告分发](../repo_agency/data/report-distribution-agent.md#L23) | 定时给销售代表发报告 | 只核对收件范围和版本，不发送 |
| [社交轮播](../repo_agency/data/marketing-carousel-growth-engine.md#L31) | 使用外部模型并持续发布 | 只给分镜和审校条件 |
| [Jira](../repo_agency/data/project-management-jira-workflow-steward.md#L41) | 要求所有仓库先有工单和特定分支 | 仅按本项目实际约定核对可追溯性 |
| [持续交付](../repo_agency/data/engineering-devops-automator.md#L105) | 示例含真实部署动作 | 仅核对配置和隔离构建，部署另行授权 |
| [文档生成](../repo_agency/data/specialized-document-generator.md#L29) | 依赖第三方库，样式要求缺少成品判定 | 对照来源与成品核对分页、渲染和可编辑性 |
| [空间应用](../repo_agency/data/visionos-spatial-engineer.md#L51) | 依赖目标系统版本，缺少真机验收过程 | 分开记录模拟环境、设备与未测限制 |

## 可复核范围

上游固定在 [`{commit[:12]}`]({repository}/tree/{commit})。已用该提交逐字节核对角色、目录和 [MIT 许可](../repo_agency/data/LICENSE-agency-agents.txt)。后续离线检查比对这批文件的固定摘要，逐项检查元数据、正文可读性、中文指引和默认权限。词表及判断逻辑见[审计脚本](../tools/audit_roles.py)。修改中文指引请编辑 [role-guides.json](../repo_agency/data/role-guides.json) 后重新生成，勿手改本表。

```sh
python3 -B tools/audit_roles.py --check
python3 -B tools/audit_roles.py --search --csv role-inventory.csv
python3 -B tools/audit_roles.py --write
```

`--search` 在无项目覆盖的空目录逐个查询 ID、原始名称和中文名，要求首条命中本人。CSV 包含固定来源链接、正文摘要和工具声明。需独立比对上游时，用 `python3 tools/build_catalog.py /path/to/agency-agents --check`，详见[重建说明](roles.md#角色来源与离线重建)。

| 原文线索 | 命中 | 未命中 |
| --- | ---: | ---: |"""
    ]
    for k in CUES:
        n = sum(bool(r[k]) for r in rows)
        lines.append(f"| {k} | {n} | {len(rows) - n} |")
    for name, count in divisions.items():
        lines.extend(
            [
                "",
                f"## {name} · {count}",
                "",
                "| 角色与原文 | 分工 | 评审规则 | 原文行号 | 外部声明 | 核对依据 |",
                "| --- | --- | --- | --- | --- | --- |",
            ]
        )
        for r in rows:
            if r["部门"] != name:
                continue
            positions = " / ".join(str(r[k] or "—") for k in CUES)
            external = "、".join(k for k in ("工具", "服务") if r[k]) or "—"
            lines.append(
                f"| [{r['中文名']}](../repo_agency/data/{r['ID']}.md) `{r['ID']}` | {r['默认分工']} | {r['评审规则'] or '—'} | {positions} | {external} | {r['核对依据']} |"
            )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Fail if generated Markdown differs")
    mode.add_argument("--write", action="store_true", help="Regenerate docs/role-inventory.md")
    parser.add_argument("--search", action="store_true", help="Exercise exact searches for every role")
    parser.add_argument("--csv", type=Path, help="Write a filterable spreadsheet")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        source, rows = inspect(Path(directory), args.search)
    markdown = render(source, rows)
    if args.write:
        REPORT.write_text(markdown, "utf-8")
    elif args.check and REPORT.read_text("utf-8") != markdown:
        parser.error("Role inventory is stale. Inspect the changes, then regenerate with --write.")
    if args.csv:
        with args.csv.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f"{len(rows)} roles, {len(rows) * 3 if args.search else 0} exact searches. No model calls.")


if __name__ == "__main__":
    main()
