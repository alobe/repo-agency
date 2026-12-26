"""Single-project MCP stdio transport. Only registered coordination operations are reachable."""

import json
import re
import sys
from pathlib import Path

from . import __version__, cli, project

_LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
_MODERN = "2026-07-28"
_NS = "io.modelcontextprotocol/"
_SERVER = {"name": "repo-agency", "version": __version__}
_CAPABILITIES = {"tools": {}}
_MAX_LINE = 1024 * 1024


def _text(description, length=6000, pattern=None):
    schema = {"type": "string", "description": description, "minLength": 1, "maxLength": length}
    if pattern:
        schema["pattern"] = pattern
    return schema


_ROLE = _text("角色 ID，见 agency_roles。", 160, "^[a-z0-9]+(?:-[a-z0-9]+)*$")
_TASK = _text("图中的任务 ID。", 48, "^[a-z][a-z0-9-]*$")
_WORKER = _text("agency_workers 返回的等待中任务标识。", 24, "^[0-9a-f]{24}$")
_TARGET = _text("build 或当前评审角色 ID。", 160, _ROLE["pattern"])
_PATHS = {"type": "array", "items": _text("项目相对路径，使用 / 分隔。", 1024), "maxItems": 100}
_EVIDENCE = {
    "by": _text("实际执行者标识。", 128),
    "at": _text("候选版本 candidate。", 64, "^[0-9a-f]{64}$"),
    "note": _text("简短结论及可复核证据。不能为单独的减号。"),
}


def _tools(writable):
    tools = {}

    def add(command, description, fields=None, required=(), *, write=False):
        if write and not writable:
            return
        name = "agency_" + command.replace("-", "_")
        tools[name] = {
            "name": name,
            "description": description,
            "inputSchema": {
                "type": "object",
                "properties": fields or {},
                "required": list(required),
                "additionalProperties": False,
            },
            "annotations": {"readOnlyHint": not write, "openWorldHint": False},
        }

    add("doctor", "检查本项目配置与本机可用的执行器。")
    add("analyze", "分析当前仓库，了解模块和技术栈。")
    add(
        "roles",
        "在本地搜索专家，省略 query 时列出前几项。",
        {
            "query": _text("角色关键词。", 256),
            "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 10},
        },
    )
    add("role", "读取指定角色的参考材料。", {"id": _ROLE}, ["id"])
    add("status", "获取迭代范围、候选版本、评审及检查状态。")
    add("graph", "读取当前任务依赖和进展。")
    add("brief", "读取实现或评审任务书。", {"task": _TARGET}, ["task"])
    add("task-brief", "读取图中一项任务的任务书。", {"id": _TASK}, ["id"])
    add("handoff", "获取当前迭代的交接摘要。")
    add("history", "列出已归档迭代。")
    add("insights", "汇总项目迭代经验。")
    add("workers", "列出用户已启动的 native 流程中等待原生子代理处理的任务。")
    add("worker-brief", "获取一项等待中的原生子代理任务书。", {"id": _WORKER}, ["id"])
    add(
        "start",
        "创建一轮迭代并选择专家。",
        {
            "request": _text("本轮需求。", 24000),
            "paths": _PATHS,
            "workflow": _ROLE,
            "roles": {"type": "array", "items": _ROLE, "maxItems": 32},
            "accept": {"type": "array", "items": _text("额外验收标准。"), "maxItems": 50},
        },
        ["request"],
        write=True,
    )
    add(
        "plan",
        "自动规划并采用任务图。未匹配文件时请通过 paths 指定相对文件路径。",
        {"paths": _PATHS},
        write=True,
    )
    add("invite", "追加本轮评审角色。", {"role": _ROLE}, ["role"], write=True)
    add(
        "retire",
        "记录原因并移除允许退出的评审角色。",
        {"role": _ROLE, "reason": _text("退出原因。")},
        ["role", "reason"],
        write=True,
    )
    add(
        "record",
        "登记真实实现或评审结果。评审须填写评审开始时的 at。",
        {
            "task": _TARGET,
            **_EVIDENCE,
            "changes": {"type": "boolean", "description": "是否要求返工。", "default": False},
        },
        ["task", "by", "note"],
        write=True,
    )
    add(
        "task-record",
        "登记图中任务的结果。at 为完成修改后最新的 candidate。",
        {"id": _TASK, **_EVIDENCE},
        ["id", "by", "at", "note"],
        write=True,
    )
    add(
        "worker-return",
        "回传原生子代理真实结果。评审末行写 VERDICT: PASS 或 VERDICT: CHANGES。",
        {
            "id": _WORKER,
            "note": _text("完整报告，保留换行和证据。", 60000),
            "fail": {
                "type": "boolean",
                "description": "子代理无法完成任务，报告失败原因。",
                "default": False,
            },
        },
        ["id", "note"],
        write=True,
    )
    return tools


def _valid(value, schema):
    """Enforce the exact subset of JSON Schema published in tools/list."""
    kind = schema["type"]
    if kind == "object":
        props = schema["properties"]
        return (
            isinstance(value, dict)
            and value.keys() <= props.keys()
            and set(schema["required"]) <= value.keys()
            and all(_valid(v, props[k]) for k, v in value.items())
        )
    if kind == "array":
        return (
            isinstance(value, list)
            and len(value) <= schema["maxItems"]
            and all(_valid(v, schema["items"]) for v in value)
        )
    if kind == "integer":
        return type(value) is int and schema["minimum"] <= value <= schema["maximum"]
    if kind == "boolean":
        return type(value) is bool
    return (
        isinstance(value, str)
        and bool(value.strip())
        and "\0" not in value
        and len(value) <= schema["maxLength"]
        and ("pattern" not in schema or re.fullmatch(schema["pattern"], value) is not None)
    )


