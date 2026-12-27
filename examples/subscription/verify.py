"""Run the application and verify that the customer preview matches this version."""

import hashlib
import json
import os
from pathlib import Path

from billing import HERE, charge, policy
from set_policy import render

rule = policy()
observations = [charge(day) for day in (21, 30)]
if "REPO_AGENCY_RESULTS" in os.environ:
    report = [{"index": i, "value": value, "unit": "CNY"} for i, value in enumerate(observations, 1)]
    Path(os.environ["REPO_AGENCY_RESULTS"]).write_text(json.dumps(report), encoding="utf-8")
if observations != {"same_day": [30, 3], "next_day": [27, 0]}[rule]:
    raise SystemExit("账单金额不符合选定起算日")
if (HERE / "index.html").read_text(encoding="utf-8") != render(rule):
    raise SystemExit("客户预览与当前实现不一致")
if "REPO_AGENCY_PREVIEW" in os.environ:
    proof = {"path": "index.html", "sha256": hashlib.sha256((HERE / "index.html").read_bytes()).hexdigest()}
    Path(os.environ["REPO_AGENCY_PREVIEW"]).write_text(json.dumps(proof), encoding="utf-8")
print(f"6 月 21 日 {observations[0]} 元，6 月 30 日 {observations[1]} 元。客户预览一致。")
