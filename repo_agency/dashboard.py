"""Offline and loopback-only workbench. No network assets or command endpoint."""

import json
import secrets
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files

from . import (
    __version__,
    activity,
    documents,
    materials,
    insight,
    iteration as it,
    memory,
    native,
    relay,
    harness,
    requirements,
    delivery,
    planner,
    project,
    team,
    studio,
    workflow,
    agents,
)


def live_workers(root, s):
    if not s or s.get("closed"):
        return []
    return [
        {"task": x["task"], "writable": x["writable"], "runtime": "native"} for x in native.workers(root)
    ] + activity.running(root, s["id"])


def revision(root):
    """Detect recorded progress cheaply. Refresh scans source only on demand."""
    # Directory timestamps also detect short jobs that start and end between polls.
    files = [it.ACTIVE, project.CONFIG, ".agency/context.md", activity.BASE, native.BASE]
    files.extend(
        [
            agents.STORE,
            workflow.FILE,
            ".agency/scheduling.json",
            ".agency/local/backlog.json",
            ".agency/local/usage",
        ]
    )
    for directory in ("skills", "knowledge", "roles"):
        files.extend(
            p.relative_to(root) for p in sorted(project.safe(root, ".agency/" + directory).glob("*.md"))
        )
    # Child coordinators write independent state files. Track their atomic
    # replacements even though the parent queue itself has not changed.
    from . import backlog, backlog_git

    if project.safe(root, backlog.STORE).is_file():
        for item in backlog._read(root)["items"]:
            if item["status"] in backlog.LIVE:
                try:
                    child, _ = backlog_git.location(root, item)
                    files.append(project.safe(child, it.ACTIVE).relative_to(root))
                except ValueError:
                    continue
    stamps = []
    for name in files:
        try:
            stat = project.safe(root, name).stat()
            stamps.append((stat.st_mtime_ns, stat.st_size, stat.st_ino))
        except FileNotFoundError:
            stamps.append(None)
    requests = [x["id"] for x in native.workers(root)]
    markers = activity.running(root)
    return project.digest(
        project.encode([stamps, requests, markers, relay.waiting(root), harness.status(root)])
    )


def work_request(root, data, drafts=None):
    """Create exactly the plan shown, or fail if the preview is no longer valid."""
    request = data.get("request")
    if not isinstance(request, str) or not 1 <= len(request.strip()) <= 2000:
        raise ValueError("请填写 1 至 2000 字需求。")

    def lines(field, maximum):
        vals = data.get(field, [])
        if (
            not isinstance(vals, list)
            or len(vals) > maximum
            or any(not isinstance(x, str) or not x.strip() or len(x) > 600 for x in vals)
        ):
            raise ValueError("路径或验收条件格式不正确。")
        return list(dict.fromkeys(x.strip() for x in vals))

    paths = lines("paths", 48)
    criteria = lines("criteria", 24)
    acceptance = data.get("acceptance", False)
    existing = data.get("existing")
    if not isinstance(acceptance, bool):
        raise ValueError("请核对验收设置。")
    if existing is not None:
        if (
            not isinstance(existing, dict)
            or set(existing) != {"by", "note"}
            or not all(isinstance(x, str) and x.strip() and len(x) <= 1000 for x in existing.values())
            or not criteria
        ):
            raise ValueError("请提供实际实现者、已有成果说明和验收条件。")
        if data.get("workflow", "quick") != "quick":
            raise ValueError("已有成果使用标准流程，请勿跳过前置审批。")
        acceptance = True
    with project.lock(root):
        previous = it.load(root)["id"] if project.safe(root, it.ACTIVE).exists() else None
        key = data.get("materials")
        if key and drafts is None:
            raise ValueError("请重新添加资料。")
        batch = drafts.take(key) if key else None
        s = it.start(
            root,
            request,
            paths,
            [],
            criteria,
            persist=False,
            workflow=data.get("workflow"),
            acceptance=acceptance,
            require_customer=data.get("require_customer", False),
            decisions=data.get("decisions"),
            attachments=batch,
            share_materials=data.get("share_materials", False),
        )
        if existing:
            s["existing"] = True
            it.record(s, it.plan(root, s, s["baseline"]), "build", existing["by"], existing["note"])
        elif paths or s["understanding"]["impact"]:
            proposal = planner.propose(root, s, it.config(root), s["targets"])
            team.apply(root, s, proposal)
        p = it.plan(root, s, s["baseline"])
        version = project.digest(
            project.encode(
                [
                    previous,
                    existing,
                    acceptance,
                    data.get("require_customer", False),
                    s.get("requirements"),
                    p["snapshot"],
                    p["head"],
                    p["policy"],
                    p["reviews"],
                    s["request"],
                    s["criteria"],
                    s.get("tasks", []),
                    s.get("learning", {}),
                ]
            )
        )
        if data["action"] == "create":
            if data.get("preview") != version:
                raise ValueError("需求、文件或项目规则有变化，请重新预览。")
            if batch:
                batch.persist(root)
            it.save(root, s)
            if batch:
                drafts.discard(key)
            return {"ok": True, "iteration": s["id"]}
        return {
            "preview": version,
            "criteria": s["criteria"],
            "acceptance": "delivery" in s,
            "workflow": s["workflow"],
            "tasks": s.get("tasks", []),
            "reviews": list(p["reviews"]),
            "risks": p["risks"],
            "writer": p["writer"],
            "acceptance_reviewers": p["acceptance_reviewers"],
        }


