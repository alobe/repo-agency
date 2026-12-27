"""Exercise the team UI over HTTP with separate browser contexts and real app checks.

The fixture supplies local implementation and independent review reports. No model
service is called. Set RA_SHOTS to a directory for screenshots of the sample project.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from repo_agency import hub, iteration as it, project, scheduling, team  # noqa: E402


def control(page, action, key=None):
    query = f'[data-act="{action}"]'
    if key is not None:
        query += f'[data-id="{key}"]'
    return page.locator(query)


def click(page, action, key=None):
    control(page, action, key).click()


def tab(page, key):
    page.locator(f'nav [data-id="{key}"]').click()


def submit(page, action, key=None):
    click(page, action, key)
    expect(page.locator("dialog")).not_to_be_visible()


def shot(page, name):
    target = os.environ.get("RA_SHOTS")
    if not target:
        return
    expect(page.locator("#notice")).not_to_be_visible(timeout=6500)
    dest = Path(target)
    dest.mkdir(exist_ok=True, parents=True)
    page.screenshot(
        path=dest / f"hub-{name}.png",
        full_page=not page.locator("dialog").is_visible(),
        animations="disabled",
    )


def refresh(page, section="work"):
    page.reload()
    expect(page.locator("#user")).not_to_be_empty()
    if section == "client":
        return
    if "项目负责人" in page.locator("#user").inner_text():
        expect(control(page, "project")).to_have_count(2)
        control(page, "project").filter(has_text="订阅服务").click()
    expect(page.locator("h1")).to_have_text("订阅服务")
    if section != "work":
        tab(page, section)


def create_members(browser, server, errors):
    def join(link, name, width=1280):
        page = browser.new_context(viewport={"width": width, "height": 920}, locale="zh-CN").new_page()
        page.set_default_timeout(12000)
        page.on("pageerror", lambda e: errors.append(f"{name} · {e}"))
        page.goto(link)
        expect(page.locator("#user")).to_contain_text(name)
        assert "#join=" not in page.url
        return page

    owner = join(server.hub.invite("owner"), "项目负责人")
    refresh(owner, "team")
    users = {"owner": owner}
    for role, name in [
        ("product", "乔言"),
        ("dev", "胡锋"),
        ("qa", "张慧"),
        ("design", "于冉"),
        ("client", "客户甲"),
    ]:
        click(owner, "invite")
        owner.locator("#name").fill(name)
        owner.locator("#role").select_option(role)
        click(owner, "add")
        link = owner.locator("#link").input_value()
        expect(control(owner, "manage").filter(has_text=name)).to_be_visible()
        submit(owner, "close")
        users[role] = join(link, name, 390 if role == "client" else 1280)
        if role == "client":
            expect(users[role].locator("#page")).to_contain_text("暂无可验收")
            expect(users[role].locator("nav")).to_have_count(0)
            duplicate = browser.new_page()
            duplicate.goto(link)
            expect(duplicate.locator("#page")).to_contain_text("失效")
            duplicate.close()
        else:
            expect(users[role].locator("h1")).to_have_text("订阅服务")
            expect(control(users[role], "invite")).to_have_count(0)
        click(owner, "assign", role)
        owner.locator("#to").select_option(
            value=owner.locator("#to option").filter(has_text=name).get_attribute("value")
        )
        submit(owner, "assignSave", role)
        expect(control(owner, "assign", role)).to_contain_text(name)
    for key, role, name in [("peer", "product", "产品乙"), ("alternate", "client", "客户乙")]:
        click(owner, "invite")
        owner.locator("#name").fill(name)
        owner.locator("#role").select_option(role)
        click(owner, "add")
        link = owner.locator("#link").input_value()
        submit(owner, "close")
        users[key] = join(link, name, 390 if role == "client" else 1280)
    tab(owner, "events")
    click(owner, "comment")
    owner.locator("#to").select_option(
        value=owner.locator("#to option").filter(has_text="张慧").get_attribute("value")
    )
    owner.locator("#body").fill("请重点核对月末当天的费用。")
    submit(owner, "post")
    qa = users["qa"]
    refresh(qa, "events")
    expect(qa.locator("#page")).to_contain_text("请重点核对月末当天的费用")
    click(qa, "seen")
    expect(control(qa, "seen")).to_have_count(0)
    return users


def decide(root, users, rule):
    product, dev = users["product"], users["dev"]
    first = rule == "same_day"
    refresh(product)
    if first:
        click(product, "new")
        product.locator("#uploads").set_input_files([root / "需求单.md", root / "报价表.csv"])
        click(product, "prepare")
        expect(product.locator("#request")).to_have_value("订阅升级按剩余天数补差价")
        expect(product.locator("#require")).to_be_checked()
        expect(product.locator(".rq-choice")).to_have_count(2)
        click(product, "approve")
        expect(product.locator("#error")).to_contain_text("请先确认")
        assert not (root / it.ACTIVE).exists()
        submit(product, "draftSave")
        peer = users["peer"]
        refresh(peer)
        expect(control(peer, "new")).to_have_count(0)
        click(peer, "draft")
        for action in ("draftSave", "edit", "approve", "start"):
            expect(control(peer, action)).to_have_count(0)
        submit(peer, "close")
        refresh(dev)
        click(dev, "draft")
        expect(control(dev, "plan")).to_have_count(0)
        submit(dev, "close")
    else:
        click(product, "revise")
        product.locator("#body").fill("客户确认报价按次日起算，请重算升级差价。")
        submit(product, "change")
        refresh(users["client"], "client")
        expect(users["client"].locator("#page")).to_contain_text("暂无可验收")
    click(product, "draft")
    expect(product.locator("#form")).to_contain_text("报价表.csv")
    product.locator(f'.rq-choice input[value="{rule}"]').check()
    if first:
        shot(product, "decision")
    submit(product, "approve")
    expect(control(product, "draft")).to_contain_text("规则已确认")
    refresh(dev)
    click(dev, "draft")
    dev.locator("#paths").fill("policy.txt\nindex.html")
    click(dev, "plan")
    expect(dev.locator("#form")).to_contain_text("30 元" if first else "27 元")
    expect(dev.locator("#form")).to_contain_text("需客户确认")
    if first:
        shot(dev, "plan")
    submit(dev, "start")
    expect(control(dev, "sources")).to_be_visible()
    s = it.load(root)
    assert s["delivery"]["require_customer"] and not s.get("preview")
    assert s["requirements"]["decisions"][0]["answer"] == rule
    assert not s["delivery"].get("records")


def implement(root, rule):
    with project.lock(root):
        subprocess.run([sys.executable, "-B", "set_policy.py", rule], cwd=root, check=True)
        s = it.load(root)
        while True:
            plan = it.plan(root, s)
            ready = [k for k, v in plan["task_status"].items() if v in ("ready", "stale")]
            if not ready:
                break
            team.record(s, plan, ready[0], "胡锋", "已重算天数并更新日期试算", plan["candidate"])
        team.finalize(root, s)
        plan = it.plan(root, s)
        assert it.overview(s, plan)["phase"] == "review"
        for role in plan["reviews"]:
            it.record(s, plan, role, "评审夹具", "核对两个升级日期的计费边界", plan["candidate"])
        result = it.verify(root, s, "billing", [sys.executable, "-B", "verify.py"], 20)
        assert result["outcome"] == "pass"
        return plan["candidate"]


def preview(page, day, amount):
    frame = page.frame_locator('iframe[title="交付预览"]')
    frame.locator("#day").select_option(str(day))
    expect(frame.locator("#due")).to_have_text(f"{amount} 元")
    expect(frame.locator("#days")).to_have_text(f"{amount // 3} 天")
    assert frame.locator("body").evaluate("node => node.scrollWidth <= innerWidth")
    return frame.locator("main")


def review_design(users, amounts):
    owner, designer = users["owner"], users["design"]
    refresh(owner)
    click(owner, "preview")
    owner.locator("#source").select_option("previous.html")
    click(owner, "bind")
    expect(owner.locator("#error")).to_contain_text("index.html")
    owner.locator("#source").select_option("index.html")
    submit(owner, "bind")
    preview(owner, 21, amounts[0])
    refresh(designer, "design")
    if amounts[0] == 30:
        # Render both states of the actual sample as review inputs. Their text
        # lengths differ, while the amount should stay aligned across dates.
        images = [preview(designer, day, n).screenshot() for day, n in zip((21, 30), amounts)]
        assert images[0] != images[1]
        click(designer, "design")
        for key, image in zip(("base", "result"), images):
            designer.locator("#" + key).set_input_files(
                {"name": f"{key}.png", "mimeType": "image/png", "buffer": image}
            )
        expect(designer.locator(".picture img")).to_have_count(2)
        designer.locator(".picture").last.click()
        designer.locator(".picture").last.press("ArrowRight")
        expect(designer.locator(".picture i")).to_have_count(2)
        designer.locator("#body").fill("切换到月末时，检查金额和单位的对齐。")
        submit(designer, "newImage")
        refresh(designer, "design")
    expect(control(designer, "images")).to_contain_text("待复核")
    expect(designer.locator(".title")).to_contain_text("设计复核")
    preview(designer, 30, amounts[1])
    click(designer, "images")
    expect(designer.locator(".picture i")).to_have_count(2)
    expect(designer.locator("#position")).to_contain_text("%")
    designer.locator("#body").fill("已核对月末试算的金额与单位对齐")
    if amounts[0] == 30:
        shot(designer, "design")
    click(designer, "resolve")
    expect(control(designer, "images")).to_contain_text("已复核")


def verify_refresh(page, index, *, interrupt):
    """Hold the read after a real write, with no sleeps or duplicate submissions."""
    writes, observed = [], []

    def handle(route):
        request = route.request.post_data_json
        if request["op"] == "verify":
            writes.append(request["index"])
        if request["op"] == "view" and writes and not observed:
            dialog = page.locator("dialog")
            pending = dialog.is_visible()
            page.keyboard.press("Escape")
            observed.append(
                (
                    pending,
                    dialog.is_visible(),
                    dialog.get_attribute("aria-busy"),
                    page.locator("#actual").is_disabled(),
                )
            )
            if interrupt:
                route.fulfill(status=503, json={"error": "受控的刷新中断"})
                return
        route.continue_()

    page.route("**/api", handle)
    try:
        submit(page, "pass", index)
        if interrupt:
            expect(page.locator("#page")).to_contain_text("已保存")
            expect(control(page, "verify")).to_have_count(0)
            click(page, "refresh")
        expect(control(page, "verify", index)).to_contain_text("通过")
        assert writes == [index], writes
        assert observed == [(True, True, "true", True)], observed
    finally:
        page.unroute("**/api", handle)


def accept(page, amounts, *, mismatch=False):
    refresh(page, "review")
    for index, amount in enumerate(amounts, 1):
        control_row = control(page, "verify", index)
        expect(control_row).to_contain_text(f"实测 {amount} 元")
        control_row.click()
        expect(page.locator("#actual")).to_have_value(f"{amount} 元")
        page.locator("#evidence").fill(f"内部核对 · 6 月 {21 if index == 1 else 30} 日账单")
        if mismatch and index == 1:
            page.locator("#actual").fill("27 元")
            click(page, "pass", index)
            expect(page.locator("#error")).not_to_be_empty()
            expect(page.locator("#page")).to_contain_text("逐条验收 · 0 / 2")
            page.locator("#actual").fill("30 元")
        if mismatch:
            verify_refresh(page, index, interrupt=index == 1)
        else:
            submit(page, "pass", index)
        expect(control_row).to_contain_text("通过")
    expect(control(page, "finish")).to_have_count(0)


def publish(users, amounts, candidate):
    owner, client = users["owner"], users["client"]
    refresh(owner, "review")
    expect(control(owner, "finish")).to_have_count(0)
    expect(owner.locator(".title")).to_contain_text("客户确认")
    if amounts[0] == 30:
        shot(owner, "verification")
        click(owner, "preview")
        owner.locator("#source").select_option("previous.html")
        click(owner, "bind")
        expect(owner.locator("#error")).to_contain_text("index.html")
        shot(owner, "blocked-switch")
        owner.keyboard.press("Escape")
        expect(owner.locator("dialog")).not_to_be_visible()
        preview(owner, 21, 30)
        refresh(client, "client")
        expect(client.locator("iframe")).to_have_count(0)
    click(owner, "publish")
    owner.locator("#name").fill("订阅升级试算")
    for i, v in enumerate(amounts, 1):
        expect(owner.locator(f"#out{i}")).to_have_value(f"{v} 元")
    if amounts[0] == 30:
        owner.locator("#out1").fill("27 元")
        click(owner, "proof")
        click(owner, "send")
        expect(owner.locator("#error")).not_to_be_empty()
        click(owner, "backProof")
        owner.locator("#out1").fill("30 元")
    click(owner, "proof")
    submit(owner, "send")
    expect(owner.locator("#page")).to_contain_text("等待反馈")
    # Keep the original customer tab open. Delivery must arrive without reloading.
    client.bring_to_front()
    expect(client.locator(".title")).to_contain_text(candidate[:9], timeout=15000)
    expect(client.locator("nav")).to_have_count(0)
    assert not any(
        value in client.locator("body").inner_text() for value in ("报价表.csv", "内部核对", "乔言", "胡锋")
    )
    assert client.evaluate("document.documentElement.scrollWidth <= innerWidth")
    preview(client, 30, amounts[1])
    preview(client, 21, amounts[0])
    if amounts[0] == 27:
        shot(client, "client")


def respond(page, reject):
    choice = "changes" if reject else "pass"
    page.locator(f'input[name="cl0"][value="{choice}"]').check()
    page.locator('input[name="cl1"][value="pass"]').check()
    if reject:
        click(page, "reply")
        expect(page.locator("#notice")).to_contain_text("退回原因")
        page.locator("#c0").fill("报价约定从次日开始计费，请调整。")
    click(page, "reply")
    expect(page.locator(".title")).to_contain_text("意见已送达")
    expect(control(page, "reply")).to_have_count(0)


def verify_cost_display(root, users):
    # A fixture provides price samples. N05R separately checks actor attribution in the live relay.
    owner, dev = users["owner"], users["dev"]
    actor = dev.evaluate("room.me")
    entry = dict(
        role="tester",
        runtime="native",
        model="",
        status="success",
        tokens=20,
        estimated=True,
        cost_estimated=False,
        duration_ms=14,
        jobs=1,
    )
    rows = [
        dict(entry, actor="owner", cost_usd=1),
        dict(entry, actor=actor, cost_usd=2),
        dict(entry, cost_usd=None),
    ]
    name = f"{scheduling.USAGE}/{it.load(root)['id']}.json"
    project.write(root, name, project.encode(rows))
    refresh(owner)
    panel = owner.locator("section.panel").filter(has_text="本轮用量")
    expect(panel.locator(".line").filter(has_text="项目负责人")).to_contain_text("$1")
    expect(panel.locator(".line").filter(has_text="胡锋")).to_contain_text("$2")
    expect(panel.locator(".line").filter(has_text="未归属")).to_contain_text("费用不全")
    expect(panel).not_to_contain_text("$0")
    refresh(dev)
    expect(dev.locator("#page")).not_to_contain_text("本轮用量")
    assert not dev.evaluate("'usage' in room")
    shot(owner, "usage")


def transfer_ticket(users, candidate):
    owner, original, alternate = users["owner"], users["client"], users["alternate"]
    refresh(alternate, "client")
    expect(alternate.locator("iframe")).to_have_count(0)
    expect(control(owner, "withdraw")).to_have_count(1)
    tab(owner, "team")
    expect(control(owner, "assign", "client")).to_have_count(0)
    expect(owner.locator(".line").filter(has_text="当前签收人")).to_contain_text("客户甲")
    tab(owner, "review")
    click(owner, "withdraw")
    submit(owner, "withdrawNow")
    expect(control(owner, "finish")).to_have_count(0)
    expect(original.locator("#page")).to_contain_text("暂无可验收", timeout=15000)
    expect(control(original, "reply")).to_have_count(0)
    tab(owner, "team")
    click(owner, "assign", "client")
    owner.locator("#to").select_option(
        value=owner.locator("#to option").filter(has_text="客户乙").get_attribute("value")
    )
    submit(owner, "assignSave", "client")
    users["client"] = alternate
    publish(users, (27, 0), candidate)
    refresh(original, "client")
    expect(original.locator("iframe")).to_have_count(0)


def revise_manual(root, users):
    product, owner = users["product"], users["owner"]
    refresh(product)
    click(product, "new")
    product.locator("#request").fill("修改登录入口")
    product.locator("#criteria").fill("只能使用密码登录")
    product.locator(".rq-add").click()
    product.locator(".rq-title").fill("允许哪种凭证？")
    product.locator(".rq-write").fill("只能用验证码登录")
    # Recompute references after typing a new criterion.
    click(product, "prepare")
    expect(product.locator(".rq-ref")).to_have_count(1)
    product.locator(".rq-refs summary").click()
    product.locator(".rq-ref").check()
    submit(product, "approve")
    refresh(owner)
    click(owner, "draft")
    owner.locator("#paths").fill("access.py")
    click(owner, "plan")
    submit(owner, "start")
    refresh(product)
    click(product, "revise")
    product.locator("#body").fill("调整按钮文案")
    submit(product, "change")
    refresh(product)
    click(product, "draft")
    expect(product.locator(".rq-question")).to_contain_text("允许哪种凭证")
    expect(product.locator(".rq-write")).to_have_value("")
    expect(product.locator(".rq-optional, .rq-remove")).to_have_count(0)
    expect(product.locator(".rq-ref")).to_be_checked()
    expect(product.locator(".rq-ref")).to_be_disabled()
    click(product, "approve")
    expect(product.locator("#error")).to_contain_text("请先确认")
    product.locator(".rq-write").fill("只用通行密钥登录")
    submit(product, "approve")
    refresh(owner)
    click(owner, "draft")
    expect(owner.locator("#form")).to_contain_text("只用通行密钥登录")
    expect(owner.locator("#form")).not_to_contain_text("只能使用密码登录")
    assert it.load(root)["closed"] == "abandoned"


def verify_archive(page, candidate, *, client):
    refresh(page, "client" if client else "work")
    expect(page.locator(".title")).to_contain_text("已归档")
    expect(page.locator(".title")).to_contain_text(candidate[:9])
    expect(control(page, "reply")).to_have_count(0)
    preview(page, 30, 0)
    preview(page, 21, 27)


def exercise(browser, server, root):
    errors = []
    users = create_members(browser, server, errors)
    owner = users["owner"]
    decide(root, users, "same_day")
    verify_cost_display(root, users)
    original = implement(root, "same_day")
    review_design(users, (30, 3))
    accept(users["qa"], (30, 3), mismatch=True)
    publish(users, (30, 3), original)
    respond(users["client"], True)
    refresh(owner, "review")
    expect(owner.locator("#page")).to_contain_text("报价约定从次日开始计费")
    expect(control(owner, "finish")).to_have_count(0)
    accept(users["qa"], (30, 3))
    refresh(owner, "review")
    expect(control(owner, "publish")).to_have_count(0)
    expect(control(owner, "finish")).to_have_count(0)
    decide(root, users, "next_day")
    revised = implement(root, "next_day")
    assert original != revised
    review_design(users, (27, 0))
    accept(users["qa"], (27, 0))
    publish(users, (27, 0), revised)
    transfer_ticket(users, revised)
    respond(users["client"], False)
    refresh(owner, "review")
    expect(owner.locator("#page")).to_contain_text("本版验收条件已全部确认")
    click(owner, "finish")
    submit(owner, "archive")
    expect(owner.locator(".title")).to_contain_text("已归档")
    verify_archive(users["client"], revised, client=True)
    verify_archive(owner, revised, client=False)
    shot(owner, "archived")
    tab(owner, "team")
    control(owner, "manage").filter(has_text="胡锋").click()
    submit(owner, "revoke")
    expect(control(owner, "manage").filter(has_text="胡锋")).to_have_count(0)
    # The next live refresh invalidates the context and clears its local session.
    dev = users["dev"]
    dev.bring_to_front()
    expect(dev.locator("#page")).to_contain_text("失效", timeout=15000)
    expect(dev.locator("nav")).to_have_count(0)
    expect(dev.locator("#user")).to_be_empty()
    dev.reload()
    expect(dev.locator("#page")).to_contain_text("邀请链接")
    expect(dev.locator("nav")).to_have_count(0)
    result = it.load(root)["result"]
    assert result["delivery"]["customer_approved"] and result["candidate"] == revised
    revise_manual(root, users)
    assert not errors, errors
    print("Eight browser identities. Customer rejected 30/3, confirmed 27/0 on the revised app. Archived.")


if __name__ == "__main__":
    expect.set_options(timeout=10000)
    with TemporaryDirectory() as tmp, sync_playwright() as api:
        root = Path(tmp).resolve() / "订阅服务"
        shutil.copytree(REPO / "examples" / "subscription", root)
        old = subprocess.check_output(
            [sys.executable, "-B", "-c", 'import set_policy; print(set_policy.render("next_day"), end="")'],
            cwd=root,
        )
        (root / "previous.html").write_bytes(old)
        other = root.with_name("订单服务")
        other.mkdir()
        for path in (root, other):
            project.install(path, [])
        with hub.server([root, other]) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            browser = api.chromium.launch(executable_path=shutil.which("chromium"))
            try:
                exercise(browser, server, root)
            finally:
                browser.close()
                server.shutdown()
                thread.join()
