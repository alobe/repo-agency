"""Build an offline desktop kit from a SHA-256 pinned Python Build Standalone distribution."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = "3.13.18"
RELEASE = "20261110"
UPSTREAM = "https://github.com/astral-sh/python-build-standalone"
LICENSE_URL = f"https://codeload.github.com/astral-sh/python-build-standalone/tar.gz/refs/tags/{RELEASE}"
LICENSE_DIGEST = "63b8166347616283ee6d3ed449e957bc71b65368bc60945d21ab957e6fcaee49"
# From python-build-standalone/releases/download/20261110/SHA256SUMS.
# Only the non-free-threaded install_only_stripped builds are included.
TARGETS = {
    "linux-x64": (
        "x86_64-unknown-linux-gnu",
        "f2d2199eb25880e07863b391cf7124e7ffa1338b0d65600dfcec117c4223a7fb",
    ),
    "macos-arm64": (
        "aarch64-apple-darwin",
        "7a2384641584ab9984221fcb0fc9265df465922af71be71410529e2a9c3f0540",
    ),
    "macos-x64": (
        "x86_64-apple-darwin",
        "d27d59a722db9f69926eb6d9564071247221f45a04da920ea7f3001c97e32f9b",
    ),
    "windows-x64": (
        "x86_64-pc-windows-msvc",
        "2e0fed09d48989f64c9305da9ff2d37a41c0d13ab2aa6283405b2b620dfbf805",
    ),
}

UNIX = """#!/bin/sh
set -eu
case "$0" in
  */*) base=${0%/*} ;;
  *) base=. ;;
esac
base=$(CDPATH= cd -P "$base" && pwd -P)
export TCL_LIBRARY="$base/runtime/lib/tcl9.0"
export TK_LIBRARY="$base/runtime/lib/tk9.0"
if [ "$#" -eq 0 ]; then set -- desktop; fi
exec "$base/runtime/bin/python3.13" -I -B -S -X utf8 "$base/repo-agency.pyz" "$@"
"""

WINDOWS = r"""@echo off
setlocal
set "TCL_LIBRARY=%~dp0runtime\tcl\tcl8.6"
set "TK_LIBRARY=%~dp0runtime\tcl\tk8.6"
if not "%~1"=="" goto cli
start "" "%~dp0runtime\pythonw.exe" -I -B -S -X utf8 "%~dp0repo-agency.pyz" desktop
exit /b %errorlevel%
:cli
"%~dp0runtime\python.exe" -I -B -S -X utf8 "%~dp0repo-agency.pyz" %*
exit /b %errorlevel%
"""


SAMPLE = "examples/subscription"
SAMPLE_FILES = (
    "README.md",
    "需求单.md",
    "报价表.csv",
    "billing.py",
    "policy.txt",
    "set_policy.py",
    "index.html",
    "verify.py",
)
SAMPLE_GUIDE = f"""首次打开桌面选择「试用示例」。需 Git，会在独立副本中使用本机脚本，不调用模型。
如只想手动导入资料，可选择 {SAMPLE} 文件夹。
新建需求时一起导入 需求单.md 和 报价表.csv，选择起算规则。打开 index.html 试算。
Choose Try example to run an isolated, scripted trial with Git. No model account is needed.
To import the files manually, select {SAMPLE} as your project folder.
Add 需求单.md and 报价表.csv together to compare rules. Open index.html for a live calculation.
See {SAMPLE}/README.md for both policies and checks.
"""


def sample_entries(source, *, required=True):
    """Never publish a local workbench, credentials or an unlisted file from a demo folder."""
    sample = source / SAMPLE
    if sample.is_symlink() or sample.parent.is_symlink():
        raise ValueError("The example directory must not be a link")
    if not required and not sample.exists():
        # Existing desktop releases built through --source predate this example.
        return {}
    entries = {}
    for name in SAMPLE_FILES:
        path = sample / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Missing or invalid subscription example file {name}")
        data = path.read_bytes()
        if not data.strip():
            raise ValueError(f"Empty subscription example file {name}")
        entries[SAMPLE + "/" + name] = data
    return entries


def entry(target):
    if target == "windows-x64":
        return "Repo Agency.cmd", WINDOWS.replace("\n", "\r\n").encode("ascii")
    name = "repo-agency.sh" if target == "linux-x64" else "Repo Agency.command"
    return name, UNIX.encode("ascii")


def native_target():
    system = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}.get(platform.system())
    machine = platform.machine().lower()
    arch = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "x64", "amd64": "x64"}.get(machine)
    return f"{system}-{arch}"


def pinned(path, url, digest):
    """All downloads must match a reviewed digest before any member is processed."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            fresh = Path(tmp) / "archive"
            with urlopen(url, timeout=120) as response, fresh.open("wb") as out:
                if not response.url.startswith("https://"):
                    raise ValueError("Untrusted redirect")
                shutil.copyfileobj(response, out)
            if hashlib.sha256(fresh.read_bytes()).hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for {path.name}")
            fresh.replace(path)
    elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch for cached file {path.name}")
    return path


def add(archive, name, data, executable=False):
    path = PurePosixPath(name)
    if (
        not name
        or name != path.as_posix()
        or path.is_absolute()
        or ".." in path.parts
        or "\\" in name
        or ":" in name
        or "\0" in name
    ):
        raise ValueError(f"Invalid archive member {name!r}")
    dest = "Repo Agency/" + name
    if dest in archive.NameToInfo:
        raise ValueError(f"Duplicate archive member {name!r}")
    info = zipfile.ZipInfo(dest)
    info.create_system = 3
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)


def add_runtime(archive, runtime, target):
    win = target == "windows-x64"
    needed = (
        {
            "python.exe",
            "pythonw.exe",
            "DLLs/_tkinter.pyd",
            "tcl/tcl8.6/init.tcl",
            "tcl/tk8.6/tk.tcl",
            "LICENSE.txt",
        }
        if win
        else {"bin/python3.13", "lib/tcl9.0/init.tcl", "lib/tk9.0/tk.tcl", "lib/python3.13/LICENSE.txt"}
    )
    extension = False
    with tarfile.open(runtime, mode="r|gz") as tar:
        for member in tar:
            # Do not materialize upstream aliases or developer tooling. Launch the
            # actual executable directly. No tar member is extracted onto disk.
            if not member.isfile():
                continue
            if not member.name.startswith("python/"):
                raise ValueError(f"Unexpected runtime layout {member.name}")
            path = member.name.removeprefix("python/")
            if (
                path.startswith(("include/", "Include/", "share/man/", "share/terminfo/", "Scripts/"))
                or path.startswith("bin/")
                and path != "bin/python3.13"
                or "/site-packages/" in path
                or "/ensurepip/" in path
            ):
                continue
            if "/_tkinter." in path and path.endswith((".so", ".pyd")):
                extension = True
            needed.discard(path)
            add(
                archive,
                "runtime/" + path,
                tar.extractfile(member).read(),
                path == "bin/python3.13" or path.endswith(".exe"),
            )
    if needed or not extension:
        raise ValueError(f"Missing Python or Tk files {sorted(needed)}")


def add_notices(archive, source):
    names = set()
    with tarfile.open(source, mode="r|gz") as tar:
        for member in tar:
            filename = PurePosixPath(member.name)
            if member.isfile() and len(filename.parts) == 2 and filename.name.startswith("LICENSE"):
                names.add(filename.name)
                add(archive, "licenses/runtime/" + filename.name, tar.extractfile(member).read())
    if not {"LICENSE", "LICENSE.cpython.txt", "LICENSE.tcl.txt", "LICENSE.openssl-3.txt"} <= names:
        raise ValueError("Missing upstream license notices")


def build(target, source, cache, output):
    triple, digest = TARGETS[target]
    filename = f"cpython-{VERSION}+{RELEASE}-{triple}-install_only_stripped.tar.gz"
    url = f"{UPSTREAM}/releases/download/{RELEASE}/" + filename.replace("+", "%2B")
    runtime = pinned(cache / filename, url, digest)
    licenses = pinned(cache / f"pbs-{RELEASE}.tar.gz", LICENSE_URL, LICENSE_DIGEST)
    # Run the checked-out target's bundle builder in its own interpreter,
    # independently from this workflow's release tooling.
    subprocess.run([sys.executable, "-I", "-B", "-S", source / "tools/build.py"], cwd=source, check=True)
    app = source / "dist/repo-agency.pyz"
    with zipfile.ZipFile(app) as bundle:
        for item in ("repo_agency/desktop.py", "repo_agency/data/LICENSE-agency-agents.txt"):
            if item not in bundle.namelist():
                raise ValueError("A release with the desktop picker is required")
        sample = sample_entries(source, required="repo_agency/requirements.py" in bundle.namelist())
        agency_license = bundle.read("repo_agency/data/LICENSE-agency-agents.txt")
    app_version = subprocess.check_output(
        [sys.executable, "-I", "-B", "-S", app, "--version"], text=True
    ).strip()
    launch, launcher = entry(target)
    guide = f"""Repo Agency {app_version} · {target}

先完整解压，打开 {launch}，选中可信项目文件夹。
保留 runtime 子目录。不用安装系统 Python。使用图形桌面和本机浏览器。
需要多个工作树时请安装 Git。编程工具和模型账户需要另行配置。
此便携包未签名。请先核对 GitHub 发行版校验值，遵守电脑的安全策略。

Extract the entire archive before opening {launch}. Keep runtime/ beside the launcher.
No system Python is needed. Requires a graphical desktop and a local browser.
Install Git for worktrees and configure your coding assistant separately.
This kit is unsigned. Verify the release checksums and follow your OS policies.

{SAMPLE_GUIDE if sample else ""}
CLI: "{launch}" --help
https://github.com/alobe/repo-agency/blob/v{app_version}/docs/portable.md

Bundled CPython {VERSION} + Tcl/Tk, Python Build Standalone {RELEASE}.
Runtime redistributed without developer files, alias links, pip and manual pages.
See licenses/runtime/ for the upstream notices.
{url}
SHA-256 {digest}
{LICENSE_URL}
SHA-256 {LICENSE_DIGEST}
"""
    output.mkdir(parents=True, exist_ok=True)
    destination = output / f"repo-agency-{target}.zip"
    with tempfile.TemporaryDirectory(dir=output) as temp:
        path = Path(temp) / destination.name
        with zipfile.ZipFile(path, "w") as archive:
            add(archive, launch, launcher, True)
            add(archive, "README.txt", guide.encode("utf-8"))
            add(archive, "repo-agency.pyz", app.read_bytes())
            add(archive, "LICENSE", (source / "LICENSE").read_bytes())
            add(archive, "licenses/LICENSE-agency-agents.txt", agency_license)
            for name, payload in sample.items():
                add(archive, name, payload)
            add_notices(archive, licenses)
            add_runtime(archive, runtime, target)
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            if bad:
                raise ValueError(f"Corrupt package member {bad}")
        path.replace(destination)
    return destination, app_version


WINDOW_TEST = r"""
import sys, tkinter as tk
sys.path.insert(0,sys.argv[1])
from repo_agency import desktop
seen=[]
original=tk.Tk.mainloop
def observe(win,*args):
    win.update_idletasks()
    assert win.title().startswith("Repo Agency")
    seen.append(win.winfo_width())
    win.after(250,win.destroy)
    return original(win,*args)
tk.Tk.mainloop=observe
assert desktop.main()==0 and seen and seen[0]>200
print("Tk",tk.TkVersion,"desktop opened using",sys.executable)
"""


def check_sample(interp, sample, env):
    """Exercise the extracted project with its bundled Python, outside the source checkout."""

    def run(*args):
        subprocess.run(
            [interp, "-E", "-S", "-B", "-X", "utf8", *args], cwd=sample, env=env, timeout=30, check=True
        )

    run("verify.py")
    for policy in ("next_day", "same_day"):
        run("set_policy.py", policy)
        if (sample / "policy.txt").read_text(encoding="utf-8").strip() != policy:
            raise ValueError("The sample did not apply the selected billing rule")
        run("verify.py")


def smoke(target, archive, version):
    if target != native_target():
        raise ValueError("Smoke tests require the matching OS and architecture")
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp).resolve()
        extracted = base / "New location" / "Repo Agency"
        with zipfile.ZipFile(archive) as kit:
            for item in kit.infolist():
                copy = Path(kit.extract(item, extracted.parent))
                if os.name != "nt":
                    copy.chmod((item.external_attr >> 16) & 0o777)
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper()
            in (
                "SYSTEMROOT",
                "SYSTEMDRIVE",
                "WINDIR",
                "COMSPEC",
                "PATHEXT",
                "DISPLAY",
                "XAUTHORITY",
                "LANG",
                "LC_ALL",
                "TMPDIR",
                "TEMP",
                "TMP",
                "USER",
                "USERNAME",
                "SESSIONNAME",
                "__CF_USER_TEXT_ENCODING",
            )
        }
        env.update(HOME=str(base), USERPROFILE=str(base), PATH=str(base / "no-system-python"))
        sample = extracted / SAMPLE
        project = sample if sample.is_dir() else base / "Test app"
        project.mkdir(exist_ok=True)
        launcher = extracted / entry(target)[0]
        if os.name == "nt":
            interp = extracted / "runtime/python.exe"
            env.update(
                TCL_LIBRARY=str(extracted / "runtime/tcl/tcl8.6"),
                TK_LIBRARY=str(extracted / "runtime/tcl/tk8.6"),
            )
            cmd = [os.environ["COMSPEC"], "/d", "/c", "call", str(launcher)]
        else:
            interp = extracted / "runtime/bin/python3.13"
            env.update(
                TCL_LIBRARY=str(extracted / "runtime/lib/tcl9.0"),
                TK_LIBRARY=str(extracted / "runtime/lib/tk9.0"),
            )
            cmd = [str(launcher)]

        def call(*opts):
            return subprocess.check_output(
                [*cmd, *opts], cwd=project, env=env, text=True, encoding="utf-8", timeout=40
            ).strip()

        if call("--version") != version:
            raise ValueError("Wrong launcher version")
        try:
            status = json.loads(call("workbench", "--no-open"))
            if not status["url"].startswith("http://127.0.0.1:") or not status["running"]:
                raise ValueError("Workbench did not start on loopback")
            if json.loads(call("doctor"))["version"] != version:
                raise ValueError("Installed version did not match launcher")
            if project == sample:
                questions = json.loads(
                    call("start", "--source", "需求单.md", "--source", "报价表.csv", "--questions")
                )
                if [q["id"] for q in questions if q["required"]] != ["billing-start"]:
                    raise ValueError("The example did not surface its billing conflict")
                check_sample(interp, sample, env)
        finally:
            call("workbench", "stop")
        subprocess.run(
            [interp, "-I", "-B", "-S", "-X", "utf8", "-c", WINDOW_TEST, extracted / "repo-agency.pyz"],
            cwd=project,
            env=env,
            check=True,
            timeout=40,
        )
        print("Relocated kit started, initialized and stopped its workbench with no Python on PATH.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=list(TARGETS), default=native_target())
    parser.add_argument("--source", type=Path, default=ROOT)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.target not in TARGETS:
        parser.error("Unsupported native platform. Choose --target explicitly.")
    with tempfile.TemporaryDirectory() as tmp:
        path, version = build(args.target, args.source.resolve(), args.cache or Path(tmp), args.output)
        if args.smoke:
            smoke(args.target, path, version)
        print(path, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
