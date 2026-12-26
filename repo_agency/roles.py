"""Offline role discovery and deterministic routing. Role text is never executed."""

import json
import re
from fnmatch import fnmatchcase
from functools import cache
from importlib.resources import files
from pathlib import Path

_DATA = files("repo_agency").joinpath("data")
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _check_id(value: str) -> None:
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"无效 ID {value!r}，请使用小写英文、数字和单个连字符。")


@cache
def _bundled() -> dict:
    return json.loads(_DATA.joinpath("catalog.json").read_text(encoding="utf-8"))["roles"]


def _directory(root: Path) -> Path:
    directory = root / ".agency" / "roles"
    if directory.parent.is_symlink() or directory.is_symlink():
        raise ValueError("项目角色目录不能是符号链接。")
    if directory.exists() and not directory.is_dir():
        raise ValueError(f"需要角色目录 {directory}")
    return directory


def _custom(path: Path) -> tuple[dict, str]:
    if path.stem == "build":
        raise ValueError("build 是保留任务名，请使用其他角色 ID。")
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"角色必须是普通文件 {path}")
    text = path.read_text(encoding="utf-8-sig")
    heading, _, body = text.partition("\n")
    name = heading.removeprefix("# ").strip()
    if not heading.startswith("# ") or not name or not body.strip():
        raise ValueError(f"{path} 首行须为 # 角色名，后面须有专业说明。")
    return {
        "name": name,
        "description": body.strip().splitlines()[0].strip(),
        "division": "project",
    }, text


def _base_catalog(root: Path) -> dict[str, dict]:
    """Return fresh metadata for bundled roles and legacy project Markdown."""
    catalog = {
        role_id: {k: data[k] for k in ("name", "description", "division")}
        for role_id, data in _bundled().items()
    }
    for path in sorted(_directory(root).glob("*.md")):
        _check_id(path.stem)
        if path.stem in catalog:
            raise ValueError(f"项目角色 ID 与内置角色重复 {path.stem}")
        metadata, _ = _custom(path)
        catalog[path.stem] = metadata
    return catalog


def load_catalog(root: Path) -> dict[str, dict]:
    """Only enabled roles are available to callers selecting a role."""
    from . import agents

    return agents.catalog(root)


def role_body(root: Path, role_id: str) -> str:
    """Only read the selected specialist's Markdown, omitting upstream metadata."""
    from . import agents

    _check_id(role_id)
    managed = agents.definition(root, role_id)
    if managed:
        return "# " + managed["name"] + "\n\n" + managed["body"]
    local = _directory(root) / f"{role_id}.md"
    if role_id in _bundled():
        if local.exists() or local.is_symlink():
            raise ValueError(f"项目角色 ID 与内置角色重复 {role_id}")
        text = _DATA.joinpath(f"{role_id}.md").read_text(encoding="utf-8")
        return text.partition("\n---\n")[2].lstrip("\n")
    if local.exists() or local.is_symlink():
        return _custom(local)[1]
    raise ValueError(f"未知角色 {role_id}")


def default_rules() -> list[dict]:
    """Every installation receives an editable copy, never a shared global list."""
    return json.loads(_DATA.joinpath("rules.json").read_text(encoding="utf-8"))


def validate_rules(rules: list[dict], catalog: dict | None) -> None:
    """Reject ambiguous IDs and typos that would silently disable risk checks."""
    if not isinstance(rules, list):
        raise ValueError("rules 必须是数组。")
    seen = set()
    for n, rule in enumerate(rules, 1):
        if not isinstance(rule, dict):
            raise ValueError(f"第 {n} 条规则必须是对象。")
        unknown = rule.keys() - {"id", "role", "keywords", "paths", "acceptance", "review_only"}
        if unknown:
            raise ValueError(f"第 {n} 条规则含未知字段 {unknown}")
        if type(rule.get("review_only", False)) is not bool:
            raise ValueError(f"第 {n} 条规则的 review_only 必须是布尔值。")
        key = rule.get("id")
        _check_id(key)
        if key in seen:
            raise ValueError(f"规则 ID 重复 {key}")
        seen.add(key)
        role_id = rule.get("role")
        _check_id(role_id)
        if catalog is not None and role_id not in catalog:
            raise ValueError(f"规则 {key} 指向未知角色 {role_id}")
        acceptance = rule.get("acceptance")
        if not isinstance(acceptance, str) or not acceptance.strip():
            raise ValueError(f"规则 {key} 缺少有效的 acceptance")
        for field in ("keywords", "paths"):
            values = rule.get(field, [])
            if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
                raise ValueError(f"规则 {key} 的 {field} 须为非空字符串组成的数组。")
        if not (rule.get("keywords") or rule.get("paths")):
            raise ValueError(f"规则 {key} 至少需要一个关键词或路径模式。")
        if any(not _normalize(k) for k in rule.get("keywords", [])):
            raise ValueError(f"规则 {key} 的关键词不能仅由分隔符组成。")


