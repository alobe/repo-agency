"""Explicit runtime grants, per-iteration admission control and private usage records.

All writers enter through the project lock. A second, in-process lock makes
reservations atomic across the worker threads of that single controller.
"""

from collections import defaultdict
from datetime import datetime, timezone
from fnmatch import fnmatchcase
import math
import re
import threading
import time

from . import activity, agents, native, project, resources, roles, runtimes

CONFIG = ".agency/scheduling.json"
USAGE = ".agency/local/usage"
DEFAULTS = {
    "max_calls": 0,
    "max_tokens": 0,
    "max_cost_usd": 0,
    "max_jobs": 4,
    "reserve_tokens": 1024,
    "usd_per_million": 0,
    "local_only": False,
    "sensitive_paths": [],
    "sensitive_roles": [],
}
_LOCAL = ("native", "adapter")


def _validate(data):
    if not isinstance(data, dict) or data.keys() - DEFAULTS.keys():
        raise ValueError("调度预算包含无效字段。")
    cfg = {**DEFAULTS, **data}
    for key in ("max_calls", "max_tokens", "max_jobs", "reserve_tokens"):
        if type(cfg[key]) is not int or not 0 <= cfg[key] <= 10**12:
            raise ValueError(f"{key} 应为非负整数。")
    if cfg["max_jobs"] not in range(1, 5):
        raise ValueError("并发上限 max_jobs 应为 1 到 4。")
    for key in ("max_cost_usd", "usd_per_million"):
        v = cfg[key]
        if type(v) not in (int, float) or not 0 <= v <= 10**9 or not math.isfinite(v):
            raise ValueError(f"{key} 应为非负金额。")
    if cfg["max_cost_usd"] and not cfg["usd_per_million"]:
        raise ValueError("限制金额时需配置 usd_per_million，以便调用前预估费用。")
    if type(cfg["local_only"]) is not bool:
        raise ValueError("local_only 应为布尔值。")
    for key in ("sensitive_paths", "sensitive_roles"):
        values = cfg[key]
        if (
            not isinstance(values, list)
            or len(values) > 200
            or any(
                not isinstance(v, str) or not v or v.strip() != v or len(v) > 600 or not v.isprintable()
                for v in values
            )
        ):
            raise ValueError(f"{key} 应为至多 200 项的非空字符串列表。")
        cfg[key] = list(dict.fromkeys(values))
    for name in cfg["sensitive_paths"]:
        if name.startswith(("/", "./")) or "\\" in name or ".." in name.split("/"):
            raise ValueError("敏感路径请使用相对项目根目录的 / 分隔模式。")
    for value in cfg["sensitive_roles"]:
        if not re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", value):
            raise ValueError("敏感角色应为角色 ID。")
    return cfg


def _budget(root):
    return _validate(project.read(root, CONFIG) if project.safe(root, CONFIG).exists() else {})


def policy(root):
    """Changes to privacy rules invalidate evidence. Extra budget need not redo work."""
    cfg = _budget(root)
    return {key: cfg[key] for key in ("local_only", "sensitive_paths", "sensitive_roles")}


def manage(root, action, data, *, web=False):
    """Update data only. Neither the CLI config nor HTTP can supply executable paths."""
    if action != "budget" or not isinstance(data, dict) or not data:
        raise ValueError("请提供非空的预算配置。")
    cfg = _validate({**_budget(root), **data})
    project.write(root, CONFIG, project.encode(cfg))
    return model(root)


def _involved(s, ids):
    active = set(ids)
    for key in ("tasks", "events", "approvals"):
        active.update(item.get("role") for item in s.get(key, []))
    for side in ("before", "after"):
        active.update(step.get("role") for step in s.get("workflow", {}).get(side, []))
    return {rid for rid in active if rid}


