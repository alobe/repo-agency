"""One non-interactive worker per invocation. Never log prompts or CLI transcripts."""

import json
import os
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path


_NAMES = ("codex", "claude", "dsh")
_MAX_OUTPUT = 32 * 1024 * 1024


def _find(name):
    # Resolve before changing directories. Avoid Windows' implicit search in cwd.
    for directory in os.get_exec_path():
        if os.path.isabs(directory):
            executable = shutil.which(os.path.join(directory, name))
            if executable:
                return executable
    return None


def available() -> dict[str, bool]:
    """Check PATH only. Do not start a CLI or access credentials."""
    return {name: _find(name) is not None for name in _NAMES}


def _flags(name, writable):
    mode = "workspace-write" if writable else "read-only"
    if name == "codex":
        return [
            "exec",
            "--json",
            "--ephemeral",
            "--sandbox",
            mode,
            "-c",
            "approval_policy=never",
            "-c",
            "agents.enabled=false",
            "-c",
            "sandbox_workspace_write.network_access=false",
            "-c",
            "sandbox_workspace_write.writable_roots=[]",
            "-",
        ]
    if name == "dsh":
        return ["headless", "--json", "--permission-mode", mode, "--approval-policy", "never", "-"]
    tools = "Read,Grep,Glob" + (",Edit,Write" if writable else "")
    flags = [
        "-p",
        "--output-format",
        "json",
        "--no-session-persistence",
        "--strict-mcp-config",
        "--disallowedTools",
        "mcp__*",
        "--disable-slash-commands",
        "--permission-mode",
        "dontAsk",
        "--tools",
        tools,
    ]
    if writable:
        flags.extend(["--allowedTools", "Edit(./**)"])
    return flags


def _stop(proc):
    """End the worker group on timeout or interruption, then reap the direct child."""
    if os.name == "nt":
        taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/taskkill.exe"
        try:
            subprocess.run(
                [str(taskkill), "/T", "/F", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait()


def run_process(argv, root, timeout, **options):
    """Wait for a worker or verification command and stop its group on interruption."""
    proc = subprocess.Popen(argv, cwd=root, start_new_session=os.name != "nt", **options)
    try:
        return proc.wait(timeout=timeout)
    except BaseException:
        _stop(proc)
        raise


def _execute(name, executable, prompt, root, writable, timeout):
    # File-backed stdio avoids a stuck pipe if a descendant inherits a handle.
    # stderr may include private provider diagnostics and reasoning.
    with tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as output:
        source.write(prompt.encode("utf-8"))
        source.seek(0)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        if name == "dsh":
            env["DSH_PERMISSION_MODE"] = "workspace-write" if writable else "read-only"
        code = run_process(
            [executable, *_flags(name, writable)],
            root,
            timeout,
            env=env,
            stdin=source,
            stdout=output,
            stderr=subprocess.DEVNULL,
        )
        if code:
            raise ValueError(f"{name} 运行失败，退出码 {code}。请单独检查版本、登录和权限。")
        if output.seek(0, os.SEEK_END) > _MAX_OUTPUT:
            raise ValueError(f"{name} 输出超过 32 MiB，请缩小任务。")
        output.seek(0)
        return output.read(_MAX_OUTPUT + 1)


def _codex(events):
    # Codex can emit config warnings before its turn starts.
    events = [
        e
        for e in events
        if not (
            e["type"] == "item.completed"
            and e["item"]["type"] == "error"
            and e["item"].get("severity") == "warning"
        )
    ]
    if (
        events[0]["type"] != "thread.started"
        or not events[0]["thread_id"]
        or events[1]["type"] != "turn.started"
    ):
        raise ValueError
    if events[-1]["type"] != "turn.completed":
        raise ValueError
    answer = None
    for event in events[2:-1]:
        if event["type"] not in ("item.started", "item.updated", "item.completed"):
            raise ValueError
        item = event["item"]
        if item.get("status") in ("declined", "denied", "rejected"):
            raise ValueError
        # Codex folds denied patch requests into file_change failures.
        if item["type"] == "error" or (item["type"] == "file_change" and item["status"] == "failed"):
            raise ValueError
        if event["type"] == "item.completed" and item["type"] == "agent_message":
            answer = item["text"] if item.get("phase") in (None, "final_answer") else None
    return answer


def _claude(result):
    if (
        result["type"] != "result"
        or result["subtype"] != "success"
        or result["is_error"] is not False
        or result.get("permission_denials", []) != []
        or result.get("stop_reason") not in (None, "end_turn", "stop_sequence")
    ):
        raise ValueError
    return result["result"]


def _dsh(events):
    first, last = events[0], events[-1]
    if (
        first["type"] != "session"
        or not first["sessionId"]
        or last["type"] != "final"
        or last["sessionId"] != first["sessionId"]
        or last["reason"]["kind"] != "completed"
    ):
        raise ValueError
    for event in events[1:-1]:
        if event["type"] == "tool_result":
            if event["status"] != "completed" or event.get("error"):
                raise ValueError
        elif event["type"] not in ("status", "thinking", "text", "tool_call"):
            raise ValueError
    return last["text"]


def _answer(name, data):
    try:
        if name == "claude":
            answer = _claude(json.loads(data.decode("utf-8")))
        else:
            events = [json.loads(line.decode("utf-8")) for line in data.split(b"\n") if line.strip()]
            answer = _codex(events) if name == "codex" else _dsh(events)
        if isinstance(answer, str) and answer.strip() and "\0" not in answer:
            answer.encode("utf-8")  # reject unpaired surrogates in JSON escapes
            return answer.strip()
    except (ValueError, TypeError, AttributeError, KeyError, IndexError, RecursionError):
        pass
    raise ValueError(f"{name} 未返回有效的成功结果，请检查工具权限和输出协议。")


def run(runtime: str, prompt: str, root: Path, *, writable: bool = False, timeout: int = 600) -> str:
    """Run a fresh worker and return only its non-empty final answer."""
    if runtime not in _NAMES:
        raise ValueError("不支持的执行器，可选 codex、claude、dsh。")
    if not isinstance(prompt, str) or not prompt.strip() or "\0" in prompt:
        raise ValueError("任务文本无效。")
    if type(writable) is not bool or type(timeout) is not int or timeout <= 0:
        raise ValueError("写入开关必须为布尔值，超时秒数必须为正整数。")
    executable = _find(runtime)
    if not executable:
        raise ValueError(f"未在 PATH 中找到 {runtime}。")
    try:
        data = _execute(runtime, executable, prompt, root, writable, timeout)
    except subprocess.TimeoutExpired:
        raise ValueError(f"{runtime} 超时，已停止执行。") from None
    except (OSError, OverflowError, UnicodeError):
        raise ValueError(f"{runtime} 无法执行，请检查工作目录和可执行文件。") from None
    return _answer(runtime, data)
