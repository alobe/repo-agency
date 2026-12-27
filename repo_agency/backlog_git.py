"""Persistent Git worktrees for independent requirements. Never remove a user's tree."""

import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from . import iteration as it, planner, project, snapshot

DIRECTORY = ".agency/local/workspaces"
ARCHIVE = ".agency/agency.pyz"
SKILLS = {project.skill_path(host) for host in project.HOSTS}
PUBLIC = {
    project.MANIFEST,
    project.CONFIG,
    ".agency/context.md",
    ".agency/agents.json",
    ".agency/scheduling.json",
    ".agency/workflows.json",
    ".agency/.gitignore",
}
PRIVATE = re.compile(
    r"(^|/)(\.aws|\.ssh|\.gnupg|\.env(?!\.(?:example|template|sample)$)|\.netrc|\.npmrc|\.pypirc|"
    r"id_(rsa|dsa|ecdsa|ed25519)|secrets?|credentials?|private[-_]?key|access[-_]?token)"
    r"(?:/|\.|$)|\.(pem|key|p12|pfx|jks)$",
    re.I,
)


def _git(root, *args, index=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "REPO_AGENCY_"))}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="")
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    cmd = [
        "git",
        "--no-optional-locks",
        "--no-replace-objects",
        "--literal-pathspecs",
        "-c",
        f"core.hooksPath={os.devnull}",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "submodule.recurse=false",
        *args,
    ]
    try:
        proc = subprocess.run(
            cmd, cwd=root, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=120
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"无法运行本地 Git {args[0]}。") from exc
    if proc.returncode:
        raise ValueError(f"Git {args[0]} 失败。请检查本地仓库、分支、Git 身份配置和工作区状态。")
    return proc.stdout


def identity(root):
    if not project.safe(root, ".git").exists() or _git(root, "rev-parse", "--show-prefix").strip():
        raise ValueError("请在已有提交的 Git 仓库根目录操作。")
    branch = _git(root, "branch", "--show-current").decode().strip()
    if not branch:
        raise ValueError("请先切换到一个本地分支。")
    return branch, _git(root, "rev-parse", "--verify", "HEAD").decode().strip()


def _private(name):
    return PRIVATE.search(name)


def normalize(name):
    return unicodedata.normalize("NFC", name).casefold()


def overlap(left, right):
    a, b = normalize(left), normalize(right)
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def check_path(root, name):
    planner.check_path(root, name)
    if not name.isprintable() or any(
        re.fullmatch(r"(?:aux|con|nul|prn|com[1-9]|lpt[1-9])(?:\..*)?", part, re.I)
        for part in name.split("/")
    ):
        raise ValueError("拒绝不可移植的文件名。")
    if _private(name):
        raise ValueError("需求路径不能包含凭据或密钥文件。")
    path = project.safe(root, name)
    if path.exists() and not path.is_file():
        raise ValueError("需要具体的普通文件路径。")
    for parent in path.parents:
        if parent == root:
            break
        if os.path.lexists(parent / ".git"):
            raise ValueError("需求不能跨入嵌套仓库。")


def _settings(root):
    manifest = project.read(root, project.MANIFEST)
    managed = manifest.get("managed", {})
    if (
        manifest.get("tool") != "repo-agency"
        or not isinstance(managed, dict)
        or ARCHIVE not in managed
        or not set(managed) <= SKILLS | {ARCHIVE}
    ):
        raise ValueError("安装记录不完整，请核对项目工具。")
    names = set(managed)
    names.update(name for name in PUBLIC if project.safe(root, name).exists())
    for folder in ("roles", "skills", "knowledge"):
        for path in project.safe(root, f".agency/{folder}").glob("*.md"):
            name = path.relative_to(root).as_posix()
            if not _private(name) and not path.name.startswith("."):
                names.add(name)
    data = {}
    for name in sorted(names):
        path = project.safe(root, name)
        if not path.is_file():
            raise ValueError(f"缺少项目设置文件 {name}")
        value = path.read_bytes()
        if name in managed and project.digest(value) != managed[name]:
            raise ValueError(f"托管文件发生变化，请先核对安装 {name}")
        data[name] = value
    return data


def _signature(data):
    return project.digest(project.encode({k: project.digest(v) for k, v in data.items()}))


def _clean(root):
    branch, head = identity(root)
    metadata = Path(os.fsdecode(_git(root, "rev-parse", "--absolute-git-dir").rstrip(b"\n")))
    if any(
        (metadata / p).exists()
        for p in (
            "index.lock",
            "MERGE_HEAD",
            "CHERRY_PICK_HEAD",
            "REVERT_HEAD",
            "rebase-merge",
            "rebase-apply",
        )
    ):
        raise ValueError("已有 Git 操作进行中，请先完成或中止。")
    if snapshot.capture(root)["dirty"] or _git(root, "diff", "--cached", "--name-only", "-z"):
        raise ValueError("项目有未提交改动，请先整理工作区和暂存区。")
    index = _git(root, "ls-files", "--stage", "-v", "-z")
    files = []
    for record in index.split(b"\0"):
        if not record:
            continue
        meta, _, raw = record.partition(b"\t")
        name = os.fsdecode(raw)
        if not meta.startswith((b"H 100644 ", b"H 100755 ")) or not meta.endswith(b" 0"):
            raise ValueError("不支持子模块、链接、未合并或隐藏变更的索引项。")
        if snapshot._generated(name):
            if name.startswith(".agency/local/"):
                raise ValueError("请先将 .agency/local 从 Git 跟踪中移除。")
            continue
        if _private(name) or "\\" in name or ":" in name or not name.isprintable():
            raise ValueError("受跟踪文件包含敏感或不安全路径，请先整理仓库。")
        if not project.safe(root, name).is_file():
            raise ValueError("需要完整检出的 Git 工作区。")
        files.append(name)
    return branch, head, files