def remember_materials(root, s, ids):
    """Retain source paths, never their text, across role edits and retirements."""
    visible = {project.CONFIG, ".agency/context.md", *s.get("material_paths", [])}
    # Lessons are frozen at start. Capture their provenance at the same time,
    # so deleting a history file later cannot relax the current restrictions.
    visible.update(s.get("material_origins", []))
    visible.update(row["name"] for row in s.get("materials", []))
    if s.get("share_materials"):
        from . import materials

        visible.update(materials._storage(row) for row in s.get("materials", []))
    if "material_paths" not in s:
        sources = {lesson["source"] for lesson in s.get("learning", {}).get("lessons", [])}
        inherited = set()
        for source in sources:
            if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[a-f0-9]{6}", source):
                raise ValueError("历史复盘来源无效。")
            path = f".agency/local/history/{source}.json"
            visible.add(path)
            if project.safe(root, path).is_file():
                prior = project.read(root, path)
                visible.update(prior.get("paths", []))
                visible.update(prior.get("material_paths", []))
                inherited.update(_involved(prior, prior.get("lesson_roles", [])))
        if inherited:
            s["lesson_roles"] = sorted(inherited)
    profiles = agents._store(root)["profiles"]
    for rid in _involved(s, ids):
        row = profiles.get(rid)
        if row is not None:
            visible.add(agents.STORE)
            for kind in resources.KINDS:
                visible.update(resources._path(kind, key) for key in row[kind])
        if rid in roles._bundled():
            visible.add(".agency/agency.pyz")
        elif not row or row["source"] == "markdown":
            visible.add(f".agency/roles/{rid}.md")
    s["material_paths"] = sorted(visible)


def _sensitive(cfg, s, p, paths=(), roles=()):
    if cfg["local_only"]:
        return True
    active = _involved(s, {p["writer"], *p["reviews"], *roles, *s.get("lesson_roles", [])})
    if active.intersection(cfg["sensitive_roles"]):
        return True
    if not cfg["sensitive_paths"]:
        return False
    # The project summary in each prompt also names indirectly affected files.
    context = s.get("understanding", {})
    visible = set(s["paths"]) | set(paths) | set(context.get("impact", []))
    visible.update(s.get("material_paths", []))
    for edge in context.get("dependencies", []):
        visible.update((edge["source"], edge["target"]))
    for pattern in cfg["sensitive_paths"]:
        pattern = pattern.casefold()
        # Support both bracket character classes and literal framework routes.
        patterns = {pattern, pattern.replace("**/", "")}
        if "[" in pattern:
            patterns.update(value.replace("[", "[[]") for value in tuple(patterns))
        for path in visible:
            name = path.replace("\\", "/").casefold()
            if (
                name == pattern
                or name.startswith(pattern.rstrip("/") + "/")
                or any(fnmatchcase(name, value) for value in patterns)
            ):
                return True
    return False


def _tokens(text):
    return (len(text.encode("utf-8")) + 2) // 3


def _price(tokens, rate):
    return round(tokens * rate / 1_000_000, 12) if rate else None


def _summary(rows):
    costs = [row["cost_usd"] for row in rows]
    unknown = costs.count(None)
    return {
        "calls": len(rows),
        "tokens": sum(row["tokens"] for row in rows),
        "cost_usd": None if unknown else round(math.fsum(costs), 12),
        "known_cost_usd": round(math.fsum(c for c in costs if c is not None), 12),
        "unknown_cost_calls": unknown,
        "estimated_calls": sum(row["estimated"] for row in rows),
        "estimated_cost_calls": sum(row["cost_estimated"] for row in rows),
        "failures": sum(row["status"] == "failed" for row in rows),
        "successes": sum(row["status"] == "success" for row in rows),
        "peak_jobs": max((row["jobs"] for row in rows), default=0),
    }


