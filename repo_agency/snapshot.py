"""Identify the working files that an iteration or review actually sees."""

import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess


_GENERATED = (
    ".agency/",
    ".agents/skills/agency-iterate/",
    ".claude/skills/agency-iterate/",
    ".dsh/skills/agency-iterate/",
)
_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".cache",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    ".gradle",
    ".next",
    ".venv",
    "venv",
    "node_modules",
    "vendor",
    "target",
    "build",
    "dist",
    "coverage",
    ".nyc_output",
    ".terraform",
    ".ssh",
    ".aws",
}
_SECRET_NAMES = {
    ".netrc",
    ".npmrc",
    ".pypirc",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}


def _generated(name: str) -> bool:
    return (name + "/").startswith(_GENERATED)


def _plain_paths(root: Path, prefix: str = ""):
    with os.scandir(root / prefix) as entries:
        for entry in entries:
            name = prefix + entry.name
            if _generated(name) or entry.name == ".git":
                continue
            if entry.is_dir(follow_symlinks=False):
                if entry.name not in _SKIP_DIRS:
                    yield from _plain_paths(root, name + "/")
                continue
            leaf = entry.name.lower()
            if leaf in _SECRET_NAMES or leaf.endswith((".pyc", ".pyo", ".pem", ".key", ".p12", ".pfx")):
                continue
            if leaf == ".env" or (
                leaf.startswith(".env.")
                and leaf
                not in {
                    ".env.example",
                    ".env.sample",
                    ".env.template",
                }
            ):
                continue
            yield name


def _git(root: Path, *args: str, unborn_ok: bool = False) -> bytes:
    env = os.environ.copy()
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_LITERAL_PATHSPECS",
        "GIT_GLOB_PATHSPECS",
        "GIT_NOGLOB_PATHSPECS",
        "GIT_ICASE_PATHSPECS",
    ):
        env.pop(key, None)
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
        cwd=root,
        env=env,
        capture_output=True,
    )
    if result.returncode and not (unborn_ok and result.returncode == 1):
        raise ValueError(f"git {args[0]} 失败。{os.fsdecode(result.stderr).strip()}")
    return result.stdout


def _git_paths(root: Path):
    head = _git(root, "rev-parse", "--verify", "--quiet", "HEAD", unborn_ok=True)
    scope = ["--", ".", *(":(exclude)" + name.rstrip("/") for name in _GENERATED)]
    listed = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard", *scope)
    paths = {os.fsdecode(item) for item in listed.split(b"\0") if item}
    # Porcelain v1 emits repo-relative names even when called inside a subdirectory.
    # Disable rename detection to get a deletion and an addition as separate records.
    prefix = _git(root, "rev-parse", "--show-prefix").removesuffix(b"\n")
    status = _git(
        root, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all", *scope
    )
    dirty = set()
    for record in status.split(b"\0"):
        if record and record[3:].startswith(prefix):
            name = os.fsdecode(record[3 + len(prefix) :]).rstrip("/")
            if name:
                dirty.add(name)
    return head.strip().decode("ascii") or None, paths, sorted(dirty)


def _file_digest(root: Path, name: str) -> str | None:
    path = root / name
    try:
        # A tracked directory may now be a symlink, while ls-files still lists
        # the old children. Never open those paths through the replacement.
        parent = root
        for part in name.split("/")[:-1]:
            parent /= part
            if not stat.S_ISDIR(parent.lstat().st_mode):
                return None
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            return hashlib.sha256(b"link\0" + os.fsencode(os.readlink(path))).hexdigest()
        if not stat.S_ISREG(mode):
            return None
        digest = hashlib.sha256(f"file:{stat.S_IMODE(mode):o}\0".encode())
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()
    except (FileNotFoundError, NotADirectoryError):
        # Tracked paths can be deleted locally without a corresponding git rm.
        return None


def capture(root: Path) -> dict:
    """Hash current file contents, paths and modes independently of Git history."""
    if not isinstance(root, (str, os.PathLike)):
        raise ValueError("请指定有效的项目路径。")
    try:
        root = Path(root).resolve(strict=True)
        if not root.is_dir():
            raise ValueError(f"请指定目录。收到 {root}")
        if any(os.path.lexists(d / ".git") for d in (root, *root.parents)):
            head, paths, dirty = _git_paths(root)
        else:
            head, paths, dirty = None, _plain_paths(root), []
        files = {}
        for name in sorted(paths):
            digest = _file_digest(root, name)
            if digest is not None:
                files[name] = digest
        payload = json.dumps(files, separators=(",", ":")).encode("ascii")
        return {"id": hashlib.sha256(payload).hexdigest(), "head": head, "files": files, "dirty": dirty}
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"无法读取 {root} 的快照。{exc}") from exc


def changed(before: dict, after: dict) -> list[str]:
    """Return paths added, modified or removed between two captures."""
    for snapshot in (before, after):
        if not isinstance(snapshot, dict) or not isinstance(snapshot.get("files"), dict):
            raise ValueError("快照中缺少有效的 files 字典。")
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in snapshot["files"].items()):
            raise ValueError("快照中的路径和摘要必须是字符串。")
    old, new = before["files"], after["files"]
    return sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
