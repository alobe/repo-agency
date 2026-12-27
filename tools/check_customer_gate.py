"""Check the browser paths from a real downloaded brief and from late feedback."""

import json
import shutil
import sys
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from repo_agency import backlog, dashboard, iteration as it, project  # noqa: E402
from tests.test_backlog_git import GitPoolTests  # noqa: E402
from tests.test_customer_gate import close, complete, record, reply, share  # noqa: E402


@contextmanager
def workbench(browser, root):
    errors = []
    page = browser.new_page(viewport={"width": 1140, "height": 850})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(10000)
    with dashboard.server(root, 0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            page.goto("http://" + server.address)
            yield page
            assert not errors, errors
        finally:
            page.close()
            server.shutdown()
            thread.join()


def from_brief(browser, tmp):
    site = browser.new_page(viewport={"width": 390, "height": 840})
    handler = partial(SimpleHTTPRequestHandler, directory=REPO / "website")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            site.goto(f"http://127.0.0.1:{server.server_port}/")
        finally:
            server.shutdown()
            thread.join()
    assert site.evaluate("document.documentElement.scrollWidth <= innerWidth")
    site.locator("#intake-source").fill(
        "小林：订阅升级按剩余天数补差价。\n客户：6 月 21 日升级按十天，算 30 元；30 号只算一天，收 3 元。\n产品：降级能退吗？"
    )
    site.locator("#intake-fill").click()
    checks = site.locator("#intake-checks").input_value().splitlines()
    assert len(checks) == 2 and "30 元" in checks[0] and "3 元" in checks[1], checks
    expect(site.locator("#intake-questions")).to_have_value("降级能退吗？")
    # Exercise the same download/import path with a 13th decision, beyond the old cap.
    site.locator("#intake-goal").fill("完善发票明细")
    site.locator("#intake-checks").fill("发票展示抬头")
    site.locator("#intake-questions").fill("\n".join(f"展示字段 {i} 吗？" for i in range(13)))
    with site.expect_download() as exported:
        site.locator("#intake-download").click()
    brief = tmp / "brief.md"
    exported.value.save_as(brief)
    site.close()
    root = tmp / "receipt"
    root.mkdir()
    (root / "source.py").write_text("x = 1\n")
    project.install(root, [])
    with workbench(browser, root) as page:
        page.locator("#first").click()
        page.locator("#materialFiles").set_input_files(str(brief))
        expect(page.locator("#answer-12")).to_be_visible()
        page.locator("#answer-12").fill("展示字段 12")
        page.locator("#requireCustomer").check()
        expect(page.locator("#acceptance")).to_be_checked()
        expect(page.locator("#acceptance")).to_be_disabled()
        # A second file repeats the question. Keep the answer and both source locations.
        page.locator("#materialFiles").set_input_files(
            {
                "name": "second.md",
                "mimeType": "text/markdown",
                "buffer": "- 问：展示字段 12 吗？\n".encode(),
            }
        )
        expect(page.locator(".rq-source").last).to_contain_text("second.md")
        expect(page.locator(".rq-item")).to_have_count(13)
        expect(page.locator("#answer-12")).to_have_value("展示字段 12")
        page.locator("#requireCustomer").uncheck()
        expect(page.locator("#acceptance")).to_be_enabled()
        page.locator("#requireCustomer").check()
        for i in range(12):
            page.locator(f"#answer-{i}").fill(f"展示字段 {i}")
        page.locator("#preview").click()
        page.locator("#back").click()
        expect(page.locator("#answer-12")).to_have_value("展示字段 12")
        page.locator("#preview").click()
        page.locator("#create").click()
        page.locator("#seeProgress").click()
        state = it.load(root)
        assert state["delivery"]["require_customer"] is True
        assert len(state["requirements"]["decisions"]) == 13
        assert state["criteria"] == ["发票展示抬头", *[f"展示字段 {i}" for i in range(13)]]


def from_history(browser):
    repo = GitPoolTests()
    repo.setUp()
    try:
        root = repo.root
        it.start(root, "Receipt", [], [], ["Title"], acceptance=True)
        complete(root)
        record(root)
        packet = share(root, 1)
        close(root)
        it.start(root, "Unrelated", [], [], [])
        with workbench(browser, root) as page:
            page.locator('nav [data-page="delivery"]').click()
            page.locator('[data-deliver="import"]').click()
            page.locator("#d-feedback").set_input_files(
                {
                    "name": "feedback.json",
                    "mimeType": "application/json",
                    "buffer": json.dumps(reply(packet, "changes")).encode(),
                }
            )
            page.locator("#d-import").click()
            page.locator("#d-follow").click()
            expect(page.locator("#st-acceptance")).to_be_checked()
            expect(page.locator("#st-acceptance")).to_be_disabled()
            page.locator("#st-requireCustomer").check()
            page.locator("#st-paths").fill("source.py")
            page.locator("#ops").get_by_role("button", name="加入", exact=True).click()
            expect(page.locator("dialog")).not_to_be_visible()
        (item,) = backlog.model(root)["items"]
        assert item["acceptance"] and item["require_customer"]
        child = repo.call("start", item["id"])
        state = it.load(Path(child["workspace"]))
        assert state["delivery"]["require_customer"] is True and state["criteria"] == ["Title"]
        assert it.load(root)["request"] == "Unrelated"
    finally:
        repo.doCleanups()


if __name__ == "__main__":
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        browser = api.chromium.launch(executable_path=shutil.which("chromium"))
        try:
            from_brief(browser, Path(tmp))
            from_history(browser)
        finally:
            browser.close()