def location(root, item):
    ticket = item["id"]
    attempt = item.get("attempt", 1)
    if not re.fullmatch(r"req-[0-9a-f]{12}", ticket) or type(attempt) is not int or attempt < 1:
        raise ValueError("需求标识或工作区版本无效。")
    suffix = ticket if attempt == 1 else f"{ticket}-{attempt}"
    return project.safe(root, f"{DIRECTORY}/{suffix}"), f"agency/{suffix}"


def child(root, item):
    path, expected = location(root, item)
    if item["branch"] != expected or item["workspace"] != str(path):
        raise ValueError("工作树与分支记录不一致。")
    for revision in [item["base"], item.get("commit") or item["base"]]:
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision):
            raise ValueError("基线或提交标识无效。")
    if not project.safe(path, ".git").is_file():
        raise ValueError("找不到原工作树，请核对目录。")
    common = ["rev-parse", "--path-format=absolute", "--git-common-dir"]
    if _git(path, *common) != _git(root, *common) or identity(path)[0] != expected:
        raise ValueError("工作树仓库或所属分支已变化。")
    if Path(os.fsdecode(_git(path, "rev-parse", "--show-toplevel").rstrip(b"\n"))).resolve() != path:
        raise ValueError("工作树目录不匹配。")
    return path


def prepare(root, item, previous=None):
    """Preflight the root and allowlisted settings before creating any branch."""
    branch, head, files = _clean(root)
    settings = _settings(root)
    it.config(root)
    for name in item["paths"]:
        check_path(root, name)
    untracked = set(item["paths"]) - set(files)
    if untracked:
        from .worktrees import _git as check

        targets = b"".join(os.fsencode(p) + b"\0" for p in sorted(untracked))
        if check(root, "check-ignore", "--no-index", "--stdin", "-z", check_paths=targets):
            raise ValueError("需求不能分配被 Git 忽略的文件。")
    if previous is not None:
        if branch != previous["target"] or head == previous["base"]:
            raise ValueError("只能在原目标分支前进后刷新。")
        _git(root, "merge-base", "--is-ancestor", previous["base"], head)
        moved = _diff(root, previous["base"], head)
        if any(overlap(p, q) for p in item["paths"] for q in moved):
            raise ValueError("目标分支已修改本需求文件，请人工核对冲突。")
    path, ref = location(root, item)
    if path.exists() or _git(root, "branch", "--list", ref):
        raise ValueError("工作树或分支已存在，已保留原内容。")
    item.update(
        target=branch,
        base=head,
        settings=_signature(settings),
        branch=ref,
        workspace=str(path),
        iteration="",
        commit="",
        status="active",
    )
    return files, settings


def launch(root, item, files, settings, *, transplant=None, attachments=None):
    path, ref = location(root, item)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Do not check out the repository's local state, links or unreviewed metadata.
    _git(root, "worktree", "add", "--no-checkout", "-b", ref, str(path), item["base"])
    child(root, item)
    _git(path, "read-tree", item["base"])
    for name in files:
        source, target = project.safe(root, name), project.safe(path, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)
    for name, value in settings.items():
        project.write(path, name, value)
    if snapshot.capture(path)["dirty"] or identity(root) != (item["target"], item["base"]):
        raise ValueError("创建期间项目代码发生变化，请检查保留的工作树。")
    opts = {
        "workflow": item.get("workflow") or None,
        "acceptance": item.get("acceptance", False),
        "require_customer": item.get("require_customer", False),
        "decisions": item.get("decisions"),
    }
    with project.lock(path):
        if attachments:
            opts.update(attachments=attachments, share_materials=item["share_materials"])
        state = it.start(path, item["request"], item["paths"], [], item["criteria"], **opts)
        item["iteration"] = state["id"]
        if transplant:
            old, changed = transplant
            for name in changed:
                check_path(path, name)
                source, target = project.safe(old, name), project.safe(path, name)
                if source.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target, follow_symlinks=False)
                else:
                    target.unlink()


def _diff(root, before, after):
    args = ["diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", before, after, "--"]
    return sorted(os.fsdecode(p) for p in _git(root, *args).split(b"\0") if p)


