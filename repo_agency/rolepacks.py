"""Self-contained review teams. No executor settings, grants or file references."""

from . import agents, roles

SCHEMA = "repo-agency/team-v1"
_PORTABLE = ("id", "name", "description", "body", "keywords", "paths", "acceptance")
_TEMPLATES = (
    (
        "saas",
        "多租户 SaaS",
        "租户边界、接口契约与回归测试",
        (
            "engineering-identity-access-engineer",
            "engineering-api-platform-engineer",
            "testing-test-automation-engineer",
        ),
    ),
    (
        "billing",
        "订阅与计费",
        "席位归属、重试去重与账单正确性",
        (
            "engineering-payments-billing-engineer",
            "engineering-identity-access-engineer",
            "testing-api-tester",
        ),
    ),
    (
        "privacy",
        "敏感数据",
        "个人信息、访问控制与应用安全",
        (
            "engineering-privacy-engineer",
            "engineering-identity-access-engineer",
            "security-appsec-engineer",
        ),
    ),
    (
        "api",
        "开放接口",
        "接口兼容性、自动化验证与性能",
        (
            "engineering-api-platform-engineer",
            "testing-api-tester",
            "testing-performance-benchmarker",
        ),
    ),
    (
        "frontend",
        "前端体验",
        "交互、可访问性与本地化",
        (
            "engineering-frontend-developer",
            "testing-accessibility-auditor",
            "engineering-i18n-engineer",
        ),
    ),
    (
        "data",
        "数据迁移",
        "数据一致性、数据库变更与回退",
        (
            "engineering-data-engineer",
            "engineering-database-reliability-engineer",
            "engineering-database-optimizer",
        ),
    ),
    (
        "delivery",
        "上线准备",
        "交付流程、云安全与回归验证",
        (
            "engineering-devops-automator",
            "security-cloud-security-architect",
            "testing-test-automation-engineer",
        ),
    ),
)


def templates():
    return [
        {"id": key, "name": name, "description": summary, "roles": list(ids)}
        for key, name, summary, ids in _TEMPLATES
    ]


def choose(key):
    for template in templates():
        if key == template["id"]:
            return template["roles"]
    raise ValueError("未找到指定团队模板。")


def export(root, ids):
    roster = agents._strings(ids, "roles", agents.MAX_TEAM)
    if not roster:
        raise ValueError("请指定需要导出的评审角色。")
    state = agents._store(root)
    rows = []
    for rid in roster:
        agents.guard(root, rid, False)
        record = agents._get(root, rid, state)
        if record["source"] == "builtin":
            rows.append({"id": rid, "builtin": True})
            continue
        if record["source"] == "markdown":
            body = roles.role_body(root, rid)
            title, _, text = body.partition("\n")
            record = {
                **record,
                "name": title[2:].strip(),
                "description": text.strip().splitlines()[0],
                "body": text.strip(),
            }
        rows.append({key: record[key] for key in _PORTABLE})
    return {"schema": SCHEMA, "roles": rows}


def stage(root, state, pack):
    """Validate the whole package before any role or team is installed."""
    if (
        not isinstance(pack, dict)
        or set(pack) != {"schema", "roles"}
        or pack["schema"] != SCHEMA
        or not isinstance(pack["roles"], list)
        or not 1 <= len(pack["roles"]) <= agents.MAX_TEAM
    ):
        raise ValueError("需要有效的 repo-agency/team-v1 角色包。")
    rows, ids = [], []
    known = agents._catalog(root, state, include_disabled=True)
    for raw in pack["roles"]:
        if not isinstance(raw, dict):
            raise ValueError("角色包条目须为对象。")
        rid = agents._id(raw.get("id"))
        if rid in ids:
            raise ValueError(f"角色包中存在重复 ID {rid}。")
        ids.append(rid)
        if raw.get("builtin") is True:
            if set(raw) != {"id", "builtin"} or rid not in roles._bundled():
                raise ValueError(f"无效的内置角色引用 {rid}。")
            agents.guard(root, rid, False)
            rows.append({"id": rid, "builtin": True, "name": known[rid]["name"]})
            continue
        if set(raw) - set(_PORTABLE):
            raise ValueError("角色包仅支持角色说明和评审触发条件，不接收工具、权限或运行配置。")
        if rid in known:
            raise ValueError(f"角色 {rid} 已存在，请先更换导入 ID。")
        row = agents._prepare(root, state, raw)
        state["profiles"][rid] = row
        rows.append(row)
    state["team"] = ids
    return {
        "roles": rows,
        "team": ids,
        "warnings": [
            "请审查角色正文和触发范围。应用后会替换默认评审团队。",
            "新角色只作评审，不导入执行器、工具、技能、知识或历史。内置角色沿用本地配置。",
        ],
    }
