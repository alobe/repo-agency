"""One concurrent wave of bounded edits, using disposable Git worktrees."""

import json
import os
import shutil
import stat
import subprocess
import tempfile
import unicodedata
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Callable

from . import snapshot
from .planner import check_path
from .project import safe


def _git(root, *args, check_paths=None):
    # Never inherit a caller's alternate index or work tree. Hooks must not run
    # while constructing the disposable repository.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    result = subprocess.run(
        [
            "git",
            "--no-optional-locks",
            "-c",
            f"core.hooksPath={os.devnull}",
            "-c",
            "core.fsmonitor=false",
            *args,
        ],
        cwd=root,
        env=env,
        capture_output=True,
        input=check_paths,
    )
    if result.returncode and not (check_paths is not None and result.returncode == 1):
        raise ValueError(f"git {args[0]} 失败。{os.fsdecode(result.stderr).strip()}")
    return result.stdout


def _target(root, name):
    path = safe(root, name)
    if path.exists() and not path.is_file():
        raise ValueError(f"需要普通文件路径 {name}")
    for parent in path.parents:
        if parent == root:
            break
        if os.path.lexists(parent / ".git"):
            raise ValueError(f"不可写入嵌套仓库 {name}")
    return path


def _validate(root, tasks, jobs):
    if not isinstance(tasks, list) or not tasks or type(jobs) is not int or jobs < 1:
        raise ValueError("任务列表不能为空，并发数须为正整数。")
    ids, paths = set(), {}
    for task in tasks:
        if not isinstance(task, dict) or any(
            not isinstance(task.get(k), str) or not task[k].strip() for k in ("id", "title", "role")
        ):
            raise ValueError("每项任务需要 id、title 和 role。")
        if task["id"] in ids:
            raise ValueError(f"任务 ID 重复 {task['id']}")
        ids.add(task["id"])
        if not isinstance(task.get("paths"), list) or not task["paths"]:
            raise ValueError("每项任务需要明确的非空文件列表 paths。")
        for name in task["paths"]:
            check_path(root, name)
            key = unicodedata.normalize("NFC", name).casefold()
            if any(part.endswith((".", " ")) for part in key.split("/")):
                raise ValueError(f"不可写路径 {name!r}")
            if any(key == k or key.startswith(k + "/") or k.startswith(key + "/") for k in paths):
                raise ValueError(f"任务文件范围重叠 {name}")
            _target(root, name)
            paths[key] = name
    return set(paths.values())


def _baseline(root, paths):
    if not (root / ".git").exists() or (root / ".git").is_symlink():
        raise ValueError("并行实现需要在有提交的 Git 工作树根目录运行。")
    base = snapshot.capture(root)
    if not base["head"]:
        raise ValueError("并行实现需要已有 Git 提交。")
    # -v marks assume-unchanged entries with lowercase tags and skip-worktree
    # entries with S. Neither is reliably reported as dirty by git status.
    index = _git(root, "ls-files", "--stage", "-v", "-z")
    untracked = {os.fsencode(p) for p in paths}
    for entry in index.split(b"\0"):
        if not entry:
            continue
        meta, _, name = entry.partition(b"\t")
        if meta[2:].startswith(b"160000 ") or not meta.endswith(b" 0"):
            raise ValueError("当前不支持含合并冲突或子模块的 Git 工作区。")
        if name in untracked:
            untracked.remove(name)
            if meta[:1].islower() or meta.startswith(b"S "):
                raise ValueError(
                    f"拒绝写入标记为 assume-unchanged 或 skip-worktree 的文件 {os.fsdecode(name)}"
                )
    # Let Git apply ignore rules to exact untracked paths. Its usual index
    # lookup treats [tenant] as a pattern and can match a different file.
    names = b"".join(p + b"\0" for p in sorted(untracked))
    ignored = _git(root, "check-ignore", "--no-index", "--stdin", "-z", check_paths=names)
    if ignored:
        first = os.fsdecode(ignored.split(b"\0", 1)[0])
        raise ValueError(f"目标被 Git 忽略 {first}")
    for name in paths:
        if (root / name).exists() and name not in base["files"]:
            raise ValueError(f"目标未纳入项目快照 {name}")
    return base, index


