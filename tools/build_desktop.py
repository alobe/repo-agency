"""Create a reproducible desktop launch kit using the same code as the release zipapp."""

from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from repo_agency import __version__, project  # noqa: E402
from tools.portable import SAMPLE_GUIDE, sample_entries  # noqa: E402


POSIX = """#!/bin/sh
cd -P "$(dirname "$0")" || exit 1
available() {
    "$1" -I -S -c 'import sys, tkinter; sys.exit(sys.version_info < (3, 10))' 2>/dev/null
}
if [ "$(uname -s)" = Linux ] && available /usr/bin/python3; then
    interpreter=/usr/bin/python3
elif available python3; then
    interpreter=python3
else
    message="请安装 Python 3.10 或更高版本，并确保包含 Tk。Requires Python 3.10+ with Tk."
    echo "$message" >&2
    if command -v zenity >/dev/null 2>&1; then
        zenity --error --title="Repo Agency" --text="$message"
    elif [ -x /usr/bin/osascript ]; then
        /usr/bin/osascript -e 'display alert "Repo Agency" message "Requires Python 3.10+ with Tk."'
    fi
    exit 1
fi
exec "$interpreter" -I -S -B -X utf8 ./repo-agency.pyz desktop
"""

WINDOWS = """# Run with pythonw on Windows.
import ctypes
from pathlib import Path
import subprocess
import sys

if sys.version_info < (3, 10):
    error = "请安装含 Tk 的 Python 3.10 或更高版本。"
else:
    base = Path(__file__).resolve().parent
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-X", "utf8", "repo-agency.pyz", "desktop"],
        cwd=base, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    error = result.stderr.decode("utf-8", "replace")[-1200:] if result.returncode else ""
if error:
    ctypes.windll.user32.MessageBoxW(None, error, "Repo Agency", 16)
"""

GUIDE = f"""Repo Agency v{__version__} · 桌面项目选择器 / Desktop project picker

先完整解压。需要 Python 3.10+、Tk 和浏览器。压缩包不含 Python 运行时。
Windows 双击 Repo Agency.pyw。macOS 双击 Repo Agency.command。
Linux 运行 repo-agency.sh。若文件管理器没有保留执行权限，请用 sh repo-agency.sh。

选择项目所在文件夹。新项目经确认后会在目录中创建 .agency，打开本机工作台。
移除记录只会忘记路径。退出选择器后已打开的工作台继续运行，按项目点击停止工作台关闭。

Extract all files first. Requires a local Python 3.10+ installation with Tk and a web browser.
Open Repo Agency.pyw on Windows, Repo Agency.command on macOS, or run sh repo-agency.sh on Linux.
Select your project folder and approve first-time setup. Stop the workbench separately before
moving the extracted files. Removing a recent item never deletes files in the project.

{SAMPLE_GUIDE}
https://github.com/alobe/repo-agency/blob/v{__version__}/docs/desktop.md
"""


def build(destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    entries = {
        "repo-agency.pyz": project.bundle(),
        "Repo Agency.command": POSIX.encode(),
        "repo-agency.sh": POSIX.encode(),
        "Repo Agency.pyw": WINDOWS.replace("\n", "\r\n").encode(),
        "README.txt": GUIDE.encode(),
        **sample_entries(ROOT),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        "LICENSE-agency-agents.txt": (ROOT / "repo_agency/data/LICENSE-agency-agents.txt").read_bytes(),
    }
    with zipfile.ZipFile(destination, "w") as output:
        for name, data in entries.items():
            item = zipfile.ZipInfo("Repo Agency/" + name)
            item.create_system = 3
            item.external_attr = (0o100755 if name.endswith((".command", ".sh")) else 0o100644) << 16
            # Store the existing zipapp as-is, with identical bytes across zlib versions.
            output.writestr(item, data)


if __name__ == "__main__":
    build(ROOT / "dist/repo-agency-desktop.zip")
