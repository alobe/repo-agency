"""Preview-only import of inert role prose from a narrow set of public formats."""

import json
import re
from urllib import error, request

from . import agents, project

_LIMIT = 128 * 1024
_SOURCES = (
    (".claude/agents", "*.md", "claude"),
    (".codex/agents", "*.toml", "codex"),
    (".agents/agents", "*.md", "auto"),
    (".dsh/presets", "*.json", "dsh"),
    (".dsh/agents", "*.json", "dsh"),
)
_HOSTED = re.compile(
    r"https://(?:raw\.githubusercontent\.com/|github\.com/)"
    r"([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9_-][A-Za-z0-9._-]{0,99})/"
    r"(blob/)?([0-9a-fA-F]{40})/([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)"
)


def discover(root):
    """Enumerate names only; project files are read on explicit preview."""
    result = []
    for directory, pattern, fmt in _SOURCES:
        try:
            base = project.safe(root, directory)
        except ValueError:
            continue
        if not base.is_dir():
            continue
        for path in sorted(base.glob(pattern)):
            if path.is_symlink() or not path.is_file():
                continue
            if path.stat().st_size <= _LIMIT:
                result.append({"path": path.relative_to(root).as_posix(), "format": fmt})
    return result


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("不接受 GitHub 重定向。")


def github(url):
    """Only one explicit raw public file at an immutable commit. No auth, no redirects."""
    match = _HOSTED.fullmatch(url) if isinstance(url, str) and len(url) <= 1200 else None
    if not match:
        raise ValueError("请提供含 40 位提交 SHA 的 GitHub 公共角色文件地址。")
    owner, repo, blob, ref, path = match.groups()
    if bool(blob) != url.startswith("https://github.com/") or {"..", "."} & set(path.split("/")):
        raise ValueError("GitHub 文件地址不合法。")
    if not path.endswith((".md", ".toml", ".json")):
        raise ValueError("仅支持 Markdown、TOML 和 JSON。")
    target = f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{path}"
    opener = request.build_opener(_NoRedirect())
    try:
        with opener.open(target, timeout=10) as response:
            raw = response.read(_LIMIT + 1)
    except (error.URLError, OSError) as exc:
        raise ValueError("读取 GitHub 公共文件失败，请核对网址与网络。") from exc
    if len(raw) > _LIMIT:
        raise ValueError("GitHub 文件超过 128 KiB。")
    return raw.decode("utf-8-sig")


def _yaml_scalar(value):
    if not value or value.startswith(("!", "&", "*", "{", "[", "|", ">", "%", "@", "`", "#")):
        raise ValueError("仅接受单行 YAML 字符串。")
    if value.startswith('"'):
        result = agents._json(value)
        if not isinstance(result, str):
            raise ValueError("元数据需要文本。")
        return result
    if value.startswith("'"):
        if not re.fullmatch(r"'(?:[^']|'')*'", value):
            raise ValueError("YAML 单引号未正确转义。")
        return value[1:-1].replace("''", "'")
    if re.search(r"\s#|:\s", value) or value.casefold() in {"true", "false", "null", "~"}:
        raise ValueError("有歧义的 YAML 值请加引号。")
    return value


def _metadata(lines, agency):
    """Only accept the exact service-list and folded-prose shapes used upstream."""
    at = 0
    while at < len(lines):
        line = lines[at]
        at += 1
        if agency and line == "services:":
            first = at
            while at < len(lines) and lines[at].startswith("  - name: "):
                fields = ("  - name: ", "    url: ", "    tier: ")
                for prefix in fields:
                    if at == len(lines) or not lines[at].startswith(prefix):
                        raise ValueError("无法确定 Agency 服务元数据的边界。")
                    _yaml_scalar(lines[at][len(prefix) :])
                    at += 1
            if first == at:
                raise ValueError("无法识别 Agency 服务列表。")
            yield "services: ignored"
            continue
        if agency and line.startswith(("description:", "vibe:")):
            parts = [line]
            while at < len(lines) and lines[at].startswith("  "):
                extra = lines[at].strip()
                if re.match(r"[-?]|[\w-]+\s*:", extra) or line.partition(":")[2].lstrip().startswith(
                    ("'", '"')
                ):
                    raise ValueError("请使用无嵌套字段的角色描述。")
                parts.append(_yaml_scalar(extra))
                at += 1
            line = " ".join(parts)
        yield line