def _normalize(text: str) -> str:
    return re.sub(r"[\s_-]+", " ", text.casefold()).strip()


def _matches(text: str, keyword: str) -> bool:
    # Match English tokens next to Chinese text, but never "ui" inside "build".
    term = _normalize(keyword)
    if not term:
        return False
    start = r"(?<![a-z0-9])" if term[0].isascii() else ""
    end = r"(?![a-z0-9])" if term[-1].isascii() else ""
    return re.search(start + re.escape(term) + end, text) is not None


def _path_matches(path: str, glob: str) -> bool:
    value = path.replace("\\", "/").removeprefix("./").casefold()
    pattern = glob.strip().replace("\\", "/").removeprefix("./").casefold()
    return fnmatchcase(value, pattern) or (pattern.startswith("**/") and fnmatchcase(value, pattern[3:]))


def route(request: str, paths: list[str], rules: list[dict], *, criteria=(), excerpts=()) -> list[dict]:
    """Match in order, once per rule. The project validates role membership."""
    validate_rules(rules, None)
    inputs = [("", _normalize(request), None)]
    inputs.extend((f"验收 {i} · ", _normalize(c), i) for i, c in enumerate(criteria, 1))
    # Keep sources separate. "API" at the end of one and "key" at the
    # beginning of another do not together make an "API key".
    inputs.extend(("资料 · ", _normalize(c), None) for c in excerpts)
    hits = []
    for rule in rules:
        match = ""
        indices = []
        for prefix, text, index in inputs:
            if not text or (match and index is None):
                continue
            term = next((k for k in rule.get("keywords", []) if _matches(text, k)), None)
            if term:
                match = match or prefix + f"关键词「{term}」"
                if index is not None:
                    indices.append(index)
        path = next((p for p in paths if any(_path_matches(p, g) for g in rule.get("paths", []))), None)
        reasons = []
        if match:
            reasons.append(match)
        if path:
            reasons.append(f"路径「{path}」")
        if reasons:
            hits.append(
                {
                    "id": rule["id"],
                    "role": rule["role"],
                    "acceptance": rule["acceptance"],
                    "reason": "，".join(reasons),
                    **({"criteria": indices} if indices else {}),
                }
            )
    return hits


# Additional Chinese discovery hints never activate a mandatory project review.
_SEARCH_HINTS = {
    "engineering-backend-architect": ("后端", "后端架构"),
    "engineering-code-reviewer": ("审查", "评审", "代码审核"),
    "engineering-database-optimizer": ("数据库", "查询优化"),
    "engineering-software-architect": ("软件架构", "系统架构"),
    "product-manager": ("产品经理",),
    "testing-accessibility-auditor": ("无障碍", "可访问性"),
    "testing-test-automation-engineer": ("测试",),
}


def search(root: Path, query: str, limit: int = 10) -> list[dict]:
    """Rank role metadata, with the bilingual default keywords as search hints."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit 必须是正整数。")
    text = _normalize(query)
    terms = set(text.split())
    from . import agents, expertise

    suggested = agents.suggestions(root, query)
    related = {role for role, words in _SEARCH_HINTS.items() if any(w in text for w in words)}
    ranked = []
    for role_id, meta in load_catalog(root).items():
        name = _normalize(meta["name"])
        identifier = _normalize(role_id)
        label = _normalize(expertise.guides().get(role_id, {}).get("label", ""))
        title = f"{identifier} {name} {label}"
        info = _normalize(f"{meta['division']} {meta['description']}")
        score = (
            text in (identifier, name, label),
            role_id in suggested,
            role_id in related,
            _matches(title, text),
            sum(_matches(title, word) for word in terms),
            sum(_matches(info, word) for word in terms),
        )
        if not text or any(score):
            guide = expertise.guides().get(role_id, {})
            ranked.append((score, {"id": role_id, **meta, **guide}))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [item for _, item in ranked[:limit]]
