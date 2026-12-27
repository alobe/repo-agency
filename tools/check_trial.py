"""Exercise the extracted Linux kit's actual Tk button, loopback UI and check results."""

import json
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from playwright.sync_api import expect, sync_playwright

# Invoke the real Tk control. Capture the local browser handoff, never its credential in logs.
OPEN = r"""
import shutil, sys, tkinter as tk
from tkinter import messagebox, ttk
sys.path.insert(0,sys.argv[1])
from repo_agency import desktop, launcher
assert not shutil.which('python') and not shutil.which('python3') and shutil.which('git')
def children(w):
    for child in w.winfo_children():
        yield child
        yield from children(child)
def error(title, body, **kwargs):
    print("ERROR", body, flush=True)
original = tk.Tk.mainloop
def start(win):
    win.update_idletasks()
    buttons = [w for w in children(win) if isinstance(w, ttk.Button) and w["text"] in ("试用示例","Try example")]
    assert len(buttons) == 1 and buttons[0].winfo_ismapped()
    win.after_idle(buttons[0].invoke)
    return original(win)
messagebox.showerror = error
launcher._browse = lambda link: print(link, flush=True)
tk.Tk.mainloop = start
desktop.main()
"""


def unpack(package, home):
    extracted = home / "Kit copy" / "Repo Agency"
    with zipfile.ZipFile(package) as archive:
        for item in archive.infolist():
            target = Path(archive.extract(item, extracted.parent))
            target.chmod((item.external_attr >> 16) & 0o777)
    return extracted


def exercise(page, link, home):
    def control(key, item=None):
        suffix = f'[data-id="{item}"]' if item is not None else ""
        return page.locator(f'[data-act="{key}"]{suffix}')

    def click(key, item=None):
        control(key, item).click()

    def submit(key, item=None):
        click(key, item)
        expect(page.locator("dialog")).not_to_be_visible()

    def capture(name):
        folder = os.environ.get("RA_SHOTS")
        if folder:
            path = Path(folder)
            path.mkdir(parents=True, exist_ok=True)
            expect(page.locator("#notice")).not_to_be_visible(timeout=8000)
            page.screenshot(
                path=path / f"trial-{name}.png",
                full_page=not page.locator("dialog").is_visible(),
                animations="disabled",
            )

    page.goto(link)
    expect(page.locator("h1")).to_have_text("订阅升级示例")
    assert "#join=" not in page.url
    expect(page.locator("#page")).to_contain_text("不调用模型")
    (root,) = (home / ".repo-agency/trials").iterdir()
    local = root / ".agency/local"
    before = (root / "index.html").read_bytes()
    assert (root / ".git").is_dir() and not (local / "harness.json").exists()
    click("draft")
    expect(page.locator(".rq-choice")).to_have_count(2)
    expect(page.locator("#form")).to_contain_text("报价表.csv")
    click("approve")
    expect(page.locator("#error")).to_contain_text("请先确认")
    assert not (local / "harness.json").exists()
    page.locator('.rq-choice input[value="next_day"]').check()
    submit("approve")
    expect(control("draft")).to_contain_text("规则已确认")
    click("draft")
    expect(page.locator("#form")).to_contain_text("policy.txt")
    click("plan")
    expect(page.locator("#form")).to_contain_text("27 元")
    submit("start")
    expect(page.locator("#page")).not_to_contain_text("可归档")
    expect(page.get_by_text("待执行", exact=True)).to_have_count(2)
    expect(control("tryResult")).to_have_count(0)
    click("run")
    expect(page.locator("#form")).to_contain_text("本机示例脚本")
    expect(page.locator("#form")).to_contain_text("billing")
    unauthorized = (local / "harness.json").exists() or (root / "index.html").read_bytes() != before
    assert not unauthorized
    capture("authorize")
    submit("execute")
    expect(page.locator(".title")).to_contain_text("业务验收", timeout=60000)
    assert (root / "index.html").read_bytes() != before
    assert (root / "policy.txt").read_text().strip() == "next_day"
    assert json.loads((local / "harness.json").read_bytes())["runtime"] == "adapter"
    click("tryResult")
    preview = page.frame_locator("iframe")
    expect(preview.locator("#due")).to_have_text("27 元")
    observed = [int(preview.locator("#due").inner_text().split()[0])]
    preview.locator("#day").select_option("30")
    expect(preview.locator("#due")).to_have_text("0 元")
    observed.append(int(preview.locator("#due").inner_text().split()[0]))
    capture("preview")
    measured = []
    page.get_by_role("button", name="逐条验收", exact=True).click()
    for n, amount in enumerate(("27 元", "0 元"), 1):
        click("verify", n)
        expect(page.locator("dialog")).to_be_visible()
        expect(page.locator("#title")).to_have_text(f"验收第 {n} 条")
        expect(page.locator("#actual")).to_have_value(amount)
        measured.append(int(page.locator("#actual").input_value().split()[0]))
        page.locator("#evidence").fill("独立浏览器试算 6 月 " + ("21" if n == 1 else "30") + " 日")
        submit("pass", n)
        expect(control("verify", n)).to_contain_text("通过")
    click("finish")
    submit("archive")
    page.reload()
    expect(page.locator(".title")).to_contain_text("已归档")
    expect(control("run")).to_have_count(0)
    expect(page.frame_locator("iframe").locator("#due")).to_have_text("27 元")
    capture("archive")
    (archived,) = (local / "history").glob("*.json")
    phase = json.loads(archived.read_bytes())["result"]["phase"]
    return dict(entry="desktop", unapproved_run=unauthorized, preview=observed, checked=measured, phase=phase)


def check(package):
    with TemporaryDirectory() as folder:
        home = Path(folder).resolve()
        kit = unpack(package, home)
        interp = kit / "runtime/bin/python3.13"
        binary = home / "git-only"
        binary.mkdir()
        (binary / "git").symlink_to(shutil.which("git"))
        env = {k: v for k, v in os.environ.items() if k in ("DISPLAY", "XAUTHORITY", "LANG", "LC_ALL")}
        env.update(
            HOME=str(home),
            PATH=str(binary),
            TCL_LIBRARY=str(kit / "runtime/lib/tcl9.0"),
            TK_LIBRARY=str(kit / "runtime/lib/tk9.0"),
        )
        cmd = [interp, "-I", "-B", "-S", "-X", "utf8", "-c", OPEN, kit / "repo-agency.pyz"]
        with subprocess.Popen(cmd, env=env, cwd=home, stdout=subprocess.PIPE, text=True) as child:
            try:
                if not select.select([child.stdout], [], [], 45)[0]:
                    raise ValueError("Desktop did not hand off the trial")
                link = child.stdout.readline().strip()
                if not re.fullmatch(r"http://127\.0\.0\.1:\d+/?#join=[A-Za-z0-9_-]+", link):
                    raise ValueError(link if link.startswith("ERROR") else "Missing trial link")
                with sync_playwright() as api:
                    browser = api.chromium.launch(executable_path=shutil.which("chromium"))
                    errors = []
                    page = browser.new_page(locale="zh-CN", viewport=dict(width=1240, height=900))
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                    try:
                        result = exercise(page, link, home)
                        assert not errors, errors
                        return result
                    finally:
                        browser.close()
            finally:
                child.terminate()
                child.wait(timeout=10)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use a non-optimized interpreter")
    print(json.dumps(check(Path(sys.argv[1]))))
