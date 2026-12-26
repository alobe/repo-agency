"""Read-only project diagnostics and explicit opt-in migration of new risk checks."""

from . import agents, expertise, iteration, project, resources, rolepacks, roles, workflow

ADDED = ("accessibility", "reliability", "idempotency", "model-quality")


def additions(config):
    known = {r["id"] for r in config["rules"]}
    return [r for r in roles.default_rules() if r["id"] in ADDED and r["id"] not in known]


def sync(root, apply=False):
    """Append only missing 2.4 checks, never restore other intentionally removed rules."""
    config = project.read(root, project.CONFIG)
    missing = additions(config)
    result = {"add": missing, "applied": False}
    if not missing or not apply:
        return result
    iteration.config(root)
    combined = {**config, "rules": [*config["rules"], *missing]}
    roles.validate_rules(agents.routes(root, combined)["rules"], roles.load_catalog(root))
    for row in missing:
        agents.guard(root, row["role"], False)
    project.write(root, project.CONFIG, project.encode(combined))
    return {**result, "applied": True}


def audit(root):
    """Check what this installation can assign. No model calls or project writes."""
    failures = []
    warnings = []
    issues = (ValueError, KeyError, TypeError, OSError)
    try:
        config = iteration.config(root)
        catalog = roles.load_catalog(root)
        state = agents._store(root)
        writers = agents.writable_roles(root, config)
    except issues as exc:
        return {"ok": False, "failures": [{"id": "config", "error": str(exc)}]}
    bundled = roles._bundled()
    for rid in sorted(set(bundled) ^ set(expertise.guides())):
        failures.append({"id": rid, "error": "内置角色与验收指引清单不一致。"})
    for rid in sorted((expertise.WRITERS.keys() | expertise.CHECKS.keys()) - bundled.keys()):
        failures.append({"id": rid, "error": "内置工作方法没有对应角色。"})
    rules = config["rules"]
    mandatory = {config["reviewer"], *state["team"], *(r["role"] for r in rules)}
    readers = set()
    for rid in sorted(mandatory - set(catalog)):
        failures.append({"id": rid, "error": "评审角色缺失或已停用。"})
    for rid in catalog:
        try:
            profile = agents.profile(root, rid)
            if rid in mandatory or profile["mode"] != "build":
                agents.guard(root, rid, False)
                readers.add(rid)
            if rid in writers:
                agents.guard(root, rid, True)
            elif rid not in readers:
                raise ValueError("开发与评审权限相互冲突。")
            if not roles.role_body(root, rid).strip() or not expertise.brief(root, rid).strip():
                raise ValueError("缺少角色正文或任务指引。")
            resources.validate(root, profile)
            if rid in writers and agents.default_mode(rid) == "review":
                warnings.append({"id": rid, "note": "项目额外授予了开发权限，请核对必要性。"})
            if profile["tools"]:
                warnings.append({"id": rid, "note": "角色声明了工具，请在宿主确认实际权限。"})
        except issues as exc:
            failures.append({"id": rid, "error": str(exc)})
    for preset in rolepacks.templates():
        missing = set(preset["roles"]) - readers
        if missing:
            warnings.append(
                {"id": preset["id"], "note": "团队模板缺少可用评审者", "roles": sorted(missing)}
            )
    try:
        for flow in workflow.catalog(root):
            try:
                workflow.select(root, flow["id"])
            except issues as exc:
                failures.append({"id": flow["id"], "error": str(exc)})
    except issues as exc:
        failures.append({"id": "workflow", "error": str(exc)})
    if project.safe(root, iteration.ACTIVE).exists():
        try:
            current = iteration.load(root)
            if not current.get("closed"):
                iteration.plan(root, current)
        except issues as exc:
            failures.append({"id": "active", "error": str(exc)})
    return {
        "ok": not failures,
        "enabled": len(catalog),
        "disabled": sum(not row["enabled"] for row in state["profiles"].values()),
        "writable": sorted(writers),
        "review_only": len(readers - writers.keys()),
        "review_rules": len(rules),
        "missing_rules": [r["id"] for r in additions(config)],
        "failures": failures,
        "warnings": warnings,
        "scope": "只检查当前项目的角色、分工权限、绑定与工作流。未运行模型或外部工具。",
    }
