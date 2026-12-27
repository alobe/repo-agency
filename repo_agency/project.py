"""Project boundaries, reproducible self-contained installation and local state."""

import hashlib
import io
import json
import os
import tempfile
import zipfile
from contextlib import contextmanager, nullcontext
from importlib.resources import files
from pathlib import Path

from . import __version__, roles

HOSTS = {"codex": ".agents", "claude": ".claude", "dsh": ".dsh"}
MANIFEST = ".agency/installation.json"
CONFIG = ".agency/config.json"


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


TRIAL_FILES = (
    "README.md",
    "需求单.md",
    "报价表.csv",
    "billing.py",
    "policy.txt",
    "set_policy.py",
    "index.html",
    "verify.py",
)


def trial_files():
    """Use the same fixed set of sources from a checkout, a wheel or the installed zipapp."""
    base = files("repo_agency").joinpath("subscription")
    if not base.is_dir():
        base = Path(__file__).resolve().parents[1] / "examples/subscription"
    if isinstance(base, Path) and (
        base.is_symlink()
        or base.parent.is_symlink()
        or any((base / name).is_symlink() for name in TRIAL_FILES)
    ):
        raise ValueError("示例不能包含符号链接。")
    return {name: base.joinpath(name).read_bytes() for name in TRIAL_FILES}


