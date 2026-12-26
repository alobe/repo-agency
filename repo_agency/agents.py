"""Versioned project role definitions, bindings and opt-in review teams.

Only manage() changes state. Its caller holds the project lock.
"""

from copy import deepcopy
from datetime import datetime, timezone
from functools import lru_cache
import json
import re

from . import expertise, project, roles

STORE = ".agency/agents.json"
HISTORY = ".agency/local/agent-history"
MAX_ROLE = 64_000
MAX_STORE = 4 * 1024 * 1024
MAX_TEAM = 32
_FIELDS = {
    "mode",
    "enabled",
    "skills",
    "knowledge",
    "tools",
    "runtime",
    "model",
    "keywords",
    "paths",
    "acceptance",
}
_TEXT = {"name", "body", "description"}
_BASE = {"id", "source", "version", "time"}
_RUNTIMES = {"", "codex", "claude", "dsh", "adapter", "native"}
_TOOL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}")


def _id(value):
    roles._check_id(value)
    if value == "build" or len(value) > 160:
        raise ValueError("角色 ID 不可为 build，且最长 160 个字符。")
    return value


def _string(value, field, size, *, empty=False, multiline=False):
    if not isinstance(value, str) or len(value) > size or (not value.strip() and not empty):
        raise ValueError(f"请核对 {field} 的内容，最多 {size} 字符。")
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]", value):
        raise ValueError(f"{field} 包含非法字符。")
    if not multiline and any(c in value for c in "\r\n\t"):
        raise ValueError(f"{field} 需要单行文本。")
    return value.strip()


def _strings(items, field, limit=64):
    if not isinstance(items, list) or len(items) > limit:
        raise ValueError(f"{field} 须为至多 {limit} 项的字符串数组。")
    return list(dict.fromkeys(_string(s, field, 300) for s in items))


def _bindings(data, default_mode="review"):
    from . import runtimes

    mode, enabled = data.get("mode", default_mode), data.get("enabled", True)
    if mode not in ("review", "build", "both") or type(enabled) is not bool:
        raise ValueError("mode 应为 review、build 或 both，enabled 须为布尔值。")
    result = {"mode": mode, "enabled": enabled}
    for key in ("skills", "knowledge", "tools", "keywords", "paths"):
        result[key] = _strings(data.get(key, []), key)
    for key in result["skills"] + result["knowledge"]:
        roles._check_id(key)
    if any(not _TOOL.fullmatch(tool) for tool in result["tools"]):
        raise ValueError("tools 仅接受工具标识，不接受命令或参数。")
    runtime = _string(data.get("runtime", ""), "runtime", 24, empty=True)
    model = _string(data.get("model", ""), "model", 160, empty=True)
    if runtime not in _RUNTIMES:
        raise ValueError("无效的执行器。")
    # A model-only preference inherits the current writer or reviewer route.
    runtimes.check_model(runtime or "adapter", model)
    triggered = bool(result["keywords"] or result["paths"])
    acceptance = _string(
        data.get("acceptance", ""), "acceptance", 2000, empty=not triggered, multiline=True
    )
    result.update(runtime=runtime, model=model, acceptance=acceptance)
    return result


def _rule(entry):
    return {
        "id": "agent-" + entry["id"],
        "role": entry["id"],
        "keywords": entry["keywords"][:],
        "paths": entry["paths"][:],
        "acceptance": entry["acceptance"],
        "review_only": entry["mode"] == "review",
    }


def _entry(data):
    if not isinstance(data, dict):
        raise ValueError("角色记录须为对象。")
    rid = _id(data.get("id"))
    source = data.get("source")
    if source not in ("project", "markdown", "builtin"):
        raise ValueError(f"角色 {rid} 的来源不受支持。")
    if (source == "builtin") != (rid in roles._bundled()):
        raise ValueError(f"不可覆盖内置角色 {rid}。")
    allowed = _FIELDS | _BASE | (_TEXT if source == "project" else set())
    if set(data) - allowed:
        raise ValueError(f"角色 {rid} 的字段不受支持或原始正文不可改写。")
    result = {"id": rid, "source": source, **_bindings(data)}
    version = data.get("version")
    if type(version) is not int or version < 0:
        raise ValueError(f"无效的角色版本 {rid}。")
    result.update(version=version, time=_string(data.get("time"), "time", 64, empty=True))
    if source == "project":
        name = _string(data.get("name"), "name", 160)
        body = _string(data.get("body"), "body", MAX_ROLE, multiline=True)
        desc = _string(data.get("description", ""), "description", 1000, empty=True)
        result.update(name=name, body=body, description=desc or body.splitlines()[0][:240])
    if result["keywords"] or result["paths"]:
        roles.validate_rules([_rule(result)], None)
    return result


