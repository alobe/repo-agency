"""Shared CLI and loopback operations. The browser never accepts arbitrary paths."""

import json
import re
import sys

from . import agents, project, resources, roles, scheduling, workflow

DOMAINS = {
    "agent": "项目专家 · list / suggest / save / preview / enable / disable / history / rollback / team / template / export / import",
    "library": "技能与知识 · list / preview / save / delete",
    "workflow": "工作流 · list / save / delete / brief / approve",
    "schedule": "运行预算 · list / budget",
    "backlog": "需求池 · list / add / edit / start / cancel / limit / import / fetch / deliver / refresh / merge",
}


def _module(domain):
    if domain == "backlog":
        from . import backlog

        return backlog
    return {"agent": agents, "library": resources, "workflow": workflow, "schedule": scheduling}[domain]


def suggest(root, data):
    """Extract project triggers and acceptance examples without a model call."""
    text = data["text"]
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
        raise ValueError("请提供 1 至 2000 字的角色描述。")
    text = text.strip()
    rules = agents.routes(root, project.read(root, project.CONFIG))["rules"]
    hits = roles.route(text, [], rules)
    terms = [
        kw for r in rules for kw in r.get("keywords", []) if roles._matches(roles._normalize(text), kw)
    ]
    terms += re.findall(r"[「“\"]([^」”\"\n]{1,40})[」”\"]", text)
    if not terms:
        terms = re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,30}", text)
    terms = list(dict.fromkeys(terms))[:10]
    names = re.split(r"[。！？,，、\n]|负责|检查|关注", text)
    name = next((s.strip() for s in names if s.strip()), "项目专家")[:22]
    if terms and len(name) < 3:
        name = terms[0] + "评审员"
    paths = re.findall(r"(?<![\w/])(?:[a-zA-Z0-9_*-]+/)+[a-zA-Z0-9_.?*-]+", text)
    checks = list(dict.fromkeys(h["acceptance"] for h in hits))[:3]
    goal = " ".join(checks)[:1800] or "逐项核对需求、正常路径与异常路径，给出可复现证据。"
    return {
        "role": {
            "id": "project-" + project.digest(text.encode())[:8],
            "name": name,
            "description": text[:240].replace("\n", " ").replace("\r", " ").replace("\t", " "),
            "body": f"## 职责\n{text}\n\n## 验收\n{goal}\n\n## 输出\n按影响排序，列出涉及文件、可复现步骤、证据和未验证事项。",
            "mode": "review",
            "keywords": terms,
            "paths": paths[:12],
            "acceptance": goal,
        },
        "warnings": ["本地规则草稿。保存前请核对触发条件与职责。"],
    }


def _perform(root, domain, action, data, web=False):
    module = _module(domain)
    if not isinstance(data, dict) or not isinstance(action, str):
        raise ValueError("参数须为 JSON 对象，操作须为字符串。")
    if action == "list":
        return module.model(root)
    if domain == "agent" and action == "suggest":
        return suggest(root, data)
    return module.manage(root, action, data, web=web)


def envelope(root, domain):
    data = _module(domain).model(root)
    # The role editor also shows the library. Bind confirmed changes to the
    # same contents, including edits made by another session.
    version = [data, resources.signature(root)] if domain == "agent" else data
    if domain == "backlog":
        from . import iteration

        version = [
            data,
            workflow.catalog(root),
            agents.signature(root),
            resources.signature(root),
            iteration.config(root),
            iteration.context(root),
            scheduling.policy(root),
        ]
    return {"revision": project.digest(project.encode(version)), "data": data}


def web(root, domain, message, *, drafts=None):
    if not isinstance(message, dict) or not isinstance(message.get("data"), dict):
        raise ValueError("请求格式错误。")
    action = message["action"]
    with project.lock(root):
        snap = envelope(root, domain)
        if snap["revision"] != message.get("revision"):
            raise ValueError("本页资料已更改，请刷新后重新核对。")
        payload = message["data"].copy()
        if domain in ("agent", "backlog"):
            payload["revision"] = snap["data"].get("revision")
        if domain == "backlog" and action in ("add", "edit") and payload.get("materials"):
            from . import backlog

            key = payload["materials"]
            if drafts is None:
                raise ValueError("请重新添加资料。")
            batch = drafts.take(key)
            result = backlog.manage(root, action, payload, web=True, attachments=batch)
            drafts.discard(key)
            return result
        return _perform(root, domain, action, payload, web=True)


def cli(root, args):
    def read(f):
        return sys.stdin.read() if str(f) == "-" else f.read_text(encoding="utf-8")

    payload = json.loads(read(args.file) if args.file else args.data or "{}")
    if not isinstance(payload, dict):
        raise ValueError("请提供 JSON 对象。")
    if args.cmd == "agent" and args.action == "import" and payload.get("schema") == "repo-agency/team-v1":
        payload = {"pack": payload}
    if args.cmd == "agent" and args.action == "import":
        # A downloaded JSON document cannot confirm its own installation.
        payload["apply"] = args.apply
    elif getattr(args, "apply", False):
        raise ValueError("--apply 仅用于已预览的团队导入。")
    if args.text_file:
        payload["text"] = read(args.text_file)
    for k in ("id", "by", "note", "at"):
        if getattr(args, k, None) is not None:
            payload[k] = getattr(args, k)
    return _perform(root, args.cmd, args.action, payload)