def _frontmatter(text, agency):
    lines = text.split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        raise ValueError("需要成对的 --- 元数据边界。")
    end = lines.index("---", 1)
    attrs = {}
    ignored = {
        "model",
        "tools",
        "disallowedTools",
        "permissionMode",
        "skills",
        "memory",
        "isolation",
        "maxTurns",
        "background",
        "effort",
    }
    public = {"name", "description", "color", "emoji", "vibe", "author"}
    if agency:
        ignored.add("services")
    for line in _metadata(lines[1:end], agency):
        if not line.strip() or line.startswith("#"):
            continue
        match = re.fullmatch(r"([A-Za-z][A-Za-z0-9_-]*):[ \t]+(.+)", line)
        if not match:
            raise ValueError("仅支持扁平 YAML 元数据，每行一个字段。")
        key, raw = match.groups()
        if key in attrs or key not in public | ignored:
            raise ValueError(f"重复或不支持的元数据字段 {key}。")
        value = raw.strip()
        if key in ignored and value.startswith("["):
            if re.fullmatch(r"\[\s*[A-Za-z0-9_-]+(?:\s*,\s*[A-Za-z0-9_-]+)*\s*\]", value):
                items = [part.strip() for part in value[1:-1].split(",")]
            else:
                items = agents._json(value)
            if not isinstance(items, list) or not all(isinstance(x, str) for x in items):
                raise ValueError("忽略的工具和技能声明须为字符串列表。")
            attrs[key] = items
        else:
            attrs[key] = _yaml_scalar(value)
    return attrs, "\n".join(lines[end + 1 :]), sorted(ignored.intersection(attrs))


def _toml_string(lines, start):
    """Parse only scalar strings. Same grammar under Python 3.10 and newer."""
    first = lines[0]
    if not first.startswith(('"', "'")):
        raise ValueError("TOML 子集仅支持带引号的字符串。")
    quote = first[0]
    if not first.startswith(quote * 3):
        if quote == "'":
            match = re.fullmatch(r"'([^']*)'\s*(?:#.*)?", first)
            if not match:
                raise ValueError("TOML 字符串不完整。")
            return match[1], start
        try:
            value, end = json.JSONDecoder().raw_decode(first)
        except json.JSONDecodeError as exc:
            raise ValueError("TOML 字符串不完整。") from exc
        if not re.fullmatch(r"\s*(?:#.*)?", first[end:]):
            raise ValueError("TOML 字符串尾部包含多余内容。")
        return value, start
    parts = []
    for n, line in enumerate(lines):
        if n == 0:
            line = line[3:]
        content, boundary, tail = line.partition(quote * 3)
        if n or content:
            parts.append(content)
        if boundary:
            if not re.fullmatch(r"\s*(?:#.*)?", tail):
                raise ValueError("TOML 多行字符串边界不明确。")
            text = "\n".join(parts)
            if quote == '"':
                # TOML permits unescaped single double quotes inside a multiline basic string.
                if re.search(r"(?<!\\)(?:\\\\)*\\(?:\n|$)", text):
                    raise ValueError("不支持 TOML 续行符。")
                escaped = re.sub(r'\\.|"', lambda m: '\\"' if m[0] == '"' else m[0], text)
                text = agents._json('"' + escaped.replace("\n", "\\n") + '"')
            return text, start + n
    raise ValueError("TOML 多行字符串未闭合。")


def _codex(text):
    ignored = {"model", "model_reasoning_effort", "sandbox_mode", "personality", "approval_policy"}
    keys = {"name", "description", "developer_instructions"}
    lines = text.split("\n")
    index, attrs = 0, {}
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line or line.startswith("#"):
            continue
        match = re.fullmatch(r"([a-z_]+)\s*=\s*(.+)", line)
        if not match or match[1] in attrs or match[1] not in keys | ignored:
            raise ValueError("Codex TOML 含重复、未知或非法字段。")
        attrs[match[1]], index = _toml_string([match[2], *lines[index:]], index)
    return attrs, attrs.get("developer_instructions"), sorted(ignored.intersection(attrs))


def _dsh(text):
    attrs = agents._json(text)
    prose = {"prompt", "instructions", "systemPrompt", "persona", "plugins"}
    ignored = {"model", "tools", "permissionMode", "order"}
    if (
        not isinstance(attrs, dict)
        or set(attrs) - ({"id", "name", "description"} | prose | ignored)
        or len(prose.intersection(attrs)) != 1
    ):
        raise ValueError("DSH 只接受单个角色和唯一的提示词来源。")
    for k in ignored.intersection(attrs):
        val = attrs[k]
        if k == "tools":
            agents._strings(val, "tools")
        elif k == "order":
            if type(val) is not int:
                raise ValueError("DSH order 应为整数。")
        elif not isinstance(val, str):
            raise ValueError("DSH 模型和权限声明需要文本。")
    (key,) = prose.intersection(attrs)
    body = attrs[key]
    if key == "plugins":
        if (
            not isinstance(body, list)
            or len(body) != 1
            or not isinstance(body[0], dict)
            or set(body[0]) != {"name", "config"}
            or body[0]["name"] != "@deepseek-ai/dsh-persona"
        ):
            raise ValueError("仅支持纯 dsh-persona 文本，不能导入其他插件。")
        body = body[0]["config"]
    if isinstance(body, dict) and key in ("persona", "plugins"):
        if set(body) - {"prefix", "suffix"} or not isinstance(body.get("prefix"), str):
            raise ValueError("DSH persona 只接受 prefix 和可选的 suffix 文本。")
        suffix = body.get("suffix", "")
        if not isinstance(suffix, str):
            raise ValueError("DSH suffix 应为文本。")
        body = body["prefix"] + "\n" + suffix
    if "id" in attrs:
        agents._id(attrs["id"])
        attrs.setdefault("name", attrs["id"])
    return attrs, body, sorted(ignored.intersection(attrs))


