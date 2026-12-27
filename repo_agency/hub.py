"""Shared, role-scoped delivery server. Agent execution stays on the trusted project host."""

import json
import re
import secrets
import ssl
import time
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from threading import Lock
from urllib.parse import urlsplit

from . import __version__, collaboration, iteration, project

ROLES = {
    "product": "产品",
    "dev": "开发",
    "qa": "测试",
    "design": "设计",
    "client": "客户",
    "lead": "负责人",
}
MEMBERS = ".agency/local/team-people.json"
ABSOLUTE_LIFETIME = 7 * 86400


def register(add):
    p = add("hub", help="打开多人协作工作台")
    p.add_argument(
        "--include", action="append", default=[], type=Path, help="同时管理另一个已安装项目，可重复"
    )
    p.add_argument("--listen", default="127.0.0.1")
    p.add_argument("--port", type=int, default=0)
    p.add_argument("--origin", help="对外 HTTPS 根地址")
    p.add_argument("--cert", type=Path)
    p.add_argument("--key", type=Path)
    p.add_argument("--no-open", action="store_true")
    p.add_argument(
        "--runtime", choices=["codex", "claude", "dsh", "native"], help="仅为首个项目预授权特定执行器"
    )
    p.add_argument("--allow-write", action="store_true")
    p.add_argument("--run-checks", action="store_true")
    p.add_argument("--qa-checks", action="store_true", help="允许测试人员复跑首项目已核对的 checks")


def token():
    return secrets.token_urlsafe(32)


class Hub:
    """Credentials belong to this server only. Issue single-use, expiring invitations."""

    def __init__(self, roots, execution=None):
        self.roots = {}
        for root in roots:
            if project.read(root, project.MANIFEST).get("version") != __version__:
                raise ValueError("请先升级项目，再打开团队工作台。")
            self.roots[project.digest(str(root).encode())[:20]] = root
        self.execution = execution
        self.people = {
            "owner": {"id": "owner", "role": "lead", "name": "项目负责人", "projects": list(self.roots)}
        }
        self.invitations = {}
        self.sessions = {}
        self.lock = Lock()
        self.origin = ""

        self._reload()

    def _reload(self):
        people = {"owner": self.people["owner"]}
        for key, root in self.roots.items():
            if not project.safe(root, MEMBERS).is_file():
                continue
            for entry in project.read(root, MEMBERS):
                uid = entry["id"]
                if not re.fullmatch("[0-9a-f]{24}", uid) or entry["role"] not in ROLES or uid in people:
                    raise ValueError("项目成员记录无效。")
                people[uid] = {**entry, "projects": [key]}
        # Tokens only exist in memory. Another process may have rotated a membership.
        for store in (self.sessions, self.invitations):
            for fingerprint, (who, expires) in list(store.items()):
                if expires <= time.time() or who not in people or people[who] != self.people.get(who):
                    del store[fingerprint]
        self.people = people

    def _members(self, pid):
        return [m for m in self.people.values() if pid in m["projects"]]

    def _manage(self, pid, data):
        root = self.roots[pid]
        with project.lock(root, ".agency/local/members.lock"):
            self._reload()
            members = self._members(pid)
            op = data["op"]
            if op == "invite":
                role = data.get("role")
                name = collaboration.label(data.get("name"), 40)
                if role not in ROLES or any(u["name"].casefold() == name.casefold() for u in members):
                    raise ValueError("请使用不同的成员名称并选择角色。")
                mid = secrets.token_hex(12)
                members.append({"id": mid, "role": role, "name": name})
            else:
                mid = data.get("id")
                if mid == "owner" or mid not in {m["id"] for m in members}:
                    raise PermissionError
            records = [
                {k: m[k] for k in ("id", "role", "name")}
                | {"revision": secrets.token_hex(12) if m["id"] == mid else m["revision"]}
                for m in members
                if m["id"] != "owner" and not (m["id"] == mid and op == "revoke")
            ]
            if op == "revoke":
                with project.lock(root, ".agency/local/team.lock"), project.lock(root):
                    collaboration.revoke_tickets(root, mid)
                    b = collaboration.board(root)
                    b["assigned"] = {k: v for k, v in b["assigned"].items() if v["id"] != mid}
                    collaboration._log(b, self.people["owner"], "移除成员 · " + self.people[mid]["name"])
                    project.write(root, collaboration.STORE, project.encode(b))
            project.write(root, MEMBERS, project.encode(records))
            self._reload()
            return {} if op == "revoke" else {"link": self.invite(mid)}

    def invite(self, uid):
        raw = token()
        self.invitations[project.digest(raw.encode())] = (uid, time.time() + 1800)
        return self.origin + "/#join=" + raw

    def connect(self, raw):
        key = project.digest(raw.encode())
        uid, expiry = self.invitations.pop(key, ("", 0))
        if uid not in self.people or expiry <= time.time():
            raise PermissionError
        sid = token()
        self.sessions[project.digest(sid.encode())] = (uid, time.time() + ABSOLUTE_LIFETIME)
        return {"session": sid}

    def route(self, auth, data):
        with self.lock:
            self._reload()
            op = data.get("op")
            if op == "join":
                return self.connect(str(data.get("code", "")))
            key = project.digest(auth.encode())
            uid, expiry = self.sessions.get(key, ("", 0))
            if uid not in self.people or expiry <= time.time():
                raise PermissionError
            actor = self.people[uid]
            if op == "logout":
                self.sessions.pop(key, None)
                return {}
            if op == "home":
                return {
                    "me": actor,
                    "projects": [collaboration.summary(self.roots[k], k, actor, self._members(k)) for k in actor["projects"]],
                    "version": __version__,
                }
            pid = data.get("project")
            if pid not in actor["projects"]:
                raise PermissionError
            root = self.roots[pid]
            members = self._members(pid)
            if op in ("invite", "revoke", "renew"):
                if uid != "owner":
                    raise PermissionError
                return self._manage(pid, data)
            options = None
            if root == next(iter(self.roots.values())) and self.execution:
                if uid == "owner":
                    options = self.execution
                elif actor["role"] == "qa" and self.execution.get("qa_checks"):
                    options = {"qa_checks": True, "checks": self.execution["checks"]}
            return collaboration.handle(root, data, actor, members, options)


