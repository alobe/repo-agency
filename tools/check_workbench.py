"""Browser regressions using a disposable local project. See CONTRIBUTING.md."""

import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from repo_agency import dashboard, iteration, project  # noqa: E402


def verify_brief(root):
    state = iteration.load(root)
    assert len(state["requirements"]["original"]) == 7
    assert len(state["criteria"]) == 10
    assert [row["value"] for row in state["requirements"]["specs"]] == [
        "32.26",
        "199",
        "100",
        "3.23",
        "50",
        "48.28",
    ]


def verify_removal(page, sample):
    # Folder order depends on the OS. Removing the PRD must drop its suggestions,
    # while removing only the prototype must leave all seven criteria intact.
    criteria = page.locator("#criteria")
    original = criteria.input_value()
    assert len(original.splitlines()) == 7
    request = page.locator("#request")
    share = page.locator("#shareMaterials")
    expect(share).not_to_be_checked()
    share.check()
    request.fill("统计租户席位")
    page.get_by_role("button", name="移除 requirements/需求PRD.md", exact=True).click()
    expect(page.locator(".material-row")).to_have_count(2)
    expect(share).not_to_be_checked()
    expect(request).to_have_value("统计租户席位")
    expect(criteria).to_have_value("")
    page.locator("#materialFiles").set_input_files(str(sample / "需求PRD.md"))
    expect(page.locator(".material-row")).to_have_count(3)
    expect(criteria).to_have_value(original)
    expect(share).not_to_be_checked()
    share.check()
    page.get_by_role("button", name="移除 requirements/升级原型.html", exact=True).click()
    expect(page.locator(".material-row")).to_have_count(2)
    expect(share).not_to_be_checked()
    expect(request).to_have_value("统计租户席位")
    expect(criteria).to_have_value(original)


def check(page, root):
    def dismiss():
        page.keyboard.press("Escape")
        expect(page.locator("dialog")).not_to_be_visible()

    dialog = page.locator("dialog")
    expect(dialog).to_have_count(1)
    page.locator("#first").click()
    request = page.locator("#request")
    expect(request).to_be_focused()
    sample = Path(__file__).resolve().parents[1] / "examples/requirements"
    page.locator("#materialFolder").set_input_files(str(sample))
    expect(page.locator(".material-row")).to_have_count(3)
    expect(request).to_have_value("订阅升级按剩余天数补差价")
    verify_removal(page, sample)
    page.locator(".d-advanced summary").first.click()
    page.locator("#paths").fill("billing.py")
    page.locator("#preview").click()
    expect(page.locator("#back")).to_be_visible()
    expect(page.locator("dialog")).to_contain_text("剩余 14 天时，闰年 2 月补 48.28 元")
    page.locator("#back").click()
    expect(request).to_have_value("统计租户席位")
    page.locator("#preview").click()
    page.locator("#create").click()
    expect(page.locator("dialog #copyNow")).to_be_visible()
    verify_brief(root)
    dismiss()

    page.locator("#viewMaterials").click()
    expect(page.locator(".material-row")).to_have_count(2)
    dismiss()

    for width in (360, 1440):
        page.set_viewport_size({"width": width, "height": 830})
        pending = page.locator("#pending")
        pending.focus()
        bounds = pending.bounding_box()
        page.keyboard.press("Enter")
        expect(pending).to_be_focused()
        assert pending.bounding_box() == bounds
        page.locator("#all").click()
        row = page.locator(".tracker").first
        for edge in (4, row.bounding_box()["width"] - 4):
            row.click(position={"x": edge, "y": 20})
            expect(dialog).to_be_visible()
            dismiss()
            expect(row).to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    # Wait for the normal polling path so a lost focus on re-render is observable.
    event = page.locator(".timeline summary").first
    event.click()
    expect(event).to_be_focused()
    with page.expect_response(lambda r: r.url.endswith("/state")):
        (root / iteration.ACTIVE).touch()
    page.wait_for_function("() => !updating")
    expect(event).to_be_focused()
    expect(page.locator(".timeline details").first).to_have_attribute("open", "")

    page.locator("#tools-nav summary").click()
    page.locator('nav [data-page="agent"]').click()
    agent = page.locator(".st-role").first
    agent.locator("h3").click()
    expect(dialog.get_by_role("button", name="保存角色")).to_be_visible()
    dismiss()
    agent.get_by_role("button", name="停用", exact=True).click()
    expect(page.locator("#dtitle")).to_have_text("停用角色")
    dismiss()
    expect(agent.get_by_role("button", name="停用", exact=True)).to_be_visible()
    scope = page.locator("#st-scope")
    scope.select_option("writable")
    expect(page.locator("#st-count")).to_have_text("17 个角色")
    page.locator("#st-filter").fill("支付计费工程师")
    expect(agent.locator("h3")).to_contain_text("支付计费工程师")
    scope.select_option("readonly")
    expect(page.locator("#st-count")).to_have_text("0 个角色")
    page.locator("#st-filter").fill("")
    expect(page.locator("#st-count")).to_have_text("267 个角色")
    scope.select_option("all")


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as playwright:
        root = Path(tmp)
        (root / "billing.py").write_text("pass\n", encoding="utf-8")
        project.install(root, [])
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        with dashboard.server(root, 0) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                page.goto("http://" + server.address)
                check(page, root)
                assert not errors, errors
            finally:
                browser.close()
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