def _scan(directory):
    """Include ignored files too. A worker cannot hide edits with .gitignore."""
    files = {}

    def visit(parent):
        for path in parent.iterdir():
            if path == directory / ".git":
                continue
            mode = path.lstat().st_mode
            if path.name == ".git" or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError(f"拒绝嵌套仓库、链接或特殊文件 {path}")
            if stat.S_ISDIR(mode):
                visit(path)
            else:
                name = path.relative_to(directory).as_posix()
                files[name] = snapshot._file_digest(directory, name)

    visit(directory)
    return files


def _prepare(root, temp, base, count):
    # A private bare clone keeps refs, indexes, and worktree registrations away
    # from the user's repository. --shared reads existing objects without copying.
    bare = temp / "private.git"
    _git(
        temp,
        "clone",
        "--local",
        "--bare",
        "--shared",
        "--template=",
        "--origin=origin",
        "--",
        str(root),
        str(bare),
    )
    _git(bare, "remote", "remove", "origin")
    trees = []
    for i in range(count):
        path = temp / f"worker-{i}"
        _git(bare, "worktree", "add", "--detach", "--no-checkout", str(path), base["head"])
        _git(path, "read-tree", base["head"])
        for name in base["files"]:
            source = safe(root, name)
            target = path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target, follow_symlinks=False)
        if _scan(path) != base["files"]:
            raise ValueError("准备工作树时源文件有变化，请重试。")
        trees.append((path, (path / ".git").read_bytes()))
    return trees


def _run_workers(tasks, trees, worker, jobs):
    # A failed wave cannot be integrated. Leave queued tasks unstarted rather
    # than launching (potentially billable) jobs while the pool shuts down.
    notes = [None] * len(tasks)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        pending = {}
        index = 0
        while pending or index < len(tasks):
            while len(pending) < jobs and index < len(tasks):
                task = tasks[index]
                item = {**task, "paths": task["paths"].copy()}
                pending[pool.submit(worker, item, trees[index][0])] = index
                index += 1
            done, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in done:
                i = pending.pop(future)
                note = future.result()
                if not isinstance(note, str) or not note.strip():
                    raise ValueError(f"任务 {tasks[i]['id']} 未返回有效说明。")
                notes[i] = note
    return notes


def _collect(tasks, trees, notes, base):
    results, edits = [], {}
    for task, (tree, marker), note in zip(tasks, trees, notes):
        key = task["id"]
        if (
            tree.is_symlink()
            or not stat.S_ISREG((tree / ".git").lstat().st_mode)
            or (tree / ".git").read_bytes() != marker
            or _git(tree, "rev-parse", "HEAD").strip().decode() != base["head"]
            or _git(tree, "diff", "--cached", "--name-only", "-z")
        ):
            raise ValueError(f"任务 {key} 改动了工作树元数据、暂存区或提交。")
        files = _scan(tree)
        names = snapshot.changed(base, {"files": files})
        outside = set(names) - set(task["paths"])
        if outside:
            raise ValueError(f"任务 {key} 写入超出范围 {sorted(outside)}")
        for name in task["paths"]:
            path = _target(tree, name)
            if path.exists() and (path.lstat().st_mode & 0o7000):
                raise ValueError(f"拒绝特殊权限位 {name}")
        for name in names:
            edits[name] = (tree / name, files.get(name))
        results.append({"id": key, "files": names, "note": note})
    return results, edits