def bundle():
    """Build the same archive from the source tree, a wheel or another zipapp."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:

        def add(name, data):
            z.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)

        add("__main__.py", b"from repo_agency.cli import main\nraise SystemExit(main())\n")
        base = files("repo_agency")
        for entry in sorted(base.iterdir(), key=lambda x: x.name):
            if entry.name.endswith(".py") or entry.name in {
                "skill.md",
                "dashboard.html",
                "dashboard.css",
                "studio.js",
                "studio.css",
                "customer.html",
                "compare.js",
                "compare.css",
                "hub.html",
                "hub.js",
                "hub.css",
                "requirements.js",
                "requirements.css",
                "delivery.js",
                "delivery.css",
            }:
                add("repo_agency/" + entry.name, entry.read_bytes())
        for entry in sorted(base.joinpath("data").iterdir(), key=lambda x: x.name):
            if entry.is_file() and not entry.name.startswith("."):
                add("repo_agency/data/" + entry.name, entry.read_bytes())
        for name, data in trial_files().items():
            add("repo_agency/subscription/" + name, data)
    return buf.getvalue()


def safe(root, rel):
    path = root
    if not rel or Path(rel).is_absolute() or ".." in Path(rel).parts or Path(rel).drive:
        raise ValueError(f"不合法的项目相对路径 {rel}")
    for segment in Path(rel).parts:
        if path.exists() and not path.is_dir():
            raise ValueError(f"需要目录，保留已有文件 {path}")
        path = path / segment
        if path.is_symlink():
            raise ValueError(f"拒绝读取或写入链接路径 {path}")
    return path


def read(root, rel):
    return json.loads(safe(root, rel).read_text(encoding="utf-8"))


def write(root, rel, data):
    path = safe(root, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


class LockBusy(ValueError):
    """Another process owns the requested project lock."""


@contextmanager
def lock(root, rel=".agency/local/lock"):
    """Use OS locks, released on process death, including during agent runs."""
    path = safe(root, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as fp:
        try:
            if os.name == "nt":
                import msvcrt

                fp.seek(0)
                msvcrt.locking(fp.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise LockBusy("另一个协调命令正在运行，请等待其结束。") from exc
        yield


def locate(start, *, missing_ok=False):
    for path in (start, *start.parents):
        if safe(path, MANIFEST).is_file():
            return path
        if (path / ".git").exists():
            break
    if missing_ok:
        return None
    raise ValueError("当前项目未安装 Repo Agency，请先运行 init。")


def skill_path(host):
    return HOSTS[host] + "/skills/agency-iterate/SKILL.md"


def install(root, hosts, dry=False, upgrade=False):
    if not root.is_dir():
        raise ValueError("目标必须是已存在的项目目录。")
    prior = None
    if safe(root, MANIFEST).exists():
        prior = read(root, MANIFEST)
        if not isinstance(prior, dict) or prior.get("tool") != "repo-agency":
            raise ValueError("已有其他工具的 .agency/installation.json")
    elif safe(root, ".agency").exists() and any((root / ".agency").iterdir()):
        raise ValueError("已有非空 .agency 目录，未改动。")
    # Creating the lock writes under .agency. Never do so for previews, first
    # installations or a directory that belongs to another tool.
    existing_write = prior is not None and not dry
    with lock(root) if existing_write else nullcontext():
        if existing_write and prior != read(root, MANIFEST):
            raise ValueError("安装记录已变化，请重新核对后再安装。")
        return _install(root, hosts, dry, upgrade, prior)


def _install(root, hosts, dry, upgrade, prior):
    exists = prior is not None
    if not exists:
        prior = {"managed": {}, "hosts": []}
    hosts = sorted(set(hosts) | set(prior["hosts"]))
    # DSH also discovers .agents/skills. Avoid registering the same Skill twice.
    paths = {skill_path(h) for h in hosts}
    if "codex" in hosts and "dsh" in hosts and skill_path("dsh") not in prior["managed"]:
        paths.discard(skill_path("dsh"))
    agent = files("repo_agency").joinpath("skill.md").read_bytes()
    managed = {p: agent for p in sorted(paths)}
    managed[".agency/agency.pyz"] = bundle()
    payload = dict(managed)
    if not exists:
        payload[CONFIG] = encode(
            {
                "schema": 1,
                "rules": roles.default_rules(),
                "checks": {},
                "implementer": "engineering-minimal-change-engineer",
                "reviewer": "engineering-code-reviewer",
            }
        )
        payload[".agency/context.md"] = (
            "# 项目背景\n\n填写可随任务交给执行者的业务约束、架构决策与历史回归。不要放凭证或真实客户数据。\n".encode()
        )
        payload[".agency/.gitignore"] = b"local/\n"
        payload[".agency/roles/README.txt"] = (
            "可在此新增项目角色 <id>.md，第一行为 # 角色名，其后是专业说明。\n".encode()
        )
    elif not safe(root, CONFIG).is_file():
        raise ValueError("缺少项目配置，请恢复 .agency/config.json")
    payload[MANIFEST] = encode(
        {
            "tool": "repo-agency",
            "version": __version__,
            "hosts": hosts,
            "managed": {p: digest(v) for p, v in managed.items()},
        }
    )
    pending = []
    for name, data in payload.items():
        path = safe(root, name)
        if path.exists():
            old = path.read_bytes()
            if old == data and (name == MANIFEST or name in prior["managed"]):
                continue
            if name != MANIFEST and (not upgrade or digest(old) != prior["managed"].get(name)):
                raise ValueError(f"保留已有文件 {name}，未安装。仅未修改的托管文件可用 --upgrade 更新。")
        pending.append(name)
    if not dry:
        for name in pending:
            write(root, name, payload[name])
    return {"project": str(root), "hosts": hosts, "dry_run": dry, "files": pending}


def uninstall(root, dry=False):
    info = read(root, MANIFEST)
    allowed = {skill_path(h) for h in HOSTS} | {".agency/agency.pyz"}
    if info.get("tool") != "repo-agency" or not set(info["managed"]) <= allowed:
        raise ValueError("安装清单无效。")
    targets, kept = [], []
    for rel, checksum in info["managed"].items():
        path = safe(root, rel)
        if path.exists():
            (targets if digest(path.read_bytes()) == checksum else kept).append(rel)
    if not dry:
        for rel in targets:
            safe(root, rel).unlink()
        info["managed"] = {p: info["managed"][p] for p in kept}
        info["hosts"] = []
        write(root, MANIFEST, encode(info))
    return {
        "removed": targets,
        "modified_kept": kept,
        "preserved": "config, roles, local",
        "dry_run": dry,
    }
