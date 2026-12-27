"""Controlled local adapter for isolated trial tests only. No model calls."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from billing import charge, policy  # noqa: E402
from set_policy import render  # noqa: E402

q = json.load(sys.stdin)
if q["writable"]:
    if q["task"] == "t1":
        Path("policy.txt").write_text("next_day\n")
    elif q["task"] == "t2":
        Path("index.html").write_text(render("next_day"))
    else:
        raise ValueError()
    ans = "Updated next-day billing for the June 21 and June 30 subscription cases."
else:
    assert [charge(d) for d in [21, 30]] == [27, 0] and Path("index.html").read_text() == render(policy())
    ans = "Verified charge(21)=27 and charge(30)=0. Tested that the preview is up to date.\nVERDICT: PASS"
print(json.dumps(dict(ok=True, result=ans)))
