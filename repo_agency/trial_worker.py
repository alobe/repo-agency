"""Offline adapter, materialized only for a fresh trial. Does not invoke any agent or model."""

import json
from pathlib import Path
import sys


def main():
    request = json.load(sys.stdin)
    rule = Path(__file__).with_suffix(".txt").read_text(encoding="ascii")
    expected = {"same_day": [30, 3], "next_day": [27, 0]}[rule]
    sys.path.insert(0, str(Path.cwd()))
    from billing import charge, policy
    from set_policy import render

    if request["writable"]:
        if request["task"] == "t1":
            Path("policy.txt").write_text(rule + "\n", encoding="utf-8")
        elif request["task"] == "t2":
            Path("index.html").write_text(render(rule), encoding="utf-8")
        else:
            raise ValueError("Unknown example task")
        result = f"本机示例按 {rule} 生成订阅计费规则与页面中分配给本任务的文件。"
    else:
        if (
            policy() != rule
            or [charge(day) for day in (21, 30)] != expected
            or Path("index.html").read_text(encoding="utf-8") != render(rule)
        ):
            raise ValueError("Example charges or preview do not match the selected policy")
        result = f"本机脚本核对了 6 月 21 日和 30 日的金额 {expected} 及生成的页面。\nVERDICT: PASS"
    print(json.dumps(dict(ok=True, result=result)))


if __name__ == "__main__":
    main()
