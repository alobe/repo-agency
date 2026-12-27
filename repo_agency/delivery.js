// Local UI for business decisions. Customer HTML has its own, much smaller data contract.
const Delivery = (() => {
  const action = (key, text, primary = false) =>
    `<button data-deliver="${html(key)}" ${primary ? 'class="primary"' : ""}>${html(text)}</button>`;
  const arrow = () => icon("more");
  const status = { pending: "待验收", pass: "通过", changes: "需调整", stale: "需重验" };
  const keys = () => state.delivery || { rows: [], total: 0, feedback: [], shares: [] };
  const issue = (row) =>
    [...keys().feedback]
      .reverse()
      .find((f) => f.index === row.index && f.current && f.outcome === "changes");
  const host = () =>
    ({ codex: "Codex", claude: "Claude Code", dsh: "DeepSeek Harness", agent: "编程助手" })[
      data.receiver?.host
    ];
  const executing = () => data.receiver?.mode === "execute";
  const connected = () =>
    host() &&
    ["build", "review", "preflight", "verify"].includes(state.phase) &&
    data.receiver.expires > Date.now() / 1000 &&
    (!executing() ||
      (data.receiver.candidate === state.candidate && data.receiver.revision === data.current.ticket));
  function dispatchStatus() {
    const run = data.harness;
    if (!run || run.iteration !== state.iteration) return "";
    const stages = {
      wait: "等待确认",
      build: "开发",
      reviews: "独立评审",
      checks: "项目检查",
      done: "结束",
    };
    const states = {
      waiting: "等待授权操作",
      running: "执行中",
      completed: "已完成",
      paused: "已暂停",
      failed: "执行失败",
      interrupted: "进程已退出",
      expired: "等待超时",
    };
    const detail = [stages[run.stage], run.runtime, run.message].filter(Boolean).join(" · ");
    const label =
      run.state === "waiting" && !connected()
        ? "等待已失效，请重新启动执行器"
        : states[run.state] || run.state;
    return `<div class="d-run" role="status"><strong>执行器 · ${html(label)}</strong><span>${html(detail)}</span></div>`;
  }
  const signedStatus = (d) =>
    ({
      pending: d.require_customer ? "等待客户签回" : "已制单，等待反馈",
      changes: "客户已退回",
      approved: "客户已确认",
      optional: "未要求客户签回",
    })[d.customer_status] || "未要求客户签回";
  const issueStatus = {
    changes: "需修改交付版本",
    recheck: "待内部复核",
    awaiting: "待重新签回",
    rechecked: "已内部复核，客户未确认",
    resolved: "新版已确认",
  };
  function ticketStatus(d) {
    if (!d.total) return "";
    const left = d.outstanding || [];
    const advice =
      d.require_customer && d.same_version_rejected
        ? "先修改项目文件，再重新评审、检查和验收。仅重复登记无法再次送签。"
        : d.require_customer && left.length
          ? "第 " + left.join("、") + " 条仍需签回。每份有效验收单均需完整回执。"
          : d.require_customer
            ? "本版本的全部条目均已签回。"
            : "客户反馈单独记录，不代替内部验收。";
    return `<div class="d-exchange"><p><strong>${html(signedStatus(d))}</strong><br>${html(advice)}</p>${canEdit && !d.require_customer ? action("require-customer", "要求签回") : ""}</div>`;
  }
  function issues(d) {
    const rows = d.issues || [];
    if (!rows.length) return "";
    return panel(
      "客户退回记录",
      rows
        .map((i) => {
          const reply = d.feedback.find((x) => x.share_id + "-" + x.index === i.id);
          return `<button class="line d-row" data-deliver="item-${i.index}">${icon("check")}<span class="line-copy"><b>第 ${i.index} 条 · ${html(issueStatus[i.status])}</b><small>${html([reply?.note, "版本 " + i.candidate.slice(0, 9), "单号 " + i.id.slice(0, 8)].filter(Boolean).join(" · "))}</small></span>${arrow()}</button>`;
        })
        .join(""),
    );
  }
  const entry = (id, glyph, title, note) =>
    `<button id="${id}" class="line launch">${icon(glyph)}<span class="line-copy"><b>${title}</b><small>${note}</small></span>${arrow()}</button>`;
  function start() {
    return `<div class="start-here"><div class="intro"><h2>今天要交付什么？</h2><p>${html(data.project)}</p></div><div class="panel">
    ${entry("first", "plus", "新建需求", "写下目标，或粘贴一段需求说明和截图")}
    ${entry("fromFile", "file", "导入需求单", "从文档、表格或产品同事发来的需求单开始")}
    ${entry("fromFolder", "folder", "从文件夹导入", "一起核对需求文档、原型和计算规则")}
    ${entry("existingWork", "check", "验收已有成果", "登记已完成的改动，直接进入独立评审")}
    </div><div class="start-extra">${link("backlog", "查看需求池")}${action("import", "导入历史交付反馈")}</div></div>`;
  }
  function queued() {
    const queue = data.queue || [];
    if (!token || !queue.length) return "";
    return panel(
      "需求池 · " + queue.length,
      queue
        .slice(0, 8)
        .map(
          (r) =>
            `<button class="line" data-page="backlog">${icon("backlog")}<span class="line-copy"><b>${html(r.request)}</b></span>${tag(r.status)}${arrow()}</button>`,
        )
        .join(""),
      link("backlog", "全部"),
    );
  }
  function todo() {
    if (!active)
      return token
        ? panel("当前项目", '<div class="note">暂无进行中的需求</div>', link("backlog", "查看需求池"))
        : empty("暂无待办");
    const d = keys(),
      [msg, page, title] = guidance();
    const issues = d.rows.filter((r) => r.status === "changes");
    const rows = d.can_record ? d.rows.filter((r) => r.status !== "pass") : issues;
    const waiting = (d.shares || []).filter((s) => s.current && !s.replied);
    return (
      panel(
        "当前需求",
        `<button class="line" data-page="overview">${icon("overview")}<span class="line-copy"><b>${html(state.request)}</b><small>${html(zh[state.phase] || state.phase)}</small></span>${arrow()}</button>`,
      ) +
      (d.enabled && rows.length
        ? panel("需要核对", rows.map((row) => criterion(row)).join(""))
        : panel(
            "下一步",
            `<button class="line" data-page="${page}">${icon("clock")}<span class="line-copy"><b>${html(msg)}</b><small>${html(title)}</small></span>${arrow()}</button>`,
          )) +
      (waiting.length
        ? panel(
            "等待客户反馈",
            waiting.map((x) => line("验收单 " + x.id.slice(0, 8), "未导入回执")).join(""),
            action("import", "导入反馈"),
          )
        : "")
    );
  }
  function criterion(row) {
    const note = issue(row)?.note || row.actual || "";
    const label = row.status === "pending" && !keys().can_record ? "待核对" : status[row.status];
    return `<button class="line d-row" data-deliver="item-${row.index}" id="d-item-${row.index}"><span class="d-num">${row.index}</span><span class="line-copy"><b>${html(row.expected)}</b>${note ? "<small>" + html(note) + "</small>" : ""}</span><span class="d-status ${row.status}">${label}</span>${arrow()}</button>`;
  }
  function section(compact = false) {
    const d = keys();
    if (!d.total)
      return compact
        ? ""
        : panel("业务验收", empty("本次需求没有单独列出验收条件。"), link("check", "查看技术记录"));
    const title = d.enabled ? "业务验收 · " + d.passed + " / " + d.total : "验收条件";
    return panel(
      title,
      d.rows.map(criterion).join(""),
      compact
        ? link("delivery", "全部")
        : !d.enabled && canEdit
          ? action("enable", "启用逐条验收")
          : link("check", "技术记录"),
    );
  }
  function view() {
    const d = keys();
    if (!state.iteration) return empty("暂无交付记录。");
    const waiting = !d.can_record && active;
    const intro =
      d.require_customer && d.same_version_rejected
        ? "请在新版本解决退回项后重新送签。"
        : waiting
          ? "独立评审和项目检查通过后，可逐条登记实际结果。"
          : !active
            ? "已归档的验收结果保留在此版本。"
            : d.can_share
              ? d.require_customer
                ? "内部验收已通过。" + signedStatus(d) + "。"
                : "核对完毕。可制作客户验收单，或在完成签核后归档。"
              : !d.enabled
                ? "逐条验收为可选项。首次登记后，所有条目都需要通过。"
                : "逐条核对预期与实测。退回的条目须重新验收。";
    const shares = (d.shares || [])
      .slice()
      .reverse()
      .map((s) =>
        line(
          "验收单 " + s.id.slice(0, 8),
          [
            s.time?.slice(0, 10),
            s.indices?.length + " 项",
            s.replied ? "已收到反馈" : s.current ? "待反馈" : "旧版",
          ].join(" · "),
        ),
      )
      .join("");
    const feedback = (d.feedback || [])
      .slice()
      .reverse()
      .map((f) =>
        line(
          "第 " +
            f.index +
            " 条 · " +
            (f.outcome === "pass" ? "符合预期" : "需要调整") +
            (f.current ? "" : " · 历史意见"),
          f.note || "无附加说明",
          "",
          "users",
        ),
      )
      .join("");
    return (
      `<div class="d-about"><h2>${html(state.request)}</h2><p>${html(d.total ? intro : "没有单独的业务验收条件。")}</p></div>` +
      section() +
      issues(d) +
      (token
        ? panel(
            "客户验收单",
            ticketStatus(d) +
              `<div class="d-exchange"><p>只交付你选定的文字。客户在浏览器中打开文件，填写后发回反馈文件。</p><div class="actions">${canEdit && d.can_share ? action("share", "制作验收单", true) : ""}${action("import", "导入反馈")}</div></div>` +
              shares +
              feedback,
          )
        : feedback
          ? panel("客户反馈", feedback)
          : "")
    );
  }
  function historySection(d) {
    if (!d?.enabled) return "";
    return (
      `<h3>业务验收 · ${d.passed} / ${d.total}</h3><p>${html(signedStatus(d))}</p>` +
      d.rows
        .map((r) =>
          line(r.expected, [r.actual, r.evidence, r.by].filter(Boolean).join(" · "), r.status, "check"),
        )
        .join("") +
      d.feedback.map((f) => line("客户反馈 · 第 " + f.index + " 条", f.note || status[f.outcome])).join("")
    );
  }
  let inFlight = false;
  function decide(title, body, buttons) {
    modal(title, body, buttons);
    $("#dtitle").focus({ preventScroll: true });
  }
  async function send(action, payload, success) {
    if (inFlight || saving) return;
    saving = inFlight = true;
    generation++;
    const controls = [...document.querySelectorAll("#ops button")];
    controls.forEach((b) => (b.disabled = true));
    $("#feedback").textContent = "";
    try {
      const result = await api("/delivery", { action, ...payload });
      if (action !== "followup") {
        try {
          paint(await api("/state"));
        } catch {
          toast("操作已保存，请刷新查看最新状态。");
        }
      }
      if (success) success(result);
      else {
        $("dialog").close();
        toast("已保存");
      }
    } catch (error) {
      if ($("dialog").open) $("#feedback").textContent = error.message;
      else toast(error.message);
    } finally {
      controls.forEach((b) => (b.disabled = false));
      saving = inFlight = false;
    }
  }
  const field = (id, label, max, placeholder = "", value = "") =>
    `<label for="d-${id}">${label}</label><textarea id="d-${id}" rows="2" maxlength="${max}" placeholder="${html(placeholder)}">${html(value)}</textarea>`;
  function inspect(index) {
    const d = keys(),
      row = d.rows[index - 1];
    if (!row) return;
    const review = (state.acceptance_reviewers?.[index - 1] || []).map(role).join("、");
    const edit = canEdit && d.can_record;
    const spec = row.spec,
      measured = row.measurement;
    const numeric = spec
      ? `<div class="d-measured"><b>预期 ${html([spec.op, spec.value, spec.unit].join(" "))}</b><p>${measured ? html("实测 " + measured.value + " " + measured.unit + " · " + measured.check + " · 版本 " + measured.candidate.slice(0, 9) + (measured.ok ? " · 符合" : " · 不符")) : "等待项目检查提供本版本的实测值。"}</p></div>`
      : "";

    const old = row.actual
      ? `<details class="d-old" ${edit ? "" : "open"}><summary>${status[row.status]} · ${html(row.by)} · ${html(row.time.slice(0, 10))}</summary><p>${html(row.actual)}</p><p>${html(row.evidence)}</p></details>`
      : "";
    const feedback = d.feedback
      .filter((f) => f.index === index)
      .map(
        (f) =>
          `<p class="d-comment">客户${f.current ? "" : "历史"}反馈 · ${html(f.note || status[f.outcome])}</p>`,
      )
      .join("");
    const body = `<div class="d-about"><h3>${html(row.expected)}</h3><p>评审 · ${html(review)}</p></div>${numeric}${feedback}${old}`;
    decide(
      "第 " + index + " 条验收",
      body +
        (edit
          ? `<label for="d-by">实际验收人</label><input id="d-by" maxlength="120" placeholder="不能由本次实现者代签">
       ${field("actual", "实际结果", 2000, "操作步骤、输入和实际看到的结果")}
       ${field("evidence", "核查依据", 2000, "可复现的命令、测试用例或截图位置")}
       ${ImageCompare.html()}
       <p class="d-help">内部记录可由交接、签核任务书和 MCP 读取，请先脱敏。${d.enabled ? "" : "首次登记将启用逐条验收。"}不会自动分享给客户。</p>`
          : active
            ? '<p class="d-help">开发、评审和检查完成后可登记。</p>'
            : ""),
      edit ? '<button id="d-changes">退回此项</button>' + primary("d-pass", "验收通过") : "",
    );
    if (!edit) return;
    ImageCompare.bind();
    for (const outcome of ["pass", "changes"]) {
      $("#d-" + outcome).onclick = () => {
        const values = {};
        for (const k of ["by", "actual", "evidence"]) {
          const el = $("#d-" + k);
          if (!el.value.trim()) {
            el.focus();
            $("#feedback").textContent = "请填写验收人、实际结果和依据。";
            return;
          }
          values[k] = el.value.trim();
        }
        send("record", { at: d.at, index, outcome, ...values }, () => {
          $("dialog").close();
          toast(outcome === "pass" ? "验收结果已记录" : "已标记为需调整，归档前须重新验收。");
        });
      };
    }
  }
  function makeShare(previous) {
    const d = keys();
    const rows = d.rows
      .map((r) => {
        const i = r.index;
        const saved = previous?.items.find((x) => x.index === i);
        return `<div class="d-choice"><label class="d-opt"><input type="checkbox" value="${i}" ${saved ? "checked" : ""}><span>${i}. ${html(r.expected)}</span></label><div ${saved ? "" : "hidden"}>
       ${field("text-" + i, "对外条件", 600, "请检查是否含内部信息", saved?.text || r.expected)}
       ${field("result-" + i, "对外结果", 1000, "只填写客户需要了解的结果", saved?.result || "")}
       </div></div>`;
      })
      .join("");
    decide(
      "制作客户验收单",
      `<p>勾选要分享的内容，改写或移除敏感信息。内部报告、证据、附件和人员信息不会自动带入。</p>${d.require_customer ? "<p class='d-help'>所有条目都需客户签回。可分多份发送，本轮每份均需回复。</p>" : ""}<label for="d-title">对外标题</label><input id="d-title" maxlength="160" value="${html(previous?.title || "")}" placeholder="如 订阅升级验收"><h3 class="topic">选择条目</h3>${rows}`,
      primary("d-preview", "预览客户收到的内容"),
    );
    for (const e of document.querySelectorAll(".d-choice input"))
      e.onchange = () => {
        e.closest("label").nextElementSibling.hidden = !e.checked;
      };
    $("#d-preview").onclick = () => {
      const items = Array.from(document.querySelectorAll(".d-choice input:checked"), (box) => {
        const i = Number(box.value);
        return { index: i, text: $("#d-text-" + i).value.trim(), result: $("#d-result-" + i).value.trim() };
      });
      const title = $("#d-title").value.trim();
      if (!title || !items.length || items.some((i) => !i.text || !i.result)) {
        $("#feedback").textContent = "请填写对外标题，至少选择一项并补全对外条件和结果。";
        return;
      }
      const draft = { title, items, at: d.at };
      decide(
        "外发预览",
        `<div class="d-about"><h2>${html(title)}</h2><p>版本 ${html(state.candidate.slice(0, 9))} · ${items.length} 项</p></div>${items.map((x, i) => line(i + 1 + ". " + x.text, x.result)).join("")}<p class="d-help">文件另含用于匹配回执的迭代、条目和版本标识。请手动发送给客户。</p>`,
        '<button id="d-edit">返回修改</button>' + primary("d-download", "下载验收单"),
      );
      $("#d-edit").onclick = () => makeShare(draft);
      $("#d-download").onclick = () =>
        send("share", draft, (result) => {
          const a = document.createElement("a"),
            url = URL.createObjectURL(new Blob([result.html], { type: "text/html;charset=utf-8" }));
          a.href = url;
          a.download = "acceptance-" + state.candidate.slice(0, 9) + ".html";
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 10000);
          $("dialog").close();
          toast("验收单已生成，请核对后手动发送。");
        });
    };
  }
  function receiveFeedback() {
    decide(
      "导入客户反馈",
      '<label for="d-feedback">选择客户发回的 JSON 文件</label><input id="d-feedback" type="file" accept=".json,application/json"><div id="d-return"></div>',
      "",
    );
    const chooser = $("#d-feedback");
    chooser.onchange = async () => {
      $("#ops").innerHTML = "";
      $("#feedback").textContent = "";
      $("#d-return").innerHTML = "";
      const f = chooser.files[0];
      if (!f) return;
      try {
        if (f.size > 1024 * 1024) throw Error("反馈文件超过 1 MB。");
        const feedback = JSON.parse(await f.text());
        if (!chooser.isConnected || chooser.files[0] !== f) return;
        if (
          !Array.isArray(feedback?.items) ||
          !feedback.items.length ||
          feedback.items.length > 48 ||
          feedback.items.some(
            (x) =>
              !Number.isInteger(x?.index) ||
              !["pass", "changes"].includes(x.outcome) ||
              typeof x.note !== "string",
          )
        )
          throw Error();
        const follow = !active || feedback.iteration !== state.iteration;
        $("#d-return").innerHTML =
          `<h3 class="topic">核对客户原话</h3>` +
          feedback.items
            .map((x) => line("第 " + x.index + " 条 · " + status[x.outcome], x.note || "无备注"))
            .join("") +
          `<p class="d-help">${follow ? "仅为已归档需求生成待核对草稿。" : "反馈不代替内部验收。退回项会阻止归档。"}</p>`;
        $("#ops").innerHTML = primary("d-import", follow ? "核对后续需求" : "确认导入");
        $("#d-import").onclick = () =>
          send(
            follow ? "followup" : "feedback",
            { at: keys().at, feedback },
            follow ? followup : undefined,
          );
      } catch (e) {
        $("#feedback").textContent =
          f.size > 1024 * 1024 ? e.message : "无法识别。请选择验收单下载的原始反馈文件。";
      }
    };
  }
  function followup(response) {
    const req = {
      request: response.request,
      criteria: response.criteria,
      wantAcceptance: true,
      acceptance: true,
      require_customer: !!response.require_customer,
      followup: true,
    };
    decide(
      "后续需求",
      `<p>${html(req.request)}</p>${response.feedback.map((x) => line("客户意见 · 第 " + x.index + " 条", x.note)).join("")}<p class="d-help">草稿保留原验收条件。请核对后再将客户原话写入需求。</p>`,
      active ? primary("d-follow", "编辑需求池草稿") : primary("d-follow", "编辑新需求"),
    );
    $("#d-follow").onclick = async () => {
      if (active) {
        history.replaceState(null, "", "#backlog");
        $("dialog").close();
        await show("backlog");
        if ($("#app").dataset.loaded !== "backlog") return toast("请刷新后再导入反馈。");
        await studio.queue(req);
      } else {
        draft = req;
        beginIntake();
        form();
      }
    };
  }
  function controls(key) {
    const d = keys();
    if (key.startsWith("item-")) return inspect(Number(key.slice(5)));
    if (key === "enable") {
      decide(
        "启用逐条验收",
        "<p>本次需求的每条验收条件都要由实际验收人登记通过后才能归档。</p>",
        primary("d-enable", "确认启用"),
      );
      $("#d-enable").onclick = () => send("enable", { at: d.at });
      return;
    }
    if (key === "require-customer") {
      decide(
        "归档前要求客户签回",
        "<p>将启用逐条验收，全部条目需取得本版本客户确认。已发出的旧单需重新制作。本轮启用后无法关闭。</p>",
        primary("d-require", "确认启用"),
      );
      $("#d-require").onclick = () => send("enable", { at: d.at, require_customer: true });
      return;
    }
    if (key === "share") return makeShare();
    if (key === "import") return receiveFeedback();
    if (key === "relay") {
      const receiver = data.receiver;
      if (!connected()) return toast("接手会话已结束，请刷新。");
      const payload = { receiver: receiver.id, ticket: data.current.ticket, candidate: state.candidate };
      decide(
        executing() ? "启动已授权任务" : "通知 " + host(),
        executing()
          ? `<h3>${html(state.request)}</h3><p class="d-help">版本 ${html(state.candidate.slice(0, 9))}。${html(receiver.runtime)} · 最多 ${html(receiver.jobs)} 个并行任务。${receiver.allow_write ? "允许修改授权范围内的文件。" : "只读。"}${receiver.run_checks ? "运行项目检查。" : ""}不会自动发布。</p>`
          : `<h3>${html(state.request)}</h3><p class="d-help">当前项目内的等待会话将收到版本标识。会话沿用已有授权，不自动批准写入、外发或部署。</p>`,
        primary("d-send", executing() ? "确认启动" : "确认交接"),
      );
      $("#d-send").onclick = () =>
        send("send", payload, (result) => {
          $("dialog").close();
          if (!result?.acknowledged) return toast("未收到确认，请在编程工具中核对接手状态。");
          toast(
            result.mode === "execute" ? "执行器已接收，请查看运行状态。" : "等待会话已收到通知，尚未派工。",
          );
        });
    }
  }
  function bindGates(node, prefix) {
    const acceptance = $("#" + prefix + "acceptance");
    const required = $("#" + prefix + "requireCustomer");
    if (!acceptance || !required || node.gatesBound) return;
    node.gatesBound = true;
    const retained = acceptance.disabled || (!prefix && draft.followup);
    if (retained && required.checked) required.disabled = true;
    const adjust = () => {
      if (required.checked) acceptance.checked = true;
      acceptance.disabled = !!retained || required.checked;
    };
    required.onchange = adjust;
    adjust();
  }
  function questions() {
    const node = $("#d-questions");
    if (!node) return;
    const prefix = $("#st-criteria") ? "st-" : "";
    if (node.initialDecisions === undefined) node.initialDecisions = draft.decisions || [];
    const fields = () => ({
      action: "questions",
      request: $("#" + prefix + "request").value.trim(),
      criteria: lines("#" + prefix + "criteria"),
      materials: intake?.draft,
    });
    const params = fields();
    const keyFor = (input) => JSON.stringify([input, intake?.files?.map((f) => [f.id, f.name])]);
    const signature = keyFor(params);
    bindGates(node, prefix);
    if (node.latest?.signature === signature && !node.latest.error) return node.latest.promise;
    const current = (node.latest = { signature });
    const valid = () => node.isConnected && node.latest === current && keyFor(fields()) === signature;
    current.promise = (async () => {
      try {
        const { suggestions } = await api("/manage", params);
        if (!valid()) return false;
        const before = node.rendered ? Requirements.read(node) : node.initialDecisions;
        const saved = before.filter(
          (d) => d.id.startsWith("manual:") || suggestions.some((q) => q.id === d.id),
        );
        const key = JSON.stringify([suggestions, params.criteria]);
        if (node.rendered !== key) {
          Requirements.mount(node, suggestions, saved, params.criteria);
          node.rendered = key;
        }
        if (node.problem && $("#feedback").textContent === node.problem) $("#feedback").textContent = "";
        node.problem = "";
        return true;
      } catch (error) {
        if (valid()) {
          node.problem = current.error = error.message;
          $("#feedback").textContent = error.message;
        }
        return false;
      }
    })();
    return current.promise;
  }
  async function decisions() {
    const node = $("#d-questions");
    if (!node) return [];
    if (!(await questions()) || !node.isConnected)
      throw Error(node.latest?.error || "资料已变化，请核对最新问题。");
    return Requirements.read(node);
  }
  return {
    section,
    view,
    todo,
    queued,
    start,
    historySection,
    controls,
    questions,
    decisions,
    dispatchStatus,
    connected,
    relay: () =>
      connected() ? action("relay", executing() ? "启动已授权任务" : "通知 " + host() + " 接手", true) : "",
  };
})();