def _match_tree(path, tree, changes):
    """Don't publish a different blob because of line-ending or clean filters."""
    present = [name for name in changes if project.safe(path, name).is_file()]
    staged = {}
    for entry in _git(path, "ls-tree", "-z", tree, "--", *changes).split(b"\0"):
        if entry:
            metadata, _, name = entry.partition(b"\t")
            staged[os.fsdecode(name)] = metadata.split()[-1]
    blobs = _git(path, "hash-object", "--no-filters", "--", *present).splitlines() if present else []
    if staged != dict(zip(present, blobs)):
        raise ValueError("Git 提交内容与验收字节不同，请检查换行转换和 Git 过滤器。")


def _accepted(root, item, path):
    s = it.load(path)
    if s["id"] != item["iteration"] or s.get("closed") != "finished":
        raise ValueError("请先在指定工作树完成本轮评审、验证和 finish。")
    history = f".agency/local/history/{s['id']}.json"
    if not project.safe(path, history).is_file() or project.read(path, history) != {
        key: value for key, value in s.items() if key != "baseline"
    }:
        raise ValueError("子迭代归档与验收证据不一致。")
    if (
        s["baseline"]["head"] != item["base"]
        or s["request"] != item["request"]
        or s.get("materials", []) != item.get("materials", [])
        or s.get("share_materials", False) != item.get("share_materials", False)
        or s.get("targets") != item["paths"]
        or s.get("requirements", {}).get("original", s["criteria"]) != item["criteria"]
        or (item.get("acceptance") and "delivery" not in s)
        or (item.get("require_customer") and not s.get("delivery", {}).get("require_customer"))
        or s.get("requirements", {}).get("decisions", []) != item.get("decisions", [])
        or s["workflow"]["id"] != (item.get("workflow") or "quick")
    ):
        raise ValueError("需求或基线不匹配。")
    if any(_signature(_settings(r)) != item["settings"] for r in (root, path)):
        raise ValueError("项目程序、技能或配置已变化，请重新核对。")
    p = it.plan(path, s)
    planner.check_snapshot(path, item["paths"], p["files"])
    if (
        p["candidate"] != s["result"]["candidate"]
        or it.overview({**s, "closed": ""}, p)["phase"] != "ready"
    ):
        raise ValueError("已验收版本发生变化，请重新评审与验证。")
    changes = p["changed"]
    if not changes or set(changes) - set(item["paths"]):
        raise ValueError("没有改动，或实际改动超出需求文件范围。")
    for name in item["paths"]:
        check_path(path, name)
    if _git(path, "diff", "--cached", "--name-only", "-z"):
        raise ValueError("工作树有已暂存内容，请先核对。")
    return changes


def verified(root, item, path):
    changes = _accepted(root, item, path)
    _, head, _ = _clean(path)
    if head != item["commit"] or _diff(path, item["base"], head) != changes:
        raise ValueError("交付分支或工作区已变化，请核对提交。")
    _match_tree(path, head, changes)
    return changes


def deliver(root, item, path):
    changes = _accepted(root, item, path)
    head = identity(path)[1]
    if head == item["base"]:
        # Construct a candidate in a temporary index. Don't stage unrelated files
        # or touch the real index if a candidate, identity or scope check fails.
        with tempfile.TemporaryDirectory() as tmp:
            idx = Path(tmp) / "index"
            _git(path, "read-tree", head, index=idx)
            _git(path, "add", "-A", "--", *changes, index=idx)
            tree = _git(path, "write-tree", index=idx).decode().strip()
            if _diff(path, head, tree) != changes:
                raise ValueError("待交付 Git 树与验收文件不一致。")
            _match_tree(path, tree, changes)
            commit = (
                _git(path, "commit-tree", tree, "-p", head, "-m", f"Deliver {item['id']}").decode().strip()
            )
            _accepted(root, item, path)
            if identity(path) != (item["branch"], head):
                raise ValueError("交付期间分支已变化，请核对工作树。")
            _git(path, "update-ref", f"refs/heads/{item['branch']}", commit, head)
            _git(path, "read-tree", commit)
            head = commit
    parents = _git(path, "rev-list", "--parents", "-n", "1", head).decode().split()
    if parents != [head, item["base"]]:
        raise ValueError("交付需基于启动版本的单一提交。")
    item["commit"] = head
    verified(root, item, path)
    item["status"] = "delivered"


def merge(root, item, path):
    if project.safe(root, it.ACTIVE).exists() and not it.load(root).get("closed"):
        raise ValueError("主项目有未关闭迭代，请先完成或中止。")
    changes = verified(root, item, path)
    branch, head, files = _clean(root)
    if branch != item["target"] or head not in (item["base"], item["commit"]):
        raise ValueError("目标分支或基线已变化。请刷新工作区并重新验收。")
    for name in changes:
        check_path(root, name)
        if name not in files and project.safe(root, name).exists():
            raise ValueError("目标已有本地文件，拒绝覆盖。")
    if head != item["commit"]:
        if identity(root) != (branch, head) or identity(path) != (item["branch"], item["commit"]):
            raise ValueError("合入前分支已变化，未执行合入。")
        _git(root, "merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", item["commit"])
    if identity(root) != (branch, item["commit"]):
        raise ValueError("目标分支已变化，请检查实际合入状态。")
    item["status"] = "merged"
