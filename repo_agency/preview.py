"""Bind delivery to one checked file, or to an explicitly reviewed manual preview."""

from urllib.parse import urlsplit

from . import project, snapshot


def load(root, path, files):
    if not isinstance(path, str) or not path.lower().endswith(".html") or path not in files:
        raise ValueError("请选择候选版本中的独立 HTML 文件。")
    file = project.safe(root, path)
    if not file.is_file() or file.stat().st_size > 1500000:
        raise ValueError("独立 HTML 不能超过 1.5 MB。")
    data = file.read_bytes()
    if snapshot._file_digest(root, path) != files[path] or len(data) > 1500000:
        raise ValueError("预览已变化，请刷新后再发布。")
    return {"path": path, "sha256": project.digest(data)}, {"html": data.decode("utf-8")}


def receipt(root, declared, files):
    if not isinstance(declared, dict) or set(declared) != {"path", "sha256"}:
        raise ValueError("预览回执需要文件路径及内容摘要。")
    target, _ = load(root, declared["path"], files)
    if target != declared:
        raise ValueError("预览内容与检查回执不一致。")
    return target


def checked(state, candidate):
    """Only the last attempt per check since the latest build can supply a receipt."""
    latest = {}
    for event in reversed(state["events"]):
        if event["kind"] == "build":
            break
        if event["kind"] == "verify" and event["candidate"] == candidate:
            latest.setdefault(event["name"], event)
    targets = [e["preview"] for e in latest.values() if e["outcome"] == "pass" and e.get("preview")]
    if not targets:
        return None
    if any(target != targets[0] for target in targets):
        # A project has to agree on one delivery object. A conflict must not
        # invalidate the ability to rerun the check that caused it.
        return {"conflict": True}
    return targets[0]


def reference(state, candidate):
    target = checked(state, candidate)
    if target is not None:
        return project.digest(project.encode(target))
    current = state.get("preview", {})
    if current.get("candidate") == candidate and current:
        # Old online previews without an explicit path need a fresh binding.
        return project.digest(project.encode(current.get("target", {"legacy": True})))
    return None


def bind(root, state, plan, path):
    if path.startswith("https://"):
        url = urlsplit(path)
        if not url.hostname or url.username or url.password or any(ord(c) < 33 or c == "\\" for c in path):
            raise ValueError("请使用受信任的 HTTPS 预览链接。")
        target, asset = {"url": path}, {"url": path}
    else:
        target, asset = load(root, path, plan["files"])
    expected = checked(state, plan["candidate"])
    if expected and expected != target:
        if expected.get("conflict"):
            raise ValueError("检查结果指向不同预览，请核对项目检查。")
        raise ValueError(f"项目检查验证了 {expected['path']}。请选该文件，或重新检查要交付的页面。")
    return {"asset": asset, "target": target, "candidate": plan["candidate"]}


def current(state, candidate):
    selection = state.get("preview", {})
    if selection.get("candidate") != candidate or not selection.get("target"):
        return False
    expected = checked(state, candidate)
    if expected and expected != selection["target"]:
        return False
    target, asset = selection["target"], selection["asset"]
    if "url" in target:
        return target == asset
    return set(asset) == {"html"} and project.digest(asset["html"].encode("utf-8")) == target.get("sha256")


def require(root, state, plan, asset):
    if not current(state, plan["candidate"]) or asset != state["preview"]["asset"]:
        raise ValueError("请重新核对客户实际体验的版本。")
    saved = state["preview"]
    target = saved["target"]
    if "path" in target:
        if bind(root, state, plan, target["path"]) != saved:
            raise ValueError("当前预览与送验内容不一致。")