def model(root, *, live=False):
    stamp = revision(root)
    current = {}
    s = it.load(root) if project.safe(root, it.ACTIVE).is_file() else {}
    if s.get("closed"):
        current = {"summary": s["result"], "graph": s.get("graph", {})}
    elif s:
        p = it.plan(root, s)
        current = {"summary": it.overview(s, p), "graph": team.graph(s, p)}
        current["required"] = sorted(
            {
                it.config(root)["reviewer"],
                *s.get("workflow", {}).get("reviewers", []),
                *(r["role"] for r in p["risks"]),
            }
        )
    if current:
        if live:
            current["summary"] = delivery.local(current["summary"], s)
        current["existing"] = bool(s.get("existing"))
        if live and not s.get("closed"):
            current["ticket"] = project.digest(project.encode(s))
    if live and current and s.get("materials"):
        current["summary"] = {**current["summary"], **materials.summary(s)}
    from itertools import islice

    history = list(islice(memory.archives(root), 50))
    from . import backlog

    queue = (
        [
            {"request": r["request"], "status": r["status"]}
            for r in backlog._read(root)["items"]
            if r["status"] in ("queued", *backlog.LIVE)
        ]
        if live
        else []
    )
    analysis = insight.analyze(root)
    return {
        "queue": queue,
        "harness": harness.status(root) if live else None,
        "project": root.name,
        "receiver": relay.waiting(root) if live else None,
        "material_extensions": sorted(documents.SUPPORTED) if live else [],
        "workflows": [{"id": w["id"], "name": w["name"]} for w in workflow.catalog(root)],
        "analysis": analysis,
        "current": current,
        "revision": stamp,
        "version": __version__,
        "workers": live_workers(root, s),
        "started": s.get("started"),
        "closed_at": s.get("closed_at"),
        "reason": s.get("reason"),
        "handoff": (s.get("handoff", "") if not s or s.get("closed") else it.handoff(s, p)),
        "events": s.get("events", []),
        "ratings": s.get("ratings", {}),
        "lessons": s.get("lessons", []),
        "catalog": agents.directory(root),
        "history": [
            {
                "overview": delivery.local(h["result"], h) if live else h["result"],
                "lessons": h.get("lessons", []),
                "time": h["closed_at"],
                "id": h["id"],
                "events": h.get("events", []),
                "graph": h.get("graph", {}),
            }
            for h in history[:50]
        ],
        "insights": memory.stats(root),
    }


def render(root, token=""):
    html = files("repo_agency").joinpath("dashboard.html").read_text(encoding="utf-8")
    css = files("repo_agency").joinpath("dashboard.css").read_text(encoding="utf-8")
    html = html.replace("__DASHBOARD_CSS__", css)
    for ext in ("js", "css"):
        asset = files("repo_agency").joinpath("studio." + ext).read_text(encoding="utf-8")
        html = html.replace("__STUDIO_" + ext.upper() + "__", asset)
        compare = files("repo_agency").joinpath("compare." + ext).read_text(encoding="utf-8")
        html = html.replace("__COMPARE_" + ext.upper() + "__", compare)
        req = files("repo_agency").joinpath("requirements." + ext).read_text(encoding="utf-8")
        html = html.replace("__REQUIREMENTS_" + ext.upper() + "__", req)
        more = files("repo_agency").joinpath("delivery." + ext).read_text(encoding="utf-8")
        html = html.replace("__DELIVERY_" + ext.upper() + "__", more)
    payload = json.dumps(model(root, live=bool(token)), ensure_ascii=True).replace("<", r"\u003c")
    return html.replace("__TOKEN__", token).replace("__STATE__", payload).encode()


def export(root):
    path = ".agency/local/dashboard.html"
    project.write(root, path, render(root))
    return {"file": str(root / path), "mode": "offline"}


def customer_page(packet):
    """Embed only explicitly selected business fields in the offline customer page."""
    template = files("repo_agency").joinpath("customer.html").read_text(encoding="utf-8")
    value = json.dumps(packet, ensure_ascii=True).replace("<", r"\u003c")
    return template.replace("__CUSTOMER_PACKET__", value)


