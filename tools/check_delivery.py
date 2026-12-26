"""Browser regression for an existing deliverable and a disconnected customer."""

import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repo_agency import dashboard, iteration, project  # noqa: E402


def exercise(page, root, destination):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(12000)
    page.locator("#existingWork").click()
    page.locator("#materialFiles").set_input_files(
        {
            "name": "requirement.md",
            "mimeType": "text/markdown",
            "buffer": "# 本月差价核对\n## 验收条件\n- 升级当天计费\n## 待确认问题\n- 问：月末怎么算？\n".encode(),
        }
    )
    expect(page.locator("#request")).to_have_value("本月差价核对")
    page.locator("#answer-0").fill("月末当天升级只算一天")
    page.locator("#existingBy").fill("dev")
    page.locator("#existingNote").fill("核对内部计费文件 billing.py")
    page.locator("#preview").click()
    expect(page.locator("#back")).to_be_visible()
    page.locator("#create").click()
    page.locator("#seeProgress").click()
    s = iteration.load(root)
    assert s["criteria"] == ["升级当天计费", "月末当天升级只算一天"]
    p = iteration.plan(root, s)
    assert iteration.overview(s, p)["phase"] == "review"
    for r in p["reviews"]:
        iteration.record(s, p, r, "independent", "核对 6 月 21 日和 30 日的差价", p["candidate"])
    iteration.verify(
        root,
        s,
        "date",
        [sys.executable, "-B", "-c", "from billing import days; assert days(21)==10 and days(30)==1"],
        20,
    )
    assert iteration.overview(s, p)["phase"] == "acceptance"
    page.reload()
    page.locator('nav [data-page="delivery"]').click()
    expect(page.locator("#d-item-2")).to_be_visible()

    def check(index):
        page.locator(f"#d-item-{index}").click()
        page.locator("#d-by").fill("林晨")
        page.locator("#d-actual").fill("包含升级日，符合预期")
        page.locator("#d-evidence").fill("内部依据 secret-log-25")
        page.locator("#d-pass").click()
        expect(page.locator("dialog")).not_to_be_visible()

    check(1)
    check(2)
    page.locator('[data-deliver="share"]').click()
    page.locator("#d-title").fill("订阅升级 </script><b>样例</b>")
    page.locator(".d-choice input").first.check()
    page.locator("#d-result-1").fill("6 月 21 日至月底，共 10 天。")
    page.locator("#d-preview").click()
    page.locator("#d-edit").click()
    expect(page.locator("#d-result-1")).to_have_value("6 月 21 日至月底，共 10 天。")
    page.locator("#d-preview").click()
    with page.expect_download() as download:
        page.locator("#d-download").click()
    packet = destination / "customer.html"
    download.value.save_as(packet)
    raw = packet.read_text(encoding="utf-8")
    assert all(
        v not in raw
        for v in ["林晨", "secret-log-25", "billing.py", "月末当天升级只算一天", "</script><b>"]
    )
    customer = page.context.new_page()
    customer.on("pageerror", lambda exc: errors.append(str(exc)))
    customer.set_viewport_size({"width": 360, "height": 780})
    customer.set_content(raw)
    expect(customer.locator("h1")).to_have_text("订阅升级 </script><b>样例</b>")
    assert customer.evaluate("document.documentElement.scrollWidth <= innerWidth")
    customer.locator('input[value="changes"]').check()
    customer.locator("#save").click()
    expect(customer.locator("#result")).to_contain_text("请说明")
    customer.locator("textarea").fill("请补充实际扣款的例子")
    with customer.expect_download() as download:
        customer.locator("#save").click()
    reply = destination / "feedback.json"
    download.value.save_as(reply)
    customer.close()
    assert len(json.loads(reply.read_text(encoding="utf-8"))["items"]) == 1
    page.locator('[data-deliver="import"]').click()
    page.locator("#d-feedback").set_input_files(str(reply))
    page.locator("#d-import").click()
    expect(page.locator("#d-item-1")).to_contain_text("需调整")
    expect(page.locator("#finish")).to_have_count(0)
    assert "请补充实际扣款" not in iteration.handoff(
        iteration.load(root), iteration.plan(root, iteration.load(root))
    )
    check(1)
    expect(page.locator("#finish")).to_be_visible()
    assert not errors, errors


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        root = Path(tmp) / "订阅服务"
        root.mkdir()
        (root / "billing.py").write_text("def days(start): return 31-start\n", encoding="utf-8")
        project.install(root, [])
        browser = api.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_context(viewport={"width": 1280, "height": 850}).new_page()
        with dashboard.server(root, 0) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                page.goto("http://" + server.address)
                exercise(page, root, Path(tmp))
            finally:
                browser.close()
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
