"""Playwright regression for local-only design comparison in the acceptance dialog."""

import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repo_agency import dashboard, iteration, project  # noqa: E402


def exercise(page, root, url):
    errors, posts = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda r: posts.append(r.post_data) if r.method == "POST" else None)
    el = page.locator
    page.goto(url)
    delivery = el('nav [data-page="delivery"]')
    delivery.click()
    # The overview has the same row ID. Wait for hash navigation to replace it.
    expect(delivery).to_have_attribute("aria-current", "page")
    png = el("#d-item-1").screenshot()
    el("#d-item-1").click()
    el("#compare summary").click()
    design = el("#cmp-design input")
    design.set_input_files({"name": "vector.svg", "mimeType": "image/svg+xml", "buffer": b"<svg/>"})
    expect(el("#cmp-message")).to_contain_text("8 MiB")
    design.set_input_files({"name": "fake.png", "mimeType": "image/png", "buffer": b"bad"})
    expect(el("#cmp-message")).to_contain_text("读取失败")
    design.set_input_files({"name": "<b>稿.png", "mimeType": "image/png", "buffer": png})
    expect(el("#cmp-design bdi")).to_have_text("<b>稿.png")
    expect(el("#cmp-design b")).to_have_count(0)
    el("#cmp-actual .cmp-pick").evaluate(
        """button => {
          const data = document.querySelector('#cmp-reference img').src.split(',')[1];
          const png = Uint8Array.from(atob(data), c => c.charCodeAt(0));
          const files = new DataTransfer();
          files.items.add(new File([png], '实测.png', {type: 'image/png'}));
          button.dispatchEvent(new ClipboardEvent('paste', {clipboardData: files, bubbles: true}));
        }"""
    )
    target = el("#cmp-target")
    target.click()
    expect(el("#cmp-target span")).to_be_visible()
    el("#cmp-actual input").set_input_files({"name": "新版.png", "mimeType": "image/png", "buffer": png})
    expect(el("#cmp-actual bdi")).to_have_text("新版.png")
    expect(el("#cmp-target span")).to_have_count(0)
    target.click()
    el("#cmp-size").click()
    el("#cmp-clear").click()
    target.press("Enter")
    target.press("Shift+ArrowDown")
    expect(el("#cmp-position")).to_have_text("距左 50% · 距顶 60%")
    el("#cmp-note").fill("按钮不应遮挡金额")
    el("#d-evidence").fill("a" * 2000)
    el("#cmp-append").click()
    expect(el("#cmp-message")).to_contain_text("超过")
    el("#d-evidence").fill("现有依据")
    el("#cmp-append").click()
    text = el("#d-evidence").input_value()
    assert all(v in text for v in ("现有依据", "<b>稿.png", "新版.png", "50%", "60%", "按钮不应遮挡金额"))
    page.set_viewport_size({"width": 360, "height": 740})
    el("#cmp-size").click()
    assert el("#body").evaluate("body => body.scrollWidth <= body.clientWidth")
    target.click()
    el("#cmp-actual .cmp-remove").click()
    expect(target).to_be_hidden()
    expect(el("#cmp-target span")).to_have_count(0)
    assert not posts, posts
    el("#d-by").fill("林晨")
    el("#d-actual").fill("确认按钮挡住了金额")
    el("#d-changes").click()
    expect(el("dialog")).to_be_hidden()
    assert len(posts) == 1 and "data:image" not in posts[0]
    state = iteration.load(root)
    row = iteration.overview(state, iteration.plan(root, state))["delivery"]["rows"][0]
    assert row["evidence"] == text and row["status"] == "changes"
    assert not errors, errors


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        root = Path(tmp)
        project.install(root, [])
        s = iteration.start(root, "核对计费页", [], [], ["金额不被遮挡"], acceptance=True)
        p = iteration.plan(root, s)
        iteration.record(s, p, "build", "dev", "修改按钮位置")
        for role in p["reviews"]:
            iteration.record(s, p, role, "reviewer", "已检查按钮位置", p["candidate"])
        iteration.verify(root, s, "unit", [sys.executable, "-B", "-c", "assert True"], 15)
        browser = api.chromium.launch(executable_path=shutil.which("chromium"))
        with dashboard.server(root, 0) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                exercise(browser.new_page(), root, "http://" + server.address)
            finally:
                browser.close()
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
