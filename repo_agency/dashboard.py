"""Offline and loopback-only workbench. No network assets or command endpoint."""

import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files

from . import insight, iteration as it, memory, native, project, roles, team


def model(root):
    current = {}
    s = it.load(root) if project.safe(root, it.ACTIVE).is_file() else {}
    if s.get("closed"):
        current = {"summary": s["result"], "graph": s.get("graph", {})}
    elif s:
        p = it.plan(root, s)
        current = {"summary": it.overview(s, p), "graph": team.graph(s, p)}
        current["required"] = sorted({it.config(root)["reviewer"], *(r["role"] for r in p["risks"])})
    history = list(memory.archives(root))
    analysis = insight.analyze(root)
    return {
        "project": root.name,
        "analysis": analysis,
        "current": current,
        "workers": [{"task": x["task"], "writable": x["writable"]} for x in native.workers(root)],
        "events": s.get("events", []),
        "ratings": s.get("ratings", {}),
        "lessons": s.get("lessons", []),
        "catalog": roles.load_catalog(root),
        "history": [
            {
                "overview": h["result"],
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
    payload = json.dumps(model(root), ensure_ascii=True).replace("<", r"\u003c")
    return html.replace("__TOKEN__", token).replace("__STATE__", payload).encode()


def export(root):
    path = ".agency/local/dashboard.html"
    project.write(root, path, render(root))
    return {"file": str(root / path), "mode": "offline"}


def server(root, port):
    from . import cli

    token = secrets.token_hex(32)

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
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def valid(self):
            return self.headers.get("Host") == self.server.address

        def do_GET(self):
            if not self.valid() or self.path != "/":
                return self.reply(404, b"{}")
            try:
                self.reply(200, render(root, token), "text/html")
            except (OSError, ValueError, KeyError, TypeError):
                self.reply(409, b'{"error":"Invalid project state"}')

        def do_POST(self):
            if (
                not self.valid()
                or self.path != "/manage"
                or self.headers.get("Origin") != "http://" + self.server.address
                or self.headers.get("X-Agency-Token") != token
                or self.headers.get_content_type() != "application/json"
            ):
                return self.reply(403, b"{}")
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 8192:
                    raise ValueError("非法消息长度")
                data = json.loads(self.rfile.read(length))
                command = data["action"]
                if command not in ("invite", "rate", "learn", "retire", "reopen"):
                    raise ValueError("无此管理操作")
                opts = ["-C", str(root), command]
                if command in ("rate", "retire"):
                    opts.append("--reason=" + data["note"])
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
                cli.perform(args)
                self.reply(200, b'{"ok":true}')
            except (TypeError, SystemExit, KeyError, ValueError, OSError) as exc:
                self.reply(409, project.encode({"error": str(exc)[:300]}))

    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.address = "127.0.0.1:" + str(httpd.server_port)
    return httpd


def serve(root, port):
    with server(root, port) as httpd:
        print("Repo Agency · http://" + httpd.address, flush=True)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