def server(root, port):
    from . import cli

    token = secrets.token_hex(32)
    drafts = materials.Drafts()
    from threading import Lock, Thread

    guard = Lock()

    class LocalServer(ThreadingHTTPServer):
        shared = None

        def server_close(self):
            if self.shared:
                self.shared.shutdown()
                self.shared.server_close()
            super().server_close()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, code, body, mime="application/json"):
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            # A tab can close or reload while a poll is still rendering.
            with suppress(BrokenPipeError, ConnectionResetError):
                self.end_headers()
                self.wfile.write(body)

        def valid(self):
            return self.headers.get("Host") == self.server.address

        def domain(self):
            return next((key for key in studio.DOMAINS if self.path == "/studio/" + key), None)

        def do_GET(self):
            if self.valid() and self.domain():
                if self.headers.get("X-Agency-Token") != token:
                    return self.reply(403, b"{}")
                try:
                    return self.reply(200, project.encode(studio.envelope(root, self.domain())))
                except (ValueError, TypeError, OSError, KeyError, RecursionError) as exc:
                    return self.reply(409, project.encode({"error": str(exc)[:300]}))

            if self.valid() and self.path in ("/pulse", "/state"):
                if self.headers.get("X-Agency-Token") != token:
                    return self.reply(403, b"{}")
                try:
                    value = (
                        model(root, live=True) if self.path == "/state" else {"revision": revision(root)}
                    )
                    return self.reply(200, project.encode(value))
                except (OSError, ValueError, TypeError, KeyError):
                    return self.reply(409, b'{"error":"Invalid project state"}')
            if not self.valid() or self.path != "/":
                return self.reply(404, b"{}")
            try:
                self.reply(200, render(root, token), "text/html")
            except (OSError, ValueError, KeyError, TypeError):
                self.reply(409, b'{"error":"Invalid project state"}')

        def do_POST(self):
            if (
                not self.valid()
                or (self.path not in ("/manage", "/intake", "/delivery") and not self.domain())
                or self.headers.get("Origin") != "http://" + self.server.address
                or self.headers.get("X-Agency-Token") != token
                or self.headers.get_content_type() != "application/json"
            ):
                return self.reply(403, b"{}")
            try:
                length = int(self.headers.get("Content-Length", 0))
                limit = (
                    34 * 1024 * 1024
                    if self.path == "/intake"
                    else (1024 * 1024 if self.domain() or self.path == "/delivery" else 65536)
                )
                if not 0 < length <= limit:
                    raise ValueError("非法消息长度")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    raise ValueError("请求格式错误。")
                if self.path == "/delivery":
                    action = data.get("action")
                    with project.lock(root):
                        if action == "send":
                            result = relay.send(root, data["receiver"], data["candidate"], data["ticket"])
                        else:
                            if action not in ("record", "enable", "share", "feedback", "followup"):
                                raise ValueError("不支持的交付操作。")
                            result = delivery.manage(
                                root, action, {k: v for k, v in data.items() if k != "action"}
                            )
                            if action == "share":
                                result = {"html": customer_page(result)}
                    return self.reply(200, project.encode(result))
                if self.path == "/intake":
                    return self.reply(200, project.encode(drafts.handle(root, data)))
                if self.domain():
                    return self.reply(
                        200, project.encode(studio.web(root, self.domain(), data, drafts=drafts))
                    )
                command = data["action"]
                if command == "hub":
                    from . import hub

                    with guard:
                        if not self.server.shared:
                            self.server.shared = hub.server([root])
                            Thread(target=self.server.shared.serve_forever, daemon=True).start()
                        room = self.server.shared.hub
                        with room.lock:
                            return self.reply(200, project.encode({"url": room.invite("owner")}))
                if command == "questions":
                    key = data.get("materials")
                    batch = drafts.take(key) if key else None
                    items = requirements.suggest(
                        data.get("request", ""), data.get("criteria", []), batch.files if batch else ()
                    )
                    return self.reply(200, project.encode({"suggestions": items}))
                if command in ("preview", "create"):
                    return self.reply(200, project.encode(work_request(root, data, drafts)))
                if command not in ("invite", "rate", "learn", "retire", "reopen", "finish"):
                    raise ValueError("无此管理操作")
                opts = ["-C", str(root), command]
                if command in ("rate", "retire"):
                    opts.append("--reason=" + data["note"])
                if command != "finish":
                    opts.extend(["--", data["value"]])
                if command == "rate":
                    if type(data["score"]) is not int or data["score"] not in range(1, 6):
                        raise ValueError("评分必须是 1 到 5 之间的整数。")
                    opts.append(str(data["score"]))
                if not all(isinstance(v, str) for v in opts):
                    raise ValueError("参数错误")
                args = cli.parser().parse_args(opts)
                args.expected = data["candidate"]
                if not isinstance(args.expected, str) or not args.expected:
                    raise ValueError("缺少候选标识")
                if command == "finish":
                    args.expected_revision = data.get("revision")
                    if not isinstance(args.expected_revision, str) or not args.expected_revision:
                        raise ValueError("缺少交接记录版本，请刷新后重新确认。")
                cli.perform(args)
                self.reply(200, b'{"ok":true}')
            except (TypeError, RecursionError, SystemExit, KeyError, ValueError, OSError) as exc:
                self.reply(409, project.encode({"error": str(exc)[:300]}))

    httpd = LocalServer(("127.0.0.1", port), Handler)
    httpd.session_digest = project.digest(token.encode())
    httpd.address = "127.0.0.1:" + str(httpd.server_port)
    return httpd


def serve(root, port, open_browser=False):
    from . import launcher

    return launcher.serve(root, port, open_browser)