def server(roots, *, listen="127.0.0.1", port=0, origin=None, cert=None, key=None, execution=None):
    if not 0 <= port <= 65535:
        raise ValueError("端口无效。")
    if bool(cert) != bool(key) or (cert and not origin):
        raise ValueError("TLS 需同时指定证书、私钥及外部地址。")
    if listen != "127.0.0.1" and not cert:
        raise ValueError("非本机访问需提供 HTTPS 证书或在本机使用 HTTPS 反向代理。")
    if origin and (
        not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::[0-9]{1,5})?", origin) or not urlsplit(origin).hostname
    ):
        raise ValueError("请填写 HTTPS 根地址，不带路径。")
    hub = Hub(roots, execution)
    assets = files("repo_agency")
    static = {
        ("/" + name if name != "hub.html" else "/"): (
            assets.joinpath(name).read_bytes(),
            kind + "; charset=utf-8",
        )
        for name, kind in [
            ("hub.html", "text/html"),
            ("hub.js", "text/javascript"),
            ("hub.css", "text/css"),
            ("requirements.js", "text/javascript"),
            ("requirements.css", "text/css"),
        ]
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def reply(self, status, body, mime="application/json; charset=utf-8"):
            if not isinstance(body, bytes):
                body = project.encode(body)
            self.send_response(status)
            for name, value in {
                "Content-Type": mime,
                "Content-Length": str(len(body)),
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
                "Content-Security-Policy": "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src data: blob:; connect-src 'self'; frame-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none' ",
            }.items():
                self.send_header(name, value)
            self.end_headers()
            with suppress(ConnectionError):
                self.wfile.write(body)

        def valid(self):
            return self.headers.get("Host") == urlsplit(hub.origin).netloc

        def do_GET(self):
            if self.valid() and self.path in static:
                return self.reply(200, *static[self.path])
            self.reply(404, {})

        def do_POST(self):
            if (
                not self.valid()
                or self.path != "/api"
                or self.headers.get("Origin") != hub.origin
                or self.headers.get_content_type() != "application/json"
                or self.headers.get("Transfer-Encoding")
            ):
                return self.reply(403, {})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 34 * 1024 * 1024:
                    return self.reply(413, {"error": "请求太大，减少附件后再试。"})
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise TypeError
                return self.reply(200, hub.route(self.headers.get("X-Session", ""), data))
            except PermissionError:
                self.reply(403, {"error": "邀请已用过、会话已失效或你无权执行此操作。"})
            except (
                ValueError,
                TypeError,
                KeyError,
                IndexError,
                AttributeError,
                RecursionError,
                OSError,
            ) as exc:
                self.reply(
                    409,
                    {
                        "error": str(exc)[:240]
                        if isinstance(exc, ValueError)
                        else "内容有误或项目暂不可用，请刷新重试。"
                    },
                )

    http = ThreadingHTTPServer((listen, port), Handler)
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
        http.socket = ctx.wrap_socket(http.socket, server_side=True)
    http.hub = hub
    hub.origin = origin or "http://127.0.0.1:" + str(http.server_port)
    return http


def launch(args):
    from . import launcher

    roots = [project.locate(path.resolve()) for path in [args.project, *args.include]]
    if (args.allow_write or args.run_checks) and not args.runtime:
        raise ValueError("请选择已授权的执行器。")
    execution = None
    if args.runtime or args.qa_checks:
        execution = {
            "runtime": args.runtime,
            "allow_write": args.allow_write,
            "run_checks": args.run_checks,
            "checks": iteration.config(roots[0]).get("checks", {}),
            "qa_checks": args.qa_checks,
        }
    with server(
        roots,
        listen=args.listen,
        port=args.port,
        cert=args.cert,
        key=args.key,
        origin=args.origin,
        execution=execution,
    ) as http:
        link = http.hub.invite("owner")
        print("团队工作台 · 负责人一次性入口（请勿转发）", link, flush=True)
        if not args.no_open:
            launcher._browse(link)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