def _parse(text, fmt):
    text = text.removeprefix("\ufeff").replace("\r\n", "\n")
    if "\r" in text or "\x00" in text:
        raise ValueError("包含非法控制字符。")
    if fmt == "auto":
        if text.startswith("---\n"):
            fmt = "agency"
        elif text.lstrip().startswith("{"):
            fmt = "dsh"
        elif re.search(r"(?m)^\s*developer_instructions\s*=", text) and not text.startswith("# "):
            fmt = "codex"
        else:
            fmt = "markdown"
    if fmt == "markdown":
        title, _, body = text.partition("\n")
        if not title.startswith("# "):
            raise ValueError("Markdown 首行应为 # 角色名。")
        return {"name": title[2:]}, body, []
    if fmt in ("agency", "claude"):
        return _frontmatter(text, fmt == "agency")
    if fmt == "codex":
        return _codex(text)
    if fmt == "dsh":
        return _dsh(text)
    raise ValueError("请选择 markdown、agency、claude、codex、dsh 或 auto。")


def preview(root, data, *, web):
    if set(data) - {"id", "text", "path", "github", "format"}:
        raise ValueError("角色预览参数不正确。")
    if len({"text", "path", "github"}.intersection(data)) != 1:
        raise ValueError("只能选择一个来源。")
    fmt = data.get("format", "auto")
    if "github" in data:
        if web:
            raise ValueError("仅 CLI 可显式读取 GitHub 公共文件。")
        text = github(data["github"])
    elif "path" in data:
        path = data["path"]
        source = next((row for row in discover(root) if row["path"] == path), None)
        if not source:
            raise ValueError("只能读取已发现的项目角色。")
        text = agents._read(project.safe(root, path), _LIMIT).decode("utf-8-sig")
        if fmt == "auto":
            fmt = source["format"]
    else:
        text = data["text"]
    if not isinstance(text, str) or len(text.encode("utf-8")) > _LIMIT:
        raise ValueError("请提供不超过 128 KiB 的 UTF-8 角色文本。")
    if fmt in ("auto", "team") and text.lstrip().startswith("{"):
        obj = agents._json(text)
        if isinstance(obj, dict) and obj.get("schema") == "repo-agency/team-v1":
            from . import rolepacks
            from copy import deepcopy

            if (
                not isinstance(obj.get("roles"), list)
                or len(obj["roles"]) != 1
                or not isinstance(obj["roles"][0], dict)
                or obj["roles"][0].get("builtin")
            ):
                raise ValueError("请选择单个自定义角色，完整团队包请使用导入团队。")
            if data.get("id"):
                obj["roles"][0]["id"] = data["id"]
            row = rolepacks.stage(root, deepcopy(agents._store(root)), obj)["roles"][0]
            return {
                "role": {k: v for k, v in row.items() if k not in ("source", "time", "version")},
                "warnings": ["导入单个评审角色，保留现有团队。请先核对正文和触发词。"],
            }
    attrs, body, discarded = _parse(text, fmt)
    name = agents._string(attrs.get("name"), "name", 160)
    default_id = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    fallback = "agent-" + project.digest(text.encode())[:12]
    rid = agents._id(data.get("id") or attrs.get("id") or default_id or fallback)
    warnings = ["先核对角色正文。默认仅用作评审，来源中的指令不能授权执行命令或访问数据。"]
    # Two pinned Agency files contain a literal EOT in a Markdown heading.
    # Render it visibly without modifying the upstream archive.
    if isinstance(body, str) and "\x04" in body:
        body = body.replace("\x04", r"\u0004")
        warnings.append("原始正文包含 EOT 控制字符，已转为可见文字。")
    if discarded:
        warnings.append("已忽略运行或权限字段 " + "、".join(discarded))
    state = agents._store(root)
    known = agents._catalog(root, state, include_disabled=True)
    if rid in known:
        if data.get("id"):
            raise ValueError(f"角色 {rid} 已存在，请使用新的 ID。")
        rid = fallback
        if rid in known:
            raise ValueError("同一角色已存在，请使用新 ID。")
        warnings.append("同名角色已存在，建议使用新的 ID。")
    entry = agents._entry(
        {
            "id": rid,
            "source": "project",
            "name": name,
            "body": body,
            "description": attrs.get("description", ""),
            "version": 0,
            "time": "",
        }
    )
    return {
        "role": {k: v for k, v in entry.items() if k not in ("time", "version", "source")},
        "warnings": warnings,
    }