def _pairs(values):
    obj = {}
    for key, value in values:
        if key in obj:
            raise ValueError("JSON 字段重复。")
        obj[key] = value
    return obj


def _json(raw):
    try:
        return json.loads(raw, object_pairs_hook=_pairs)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise ValueError("请检查 JSON 格式。") from exc


def _read(path, limit=MAX_STORE):
    if not path.is_file():
        raise ValueError(f"需要普通文件 {path.name}。")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError(f"{path.name} 超出大小限制。")
    return raw


@lru_cache(maxsize=4)
def _parse(raw):
    data = _json(raw)
    if not isinstance(data, dict) or set(data) != {"schema", "team", "profiles"}:
        raise ValueError("角色配置格式不正确。")
    if type(data["schema"]) is not int or data["schema"] != 1 or not isinstance(data["profiles"], dict):
        raise ValueError("角色配置版本不兼容。")
    profiles = {}
    for rid, row in data["profiles"].items():
        record = _entry(row)
        if rid != record["id"]:
            raise ValueError("角色 ID 与存储键不一致。")
        profiles[rid] = record
    team_ids = [_id(rid) for rid in _strings(data["team"], "team", MAX_TEAM)]
    return {"schema": 1, "profiles": profiles, "team": team_ids}


def _store(root):
    path = project.safe(root, STORE)
    if not path.exists():
        return {"schema": 1, "profiles": {}, "team": []}
    return _parse(_read(path))


def signature(root):
    """Hash current configuration and legacy sources, never private undo data."""
    legacy = {
        path.stem: project.digest(roles._custom(path)[1].encode())
        for path in roles._directory(root).glob("*.md")
    }
    return project.digest(project.encode([_store(root), legacy]))


def _catalog(root, data, *, include_disabled=False):
    result = roles._base_catalog(root)
    for rid, entry in data["profiles"].items():
        if entry["source"] == "project":
            if rid in result:
                raise ValueError(f"项目角色与已有角色重复 {rid}")
            result[rid] = {
                "name": entry["name"],
                "description": entry["description"],
                "division": "project",
            }
        elif rid not in result:
            raise ValueError(f"找不到角色 {rid} 的原始定义。")
        if not entry["enabled"] and not include_disabled:
            result.pop(rid)
    return result


def catalog(root):
    return _catalog(root, _store(root))


def definition(root, rid):
    row = _store(root)["profiles"].get(rid)
    if row and not row["enabled"]:
        raise ValueError(f"角色已禁用 {rid}")
    if row and row["source"] == "project":
        if (roles._directory(root) / f"{rid}.md").exists():
            raise ValueError(f"项目角色与已有角色重复 {rid}")
        return {"name": row["name"], "body": row["body"]}
    return None


def _source(root, rid):
    if rid in roles._bundled():
        return "builtin"
    path = roles._directory(root) / f"{rid}.md"
    if path.exists() or path.is_symlink():
        roles._custom(path)
        return "markdown"
    return "project"


def default_mode(rid):
    """Only reviewed implementation profiles have an implicit write capability."""
    return "both" if rid in expertise.WRITERS else "review"


def _get(root, rid, data):
    _id(rid)
    row = data["profiles"].get(rid)
    source = _source(root, rid)
    if row is not None:
        if source != row["source"]:
            raise ValueError(f"角色来源已变化 {rid}，请核对同名文件。")
        return row
    if source == "project":
        raise ValueError(f"未知角色 {rid}")
    return {"id": rid, "source": source, "time": "", "version": 0, **_bindings({}, default_mode(rid))}


def profile(root, rid):
    row = _get(root, rid, _store(root))
    return {k: deepcopy(row[k]) for k in sorted(_FIELDS)}


def guard(root, rid, writable):
    row = _get(root, rid, _store(root))
    if not row["enabled"]:
        raise ValueError(f"角色已禁用 {rid}")
    if writable and (row["mode"] == "review" or rid in review_only(root)):
        raise ValueError(f"只读评审角色 {rid} 不可执行开发任务。")
    if not writable and row["mode"] == "build":
        raise ValueError(f"仅开发角色 {rid} 不可参与评审。")


def _config(root):
    if project.safe(root, project.CONFIG).is_file():
        return project.read(root, project.CONFIG)
    return {"rules": roles.default_rules()}


def review_only(root):
    return {r["role"] for r in _config(root)["rules"] if r.get("review_only")}


def team(root):
    return _store(root)["team"][:]


def _triggers(data, writable):
    skip = "review" if writable else "build"
    return [
        _rule(row)
        for _, row in sorted(data["profiles"].items())
        if row["enabled"] and row["mode"] != skip and (row["keywords"] or row["paths"])
    ]


def routes(root, cfg):
    """Combine project risk rules and enabled review triggers without mutating cfg."""
    result = deepcopy(cfg)
    result["rules"].extend(_triggers(_store(root), False))
    return result