def _read(root, rel):
    rows = project.read(root, rel)
    if not isinstance(rows, list) or any(
        not isinstance(row, dict)
        or row.get("status") not in ("reserved", "success", "failed")
        or type(row.get("tokens")) is not int
        or row["tokens"] < 0
        or row.get("cost_usd") is not None
        and not (type(row["cost_usd"]) in (int, float) and 0 <= row["cost_usd"] <= 10**18)
        for row in rows
    ):
        raise ValueError("用量记录无效，无法核对预算。")
    return rows


def _by_member(rows):
    groups = defaultdict(list)
    for row in rows:
        # Identity is supplied by an authenticated hub session. Historical
        # commands and standalone CLI calls have no authenticated principal.
        uid = row.get("actor")
        if not isinstance(uid, str) or not re.fullmatch("owner|[0-9a-f]{24}", uid):
            uid = None
        groups[uid].append(row)
    return [{"id": uid, **_summary(entries)} for uid, entries in groups.items()]


def model(root):
    """Summarize recorded CLI attempts. Transport success is not a quality score."""
    from . import iteration as it

    cfg = _budget(root)
    s = it.load(root) if project.safe(root, it.ACTIVE).exists() else {}
    current = s.get("id")
    restricted = cfg["local_only"]
    if s and not s.get("closed") and (cfg["sensitive_paths"] or cfg["sensitive_roles"]):
        try:
            restricted = _sensitive(cfg, s, it.plan(root, s))
        except (OSError, ValueError, TypeError, KeyError):
            # The budget editor must remain usable even if a role is missing.
            restricted = True
    rows = []
    groups = defaultdict(list)
    for path in sorted(project.safe(root, USAGE).glob("*.json")):
        entries = _read(root, path.relative_to(root))
        if path.stem == current:
            rows = entries
        for item in entries:
            if item["status"] != "reserved":
                groups[item["role"], item["runtime"], item["model"]].append(item)
    performance, best = [], {}
    for (role, runtime, name), entries in sorted(groups.items()):
        totals = _summary(entries)
        n = totals["calls"]
        avg = round(sum(x["duration_ms"] for x in entries) / n)
        row = {
            "role": role,
            "runtime": runtime,
            "model": name,
            **totals,
            "avg_ms": avg,
            "success_rate": round(totals["successes"] / n, 4),
        }
        performance.append(row)
        if role == "planner" or not totals["successes"]:
            continue
        if runtime not in _LOCAL and (restricted or role in cfg["sensitive_roles"]):
            continue
        score = ((totals["successes"] + 1) / (n + 2), -avg)
        if role not in best or score > best[role][0]:
            best[role] = (
                score,
                {
                    "role": role,
                    "runtime": runtime,
                    "model": name,
                    "reason": f"历史调用成功 {totals['successes']}/{n}，平均 {avg} ms。仅供参考。",
                },
            )
    return {
        "budget": cfg,
        "restricted": restricted,
        "usage": {"iteration": current, "by_member": _by_member(rows), **_summary(rows)},
        "recent": list(reversed(rows[-50:])),
        "performance": performance,
        "recommendations": [value for _, value in best.values()],
    }