def _replace(source, target, new):
    """Publish a complete file. Never clobber a concurrent creation."""
    fd, tmp = tempfile.mkstemp(dir=target.parent)
    os.close(fd)
    try:
        shutil.copy2(source, tmp)
        if new:
            os.link(tmp, target)
        else:
            os.replace(tmp, target)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _integrate(root, edits, base, index, recovery):
    before = base["files"]
    expected = before.copy()
    applied, created = [], []
    recovery.mkdir(parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(dir=recovery, prefix="wave-"))
    try:
        (backup / ".gitignore").write_text("*\n", encoding="ascii")
        manifest = {"head": base["head"], "files": {}}
        for name, (_, digest) in edits.items():
            if name in before:
                saved = backup / "before" / name
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(_target(root, name), saved)
                if snapshot._file_digest(backup / "before", name) != before[name]:
                    raise ValueError(f"备份期间文件发生变化 {name}")
            manifest["files"][name] = {"before": before.get(name), "after": digest}
        (backup / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        for name, (source, digest) in edits.items():
            path = _target(root, name)
            if snapshot._file_digest(root, name) != before.get(name):
                raise ValueError(f"目标文件发生变化 {name}")
            # An interrupt can land after the filesystem change but before
            # the syscall returns. Register the target before publishing.
            applied.append(name)
            if digest is None:
                path.unlink()
                del expected[name]
            else:
                for parent in reversed(path.parents):
                    if parent.is_relative_to(root) and not parent.exists():
                        parent.mkdir()
                        created.append(parent)
                try:
                    _replace(source, path, name not in before)
                except FileExistsError:
                    # A concurrent creator owns the target, even if identical.
                    applied.pop()
                    raise
                expected[name] = digest
        final = snapshot.capture(root)
        if (
            final["files"] != expected
            or final["head"] != base["head"]
            or _git(root, "ls-files", "--stage", "-v", "-z") != index
        ):
            raise ValueError("集成后工作区与预期不符，请检查并发编辑或忽略规则。")
    except BaseException:
        try:
            for name in reversed(applied):
                target = _target(root, name)
                actual = snapshot._file_digest(root, name)
                if actual == before.get(name):
                    continue
                if actual != edits[name][1]:
                    raise ValueError(f"回滚时检测到并发编辑 {name}")
                if name in before:
                    _replace(backup / "before" / name, target, edits[name][1] is None)
                else:
                    target.unlink()
            for parent in reversed(created):
                parent.rmdir()
        except BaseException as error:
            raise ValueError(f"自动回滚未完成，请检查恢复记录 {backup}") from error
        shutil.rmtree(backup)
        raise
    if set(edits).intersection(base["dirty"]):
        # Preserve local drafts which Git history might not contain.
        backup.rename(backup.with_name("saved-" + backup.name.removeprefix("wave-")))
    else:
        shutil.rmtree(backup)


def execute(
    root: Path,
    tasks: list[dict],
    worker: Callable[[dict, Path], str],
    jobs: int = 2,
    *,
    include_digests: bool = False,
) -> list[dict]:
    """Run a wave, returning results in task order only after successful integration."""
    try:
        root = Path(root).resolve(strict=True)
        paths = _validate(root, tasks, jobs)
        recovery = safe(root, ".agency/local/recovery")
        if recovery.exists() and any(recovery.glob("wave-*")):
            raise ValueError(f"请先核对上次中断的恢复记录 {recovery}")
        base, index = _baseline(root, paths)
        with tempfile.TemporaryDirectory(prefix="agency-worktrees-") as tmp:
            temp = Path(tmp).resolve()
            if temp.is_relative_to(root):
                raise ValueError("临时目录须位于原项目之外。")
            trees = _prepare(root, temp, base, len(tasks))
            notes = _run_workers(tasks, trees, worker, jobs)
            results, edits = _collect(tasks, trees, notes, base)
            if _baseline(root, paths) != (base, index):
                raise ValueError("执行期间原工作区或暂存区有变化，本波结果未写回。")
            if edits:
                _integrate(root, edits, base, index, safe(root, ".agency/local/recovery"))
            if include_digests:
                for result in results:
                    result["digests"] = {name: edits[name][1] for name in result["files"]}
            return results
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"工作树执行失败。{exc}") from exc