def suggestions(root, query):
    data = _store(root)
    rules = _config(root)["rules"] + _triggers(data, False)
    builds = [r for r in _triggers(data, True) if data["profiles"][r["role"]]["mode"] == "build"]
    return {hit["role"] for hit in roles.route(query, [], rules + builds)}


def build_rules(root, cfg):
    """Prefer explicit project writer bindings over generic path defaults."""
    data = _store(root)
    banned = {r["role"] for r in cfg["rules"] if r.get("review_only")}
    custom = _triggers(data, True)
    ids = {r["id"] for r in custom}
    rules = custom + [r for r in cfg["rules"] if r["id"] not in ids]
    return [r for r in rules if can_build(data, r["role"], banned)]


def writable_roles(root, cfg=None):
    data = _store(root)
    banned = review_only(root)
    if cfg is not None:
        banned.update(r["role"] for r in cfg["rules"] if r.get("review_only"))
    return {rid: meta for rid, meta in _catalog(root, data).items() if can_build(data, rid, banned)}


def can_build(data, rid, banned):
    row = data["profiles"].get(rid, {})
    return rid not in banned and row.get("enabled", True) and row.get("mode", default_mode(rid)) != "review"


def directory(root):
    """Expose only public descriptions and effective permissions, never bound resources."""
    data = _store(root)
    banned = review_only(root)
    result = {}
    for rid, meta in _catalog(root, data).items():
        mode = data["profiles"].get(rid, {}).get("mode", default_mode(rid))
        result[rid] = {
            **meta,
            **expertise.guides().get(rid, {}),
            "mode": "review" if rid in banned else mode,
        }
    return result


def model(root):
    """Public management data. Never read native prompts or history for the list."""
    from . import agent_imports, rolepacks

    data = _store(root)
    catalog = _catalog(root, data, include_disabled=True)
    items = []
    banned = review_only(root)
    for rid, meta in catalog.items():
        row = data["profiles"].get(rid)
        if row is None:
            source = "builtin" if rid in roles._bundled() else "markdown"
            row = {
                "id": rid,
                "source": source,
                "version": 0,
                "time": "",
                **_bindings({}, default_mode(rid)),
            }
        items.append(
            {
                **meta,
                **deepcopy(row),
                **expertise.guides().get(rid, {}),
                "effective_mode": "review" if rid in banned else row["mode"],
            }
        )
    return {
        "revision": signature(root),
        "roles": items,
        "discovered": agent_imports.discover(root),
        "templates": rolepacks.templates(),
        "team": data["team"][:],
    }