class _Ledger:
    def __init__(self, root, iteration, actor=None):
        self.actor = actor
        self.root = root
        self.iteration = iteration
        self.cfg = _budget(root)
        if not re.fullmatch("[A-Za-z0-9_-]+", iteration):
            raise ValueError("迭代标识无效。")
        self.path = f"{USAGE}/{iteration}.json"
        self.rows = _read(root, self.path) if project.safe(root, self.path).exists() else []
        self.lock = threading.Lock()
        self.running = 0

    def _check(self, calls, tokens):
        cfg = self.cfg
        if _budget(self.root) != cfg:
            raise ValueError("调度配置已变化，请核对预算后重新执行。")
        if cfg["max_calls"] and len(self.rows) + calls > cfg["max_calls"]:
            raise ValueError("本轮调用次数预算不足。")
        if cfg["max_tokens"] and sum(r["tokens"] for r in self.rows) + tokens > cfg["max_tokens"]:
            raise ValueError("本轮 Token 预算不足。")
        if cfg["max_cost_usd"]:
            rate = cfg["usd_per_million"]
            used = math.fsum(
                row["cost_usd"] if row["cost_usd"] is not None else _price(row["tokens"], rate)
                for row in self.rows
            )
            if round(used + _price(tokens, rate), 12) > cfg["max_cost_usd"]:
                raise ValueError("本轮费用预算不足。")

    def batch(self, prompts):
        """Avoid spending on a wave known to be too large even before it starts."""
        with self.lock:
            self._check(len(prompts), sum(_tokens(p) + self.cfg["reserve_tokens"] for p in prompts))

    def call(
        self,
        route,
        task,
        role,
        prompt,
        cwd,
        writable,
        timeout,
        adapter=None,
        validate=None,
        fallback=False,
    ):
        runtime, name = route
        estimate = _tokens(prompt) + self.cfg["reserve_tokens"]
        with self.lock:
            self._check(1, estimate)
            if self.running >= self.cfg["max_jobs"]:
                raise ValueError("已达本轮并发上限。")
            row = {
                "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "role": role,
                "task": task,
                "runtime": runtime,
                "model": name,
                "writable": writable,
                "status": "reserved",
                "fallback": fallback,
                "tokens": estimate,
                "estimated": True,
                "duration_ms": 0,
                "jobs": self.running + 1,
                "cost_usd": _price(estimate, self.cfg["usd_per_million"]),
                "cost_estimated": bool(self.cfg["usd_per_million"]),
            }
            if self.actor:
                row["actor"] = self.actor
            self.rows.append(row)
            project.write(self.root, self.path, project.encode(self.rows))
            self.running += 1
        start = time.monotonic()
        answer = ""
        success = False
        with runtimes.measure() as report:
            try:
                if runtime == "native":
                    answer = native.delegate(self.root, cwd, task, prompt, writable, timeout)
                else:
                    options = {"model": name} if name else {}
                    if runtime == "adapter":
                        options.update(adapter=adapter, role=role, task=task)
                    with activity.tracking(self.root, self.iteration, task, runtime, writable, timeout):
                        answer = runtimes.run(
                            runtime, prompt, cwd, writable=writable, timeout=timeout, **options
                        )
                result = validate(answer) if validate else answer
                if _budget(self.root) != self.cfg:
                    raise ValueError("执行期间调度配置发生变化，未采纳结果。")
                success = True
                return result
            finally:
                # A crash leaves the prior reservation charged. Never store raw input/output.
                with self.lock:
                    self.running -= 1
                    tokens = report.get("tokens", _tokens(prompt) + _tokens(answer) if answer else estimate)
                    row.update(
                        status="success" if success else "failed",
                        duration_ms=round((time.monotonic() - start) * 1000),
                        tokens=tokens,
                        estimated="tokens" not in report,
                        cost_usd=report.get("cost_usd", _price(tokens, self.cfg["usd_per_million"])),
                        cost_estimated="cost_usd" not in report and bool(self.cfg["usd_per_million"]),
                    )
                    project.write(self.root, self.path, project.encode(self.rows))


def _route(runtime, name=""):
    if runtime not in (*project.HOSTS, *_LOCAL):
        raise ValueError("执行器应为 codex、claude、dsh、native 或 adapter。")
    runtimes.check_model(runtime, name)
    return runtime, name


def _parse(value):
    runtime, sep, name = value.partition(":")
    if sep and not name:
        raise ValueError("冒号后应指定模型名称。")
    return _route(runtime, name)


def _assign(items, allowed):
    routes = {}
    for item in items:
        key, sep, value = item.partition("=")
        if not sep or key not in allowed or key in routes:
            raise ValueError("执行器分配需使用已知且不重复的 ID=执行器[:模型]。")
        routes[key] = _parse(value)
    return routes


