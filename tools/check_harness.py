"""Exercise authenticated handoff, real isolated child processes, approvals and failed-check resume.

The local adapter below simulates worker decisions, never provider performance.
No model API, credential or external application is required.
"""

from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from threading import Thread
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repo_agency import dashboard, project  # noqa: E402

ADAPTER = r"""
import json,os,sys,time
from pathlib import Path
msg=json.load(sys.stdin)
assert msg["writable"]
task=msg["task"]
files={
    "dates": ("days.py","def days(day):\n    return 31 - day\n"),
    "price": ("price.py","def daily(delta):\n    return delta // 30\n"),
    "billing": ("billing.py","from days import days\nfrom price import daily\ndef quote(day):\n    return days(day) * daily(90)\n"),
}
root=Path(__file__).parent
here=Path.cwd()
assert (here/".git").is_file() and here!=(root/"app")
name,text=files[task]
assert name in msg["prompt"]
(root/(task+".started")).write_text(str(here),encoding="utf-8")
if task=="billing":
    for key in ["dates","price"]:
        file,expected=files[key]
        assert (here/file).read_text()==expected
else:
    end=time.monotonic()+15
    while not all((root/(k+".started")).exists() for k in ("dates","price")):
        assert time.monotonic()<end, "First wave did not run concurrently"
        time.sleep(.05)
(here/name).write_text(text,encoding="utf-8")
print(json.dumps({"ok":True,"result":"Implemented the quoted calculation in "+name}))
"""

VERIFY = r"""
from billing import quote
from pathlib import Path
import os,json
values=[quote(21),quote(30)]
assert values==[30,3]
if "REPO_AGENCY_RESULTS" in os.environ:
    Path(os.environ["REPO_AGENCY_RESULTS"]).write_text(json.dumps([
        {"index":i,"unit":"元","value":v} for i,v in enumerate(values,1)
    ]),encoding="utf-8")
"""


