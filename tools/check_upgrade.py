"""Install the actual previous build, carry a live order across the upgrade and reopen its local program."""

import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from tools import iteration


def exercise(old, new):
    with TemporaryDirectory() as folder:
        base = Path(folder)
        root = base / "订单项目"
        root.mkdir()
        before = base / "old.pyz"
        after = base / "new.pyz"
        before.write_bytes(old)
        after.write_bytes(new)
        local = root / ".agency/agency.pyz"
        manifest = root / ".agency/installation.json"
        skill = root / ".agents/skills/agency-iterate/SKILL.md"

        def run(app, *args, expected=0):
            p = subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-X", "utf8", str(app), *args],
                cwd=root,
                capture_output=True,
                timeout=40,
            )
            if p.returncode != expected:
                raise ValueError(f"Unexpected exit during upgrade check {args[0]} ({p.returncode})")
            return json.loads(p.stdout) if not expected else p.stderr.decode("utf-8")

        def snapshot():
            return {
                p.relative_to(root): iteration.digest(p.read_bytes()) for p in root.rglob("*") if p.is_file()
            }

        (root / "order.md").write_text("客户订阅订单和原始凭证", encoding="utf-8")
        run(before, "init", "--host", "codex")
        source_version = iteration.read(manifest)["version"]
        if local.read_bytes() != old:
            raise ValueError("Old installation does not match its build")
        run(
            local,
            "start",
            "核对订单",
            "--source",
            "order.md",
            "--require-customer",
            "--accept",
            "使用微信或支付宝支付，6 月 21 日升级应收 30 元",
        )
        previous = run(local, "status")
        original = skill.read_bytes()
        skill.write_bytes(original + b"\nOwn instructions\n")
        edited = snapshot()
        error = run(after, "init", "--host", "none", "--upgrade", expected=2)
        guarded = "保留已有文件" in error and snapshot() == edited
        skill.write_bytes(original)

        initial = snapshot()
        run(after, "init", "--host", "none", "--upgrade", "--dry-run")
        read_only = initial == snapshot()
        run(after, "init", "--host", "none", "--upgrade")
        latest = snapshot()
        managed = {p.relative_to(root) for p in (local, manifest, skill)}
        preserved = all(latest.get(p) == digest for p, digest in initial.items() if p not in managed)
        actual = run(local, "status")
        expected = actual["delivery"]["rows"][0].get("spec") or {}
        destination = iteration.read(manifest)["version"]
        return dict(
            old=iteration.digest(old),
            new=iteration.digest(local.read_bytes()),
            source=source_version,
            destination=destination,
            protected_local_edits=guarded,
            dry_run=read_only,
            preserved=preserved and any("materials" in p.parts for p in initial),
            same_request=all(previous[k] == actual[k] for k in ("iteration", "request", "criteria")),
            confirmation_required=actual["delivery"]["require_customer"],
            prior_grant_stale=actual["candidate"] != previous["candidate"]
            if source_version != destination
            else None,
            price=[expected.get("value"), expected.get("unit")],
        )


def verify(proof, before, after, version, sha):
    raw = iteration.git("show", f"{sha}:repo_agency/__init__.py")
    previous = re.search(r'(?m)^__version__ = "([^"]+)"', raw)[1]
    expected = dict(
        old=before,
        new=after,
        source=previous,
        destination=version,
        protected_local_edits=True,
        dry_run=True,
        preserved=True,
        same_request=True,
        confirmation_required=True,
        prior_grant_stale=True if previous != version else None,
        price=["30", "CNY"],
    )
    if not proof["source"] or iteration.encoded(proof) != iteration.encoded(expected):
        raise ValueError("Cannot safely upgrade and recover the pending order")
