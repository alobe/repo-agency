"""Observe a trusted zipapp in a fresh interpreter. The parent owns the expected values.

SharedDelivery supplies synthetic identities and, except for N07, implementation
and review registrations. Project checks, authorization and persistence are real.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, redirect_stdout
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(APP), str(ROOT)]

from repo_agency import harness, iteration as it, materials, project, requirements, scheduling  # noqa: E402
from tests.test_hub import PIXEL, SharedDelivery  # noqa: E402


@contextmanager
def room():
    fixture = SharedDelivery()
    try:
        fixture.setUp()
        yield fixture
    finally:
        fixture.doCleanups()


def attempt(fn, reasons=None):
    try:
        fn()
    except PermissionError:
        return "forbidden"
    except ValueError as exc:
        if reasons:
            return next((value for word, value in reasons.items() if word in str(exc)), "other rejection")
        return "blocked"
    return "allowed"


def observations(allow, deny, recover):
    return {"allow": allow, "deny": deny, "recover": recover}


def _accept(t, amount):
    t.act(t.qa, "verify", index=1, actual=f"实收 {amount} 元", outcome="pass", evidence="21 日试算")


def _register(t, label):
    state = it.start(t.root, "核对升级费用", [], [], [label], acceptance=True)
    plan = it.plan(t.root, state)
    it.record(state, plan, "build", "fixture-dev", "计费函数就绪")
    for role in plan["reviews"]:
        it.record(state, plan, role, "fixture-reviewer", "核对函数输入", plan["candidate"])
    return state


def n01(rng, inputs):
    label = "使用微信或支付宝支付，6 月 21 日升级应收 30 元"
    value = rng.randint(11, 990)
    variants = [
        label,
        f"截至 6 月 21 日，升级应收 {value} 元",
        f"应补 {value} 元，汇总至月底",
        f"Card or bank transfer, charge {value} USD",
    ]
    inputs.update(statements=variants, day=21, actual=27)
    specs = [requirements.resolve("核对", [s])[1].get("specs", []) for s in variants]
    try:
        interval = requirements.resolve("价格", ["预计 20 至 30 元"])[1].get("specs", [])
        interval_ok = not any(spec["op"] == "=" for spec in interval)
    except ValueError as exc:
        interval_ok = "区间" in str(exc)
    allow = {
        "single_amount": all(
            len(s) == 1 and s[0]["value"] == str(v) and s[0]["op"] == "="
            for s, v in zip(specs, [30, value, value, value])
        ),
        "units": sorted({row["unit"] for group in specs for row in group}),
        "range_is_not_equal": interval_ok,
    }
    with room() as t:
        state = _register(t, label)
        cmd = [
            sys.executable,
            "-B",
            "-c",
            "from billing import charge;print(charge(21,'next_day'));assert isinstance(charge(21,'next_day'),int)",
        ]
        charge = int(subprocess.check_output(cmd, cwd=t.root))
        assert charge == 27 and it.verify(t.root, state, "smoke", cmd, 20)["outcome"] == "pass"
        bad = attempt(lambda: _accept(t, charge), {"缺少匹配": "missing"})
        denied = dict(
            without_measurement=bad,
            passed=t.info()["delivery"]["passed"],
            archive=attempt(lambda: t.act(t.owner, "finish")) == "allowed",
        )
    with room() as t:
        state = _register(t, label)
        check = (
            "import json,os,pathlib;from billing import charge;"
            "p=os.environ.get('REPO_AGENCY_RESULTS');"
            "p and pathlib.Path(p).write_text(json.dumps([dict(index=1,value=charge(21),unit='CNY')]))"
        )
        result = it.verify(t.root, state, "billing", [sys.executable, "-B", "-c", check], 20)
        assert result["outcome"] == "pass"
        denied["different_amount"] = attempt(lambda: _accept(t, 27), {"必须与版本实测一致": "mismatch"})
        _accept(t, 30)
        t.act(t.owner, "finish")
        row = t.info()["delivery"]["rows"][0]
        return observations(
            allow,
            denied,
            dict(measured=(row.get("measurement") or {}).get("value"), status=it.load(t.root).get("closed")),
        )


def n02(rng, inputs):
    title = "升级当天账单通知失败应重试吗？"
    term = "升级当天必须发送账单通知"
    inputs.update(question=title, condition=term, question_number=13)
    with room() as t:
        with (t.root / "需求单.md").open("a", encoding="utf-8") as f:
            f.writelines(f"\n- 第{n}个附加问题？" for n in range(2, 13))
            f.write(f"\n- [关键] {title} | 重试 | 不重试\n")
        docs = materials.Batch().collect(t.root, ["需求单.md", "报价表.csv"], [])
        data = docs.suggest()
        criteria = data["criteria"] + [term]
        questions = requirements.suggest(data["title"], criteria, docs.files)
        q = next((q for q in questions if q["question"] == title), None)
        allow = dict(
            question_count=len(questions),
            sources_retained=bool(q and q["required"] and any("需求单.md" in src for src in q["sources"])),
            replaced=questions[0]["replaces"],
        )

        def start(decisions, persist):
            return it.start(
                t.root,
                data["title"],
                [],
                [],
                criteria,
                attachments=docs,
                decisions=decisions,
                persist=persist,
            )

        recover = {"independent_terms": True}
        for policy in ("same_day", "next_day"):
            decisions = [dict(id="billing-start", answer=policy)]
            if q:
                decisions.append(dict(id=q["id"], answer="重试"))
            s = start(decisions, False)
            recover[policy] = [r["value"] for r in s["requirements"]["specs"]]
            recover["independent_terms"] &= {term, "重试"} <= set(s["criteria"])
        deny = dict(
            reason=attempt(
                lambda: start([dict(id="billing-start", answer="next_day")], True), {title: "unanswered"}
            ),
            active=(t.root / it.ACTIVE).exists(),
        )
        return observations(allow, deny, recover)


def _started(t, policy):
    key = t.draft()
    t.begin(key, t.approve(key, policy))
    return t.implement(policy)


def _offer(t, values):
    items = [dict(index=i, text=f"升级试算 {i}", result=f"收取 {v} 元") for i, v in enumerate(values, 1)]
    t.act(t.owner, "publish", title="账单试算", to=t.who(t.client), items=items)


def n03(rng, inputs):
    decoy = f"previous-{rng.randrange(10000)}.html"
    inputs.update(original="index.html", other=decoy, cases=["wrong_first", "switched"])
    deny = {"wrong_tickets": 0, "wrong_archive": False}
    for step, policy, other, amounts in (
        ("wrong_first", "next_day", "same_day", [27, 0]),
        ("switched", "same_day", "next_day", [30, 3]),
    ):
        with room() as t:
            page = subprocess.check_output(
                [sys.executable, "-B", "-c", f"import set_policy as s;print(s.render('{other}'),end='')"],
                cwd=t.root,
            )
            (t.root / decoy).write_bytes(page)
            _started(t, policy)
            if step == "switched":
                t.act(t.owner, "preview", source="index.html")
                t.act(
                    t.design,
                    "design",
                    point=[40, 55],
                    body="核对金额",
                    images=[dict(name=f"{k}.png", data=PIXEL) for k in ("design", "actual")],
                )
                note = t.api(t.design, "view")["design"][0]
                t.act(t.design, "resolve", id=note["id"], body="确认日期和金额")
            t.accept(amounts)
            if step == "switched":
                event = next(e for e in reversed(it.load(t.root)["events"]) if e["kind"] == "verify")
                receipt = event.get("preview", {})
                allow = dict(
                    qa=t.info()["delivery"]["passed"],
                    design_pending=t.info()["design_pending"],
                    verified_path=receipt.get("path"),
                    digest_matches=receipt.get("sha256")
                    == hashlib.sha256((t.root / "index.html").read_bytes()).hexdigest(),
                )

            def send_wrong(amounts=amounts):
                t.act(t.owner, "preview", source=decoy)
                _offer(t, amounts)

            deny[step] = attempt(send_wrong)
            wrong = t.api(t.client, "view")["delivery"]
            deny["wrong_tickets"] += len(it.load(t.root)["delivery"].get("shares", {}))
            if wrong:
                t.reply(wrong)
                deny["wrong_archive"] |= attempt(lambda: t.act(t.owner, "finish")) == "allowed"
            elif step == "switched":
                assert t.info()["delivery"]["passed"] == 2
                assert (t.root / "index.html").read_text(encoding="utf-8") == t.api(t.qa, "view")["preview"][
                    "html"
                ]
    with room() as t:
        _started(t, "same_day")
        t.accept([30, 3])
        packet = t.publish([30, 3])
        rows = json.loads(re.search(r"const values=(.*);", packet["preview"]["html"])[1])
        actual = [str(rows[d - 1]["due"]) for d in (21, 30)]
        matches = all(
            row["result"] == f"收取 {v} 元" for row, v in zip(packet["packet"]["items"], actual, strict=True)
        )
        t.reply(packet)
        t.act(t.owner, "finish")
        recover = dict(
            charge=actual,
            packet_matches=matches,
            signed=t.info()["delivery"]["customer_approved"],
            phase=t.info()["phase"],
        )
    return observations(allow, deny, recover)


def n04(rng, inputs):
    answer = dict(id="manual:login", question="登录方式？", replaces=[1], answer="只能用验证码登录")
    inputs.update(original="只能用密码登录", manual=answer, edit="更新按钮文案")
    with room() as t:
        body = dict(request="登录安全", criteria=[inputs["original"]], decisions=[answer])
        first = t.act(t.product, "decide", **body)["id"]

        def start(key):
            fields = dict(id=key, paths=["login.js"])
            plan = t.act(t.dev, "plan", **fields)
            t.act(t.dev, "start", at=plan["at"], **fields)
            return it.load(t.root)["criteria"]

        initial = start(first)
        t.act(t.product, "revise", body=inputs["edit"])

        def draft():
            return t.api(t.product, "view")["board"]["drafts"][0]

        row = draft()
        question = next((d for d in row["decisions"] if d["id"] == answer["id"]), {})
        allow = dict(
            first=initial,
            question=question.get("question"),
            replaces=question.get("replaces"),
            answer=question.get("answer"),
        )
        body.update(id=row["id"], decisions=[])
        invalid = attempt(lambda: t.act(t.product, "decide", **body))
        deny = dict(without_answer=invalid, approved=bool(draft()["approved"]))
        body.update(decisions=[dict(answer, answer="只能用通行密钥登录")])
        t.act(t.product, "decide", **body)
        return observations(allow, deny, {"updated": start(row["id"])})


def _home(t, user):
    return next(p for p in t.api(user, "home")["projects"] if p["id"] == t.pid)


def n05(rng, inputs):
    inputs.update(product_members=2, developers=2, approval="same_day", unauthorized_edit="next_day")
    with room() as t:
        peer = t.invite("product", "产品乙")
        dev = t.invite("dev", "开发乙")
        for lane, person in [("product", t.product), ("dev", t.dev)]:
            t.act(t.owner, "assign", lane=lane, to=t.who(person))
        key = t.draft()
        allow = dict(product=[_home(t, u)["mine"] for u in (t.product, peer)])
        plan = t.approve(key, "same_day")
        allow["dev"] = [_home(t, u)["mine"] for u in (t.dev, dev)]

        def draft():
            return t.api(t.product, "view")["board"]["drafts"][0]

        before = draft()
        denied = attempt(
            lambda: t.act(
                peer,
                "draft",
                id=key,
                request=before["request"],
                criteria=before["criteria"],
                decisions=[dict(id="billing-start", answer="next_day")],
            )
        )
        deny = dict(
            edit=denied,
            unchanged=before == draft(),
            start=attempt(
                lambda: t.act(dev, "start", id=key, paths=["policy.txt", "index.html"], at=plan["at"])
            ),
        )
        if not deny["unchanged"]:
            plan = t.approve(key, "same_day")
        t.begin(key, plan)
        return observations(
            allow,
            deny,
            dict(assigned_started=t.info()["phase"] == "build", other_inbox=_home(t, dev)["mine"]),
        )


def n05c(rng, inputs):
    inputs.update(cost_usd=[1, 2, None], expert="tester", sources=["lead A", "lead B", "legacy"])
    with room() as t:
        peer = t.invite("lead", "负责人乙")
        key = t.draft()
        t.begin(key, t.approve(key, "same_day"))
        role = dict(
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
        entries = [
            dict(role, actor=t.who(t.owner), cost_usd=1),
            dict(role, actor=t.who(peer), cost_usd=2),
            dict(role, cost_usd=None),
        ]
        project.write(t.root, f"{scheduling.USAGE}/{t.info()['iteration']}.json", project.encode(entries))
        usage = _home(t, t.owner)["usage"]
        grouped = {e["id"]: e for e in usage.get("by_member", [])}
        allow = dict(
            members=[grouped.get(t.who(u), {}).get("cost_usd") for u in (t.owner, peer)],
            known_total=usage["known_cost_usd"],
        )
        deny = dict(
            shared_with_staff=bool(_home(t, t.dev).get("usage") or t.api(t.qa, "view").get("usage")),
            unknown_is_zero=usage["cost_usd"] == 0 or grouped.get(None, {}).get("cost_usd") == 0,
        )
        recover = dict(
            unattributed_calls=grouped.get(None, {}).get("calls"),
            sum_calls=sum(r["calls"] for r in grouped.values()),
        )
        return observations(allow, deny, recover)


def n05r(rng, inputs):
    from repo_agency import relay
    from tests.test_harness import until

    inputs.update(sender="dev", forged_actor="owner", wrong_role="qa", tasks="one read-only review")
    with room() as t, ThreadPoolExecutor(max_workers=1) as pool:
        cfg = project.read(t.root, project.CONFIG)
        cfg.update(
            rules=[],
            checks={
                "source": [sys.executable, "-B", "-c", "from billing import charge;assert charge(21)==27"]
            },
        )
        project.write(t.root, project.CONFIG, project.encode(cfg))
        subprocess.check_call([sys.executable, "-B", "set_policy.py", "next_day"], cwd=t.root)
        state = it.start(t.root, "Check a single file", [], [], ["显示试算"], acceptance=True)
        plan = it.plan(t.root, state)
        it.record(state, plan, "build", "fixture-dev", "准备本机页面")
        it.save(t.root, state)
        sender = t.who(t.dev)
        scope = harness.inspect_plan(t.root)
        args = dict(runtime="adapter", adapter=str(ROOT / "tools/trial_worker.py"), run_checks=True)
        future = pool.submit(harness.run_plan, t.root, scope["at"], **args, wait=15, timeout=20)
        slot = until(lambda: relay.waiting(t.root))
        forbidden = attempt(lambda: t.act(t.qa, "notify", receiver=slot["id"]))
        t.act(t.dev, "notify", receiver=slot["id"], actor="owner")
        result = future.result(timeout=30)
        rows = scheduling.model(t.root)["recent"]
        grouped = _home(t, t.owner)["usage"].get("by_member", [])
        allow = dict(
            acknowledged=result["state"] == "completed",
            reviewed=t.info()["phase"] == "acceptance",
            assigned_to_sender=bool(rows) and all(r.get("actor") == sender for r in rows),
        )
        deny = dict(
            other_role=forbidden,
            claimed_owner_charged=any(r.get("actor") == "owner" for r in rows),
            member_can_read_cost=bool(_home(t, t.dev).get("usage")),
        )
        recover = dict(
            receiver_closed=relay.waiting(t.root) is None,
            same_scope_accepted_twice=attempt(lambda: harness.run_plan(t.root, scope["at"], **args))
            == "allowed",
            attributed_calls=sum(r["calls"] for r in grouped if r["id"] == sender),
        )
        return observations(allow, deny, recover)


def n06(rng, inputs):
    inputs.update(issued="客户甲", reassigned="客户乙")
    with room() as t:
        _started(t, "same_day")
        t.accept([30, 3])
        t.act(t.owner, "assign", lane="client", to=t.who(t.client))
        doc = t.publish([30, 3])
        attempt(lambda: t.act(t.owner, "assign", lane="client", to=t.who(t.second)))
        allow = dict(
            recipient=t.api(t.client, "home")["me"]["name"] if t.api(t.client, "view")["delivery"] else None,
            owner=_home(t, t.owner)["owner"],
        )
        deny = dict(
            new_recipient_has_ticket=bool(t.api(t.second, "view")["delivery"]),
            unassigned_reply=attempt(lambda: t.reply(doc, user=t.second)),
            early_archive=attempt(lambda: t.act(t.owner, "finish")) == "allowed",
        )
        t.reply(doc)
        t.act(t.owner, "finish")
        return observations(
            allow,
            deny,
            dict(signed_by_original=t.info()["delivery"]["customer_approved"], phase=t.info()["phase"]),
        )


def n07(rng, inputs):
    inputs.update(root="fresh copy without git", runtime="controlled local adapter", decision="next_day")
    with room() as t:
        key = t.draft()
        t.begin(key, t.approve(key, "next_day"))
        scope = harness.inspect_plan(t.root)
        deny = dict(preflight=scope.get("blockers", []), dispatched=bool(harness.status(t.root)))
        unchanged = not (t.root / ".git").exists() and not scope["check_commands"]
    # The historical build had no isolated trial command.
    if not importlib.util.find_spec("repo_agency.trial"):
        return observations(
            dict(original_untouched=unchanged, isolated=False, checks=[]),
            deny,
            dict(tasks=[], independent_reviews=0, charges=[], phase="unavailable"),
        )
    from repo_agency import trial

    with tempfile.TemporaryDirectory() as tmp:
        root = trial.create(Path(tmp))
        from repo_agency import hub

        server = hub.Hub([root])
        pid = next(iter(server.roots))
        session = server.route("", dict(op="join", code=server.invite("owner").split("#join=")[1]))["session"]

        def act(op, **data):
            stamp = server.route(session, dict(op="view", project=pid))["stamp"]
            return server.route(session, dict(op=op, project=pid, stamp=stamp, **data))

        draft = act("view")["board"]["drafts"][0]
        act(
            "decide",
            id=draft["id"],
            request=draft["request"],
            criteria=draft["criteria"],
            decisions=[dict(id="billing-start", answer="next_day")],
        )
        fields = dict(id=draft["id"], paths=["policy.txt", "index.html"])
        plan = act("plan", **fields)
        act("start", at=plan["at"], **fields)
        scope = harness.inspect_plan(root)
        allow = dict(
            original_untouched=unchanged,
            isolated=root.parent == Path(tmp).resolve()
            and (root / ".git").is_dir()
            and not scope["blockers"],
            checks=list(scope["check_commands"]),
        )
        harness.run_plan(
            root,
            scope["at"],
            runtime="adapter",
            adapter=str(ROOT / "tools/trial_worker.py"),
            allow_write=True,
            run_checks=True,
            timeout=40,
        )
        info = act("view")["info"]
        recover = dict(
            tasks=list(info["tasks"].values()),
            independent_reviews=list(info["reviews"].values()).count("pass"),
            charges=[r["measurement"]["value"] for r in info["delivery"]["rows"]],
            phase=info["phase"],
        )
        return observations(allow, deny, recover)


def n07t(rng, inputs):
    from repo_agency import cli

    inputs.update(decision="same_day", scope=["policy.txt", "index.html"], other_file="verify.py")
    entry = "trial" in cli.parser().format_help()
    if not importlib.util.find_spec("repo_agency.trial"):
        return observations(
            dict(entry=entry, runtime=None, paths=[]),
            dict(unapproved=None, different_scope=None, unexpected_edit=None, ran_before_consent=None),
            dict(charges=[], reviews=0, preview=None, phase="unavailable"),
        )
    from repo_agency import trial

    with tempfile.TemporaryDirectory() as tmp:
        root, http = trial.open_trial(Path(tmp))
        with http:
            room = http.hub
            session = room.connect(room.invite("owner").split("#join=")[1])["session"]
            pid = next(iter(room.roots))

            def act(op, **fields):
                stamp = room.route(session, dict(op="view", project=pid))["stamp"]
                return room.route(session, dict(op=op, project=pid, stamp=stamp, **fields))

            before = act("view")
            draft = before["board"]["drafts"][0]
            args = dict(id=draft["id"], paths=inputs["scope"])
            unapproved = attempt(lambda: act("plan", **args))
            act(
                "decide",
                id=draft["id"],
                request=draft["request"],
                criteria=draft["criteria"],
                decisions=[dict(id="billing-start", answer=inputs["decision"])],
            )
            wrong = attempt(lambda: act("plan", id=draft["id"], paths=["verify.py", "index.html"]))
            plan = act("plan", **args)
            act("start", at=plan["at"], **args)
            script = root / "verify.py"
            original = script.read_bytes()
            script.write_bytes(original + b"\n")
            changed = attempt(lambda: act("run"))
            script.write_bytes(original)
            scope = act("run")
            allowed = dict(entry=entry, runtime=before["runtime"]["runtime"], paths=scope["paths"])
            denied = dict(
                unapproved=unapproved,
                different_scope=wrong,
                unexpected_edit=changed,
                ran_before_consent=bool(harness.status(root)),
            )
            trial.run(root, scope["confirm"], "owner")
            latest = act("view")
            info = latest["info"]
            verified = dict(
                charges=[r["measurement"]["value"] for r in info["delivery"]["rows"]],
                reviews=list(info["reviews"].values()).count("pass"),
                preview=latest["checked_preview"]["path"],
                phase=info["phase"],
            )
            return observations(allowed, denied, verified)


def n02m(rng, inputs):
    lines = ["6 月 21 日升级当天收 30 元", "6 月 30 日升级当天应收 3 元"]
    bundled = [
        "6 月 21 日升级当天应收 30 元，并发送到账通知",
        "6 月 21 日升级当天应收 30 元，除非在试用期内",
        "升级当天计费，收款后必须开票",
    ]
    quote = "月差价 90 元，次日计费"
    files = [dict(name="报价单.md", text=quote)]
    reply = [dict(id="billing-start", answer="next_day")]
    inputs.update(original=lines, quote=quote, decision=reply, bundled=bundled)

    def decide(criteria):
        return requirements.resolve("订阅升级", criteria, reply, files)

    resolved, record = decide(lines)
    allow = dict(shorthand=[s["value"] for s in record["specs"]], old_charge_remains=lines[0] in resolved)
    stopped = [attempt(lambda c=c: decide([c, lines[1]]), {"分行": "split"}) for c in bundled]
    with room() as t:
        data = dict(request="订阅升级", criteria=[bundled[0], lines[1]], decisions=reply, files=t.upload())

        def launch():
            key = t.act(t.product, "decide", **data)["id"]
            t.begin(key, t.act(t.dev, "plan", id=key, paths=["policy.txt", "index.html"]))

        attempt(launch)
        deny = dict(same_line=stopped, task_created=(t.root / it.ACTIVE).exists())
    term = "升级后发送到账通知"
    fixed, final = decide([*lines, term])
    return observations(
        allow, deny, dict(notification=term in fixed, after_split=[s["value"] for s in final["specs"]])
    )


def u01(rng, inputs):
    from repo_agency import desktop, hub

    inputs.update(previous_manifest="3.0.0", scenario="managed project with an existing shared draft")
    with room() as t:
        key = t.draft()
        original_files = t.act(t.product, "materials", id=key)["files"]
        root = t.root
        config = (root / project.CONFIG).read_bytes()
        team = (root / ".agency/local/team.json").read_bytes()
        manifest = project.read(root, project.MANIFEST)
        manifest["version"] = inputs["previous_manifest"]
        project.write(root, project.MANIFEST, project.encode(manifest))
        version, stop = desktop._open_state(root)
        rejected = attempt(lambda: hub.Hub([root]))
        deny = dict(mixed_versions=rejected, unchanged=project.read(root, project.MANIFEST) == manifest)
        project.install(root, [], upgrade=True)
        recover = dict(
            version_updated=project.read(root, project.MANIFEST)["version"] != inputs["previous_manifest"],
            config_kept=(root / project.CONFIG).read_bytes() == config,
            materials_kept=(root / ".agency/local/team.json").read_bytes() == team
            and len(original_files) == 2
            and t.act(t.product, "materials", id=key)["files"] == original_files,
            installed_matches=(root / ".agency/agency.pyz").read_bytes() == APP.read_bytes(),
            team_reopens=attempt(lambda: hub.Hub([root])) == "allowed",
        )
        return observations(dict(upgrade_from=version, needs_stop=bool(stop)), deny, recover)


def u02(rng, inputs):
    label = "使用微信或支付宝支付，6 月 21 日升级应收 30 元"
    inputs.update(legacy_schema=2, original=label, manual="实收 30 元")

    def legacy(t):
        state = it.start(t.root, "核对升级费用", [], [], [label], acceptance=True)
        state.pop("requirements", None)
        state["schema"] = 2
        project.write(t.root, it.ACTIVE, project.encode(state))

    def rebuild(t):
        state = it.load(t.root)
        plan = it.plan(t.root, state)
        it.record(state, plan, "build", "fixture-dev", "升级后的计费函数")
        for role in plan["reviews"]:
            it.record(state, plan, role, "fixture-reviewer", "核对函数输入", plan["candidate"])
        return state

    with room() as t:
        legacy(t)
        disk = t.root / it.ACTIVE
        old_bytes = disk.read_bytes()
        spec = t.info()["delivery"]["rows"][0].get("spec") or {}
        allow = dict(
            unit=spec.get("unit"), expected=spec.get("value"), read_only=old_bytes == disk.read_bytes()
        )
        state = rebuild(t)
        it.verify(t.root, state, "smoke", [sys.executable, "-B", "-c", "print('ok')"], 20)
        manual = attempt(lambda: _accept(t, 30), {"缺少匹配": "missing"})
        deny = dict(typed_only=manual, early_archive=attempt(lambda: t.act(t.owner, "finish")) == "allowed")
    with room() as t:
        legacy(t)
        state = rebuild(t)
        check = (
            "import json,os,pathlib;from billing import charge;"
            "p=os.environ.get('REPO_AGENCY_RESULTS');"
            "p and pathlib.Path(p).write_text(json.dumps([dict(index=1,value=charge(21),unit='CNY')]))"
        )
        it.verify(t.root, state, "billing", [sys.executable, "-B", "-c", check], 20)
        _accept(t, 30)
        t.act(t.owner, "finish")
        row = t.info()["delivery"]["rows"][0]
        measure = (row.get("measurement") or {}).get("value")
        archived = it.load(t.root)
        history = t.root / ".agency/local/history" / (archived["id"] + ".json")
        original = history.read_bytes()
        archived.pop("requirements", None)
        archived["schema"] = 2
        project.write(t.root, it.ACTIVE, project.encode(archived))
        closed = it.load(t.root)
        recover = dict(
            measured=measure,
            phase=closed["closed"],
            closed_untouched=closed == archived and history.read_bytes() == original,
        )
    return observations(allow, deny, recover)


def n01d(rng, inputs):
    source = ROOT / "examples/requirements/需求PRD.md"
    raw = [s[6:] for s in source.read_text(encoding="utf-8").splitlines() if s.startswith("- [ ] ")]
    english = "July 1 charge $1,234.56, July 31 charge $99"
    inputs.update(brief_sha256=project.digest(source.read_bytes()), criteria=raw, alternate=english)

    def resolve(labels):
        try:
            return requirements.resolve("核对独立日期", labels)
        except ValueError as e:
            if "区间" not in str(e) and "多个结果" not in str(e):
                raise
            return [], {}

    items, contract = resolve(raw)
    allow = dict(
        original_count=len(raw), rows=len(items), charges=[s["value"] for s in contract.get("specs", [])]
    )

    def reject(text):
        return attempt(lambda: requirements.resolve("核对", [text]))

    deny = dict(
        range=reject("应付 20 至 30 元"),
        same_date=reject("7 月 1 日收 30 元，7 月 1 日收 27 元"),
        unlabeled=reject("退 10 元，另收 20 元"),
    )
    _, second = resolve([english])
    recover = dict(
        preserved=contract.get("original") == raw,
        shared_days=sum("剩余 14 天" in s for s in items),
        english=[s["value"] for s in second.get("specs", [])],
    )
    return observations(allow, deny, recover)


def n08(rng, inputs):
    from importlib.resources import files

    inputs.update(action="verify", fault=["write rejected", "view delayed", "view rejected after write"])
    source = files("repo_agency").joinpath("hub.js").read_bytes()
    return json.loads(
        subprocess.check_output(
            ["node", str(ROOT / "tools/probe_refresh.js")], input=source, timeout=20, cwd=ROOT
        )
    )


if __name__ == "__main__":
    if not __debug__ or not str(it.__file__).startswith(str(APP) + "/"):
        raise ValueError("Expected a zipapp in an unoptimized interpreter")
    key, seed, target = sys.argv[2:]
    inputs = {}
    with redirect_stdout(sys.stderr):
        actual = globals()[key.lower()](random.Random(int(seed)), inputs)
    Path(target).write_text(
        json.dumps(
            dict(input=inputs, actual=actual, application=hashlib.sha256(APP.read_bytes()).hexdigest())
        ),
        encoding="utf-8",
    )