class Schedule:
    """Resolve user-granted routes once, before running a wave of workers."""

    def __init__(self, root, s, p, args):
        self.root, self.s, self.timeout = root, s, args.timeout
        self.ledger = _Ledger(root, s["id"], getattr(args, "actor", None))
        self.jobs = min(args.jobs, self.ledger.cfg["max_jobs"])
        self.adapter = getattr(args, "adapter", None)
        if self.adapter:
            self.adapter = runtimes.adapter_path(self.adapter, root)
        self.writer = _route(args.runtime, getattr(args, "model", None) or "")
        review_model = getattr(args, "review_model", None)
        if not args.review_runtime and not review_model:
            self.reader = self.writer
        else:
            self.reader = _route(args.review_runtime or args.runtime, review_model or "")
        self.tasks = _assign(args.assign, {t["id"] for t in s.get("tasks", [])})
        self.roles = _assign(getattr(args, "role_runtime", []), agents.catalog(root))
        self.allowed = {_parse(v) for v in getattr(args, "allow_route", [])}
        self.fallback = _parse(args.fallback) if getattr(args, "fallback", None) else None
        self.restrict(p)

    def restrict(self, p):
        # Every worker sees project context, so one sensitive target limits the entire round.
        self.private = _sensitive(self.ledger.cfg, self.s, p)
        self.candidate = p["candidate"]

    def _check(self, route):
        runtime, _ = route
        if self.private and runtime not in _LOCAL:
            raise ValueError("本轮涉及敏感数据，仅允许 native 或已明确授权的本地 adapter。")
        if runtime == "adapter" and not self.adapter:
            raise ValueError("使用 adapter 必须通过 --adapter 指定可信本地程序。")
        return route

    def resolve(self, task, role, writable):
        agents.guard(self.root, role, writable)
        default = self.writer if writable else self.reader
        if writable and task in self.tasks:
            route = self.tasks[task]
        elif role in self.roles:
            route = self.roles[role]
        else:
            profile = agents.profile(self.root, role)
            preference = (profile["runtime"] or default[0], profile["model"])
            configured = profile["runtime"] or profile["model"]
            route = preference if configured and preference in self.allowed else default
        if not writable and self.fallback:
            self._check(self.fallback)
        return self._check(route)

    def launch(self, route, task, role, prompt, cwd, writable, *, validate=None):
        """Only transport unavailability permits a single explicit review fallback."""
        try:
            result = self.ledger.call(
                route, task, role, prompt, cwd, writable, self.timeout, self.adapter, validate
            )
        except runtimes.Unavailable:
            if writable or not self.fallback or route == self.fallback:
                raise
            from . import iteration

            if iteration.plan(self.root, dict(self.s))["candidate"] != self.candidate:
                raise ValueError("候选版本已变化，未启动备用执行器。") from None
            route = self._check(self.fallback)
            result = self.ledger.call(
                route,
                task,
                role,
                prompt,
                cwd,
                False,
                self.timeout,
                self.adapter,
                validate,
                fallback=True,
            )
        return result, route[0] + "/" + task


def plan(root, s, runtime, prompt, *, timeout=180, paths=(), roles=()):
    """Use the same privacy and budget checks for optional external planning."""
    from . import iteration

    if runtime not in project.HOSTS:
        raise ValueError("模型规划需要明确指定 codex、claude 或 dsh。")
    ledger = _Ledger(root, s["id"])
    p = iteration.plan(root, s)
    # The planner sees descriptions of possible roles, including unassigned ones.
    preview = dict(s)
    remember_materials(root, preview, roles)
    if _sensitive(ledger.cfg, preview, p, paths, roles):
        raise ValueError("本轮涉及敏感数据，无法使用外部规划执行器。请省略 --runtime 离线规划。")
    return ledger.call((runtime, ""), "plan", "planner", prompt, root, False, timeout)
