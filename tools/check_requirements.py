"""Revisit the v2.5.0 two-file billing counterexample on an isolated live workbench."""

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

SOURCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SOURCE))

from repo_agency import dashboard, iteration as it, project, team  # noqa: E402

BRIEF = "# 订阅升级补差价\n## 验收条件\n- 6 月 21 日升级按当天起算，收 30 元\n## 待确认问题\n- 问：报价表写次日起算 27 元，到底按哪天收？\n"
CSV = "升级日期,计费起点,应收金额\n6 月 21 日,次日,27 元\n6 月 30 日,次日,0 元\n"


def check_choices(page, root):
    page.locator("#first").click()
    page.locator("#materialFiles").set_input_files(
        [
            dict(name="需求单.md", mimeType="text/markdown", buffer=BRIEF.encode()),
            dict(name="报价表.csv", mimeType="text/csv", buffer=CSV.encode()),
        ]
    )
    page.locator("#acceptance").check()
    same = page.locator('.rq-choice input[value="same_day"]')
    other = page.locator('.rq-choice input[value="next_day"]')
    expect(same).to_be_visible()
    expect(other).to_be_visible()
    page.locator("#preview").click()
    expect(page.locator("#feedback")).to_contain_text("确认")
    expect(page.locator("#create")).to_have_count(0)
    assert not (root / it.ACTIVE).exists()
    same.check()
    page.locator("#preview").click()
    expect(page.locator("#back")).to_be_visible()
    expect(page.locator("dialog")).to_contain_text("6 月 30 日应补 3 元")
    page.locator("#back").click()
    expect(same).to_be_checked()
    other.check()
    page.locator("#preview").click()
    expect(page.locator("#create")).to_be_visible()
    expect(page.locator("dialog")).to_contain_text("6 月 30 日应补 0 元")
    page.locator("#create").click()
    expect(page.locator("#seeProgress")).to_be_visible()
    state = it.load(root)
    p = it.plan(root, state)
    assert [x["value"] for x in state["requirements"]["specs"]] == ["27", "0"]
    assert len(state["criteria"]) == 2
    brief = team.brief(root, state, p, state["tasks"][0]["id"])
    assert "27 元" in brief and "收 30 元" not in brief and "到底按哪天收" not in brief


def check_mismatch(page, root):
    """Reproduce the old manual-pass and customer-copy loopholes with a real function."""
    s = it.start(root, "订阅升级", [], [], ["6 月 21 日升级应收 30 元"], acceptance=True)
    plan = it.plan(root, s)
    it.record(s, plan, "build", "吴浩", "实现计费函数 charge")
    for role in plan["reviews"]:
        it.record(s, plan, role, "梁静", "复查计费入口和返回类型", plan["candidate"])
    command = [sys.executable, "-B", "-c"]
    smoke = "from billing import charge; assert isinstance(charge(21),int)"
    assert it.verify(root, s, "smoke", [*command, smoke], 15)["outcome"] == "pass"
    actual = subprocess.check_output([*command, "from billing import charge; print(charge(21))"], cwd=root, text=True).strip()
    assert actual == "27"
    page.reload()
    page.locator('nav [data-page="delivery"]').click()
    page.locator("#d-item-1").click()
    expect(page.locator(".d-measured")).to_contain_text("30 CNY")
    expect(page.locator(".d-measured")).to_contain_text("等待项目检查")

    def fill():
        page.locator("#d-by").fill("章宜")
        page.locator("#d-actual").fill(f"6 月 21 日实际收取 {actual} 元")
        page.locator("#d-evidence").fill(f"调用 charge(21) 返回 {actual}")

    fill()
    page.locator("#d-changes").click()
    expect(page.locator("#d-item-1")).to_contain_text("需调整")
    before = (root / it.ACTIVE).read_bytes()
    page.locator("#d-item-1").click()
    fill()
    page.locator("#d-pass").click()
    expect(page.locator("#feedback")).to_contain_text("实测")
    expect(page.locator("#finish")).to_have_count(0)
    assert before == (root / it.ACTIVE).read_bytes()
    state = it.load(root)
    assert not it.overview(state, it.plan(root, state))["delivery"]["can_share"]
    report = smoke + ";import os,json;json.dump([dict(index=1,value=charge(21),unit='CNY')],open(os.environ['REPO_AGENCY_RESULTS'],'w'))"
    check = it.verify(root, state, "billing", [*command, report], 15)
    assert check["exit"] == 0 and check["outcome"] == "fail"
    page.reload()
    page.locator('nav [data-page="delivery"]').click()
    page.locator("#d-item-1").click()
    expect(page.locator(".d-measured")).to_contain_text("实测 27 CNY")
    expect(page.locator(".d-measured")).to_contain_text("不符")
    expect(page.locator("#finish")).to_have_count(0)


def check_preview(page, root):
    for policy, first, last in (("same_day", 30, 3), ("next_day", 27, 0)):
        subprocess.run([sys.executable, "-B", "set_policy.py", policy], cwd=root, check=True)
        subprocess.run([sys.executable, "-B", "verify.py"], cwd=root, check=True)
        page.set_content((root / "index.html").read_text(encoding="utf-8"))
        expect(page.locator("#due")).to_have_text(f"{first} 元")
        page.locator("#day").select_option("30")
        expect(page.locator("#due")).to_have_text(f"{last} 元")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")


def main():
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        browser = api.chromium.launch(executable_path=shutil.which("chromium"))
        errors = []
        for name, width, check in (
            ("mobile", 360, check_choices),
            ("desktop", 1180, check_choices),
            ("mismatch", 1180, check_mismatch),
        ):
            root = Path(tmp) / name
            root.mkdir()
            (root / "billing.py").write_text("def charge(day): return 3*(30-day)\n")
            project.install(root, [])
            with dashboard.server(root, 0) as server:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    page = browser.new_page(viewport={"width": width, "height": 820})
                    page.set_default_timeout(12000)
                    page.on("pageerror", lambda exc: errors.append(str(exc)))
                    page.goto("http://" + server.address)
                    check(page, root)
                    page.close()
                finally:
                    server.shutdown()
                    thread.join()
        sample = Path(tmp) / "试算"
        shutil.copytree(SOURCE / "examples" / "subscription", sample)
        page = browser.new_page(viewport={"width": 360, "height": 720})
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        check_preview(page, sample)
        browser.close()
        assert not errors, errors
        print("Unresolved requests blocked, 27/0 selected and 30/3 retired. Both previews verified. False passes rejected.")


if __name__ == "__main__":
    main()