def _prepare(root, state, fields):
    """Normalize edits, taking ownership decisions from local files, not user input."""
    from . import resources

    if set(fields) - (_FIELDS | _TEXT | {"id"}):
        raise ValueError("不支持的角色字段。")
    rid = _id(fields.get("id"))
    old = state["profiles"].get(rid)
    source = _source(root, rid)
    if old is not None and old["source"] != source:
        raise ValueError("角色来源发生变化，请检查已有角色。")
    if old is None and source != "project":
        old = _get(root, rid, state)
    if source != "project":
        # A UI may round-trip a read-only name or description with a binding.
        if set(fields).intersection(_TEXT):
            info = roles._base_catalog(root)[rid]
            for key in set(fields).intersection(_TEXT):
                if fields[key] != info.get(key, ""):
                    raise ValueError("内置或旧版 Markdown 角色仅支持编辑绑定，修改正文请另存项目角色。")
            fields = {k: v for k, v in fields.items() if k not in _TEXT}
    record = _entry(
        {
            **(old or {}),
            **fields,
            "source": source,
            "version": (old or {}).get("version", 0) + 1,
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    )
    resources.validate(root, record)
    return record


def _in_use(root, cfg):
    """Read persisted assignments without calling iteration.plan() recursively."""
    from . import snapshot

    path = ".agency/local/active.json"
    if not project.safe(root, path).is_file():
        return set(), set()
    current = project.read(root, path)
    if current.get("closed"):
        return set(), set()
    workflow = current.get("workflow", {})
    writers = {t["role"] for t in current.get("tasks", [])}
    writers.add(current.get("writer", cfg["implementer"]))
    reviewers = set(current.get("extra", [])) | set(workflow.get("reviewers", []))
    reviewers.update(set(current.get("adaptive", [])) - set(current.get("retired", {})))
    for side in ("before", "after"):
        reviewers.update(step["role"] for step in workflow.get(side, []) if step.get("role"))
    paths = set(current["paths"])
    snap = snapshot.capture(root)
    paths.update(snapshot.changed(current["baseline"], snap))
    paths.update(snap["dirty"])
    from . import materials

    hits = materials.risks(current, sorted(paths), routes(root, cfg)["rules"])
    reviewers.update(hit["role"] for hit in hits)
    return writers, reviewers


def _validate(root, state):
    catalog = _catalog(root, state)
    cfg = _config(root)
    generated = [
        _rule(row)
        for row in state["profiles"].values()
        if row["enabled"] and (row["keywords"] or row["paths"])
    ]
    roles.validate_rules(cfg["rules"] + generated, catalog)
    writers, reviewers = _in_use(root, cfg)
    for rid in [*reviewers, *state["team"], *(r["role"] for r in cfg["rules"]), cfg.get("reviewer")]:
        if rid is not None and (rid not in catalog or _get(root, rid, state)["mode"] == "build"):
            raise ValueError(f"{rid} 正在用于评审，请先处理当前迭代或调整配置。")
    banned = review_only(root)
    for writer in [*writers, cfg.get("implementer")]:
        if writer and (writer not in catalog or not can_build(state, writer, banned)):
            raise ValueError(f"{writer} 正在用于开发，请先处理当前迭代或调整配置。")
    raw = project.encode(state)
    if len(raw) > MAX_STORE:
        raise ValueError("项目角色配置超过 4 MiB。")
    return raw


def _history(root, rid, state):
    current = _get(root, rid, state)
    path = project.safe(root, f"{HISTORY}/{rid}.json")
    records = _json(_read(path, 16 * MAX_STORE)) if path.exists() else []
    if not isinstance(records, list):
        raise ValueError("角色历史格式不正确。")
    versions = []
    for value in records:
        row = _entry(value)
        if row["id"] != rid or row["source"] != current["source"]:
            raise ValueError("角色历史与当前角色不匹配。")
        if row["version"] < current["version"]:
            versions.append(row)
    return [current, *versions]


def _persist(root, state, previous=None):
    raw = _validate(root, state)
    if previous:
        rid = previous[0]["id"]
        history = project.encode(previous)
        if len(history) > 16 * MAX_STORE:
            raise ValueError("角色历史超过 64 MiB，请备份整理后重试。")
        project.write(root, f"{HISTORY}/{rid}.json", history)
    # The entire current catalog, including team membership, changes in one replace.
    project.write(root, STORE, raw)


def manage(root, action, data, *, web=False):
    """Execute one explicit management operation. Caller holds the coordinator lock."""
    from . import agent_imports, rolepacks

    if not isinstance(data, dict):
        raise ValueError("角色操作参数须为 JSON 对象。")
    data = dict(data)
    revision = data.pop("revision", None)
    if action == "preview":
        return agent_imports.preview(root, data, web=web)

    state = deepcopy(_store(root))
    if action == "history":
        return {"versions": _history(root, _id(data.get("id")), state)}
    if action == "export":
        return rolepacks.export(root, data.get("roles", state["team"]))
    if action == "import":
        apply = data.pop("apply", False)
        if type(apply) is not bool:
            raise ValueError("apply 需要布尔值。")
        pack = data["pack"] if set(data) == {"pack"} else data
        result = rolepacks.stage(root, state, pack)
        if not apply:
            _validate(root, state)
            return {**result, "applied": False}

    if (web or revision is not None) and revision != signature(root):
        raise ValueError("角色配置已变化，请刷新后重试。")
    if action == "import":
        _persist(root, state)
        return {**result, "applied": True, "ok": True}
    if action in ("team", "template"):
        roster = rolepacks.choose(data.get("id")) if action == "template" else data.get("roles")
        state["team"] = [_id(item) for item in _strings(roster, "roles", MAX_TEAM)]
        _persist(root, state)
        return {"ok": True, "team": state["team"]}
    if action not in ("save", "enable", "disable", "rollback"):
        raise ValueError("未知角色管理操作。")

    rid = _id(data.get("id"))
    previous = None
    if rid in state["profiles"] or _source(root, rid) != "project":
        previous = _history(root, rid, state)
    if action == "save":
        fields = data
    elif not previous:
        raise ValueError(f"未知角色 {rid}")
    elif action == "rollback":
        version = data.get("version")
        if type(version) is not int:
            raise ValueError("version 需要整数版本。")
        chosen = next((v for v in previous if v["version"] == version), None)
        if chosen is None:
            raise ValueError("不存在指定的本机历史版本。")
        fields = {k: v for k, v in chosen.items() if k not in ("source", "version", "time")}
    else:
        fields = {"id": rid, "enabled": action == "enable"}
    record = _prepare(root, state, fields)
    state["profiles"][rid] = record
    if (not record["enabled"] or record["mode"] == "build") and rid in state["team"]:
        state["team"].remove(rid)
    _persist(root, state, previous)
    return {"ok": True, "id": rid, "version": record["version"], "team": state["team"]}