_POSITIONAL = {
    "roles": "query",
    "role": "id",
    "start": "request",
    "invite": "role",
    "retire": "role",
    "brief": "task",
    "record": "task",
    "task-brief": "id",
    "task-record": "id",
    "worker-brief": "id",
    "worker-return": "id",
}


def _invoke(root, tool, values):
    # Never accept a CLI argument vector. Only validated schema keys become options.
    if not _valid(values, tool["inputSchema"]) or values.get("note") == "-":
        raise ValueError("参数与工具定义不符。请核对必填字段、类型和取值。")
    if root.resolve() != root or not project.safe(root, project.MANIFEST).is_file():
        raise ValueError("固定项目不可用，请检查安装状态。")
    for path in values.get("paths", []):
        if (
            ":" in path
            or "\\" in path
            or not Path(path).parts
            or not project.safe(root, path).resolve().is_relative_to(root)
        ):
            raise ValueError("请使用项目内的相对路径。")
    command = tool["name"].removeprefix("agency_").replace("_", "-")
    positional = _POSITIONAL.get(command)
    args = [command]
    for key, value in values.items():
        if key == positional:
            continue
        if isinstance(value, bool):
            if value:
                args.append(f"--{key}")
            continue
        if command == "start":
            key = {"roles": "role", "paths": "path"}.get(key, key)
        for item in value if isinstance(value, list) else [value]:
            args.append(f"--{key}={item}")
    if positional in values:
        args.extend(["--", values[positional]])
    parsed = cli.parser().parse_args(args)
    parsed.project = root
    parsed.read_only = tool["annotations"]["readOnlyHint"]
    try:
        return cli.perform(parsed)
    except ValueError as exc:
        if command == "plan" and not values.get("paths") and "无法确定可写文件" in str(exc):
            raise ValueError("未匹配到项目文件。请用 paths 数组指定要分配的相对文件路径。") from None
        raise


def _content(value, error=False):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return {"content": [{"type": "text", "text": text}], "isError": error}


def _error(request_id, code, message, **data):
    error = {"code": code, "message": message}
    if data:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


class _Session:
    def __init__(self, root, writable):
        self.root = root
        self.tools = _tools(writable)
        self.initialized = False

    def handle(self, request):
        if (
            not isinstance(request, dict)
            or request.get("jsonrpc") != "2.0"
            or not isinstance(request.get("method"), str)
        ):
            return _error(None, -32600, "Invalid request")
        if "id" not in request:
            return None  # Never dispatch a tool on a notification.
        rid = request["id"]
        if type(rid) not in (int, str):
            return _error(None, -32600, "Invalid id")
        method = request["method"]
        params = request.get("params", {})
        if not isinstance(params, dict) or not isinstance(params.get("_meta", {}), dict):
            return _error(rid, -32602, "Invalid params")
        meta = params.get("_meta", {})
        modern = _NS + "protocolVersion" in meta
        if modern:
            version = meta[_NS + "protocolVersion"]
            if version != _MODERN:
                return _error(
                    rid,
                    -32022,
                    "Unsupported protocol version",
                    requested=version,
                    supported=[_MODERN, *_LEGACY],
                )
            if not isinstance(meta.get(_NS + "clientCapabilities"), dict):
                return _error(rid, -32602, "Missing client capabilities")

        if method == "initialize" and not modern:
            version = params.get("protocolVersion")
            self.initialized = True
            result = {
                "protocolVersion": version if version in _LEGACY else _LEGACY[0],
                "capabilities": _CAPABILITIES,
                "serverInfo": _SERVER,
            }
        elif method == "server/discover" and modern:
            result = {"supportedVersions": [_MODERN, *_LEGACY], "capabilities": _CAPABILITIES}
        elif method == "ping":
            result = {}
        elif not modern and not self.initialized:
            return _error(rid, -32600, "Initialize first")
        elif method == "tools/list":
            result = {"tools": list(self.tools.values())}
        elif method == "tools/call":
            name = params.get("name")
            if not isinstance(name, str) or name not in self.tools:
                return _error(rid, -32602, "Unknown or disabled tool")
            try:
                result = _content(_invoke(self.root, self.tools[name], params.get("arguments", {})))
            except (ValueError, OSError, KeyError, TypeError, SystemExit) as exc:
                message = str(exc) if type(exc) is ValueError else "请检查项目状态和参数。"
                result = _content(message[:500], error=True)
        else:
            return _error(rid, -32601, "Method not found")
        if modern:
            result.update(resultType="complete", _meta={_NS + "serverInfo": _SERVER})
        return {"jsonrpc": "2.0", "id": rid, "result": result}


def serve(root: Path, writable: bool = False) -> int:
    """Serve one local client until EOF. stdout is reserved for JSON-RPC."""
    session = _Session(root.resolve(strict=True), writable)
    source, sink = sys.stdin.buffer, sys.stdout.buffer
    while line := source.readline(_MAX_LINE + 1):
        if len(line) > _MAX_LINE:
            while line and not line.endswith(b"\n"):
                line = source.readline(_MAX_LINE + 1)
            reply = _error(None, -32600, "Message too large")
        else:
            try:
                reply = session.handle(json.loads(line.decode("utf-8")))
            except (ValueError, RecursionError):
                reply = _error(None, -32700, "Parse error")
        if reply is not None:
            try:
                sink.write(json.dumps(reply, ensure_ascii=True).encode("ascii") + b"\n")
                sink.flush()
            except BrokenPipeError:
                return 0
    return 0