def exercise(base):
    root = base / "app"
    root.mkdir()
    git = shutil.which("git")
    if not git:
        raise RuntimeError("Requires Git")
    env = {k: os.environ[k] for k in ("SystemRoot", "COMSPEC", "PATHEXT") if k in os.environ}
    env.update(
        PATH=str(Path(git).parent),
        HOME=str(base),
        USERPROFILE=str(base),
        TMPDIR=str(base),
        TEMP=str(base),
        TMP=str(base),
        GIT_CONFIG_NOSYSTEM="1",
    )
    py = [sys.executable, "-B", "-I", "-S"]

    def command(*cmd, stdin=None, code=0):
        response = subprocess.run(
            cmd,
            cwd=root,
            env=env,
            text=True,
            capture_output=True,
            input=stdin,
            timeout=45,
            encoding="utf-8",
        )
        assert response.returncode == code, (cmd, response.returncode, response.stderr)
        return response.stdout

    command(git, "init", "--quiet", "--template=")
    for name in ("days.py", "price.py", "billing.py"):
        (root / name).write_text("# stub\n")
    command(git, "add", "days.py", "price.py", "billing.py")
    command(
        git, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Initial"
    )
    project.install(root, [])
    installed = [*py, root / ".agency/agency.pyz"]

    def cli(*args, stdin=None):
        return json.loads(command(*installed, *args, stdin=stdin))

    adapter = base / "adapter.py"
    adapter.write_text(ADAPTER, encoding="utf-8")
    config = project.read(root, project.CONFIG)
    config["checks"] = {
        "quote": [sys.executable, "-B", "-S", "-c", VERIFY],
        "service": [
            sys.executable,
            "-B",
            "-S",
            "-c",
            "from pathlib import Path; assert Path('../available').is_file()",
        ],
    }
    project.write(root, project.CONFIG, project.encode(config))
    cli(
        "start",
        "订阅升级当天补差价",
        "--accept",
        "6 月 21 日升级收 30 元。",
        "--accept",
        "6 月 30 日升级收 3 元。",
        "--acceptance",
    )
    tasks = [
        dict(
            id=key,
            title="Update " + name,
            role=config["implementer"],
            paths=[name],
            depends=["dates", "price"] if key == "billing" else [],
        )
        for key, name in (("dates", "days.py"), ("price", "price.py"), ("billing", "billing.py"))
    ]
    cli("plan", "--file", "-", stdin=json.dumps(tasks))
    plan = cli("harness", "inspect")
    assert list(map(len, plan["waves"])) == [2, 1]
    cmd = [
        *installed,
        "harness",
        "wait",
        "--at",
        plan["at"],
        "--runtime",
        "adapter",
        "--adapter",
        adapter,
        "--review-runtime",
        "native",
        "--allow-write",
        "--run-checks",
        "--jobs",
        "2",
        "--timeout",
        "40",
        "--wait",
        "30",
    ]
    with dashboard.server(root, 0) as server:
        host = server.address
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        proc = subprocess.Popen(
            cmd, cwd=root, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        try:
            headers = {}

            def http(path, body=None):
                client = HTTPConnection(host, timeout=20)
                try:
                    client.request(
                        "POST" if body else "GET", path, json.dumps(body) if body else None, headers
                    )
                    res = client.getresponse()
                    content = res.read().decode()
                    assert res.status == 200, (res.status, content[:350])
                    return content if path == "/" else json.loads(content)
                finally:
                    client.close()

            token = re.search(r'\btoken\s*=\s*"([0-9a-f]{64})"', http("/"))[1]
            headers.update(
                {"X-Agency-Token": token, "Origin": "http://" + host, "Content-Type": "application/json"}
            )
            deadline = time.monotonic() + 90
            while True:
                state = http("/state")
                if state.get("receiver"):
                    break
                assert time.monotonic() < deadline and proc.poll() is None, proc.communicate(timeout=5)
                time.sleep(0.1)
            slot = state["receiver"]
            assert slot["mode"] == "execute" and slot["revision"] == state["current"]["ticket"]
            assert not list(base.glob("*.started"))
            reply = http(
                "/delivery",
                dict(
                    action="send", receiver=slot["id"], candidate=slot["candidate"], ticket=slot["revision"]
                ),
            )
            assert reply["mode"] == "execute" and reply["acknowledged"]
            reviews = set()
            while proc.poll() is None:
                assert time.monotonic() < deadline
                for job in cli("workers"):
                    assert not job["writable"] and Path(job["cwd"]).resolve() == root
                    assert "订阅升级" in command(*installed, "worker-brief", job["id"])
                    command(sys.executable, "-B", "-S", "-c", VERIFY)
                    cli(
                        "worker-return",
                        job["id"],
                        "--note",
                        "Checked quote(21)=30 and quote(30)=3.\nVERDICT: PASS",
                    )
                    reviews.add(job["task"])
                time.sleep(0.1)
            out, error = proc.communicate(timeout=5)
            assert proc.returncode == 2 and "service" in error, (proc.returncode, out, error)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)
            server.shutdown()
            thread.join(timeout=5)
    assert (base / "dates.started").read_text() != (base / "price.started").read_text()
    assert cli("harness", "status")["state"] == "failed"
    failed = cli("status")
    assert set(failed["reviews"]) == reviews and reviews
    assert failed["checks"] == {"quote": "pass", "service": "fail"}
    (base / "available").touch()
    command(*installed, "harness", "run", "--at", plan["at"], "--runtime", "native", "--run-checks", code=2)
    retry = cli("harness", "inspect")
    final = cli("harness", "run", "--at", retry["at"], "--runtime", "native", "--run-checks")
    assert final["state"] == "completed" and final["phase"] == "acceptance"
    history = project.read(root, ".agency/local/active.json")["events"]
    assert sum(e.get("name") == "quote" for e in history) == 1
    assert sum(e["kind"] == "review" for e in history) == len(reviews)
    assert sum(e["kind"] == "build" for e in history) == 1
    assert cli("progress", "--json")["build"] == {"done": 3, "total": 3}
    print(
        f"HTTP ACK, 2 concurrent worktrees + 1 dependent task, {len(reviews)} native reviews, 30/3 verified, failed check resumed once. No model calls."
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(tmp).resolve())
