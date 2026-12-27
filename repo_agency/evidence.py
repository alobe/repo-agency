"""One protocol for manually submitted findings and automatic worker replies."""

import re
import sys
import tempfile
from pathlib import Path
from unicodedata import category, normalize


def _plain(text):
    # Compatibility forms, non-rendering format controls and variation selectors
    # must not distinguish two spellings of the same contributor or verdict.
    visible = "".join(
        c for c in text if category(c) != "Cf" and c != "\u034f" and not "\ufe00" <= c <= "\ufe0f"
    )
    return " ".join(normalize("NFKC", visible).casefold().split())


def actor(value):
    if (
        not isinstance(value, str)
        or len(value.strip().splitlines()) != 1
        or any(category(c) == "Cc" for c in value.strip())
        or not any(c.isalnum() for c in _plain(value))
    ):
        raise ValueError("请填写单行的实际执行者标识。")
    return value.strip()


def independent(state, by):
    identity = _plain(by)
    if any(
        _plain(event["by"]) == identity for event in state["events"] if event["kind"] in ("build", "task")
    ):
        raise ValueError("评审和最终签核人须独立于本轮实现者。")


_MARKER = re.compile(r"verdict\s*(?:[:=]|(?:pass|changes)\b)")
_PLACEHOLDERS = {"pass", "changes", "n/a", "none", "null", "todo", "tbd", "无", "通过"}
_UNVERIFIED = {
    "not checked",
    "not tested",
    "not reviewed",
    "not verified",
    "unverified",
    "unable to verify",
    "no evidence",
    "not implemented",
    "failed",
    "fail",
    "blocked",
    "rejected",
    "未实现",
    "未通过",
    "拒绝",
    "失败",
    "返工",
    "无法确认",
    "未执行",
    "无依据",
    "无证据",
}
_NO_CHECK = re.compile(
    r"(?:也|且|并|仍)?(?:还)?(?:没有|没|未|无法|未能)(?:做|跑|进行|运行|执行)?(?:任何)?"
    r"(?:检查|测试|核实|验收|验证|评审|审查|依据|证据)(?:过)?"
    r"|(?:所有|全部)?(?:测试|用例|测试用例)(?:全都|全部|全体|均|都)?(?:已)?(?:被)?(?:跳过|略过)"
    r"|(?:(?:all|[0-9]+) )?tests? (?:were |are )?(?:skipped|not run|not executed)"
    r"|(?:no|0) tests?(?: (?:were )?(?:run|executed|ran|collected))?"
)


def _empty_claim(message, rejected):
    # Match whole statements only. "No evidence of regressions" and notes
    # describing partial coverage are findings, even if another check was skipped.
    for line in message.splitlines():
        for part in re.split(r"[,;。.!、]|\b(?:and|or|but)\b", _plain(line)):
            claim = part.strip(" *#-_`")
            if not any(c.isalnum() for c in claim) or claim in _PLACEHOLDERS:
                continue
            if rejected or (claim not in _UNVERIFIED and not _NO_CHECK.fullmatch(claim)):
                return False
    return True


def report(text, *, rejected=False):
    if not isinstance(text, str) or "\0" in text:
        raise ValueError("请填写实际检查或执行依据。")
    # The archive retains at most 6000 characters. Check what will be saved.
    message = text.strip()[:6000].strip()
    if _empty_claim(message, rejected):
        raise ValueError("请提供具体结果和依据，不能只填写结论或占位符。")
    return message


def review(text, *, automatic=False, changes=False):
    """Manual notes may omit the final verdict. An explicit rejection always wins."""
    if not isinstance(text, str):
        raise ValueError("请提供评审报告。")
    lines = text.strip().splitlines()
    if automatic or _MARKER.search(_plain(text)):
        if (
            len(lines) < 2
            or lines[-1].strip() not in ("VERDICT: PASS", "VERDICT: CHANGES")
            or _MARKER.search(_plain("\n".join(lines[:-1])))
        ):
            raise ValueError("评审须含检查依据和唯一的末行结论 VERDICT: PASS 或 VERDICT: CHANGES。")
        rejected = lines[-1].strip() == "VERDICT: CHANGES"
        if changes and not rejected:
            raise ValueError("--changes 与末行通过结论冲突，请核对原始评审结果。")
        text, changes = "\n".join(lines[:-1]), rejected
    return report(text, rejected=changes), changes


def completion(text):
    """A worker reply explicitly requesting changes cannot mark a task or gate done."""
    message, rejected = review(text)
    if rejected:
        raise ValueError("报告明确要求返工，不能登记完成或签核。")
    return message


def _unittest(command):
    """Only the direct Python CLI has a well-defined unittest result format."""
    if not re.fullmatch(r"(?:py|python|pypy)[0-9.]*[a-z]?(?:\.exe)?", Path(command[0]).name, re.I):
        return False
    arguments = iter(command[1:])
    for arg in arguments:
        if not arg.startswith("-") or arg in {"--", "-"}:
            break
        if arg == "--check-hash-based-pycs":
            next(arguments, None)
            continue
        # CPython allows combined short flags such as -Bm and -Bmunittest.
        option = re.fullmatch(r"-[bBdEiIOPqRsSuvVx]*([cmWX])(.*)", arg, re.S)
        if not option:
            continue
        if option[1] == "c":
            break
        value = option[2] or next(arguments, None)
        if option[1] == "m":
            return value in {"unittest", "unittest.__main__"}
    return False


def check(command, root, timeout, event, *, env=None):
    """Keep exit status for all checks. Guard unittest's successful all-skipped case."""
    from .runtimes import run_process

    if not _unittest(command):
        event["exit"] = run_process(command, root, timeout, **({"env": env} if env is not None else {}))
        return

    # Keep stderr available to the caller without storing logs in project state.
    # A file avoids waiting on pipes held open by descendants after a timeout.
    with tempfile.TemporaryFile() as output:
        try:
            event["exit"] = run_process(command, root, timeout, stderr=output, env=env)
        finally:
            output.seek(0)
            tail = b""
            while block := output.read(65536):
                tail = (tail + block)[-65536:]
                if hasattr(sys.stderr, "buffer"):
                    sys.stderr.buffer.write(block)
                else:
                    sys.stderr.write(block.decode("utf-8", errors="replace"))
    counts = re.findall(rb"(?m)^Ran ([0-9]{1,12}) tests? in .+$", tail)
    if not counts:
        if event["exit"] == 0:
            event["note"] = "未找到 unittest 运行结果，请核对测试命令。"
        return
    count = int(counts[-1])
    summary = tail.rsplit(b"\nRan ", 1)[-1]
    skipped = re.search(rb"(?m)^OK \([^\r\n]*\bskipped=([0-9]{1,12})\b", summary)
    event.update(tests_run=count, tests_skipped=int(skipped[1]) if skipped else 0)
    if not count:
        event["note"] = "unittest 没有发现测试。"
    elif event["tests_skipped"] >= count:
        event["note"] = "unittest 已跳过全部测试。"
