"""Read current progress without acquiring the coordinator lock or saving state."""

from . import activity, iteration, native, project

_PHASES = {
    "design": "设计复核",
    "idle": "尚未开始",
    "build": "实现中",
    "preflight": "开发前确认",
    "approval": "等待签核",
    "review": "独立评审",
    "verify": "验证中",
    "acceptance": "逐条验收",
    "customer": "等待客户确认",
    "ready": "可归档",
    "finished": "已完成",
    "abandoned": "已中止",
}


def _counts(items, passed, minimum=0):
    return {"done": list(items.values()).count(passed), "total": max(minimum, len(items))}


def _guidance(info, workers, running):
    phase = info["phase"]
    if phase == "idle":
        return [], '用 start "目标" --accept "验收条件" 开始迭代。'
    if phase in ("finished", "abandoned"):
        return [], '用 handoff 查看归档，或用 start "目标" 开始下一轮。'

    tasks, reviews, checks = info["tasks"], info["reviews"], info["checks"]
    # Verification records a provisional failure before invoking the command.
    verifying = {job["task"] for job in running if job["runtime"] == "verify"}
    checks = {name: result for name, result in checks.items() if name not in verifying}
    blockers = []
    if info["build"] == "stale":
        blockers.append("候选已变化，原实现记录已过期")
    for items, status, label in (
        (tasks, "stale", "任务过期"),
        (tasks, "blocked", "等待上游"),
        (reviews, "changes", "评审要求返工"),
        (reviews, "stale", "评审过期"),
        (checks, "fail", "检查未通过"),
        (checks, "stale", "检查过期"),
    ):
        matches = [key for key, value in items.items() if value == status]
        if matches:
            blockers.append(label + " · " + "、".join(matches))

    error = info.get("last_error")
    if error and phase == "build":
        blockers.append("上次执行失败 · " + error["message"])
    if workers:
        return blockers, "用 workers 核对待回传的原生任务，按临时 ID 处理，避免重复派工。"
    if running:
        return blockers, "等待当前执行器返回，用 progress 查看最新进度，避免重复派工。"
    if phase in ("preflight", "approval"):
        return blockers + [
            info["workflow"]["gate"]["name"]
        ], "用 workflow brief 获取要求，核对证据后用 workflow approve 确认。"
    if phase == "design":
        return blockers + ["待设计复核"], "请在团队工作台复核新版的界面标注。"
    if phase == "customer":
        if info["delivery"].get("same_version_rejected"):
            return blockers + ["客户已退回本版本"], "修改代码、独立评审并重验，再发送新版。"
        return blockers + ["等待客户确认"], "在验收与反馈中发送结果，核对客户回执。"
    if phase == "acceptance":
        returned = [str(row["index"]) for row in info["delivery"]["rows"] if row["status"] == "changes"]
        if returned:
            blockers.append("验收退回 · " + "、".join(returned))
            return blockers, "核对退回项再复验。如需修复，重开相应任务或修复后重新登记实现。"
        return blockers, "在工作台逐条登记实际结果和核查依据，验收人须独立于开发者。"
    if phase == "build":
        if info.get("existing"):
            return blockers, "仅验收已有成果，请在修复后用 record build 重新登记实际实现者与依据。"
        if error:
            return blockers, "用 status 核对上次失败的任务和工作区，确认旧执行者停止后再重试。"
        if "changes" in reviews.values():
            fix = "用 reopen 任务ID 重开相关任务。" if tasks else "修复后用 record build 重新登记。"
            return blockers, "用 handoff 查看评审意见，" + fix
        if tasks:
            for key, status in tasks.items():
                if status in ("ready", "stale"):
                    return blockers, f"用 graph 查看分工，用 task-brief {key} 获取可执行任务。"
            return blockers, "核对集成结果和新增要求后，用 record build 重新登记实现。"
        return blockers, "用 brief build 获取单人任务书，或用 plan --preview 预览分工。"
    if phase == "review":
        role = next(key for key, status in reviews.items() if status != "pass")
        return blockers, f"用 brief {role} 交给独立评审者，保留评审开始时的候选标识。"
    if phase == "verify":
        pending = [key for key, status in checks.items() if status != "pass"]
        if pending:
            return blockers, "用 verify --name 检查名 -- 命令 逐项验证 " + "、".join(pending)
        return blockers, "用 verify -- 实际命令 至少执行一项检查。"
    return blockers, "核对验收证据后，用 finish 归档。"


def collect(root):
    """Use the same live candidate as status, or the frozen result for closed iterations."""
    info = {"phase": "idle"}
    if root is not None and project.safe(root, iteration.ACTIVE).is_file():
        state = iteration.load(root)
        if state.get("closed"):
            info = state["result"]
        else:
            info = iteration.overview(state, iteration.plan(root, state))
    active = info["phase"] not in ("idle", "finished", "abandoned")
    workers = native.workers(root) if active else []
    running = activity.running(root, info["iteration"]) if active else []
    blockers, action = _guidance(info, workers, running)
    if root is None:
        action = "项目尚未安装。用 init --dry-run 预览，或在项目根目录用 ui 安装并打开工作台。"
    tasks = info.get("tasks") or ({"build": info["build"]} if "build" in info else {})
    return {
        "phase": info["phase"],
        "iteration": info.get("iteration"),
        "request": info.get("request"),
        "candidate": info.get("candidate"),
        "build": _counts(tasks, "done"),
        "reviews": _counts(info.get("reviews", {}), "pass"),
        # Even without configured checks, finish requires one real verification.
        "checks": _counts(info.get("checks", {}), "pass", minimum=int("build" in info)),
        **(
            {"acceptance": {"done": info["delivery"]["passed"], "total": info["delivery"]["total"]}}
            if info.get("delivery", {}).get("enabled")
            else {}
        ),
        "blockers": blockers,
        "next": action,
        "workers": workers,
        "running": running,
    }


def _line(value, limit=160):
    text = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    return text if len(text) <= limit else text[:limit] + "…"


def render(report):
    phase = report["phase"]
    lines = [f"Repo Agency · {_PHASES[phase]} ({phase})"]
    if report["request"]:
        lines.append("目标  " + _line(report["request"]))
    lines.append(
        " · ".join(
            f"{title} {report[key]['done']}/{report[key]['total']}"
            for key, title in (("build", "实现"), ("reviews", "评审"), ("checks", "检查"))
        )
    )
    if "acceptance" in report:
        lines.append(f"逐条验收 {report['acceptance']['done']}/{report['acceptance']['total']}")
    for worker in report["workers"]:
        mode = "可写" if worker["writable"] else "只读"
        lines.append(f"原生任务  {_line(worker['task'])}（{mode}） · {_line(worker['id'])}")
    for worker in report["running"]:
        lines.append(f"执行中  {_line(worker['task'])} · {_line(worker['runtime'])}")
    lines.extend("阻塞  " + _line(reason) for reason in report["blockers"])
    lines.append("下一步  " + _line(report["next"]))
    return "\n".join(lines)
