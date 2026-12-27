"use strict";
const $ = (s) => document.querySelector(s),
  all = (s) => [...document.querySelectorAll(s)];
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const value = (id) => $("#" + id).value.trim(),
  lines = (id) =>
    value(id)
      .split("\n")
      .map((x) => x.trim())
      .filter(Boolean);
const roles = { product: "产品", dev: "开发", qa: "测试", design: "设计", client: "客户", lead: "负责人" };
const phases = {
  idle: "暂无进行中的需求",
  pending: "等待交付",
  replied: "已回复",
  preflight: "确认方案",
  build: "开发中",
  review: "独立评审",
  verify: "项目检查",
  design: "设计复核",
  acceptance: "业务验收",
  customer: "客户确认",
  approval: "待签核",
  ready: "可归档",
  finished: "已归档",
  abandoned: "已中止",
  pass: "通过",
  done: "完成",
  fail: "失败",
  stale: "需重验",
  blocked: "阻塞",
  changes: "退回",
  approved: "已签回",
  optional: "无需签回",
  paused: "暂停",
  waiting: "等待",
  running: "执行中",
  completed: "执行结束",
  failed: "执行失败",
  interrupted: "中断",
  expired: "过期",
};
const phase = (x) => phases[x] || x || "",
  tabs = { work: "需求", review: "验收", design: "设计", team: "成员", events: "动态" };
const button = (act, text, kind = "", key = "") =>
  `<button data-act="${act}" data-id="${esc(key)}" class="${kind}">${esc(text)}</button>`;
function line(title, note = "", end = "", act = "", key = "") {
  const el = act ? "button" : "div";
  return `<${el} class="line" ${act ? `data-act="${act}" data-id="${esc(key)}"` : ""}><span><b>${esc(title)}</b>${note ? `<small>${esc(note)}</small>` : ""}</span><span>${esc(end)}</span></${el}>`;
}
const panel = (title, body, action = "") =>
  `<section class="panel"><div class="bar"><h2>${esc(title)}</h2>${action}</div>${body}</section>`;
const empty = (text) => `<div class="empty">${esc(text)}</div>`,
  pad = (body) => `<div class="pad">${body}</div>`;
const info = (text) => `<p class="hint">${esc(text)}</p>`;
const field = (title, id, initial = "", placeholder = "", rows = 0) =>
  `<label>${esc(title)}${rows ? `<textarea id="${id}" rows="${rows}" placeholder="${esc(placeholder)}">${esc(initial)}</textarea>` : `<input id="${id}" value="${esc(initial)}" placeholder="${esc(placeholder)}">`}</label>`;
const select = (title, id, items, selected = "") =>
  `<label>${esc(title)}<select id="${id}">${items.map(([k, v]) => `<option value="${esc(k)}" ${k === selected ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`;
const choose = (title, id, multiple = false, accept = "") =>
  `<label>${title}<input type="file" id="${id}" ${multiple ? "multiple" : ""} accept="${accept}"></label>`;
const users = (pred = () => true) =>
  room.members.filter(pred).map((m) => [m.id, m.name + " · " + roles[m.role]]);
const dollars = (u) =>
  !u?.calls
    ? "暂无调用"
    : u.cost_usd === null
      ? `${u.calls} 次调用 · 费用不全`
      : `${u.calls} 次调用 · ${u.estimated_cost_calls ? "约 " : ""}$${Number(u.cost_usd.toFixed(6))}`;
function usagePanel(usage) {
  if (!usage) return "";
  const rows = usage.by_member.map((row) => {
    const who = row.id ? room.members.find((m) => m.id === row.id)?.name || "已移除的成员" : "未归属";
    const known = row.unknown_cost_calls
      ? row.unknown_cost_calls + " 次未知" + (row.known_cost_usd ? " · 已知 $" + row.known_cost_usd : "")
      : "";
    return line(who, known, dollars(row));
  });
  return panel("本轮用量", pad(esc(dollars(usage))) + rows.join("") +
    (rows.length ? info("按发起执行的成员汇总。") : ""));
}
const date = (s) =>
  new Date(s).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
let sid = sessionStorage.getItem("team") || "",
  home,
  room,
  pid = "",
  tab = "work",
  busy = false,
  acting = false,
  mine = false,
  editor,
  point,
  art = [],
  last = "",
  poll;
const dialog = $("dialog"),
  page = $("#page");
function notice(msg) {
  $("#notice").textContent = msg;
  $("#notice").hidden = false;
  clearTimeout(notice.timer);
  notice.timer = setTimeout(() => ($("#notice").hidden = true), 4500);
}
function fail(err) {
  if (dialog.open) $("#error").textContent = err.message;
  else notice(err.message);
}
function show(title, body, ops = "") {
  $("#title").textContent = title;
  $("#form").innerHTML = body;
  $("#error").textContent = "";
  $("#ops").innerHTML = ops;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
async function api(op, data = {}) {
  const result = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Session": sid },
    body: JSON.stringify({ project: pid, stamp: room?.stamp, ...data, op }),
  });
  const response = await result.json();
  if (result.status === 403 && op === "view") {
    if (dialog.open) dialog.close();
    login(response.error);
    return Promise.reject(Error(response.error));
  }
  if (!result.ok) throw Error(response.error || "请重新打开链接。");
  return response;
}
const fileData = async (file) => {
  if (!file || file.size > 8 * 1024 * 1024) throw Error("请选择单份不超过 8 MiB 的文件。");
  const data = await new Promise((ok, bad) => {
    const reader = new FileReader();
    reader.onload = () => ok(reader.result.split(",")[1]);
    reader.onerror = () => bad(Error("无法读取文件"));
    reader.readAsDataURL(file);
  });
  return { name: file.webkitRelativePath || file.name, data };
};
dialog.addEventListener("cancel", (event) => {
  if (dialog.getAttribute("aria-busy") === "true") event.preventDefault();
});
async function commit(op, data = {}, message = "已保存") {
  const surface = dialog.open ? dialog : page;
  const enabled = surface.querySelectorAll("button:enabled, input:enabled, textarea:enabled, select:enabled");
  surface.setAttribute("aria-busy", "true");
  for (const control of enabled) control.disabled = true;
  try {
    // A rejected write leaves the editor intact. After a successful write, never
    // expose stale actions while the next view is still being fetched.
    await api(op, data);
    try {
      await sync(true);
      notice(message);
    } catch (error) {
      if (!sid) throw error; // Access was revoked. Keep the sign-in screen.
      last = "";
      room = null;
      $("#notice").hidden = true;
      page.innerHTML = panel("已保存", empty("暂时无法读取最新结果，请刷新。"), button("refresh", "刷新"));
    } finally {
      if (dialog.open) dialog.close();
    }
  } finally {
    surface.removeAttribute("aria-busy");
    for (const control of enabled) control.disabled = false;
  }
}
async function enter() {
  const code = new URLSearchParams(location.hash.slice(1)).get("join");
  history.replaceState(null, "", location.pathname);
  if (code) {
    sid = (await api("join", { code })).session;
    sessionStorage.setItem("team", sid);
  }
  if (!sid) throw Error("请打开项目负责人发给你的邀请链接。");
  home = await api("home");
  $("#user").innerHTML =
    `<span>${esc(home.me.name)}　${roles[home.me.role]}</span>${button("logout", "退出", "quiet")}`;
  pid = home.projects.length === 1 ? home.projects[0].id : "";
  await sync(true);
  clearInterval(poll);
  poll = setInterval(() => {
    if (!acting && !dialog.open && !document.hidden) sync(false).catch(fail);
  }, 6000);
}
function login(error) {
  clearInterval(poll);
  sid = "";
  sessionStorage.removeItem("team");
  $("#user").innerHTML = "";
  $("#bread").textContent = "";
  page.innerHTML = panel("团队协作", empty(error.message || error));
}
async function sync(force) {
  if (!force && busy) return;
  const req = ++sync.seq,
    key = pid;
  busy = true;
  try {
    const next = await api(key ? "view" : "home");
    if (req !== sync.seq || key !== pid || (!force && (dialog.open || acting))) return;
    const stamp = JSON.stringify(next);
    if (!force && stamp === last) return;
    if (!force && page.querySelector("textarea:focus,input:focus")) return;
    if (
      !force &&
      room?.role === "client" &&
      room.delivery?.packet?.share_id === next.delivery?.packet?.share_id &&
      page.querySelector("input:checked,textarea:not(:placeholder-shown)")
    )
      return;
    last = stamp;
    if (!pid) {
      home = next;
      room = null;
      list();
      return;
    }
    room = next;
    if (room.role === "client") client();
    else projectView();
  } finally {
    busy = false;
  }
}
sync.seq = 0;
function list() {
  $("#bread").textContent = "";
  const projects = home.projects.filter((r) => !mine || r.mine);
  page.innerHTML =
    `<div class="title"><h1>我的项目</h1><div class="actions">${button("mine", mine ? "查看全部" : "只看待我处理", "quiet")}${button("refresh", "刷新")}</div></div>` +
    panel(
      "项目 · " + projects.length,
      projects
        .map((p) =>
          line(
            p.name,
            [
              p.request,
              p.owner ? "当前负责人 " + p.owner : roles[p.lane],
              p.drafts ? p.drafts + " 条待办需求" : "",
              p.total ? `验收 ${p.done}/${p.total}` : "",
              p.risk ? p.risk + " 个风险点" : "",
              p.returned ? p.returned + " 项退回" : "",
              p.usage ? dollars(p.usage) : "",
              p.alerts?.length ? p.alerts.length + " 条提醒" : "",
            ]
              .filter(Boolean)
              .join("  ·  "),
            (p.mine ? "待我处理 · " : "") + phase(p.phase),
            "project",
            p.id,
          ),
        )
        .join("") || empty("没有符合条件的项目。"),
    );
}
const rights = (...r) => r.includes(room.role);
const canHandle = (lane) =>
  rights(lane, "lead") && (!room.board.assigned[lane] || room.board.assigned[lane].id === room.me);
function projectView() {
  const { info: i, board: b, role } = room,
    live = i.iteration && !["finished", "abandoned"].includes(i.phase);
  $("#bread").textContent = " / " + (room.trial_paths ? "本机示例" : room.name);
  const lead = rights("lead"),
    product = canHandle("product"),
    dev = canHandle("dev");
  const owner = (room.lane === "client" && room.signer) || b.assigned[room.lane]?.name || roles[room.lane];
  const trial = !!room.trial_paths;
  const head = `<div class="title"><div><h1>${trial ? "订阅升级示例" : esc(room.name)}</h1><small>${esc([...(trial ? ["本机脚本 · 不调用模型"] : []), phase(i.phase), owner ? "下一步 · " + owner : "", i.candidate ? "版本 " + i.candidate.slice(0, 9) : ""].filter(Boolean).join("　"))}</small></div><div class="actions">${button("refresh", "刷新", "quiet")}${product && !trial ? button("new", "提交需求", "major") : ""}</div></div>`;
  const alerts = b.events.filter((e) => e.to === room.me && !e.seen);
  let nav = `<nav class="tabs">${Object.entries(tabs)
    .map(([k, v]) =>
      button(
        "tab",
        v + (k === "events" && alerts.length ? " (" + alerts.length + ")" : ""),
        tab === k ? "on" : "",
        k,
      ),
    )
    .join("")}</nav>`;
  let content = "";
  const d = i.delivery;
  const events = b.events
    .slice()
    .reverse()
    .map((e) => line(e.body, e.by + " · " + date(e.time), e.to === room.me && !e.seen ? "未读" : ""));
  const rolesList = Object.entries(roles)
    .filter(([k]) => k !== "lead")
    .map(([k, r]) =>
      k === "client" && room.signer
        ? line(r, room.signer, "当前签收人")
        : line(r, b.assigned[k]?.name || "未指派", lead ? "指派" : "", lead ? "assign" : "", k),
    )
    .join("");
  if (tab === "work") {
    let active = "";
    if (i.iteration) {
      const a = room.work;
      const taskList = room.tasks
        .map((t) =>
          line(
            t.title || t.id,
            t.role +
              "　" +
              t.paths.join("、") +
              (t.depends.length ? " · 等待 " + t.depends.join("、") : ""),
            t.status === "ready" ? "待执行" : phase(t.status),
            live && dev && t.status === "done" ? "reopen" : "",
            t.id,
          ),
        )
        .join("");
      const checks = Object.entries({ ...i.reviews, ...i.checks })
        .map(([k, v]) => line(k, "", v === "pending" ? "待处理" : phase(v)))
        .join("");
      const pending = d?.issues?.some((x) => x.status === "changes");
      const controls = [
        live && room.receiver && dev
          ? button("notify", room.receiver.mode === "execute" ? "确认交给执行器" : "通知等待会话", "major")
          : "",
        live && room.runtime && ["build", "review", "verify"].includes(i.phase)
          ? button("run", "核对执行范围", "major")
          : "",
        live && lead && !trial ? button("preview", "绑定体验版本") : "",
        live && trial && room.checked_preview?.path && !room.preview
          ? button("tryResult", "试算结果", "major")
          : "",
        live && trial && room.preview && i.phase === "acceptance"
          ? button("tab", "逐条验收", "major", "review")
          : "",
        live && i.phase === "ready" && lead ? button("finish", "确认归档", "major") : "",
        product && room.can_revise ? button("revise", "变更规则") : "",
        i.iteration ? button("sources", "查看资料", "quiet") : "",
      ].join("");
      active =
        panel(
          "当前需求",
          pad(
            `<h2>${esc(i.request)}</h2>${pending ? '<p class="warn">客户退回此版本，请修改后重新送验。</p>' : ""}${a ? info("执行器 · " + phase(a.state) + "　" + (a.message || a.stage)) : ""}${controls ? `<div class="actions">${controls}</div>` : ""}`,
          ) +
            (room.decisions || [])
              .filter((x) => x.answer)
              .map((x) =>
                line(
                  x.question || "产品决议",
                  x.answer === "same_day"
                    ? "当天开始计费"
                    : x.answer === "next_day"
                      ? "次日开始计费"
                      : x.answer,
                ),
              )
              .join("") +
            (d?.rows || [])
              .map((x) =>
                line(
                  x.expected,
                  x.actual,
                  x.status === "pending" ? "待验收" : phase(x.status),
                  "tab",
                  "review",
                ),
              )
              .join(""),
        ) +
        (room.preview ? play(room.preview) : "") +
        (taskList || checks ? panel("开发与检查", taskList + checks) : "");
    }
    const draftPanel = panel(
      "待办需求 · " + b.drafts.length,
      b.drafts
        .map((x) =>
          line(
            x.request,
            x.owner + " · " + (x.approved ? "规则已确认" : "待确认规则"),
            x.approved ? "查看分工" : "核对需求",
            "draft",
            x.id,
          ),
        )
        .join("") || empty("暂无待办需求。"),
    );
    const risks = (i.risks || []).map((x) => line(x.acceptance, x.role)).join("");
    const history = panel("最近动态", events.slice(0, 4).join("") || empty("暂无动态"),
      trial ? "" : button("comment", "留言", "quiet"));
    const requests = b.drafts.length || !i.iteration ? draftPanel : "";
    const main = active + requests + (!trial && risks ? panel("风险与核查", risks) : "");
    const side = trial ? history : usagePanel(room.usage) + panel("分工", rolesList) + history;
    content = `<div class="grid"><div>${main}</div><div>${side}</div></div>`;
  } else if (tab === "review") {
    content = !d
      ? empty("开始需求后，在这里核对结果。")
      : (room.rerun.length && canHandle("qa")
          ? panel(
              "项目检查",
              room.rerun.map((k) => line(k, phase(i.checks[k]), "重新检查", "rerun", k)).join(""),
            )
          : "") +
        panel(
          `逐条验收 · ${d.passed} / ${d.total}`,
          d.rows
            .map((x) =>
              line(
                x.expected,
                [measurement(x), x.actual].filter(Boolean).join(" · "),
                x.status === "pending" ? "待核对" : phase(x.status),
                "verify",
                x.index,
              ),
            )
            .join("") || empty("无验收条件"),
        ) +
        panel(
          d.require_customer ? "客户签回 · " + phase(d.customer_status) : "客户反馈",
          pad(
            room.pending_signatures.map((p) => line(p.name, "待签回", "撤回", "withdraw", p.id)).join("") +
            `<div class="actions">${live && lead ? button("preview", "绑定体验版本") : ""}${live && lead && d.can_share ? button("publish", "交给客户", "major") : ""}${live && lead && i.phase === "ready" ? button("finish", "确认归档", "major") : ""}</div>` +
              info(
                d.same_version_rejected && d.require_customer
                  ? "客户已退回，需修改候选代码并重验。"
                  : d.require_customer
                    ? d.outstanding.length
                      ? "尚未确认第 " + d.outstanding.join("、") + " 条"
                      : "本版验收条件已全部确认。"
                    : "本轮不强制客户签回。",
              ),
          ) +
            d.feedback
              .map((x) =>
                line("第 " + x.index + " 条 · " + phase(x.outcome), x.note, x.current ? "当前" : "历史"),
              )
              .join("") +
            d.shares
              .map((x) =>
                line(
                  "验收单 " + x.id.slice(0, 8),
                  date(x.time),
                  !x.current ? "旧版" : x.replied ? "已回执" : "等待反馈",
                ),
              )
              .join(""),
        ) +
        (room.preview ? play(room.preview) : "");
  } else if (tab === "design") {
    content =
      panel(
        "设计复核",
        room.design
          .map((x) =>
            line(
              x.body,
              x.by + " · " + x.candidate.slice(0, 9),
              x.review?.candidate === i.candidate && (x.review.target ?? null) === room.review_target ? "已复核" : "待复核",
              "images",
              x.id,
            ),
          )
          .join("") || empty("暂无标注。"),
        live && canHandle("design") ? button("design", "对照截图", "major") : "",
      ) + (room.preview ? play(room.preview) : "");
  } else if (tab === "team") {
    content = `<div class="grid"><div>${panel("项目成员", room.members.map((x) => line(x.name, roles[x.role], room.me === "owner" && x.id !== "owner" ? "管理" : "", room.me === "owner" && x.id !== "owner" ? "manage" : "", x.id)).join(""), room.me === "owner" ? button("invite", "邀请成员", "major") : "")}</div><div>${panel("责任人", rolesList)}</div></div>`;
  } else {
    content =
      panel(
        "动态与提醒",
        events.join("") || empty("暂无动态"),
        `<div>${alerts.length ? button("seen", "标为已读", "quiet") : ""}${button("comment", "留言或提醒", "major")}</div>`,
      ) +
      (b.editions.length
        ? panel(
            "历次规则",
            b.editions.map((x) => line(x.id, x.criteria.join(" · "), x.candidate.slice(0, 9))).join(""),
          )
        : "");
  }
  page.innerHTML = head + nav + content;
  loadPreview(room.preview);
}
function measurement(x) {
  const m = x.measurement;
  if (!m) return x.spec ? "等待检查输出实测值" : "";
  return `${m.check} 实测 ${m.value} ${m.unit === "CNY" ? "元" : m.unit} · ${m.ok ? "符合预期" : "不匹配"}`;
}
function play(asset) {
  if (!asset) return "";
  return panel(
    "体验当前版本",
    asset.url
      ? pad(
          `<a target="_blank" rel="noopener noreferrer" href="${esc(asset.url)}">打开外部预览 ↗</a><small>外部内容可能更新，请核对版本。</small>`,
        )
      : '<iframe title="交付预览" sandbox="allow-scripts" referrerpolicy="no-referrer"></iframe>',
  );
}
function loadPreview(asset) {
  if (!asset?.html || !$("iframe")) return;
  $("iframe").srcdoc =
    `<meta http-equiv="Content-Security-Policy" content="default-src 'none';script-src 'unsafe-inline';style-src 'unsafe-inline';img-src data:;connect-src 'none';form-action 'none';base-uri 'none'">` +
    asset.html;
}
function client() {
  $("#bread").textContent = " / 客户验收";
  const doc = room.delivery;
  if (!doc) {
    page.innerHTML = empty("暂无可验收的版本。交付后这里会自动更新。");
    return;
  }
  const { packet, replied, archived, answers, preview } = doc;
  page.innerHTML = `<div class="delivery"><div class="title"><div><h1>${esc(packet.title)}</h1><small>版本 ${esc(packet.candidate.slice(0, 9))}　${archived ? "已归档" : replied ? "意见已送达" : "待你确认"}</small></div>${button("refresh", "刷新", "quiet")}</div>${play(preview)}${panel(
    "验收结果",
    packet.items
      .map((x, n) => {
        const a = answers.find((y) => y.index === x.index);
        return `<div class="pad customer-row"><h3>${n + 1}. ${esc(x.text)}</h3><p>${esc(x.result)}</p>${a ? info(phase(a.outcome) + "　" + a.note) : archived ? "" : `<div class="actions"><label><input type="radio" name="cl${n}" value="pass">符合预期</label><label><input type="radio" name="cl${n}" value="changes">需要调整</label></div><textarea aria-label="反馈 ${n + 1}" id="c${n}" placeholder="退回时请说明原因"></textarea>`}</div>`;
      })
      .join("") + (replied || archived ? "" : pad(button("reply", "提交反馈", "major"))),
  )}</div>`;
  loadPreview(preview);
}

const documents = (files) =>
  (files || [])
    .map(
      (f) =>
        `<details><summary>${esc(f.name)}</summary>${f.image ? `<img style="max-width:100%" alt="" src="${esc(f.image)}">` : ""}<pre>${esc(f.text || f.note || "仅原件，未提取文字")}</pre></details>`,
    )
    .join("");
function compose(x = {}) {
  editor = { ...x, files: x.files || [] };
  const can = canHandle("product");
  show(
    "整理需求",
    field("这次要解决什么", "request", x.request, "写下目标，或从文档中提取", 2) +
      (!x.id
        ? `<div class="twins">${choose("需求资料", "uploads", true)}${choose("整个文件夹", "folder", true)}</div>` +
          info("原件存入项目所在电脑。仅确认的目标和验收条件进入任务书。")
        : "") +
      documents(x.documents) +
      field("验收条件，每行一条", "criteria", x.criteria?.join("\n"), "描述可以验证的结果", 4) +
      `<label><input id="require" type="checkbox" ${x.require_customer === false ? "" : "checked"} ${x.id && x.require_customer ? "disabled" : ""}>归档前需客户确认</label><div id="questions" class="section"></div>`,
    can
      ? button("prepare", "提取并核对") +
          button("draftSave", "保存待办") +
          button("approve", "确认规则", "major")
      : "",
  );
  $("#folder")?.setAttribute("webkitdirectory", "");
  const inherited = (x.inherited || []).map((q) => ({ ...q, required: true, inherited: true }));
  Requirements.mount($("#questions"), [...(x.suggestions || []), ...inherited], x.decisions, x.criteria);
}
async function fields() {
  const files = [...($("#uploads")?.files || []), ...($("#folder")?.files || [])];
  if (files.length > 32 || files.reduce((n, f) => n + f.size, 0) > 24 * 1024 * 1024)
    throw Error("请选择最多 32 份资料，合计不超过 24 MiB。");
  return {
    id: editor.id,
    files: files.length ? await Promise.all(files.map(fileData)) : editor.files,
    request: value("request"),
    criteria: lines("criteria"),
    decisions: Requirements.read($("#questions")),
    require_customer: $("#require").checked,
  };
}
let dispatch, order;
function displayPlan(x) {
  editor = x;
  show(
    "确认分工",
    line(x.request, x.approved ? "产品决议 · " + x.approved : "等待产品确认") +
      (x.resolved || x.criteria).map((c, n) => line(n + 1 + ". " + c)).join("") +
      (room.trial_paths
        ? line("本机示例", room.trial_paths.join("、"))
        : field("可修改的项目文件，每行一个", "paths", "", "留空按项目分析推荐", 3)),
    (canHandle("product") ? button("edit", "重新核对规则", "quiet") : "") +
      (x.approved ? button("plan", "预览分工", "major") : ""),
  );
}
const money = (m) => (m ? m.value + " " + (m.unit === "CNY" ? "元" : m.unit) : "");
function inspect(x) {
  const d = room.info.delivery,
    m = x.measurement;
  const can = d.can_record && canHandle("qa");
  show(
    "验收第 " + x.index + " 条",
    `<h3>${esc(x.expected)}</h3>` +
      info(measurement(x)) +
      (m
        ? info(
            "检查版本 " +
              m.candidate.slice(0, 9) +
              "　" +
              date(m.time) +
              "　命令标识 " +
              m.command_digest.slice(0, 10),
          )
        : "") +
      (x.by ? line(x.by + " · " + phase(x.status), x.actual + " · " + x.evidence) : "") +
      (can
        ? field("实际结果", "actual", money(m), "填写本次实际观察到的结果", 2) +
          field("核查依据", "evidence", "", "测试编号、复现步骤或检查结果", 3)
        : info("独立评审、项目检查和设计复核通过后可由验收人登记。")),
    can ? button("reject", "退回", "", x.index) + button("pass", "验收通过", "major", x.index) : "",
  );
}
async function imageInput() {
  const a = $("#base").files[0],
    b = $("#result").files[0];
  if (!a || !b) return;
  if (a.size > 4194304 || b.size > 4194304) throw Error("单张图片最多 4 MiB。");
  art = await Promise.all([fileData(a), fileData(b)]);
  point = null;
  pictures(
    [a, b].map((file, i) => "data:" + file.type + ";base64," + art[i].data),
    true,
  );
}
function pictures(src, mark) {
  $("#pictures").innerHTML = src
    .map(
      (url, i) =>
        `<div>${info(i ? "实测" : "设计稿")}<button type="button" class="picture" aria-label="${i ? "实测图" : "设计图"}"><img src="${esc(url)}" alt=""></button></div>`,
    )
    .join("");
  function place() {
    all(".picture").forEach((pic) => {
      pic.querySelector("i")?.remove();
      if (point) pic.insertAdjacentHTML("beforeend", `<i style="left:${point[0]}%;top:${point[1]}%"></i>`);
    });
    $("#position").textContent = point
      ? "位置 " + point[0] + "% · " + point[1] + "%"
      : "点击图片定位，也可聚焦图片后用方向键调整。";
  }
  place();
  if (mark)
    all(".picture").forEach((pic) => {
      pic.onclick = (e) => {
        const r = pic.getBoundingClientRect();
        point = e.detail
          ? [
              Math.round((100 * (e.clientX - r.left)) / r.width),
              Math.round((100 * (e.clientY - r.top)) / r.height),
            ]
          : point || [50, 50];
        place();
      };
      pic.onkeydown = (e) => {
        const moves = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0] },
          d = moves[e.key];
        if (!d) return;
        e.preventDefault();
        point = (point || [50, 50]).map((v, i) => Math.min(100, Math.max(0, v + d[i])));
        place();
      };
    });
}
const pair = '<div class="twins section" id="pictures"></div><p class="hint" id="position"></p>';
function inviteLink(link) {
  show(
    "一次性邀请",
    info("请私下交给指定成员，30 分钟内有效。以 127.0.0.1 开头的链接仅限本机。") +
      field("邀请链接", "link", link),
    button("copyLink", "复制链接", "major"),
  );
  $("#link").readOnly = true;
  $("#link").select();
}
function publicItems() {
  return room.info.delivery.rows.map((x) => ({
    index: x.index,
    text: value("txt" + x.index),
    result: value("out" + x.index),
  }));
}
let outgoing;
async function action(act, id) {
  const i = room?.info;
  switch (act) {
    case "close":
      dialog.close();
      break;
    case "logout":
      await api("logout");
      login("已退出。再次进入请向负责人领取新链接。");
      break;
    case "home":
      pid = "";
      tab = "work";
      await sync(true);
      break;
    case "project":
      pid = id;
      tab = "work";
      await sync(true);
      break;
    case "mine":
      mine = !mine;
      list();
      break;
    case "refresh":
      await sync(true);
      break;
    case "tab":
      tab = id;
      projectView();
      break;
    case "new":
      compose();
      break;
    case "draft": {
      const x = room.board.drafts.find((r) => r.id === id);
      if (x.approved || !canHandle("product")) displayPlan(x);
      else compose({ ...x, documents: (await api("materials", { id })).files });
      break;
    }
    case "edit":
      compose({ ...editor, documents: (await api("materials", { id: editor.id })).files });
      break;
    case "prepare": {
      const data = await fields(),
        r = await api("prepare", data);
      compose({ ...r, id: data.id, files: data.files });
      break;
    }
    case "draftSave":
      await commit("draft", await fields(), "需求已保存");
      break;
    case "approve":
      await commit("decide", await fields(), "规则已确认，可核对分工");
      break;
    case "plan": {
      dispatch = { id: editor.id, paths: room.trial_paths || lines("paths") };
      const r = await api("plan", dispatch);
      dispatch.at = r.at;
      show(
        "核对任务与验收",
        `<h3>${esc(editor.request)}</h3>` +
          (r.tasks.map((t) => line(t.title || t.id, t.paths.join("、"), t.role)).join("") ||
            line("单人实现", r.writer)) +
          line(room.trial_paths ? "本机脚本复核" : "独立评审", r.reviews.join("、")) +
          (r.blockers.includes("git") ? info("开发需要已有 Git 提交。请打开已提交的项目根目录，或在桌面试用示例。") : "") +
          (r.blockers.includes("checks") ? info("项目尚未配置自动检查，开发后需手动验证。") : "") +
          r.criteria.map((t, n) => line("验收 " + (n + 1), t)).join("") +
          info((r.require_customer ? "归档前需客户确认。" : "") + "建立任务后，须另行授权执行。"),
        button("backPlan", "返回修改") +
          (canHandle("dev") ? button("start", "建立开发任务", "major") : ""),
      );
      break;
    }
    case "backPlan":
      displayPlan(editor);
      if ($("#paths")) $("#paths").value = dispatch.paths.join("\n");
      break;
    case "start":
      await commit("start", dispatch, "已建立任务，等待执行");
      break;
    case "sources":
      show("需求资料", documents((await api("materials")).files) || empty("未附加文件。"));
      break;
    case "notify":
      await commit(
        "notify",
        { receiver: room.receiver.id },
        room.receiver.mode === "execute" ? "执行器已接收" : "会话已接收通知，尚未派工",
      );
      break;
    case "reopen":
      show(
        "重开开发任务",
        line(id) +
          field("需要修正什么", "reason", "", "说明问题或引用退回意见", 3) +
          info("下游任务、验收和签回将需要重新核对。"),
        button("reopenSave", "确认返工", "major", id),
      );
      break;
    case "reopenSave":
      await commit("reopen", { id, body: value("reason") }, "已重开任务");
      break;
    case "rerun":
      show(
        "复验项目检查",
        line(id) + info("在项目电脑上运行已授权的检查。当前版本需要重新验收。"),
        button("rerunConfirm", "运行检查", "major", id),
      );
      break;
    case "rerunConfirm":
      await commit("rerun", { name: id }, "已请求复验，结果将显示在动态中");
      break;
    case "run": {
      const scope = await api("run");
      order = scope.confirm;
      show(
        "执行授权",
        line("执行器", room.trial_paths ? "本机示例脚本" : room.runtime.runtime) +
          line("文件范围", scope.paths.join("、") || "只读") +
          line("检查", room.runtime.run_checks ? scope.checks.join("、") : "不运行") +
          info(
            room.trial_paths
              ? "只修改示例副本。不联网，不调用模型。"
              : room.runtime.allow_write
              ? "仅允许在以上范围修改。请先核对项目和模型的数据授权。"
              : "仅允许独立评审和已授权检查。",
          ),
        button("execute", "确认执行", "major"),
      );
      break;
    }
    case "execute":
      await commit("run", { at: order }, "已提交，等待执行器回报");
      break;
    case "revise":
      show(
        "变更本轮规则",
        info("中止原版本并保留记录。上次的测试和客户签回失效，修改规则后需重新送验。代码不会回滚。") +
          field("为什么要变更", "body", "", "", 3),
        button("change", "建立变更草稿", "major"),
      );
      break;
    case "change":
      await commit("revise", { body: value("body") }, "请重新确认规则");
      break;
    case "invite":
      show(
        "邀请项目成员",
        field("姓名", "name") +
          select("职责", "role", Object.entries(roles)) +
          info("内部成员能看到项目资料。客户只看到明确交给自己的版本。"),
        button("add", "生成邀请", "major"),
      );
      break;
    case "add":
      inviteLink((await api("invite", { name: value("name"), role: value("role") })).link);
      await sync(true);
      break;
    case "manage":
      show(
        "管理成员",
        info("重新邀请或撤销后，旧链接与现有会话立即失效。"),
        button("revoke", "撤销访问", "", id) + button("renew", "重新邀请", "major", id),
      );
      break;
    case "renew":
      inviteLink((await api("renew", { id })).link);
      break;
    case "revoke":
      await commit("revoke", { id }, "已撤销访问");
      break;
    case "copyLink":
      try {
        await navigator.clipboard.writeText(value("link"));
        dialog.close();
        notice("已复制");
      } catch {
        $("#link").select();
        throw Error("请复制所选链接。");
      }
      break;
    case "assign":
      show(
        "指派" + roles[id],
        select(
          "负责人",
          "to",
          [["", "取消指派"], ...users((x) => x.role === id || (id !== "client" && x.role === "lead"))],
          room.board.assigned[id]?.id,
        ),
        button("assignSave", "保存", "major", id),
      );
      break;
    case "assignSave":
      await commit("assign", { lane: id, to: value("to") });
      break;
    case "comment":
      show(
        "留言或提醒",
        select("提醒对象", "to", [["", "仅记录"], ...users((m) => m.role !== "client")]) +
          field("内容", "body", "", "", 4),
        button("post", "发布到项目", "major"),
      );
      break;
    case "post":
      await commit("comment", { body: value("body"), to: value("to") });
      break;
    case "seen":
      await commit("seen");
      break;
    case "verify":
      inspect(i.delivery.rows.find((x) => x.index === +id));
      break;
    case "pass":
    case "reject":
      await commit(
        "verify",
        {
          index: +id,
          outcome: act === "pass" ? "pass" : "changes",
          actual: value("actual"),
          evidence: value("evidence"),
        },
        "验收已记录",
      );
      break;
    case "design": {
      art = [];
      point = null;
      const fmt = "image/png,image/jpeg,image/webp";
      show(
        "标记界面差异",
        info("两张图片将保存在项目中，仅对内部成员可见。") +
          `<div class="twins">${choose("设计稿", "base", false, fmt)}${choose("实测截图", "result", false, fmt)}</div>` +
          pair +
          field("需要修改什么", "body", "", "", 2),
        button("newImage", "提交标注", "major"),
      );
      for (const f of [$("#base"), $("#result")])
        f.onchange = () => {
          art = [];
          point = null;
          imageInput().catch(fail);
        };
      break;
    }
    case "newImage":
      if (!point) throw Error("请在实测图上标出位置。");
      await commit("design", { images: art, point, body: value("body") });
      break;
    case "images": {
      const x = room.design.find((r) => r.id === id),
        res = await api("images", { id });
      const can = canHandle("design") && !["finished", "abandoned"].includes(i.phase);
      point = x.point;
      show(
        "设计标注",
        line(x.body, x.by + " · " + x.candidate.slice(0, 9)) +
          pair +
          (x.review ? line(x.review.body, x.review.by + " · " + x.review.candidate.slice(0, 9)) : "") +
          (can ? field("本版本复核依据", "body", "", "", 3) : ""),
        can ? button("resolve", "确认已解决", "major", id) : "",
      );
      pictures(res.images, false);
      break;
    }
    case "resolve":
      await commit("resolve", { id, body: value("body") });
      break;
    case "withdraw":
      show("撤回待签单", info("原收件人将无法查看或签回此单。已保存的内容不会被删除。"),
        button("withdrawNow", "确认撤回", "major", id));
      break;
    case "withdrawNow":
      await commit("withdraw", { id }, "已撤回，可重新指派客户");
      break;
    case "tryResult":
      await commit("preview", { source: room.checked_preview.path });
      break;
    case "preview":
      show(
        "绑定实际版本",
        select("独立 HTML", "source", [["", "选择项目文件"], ...room.files.map((x) => [x, x])]) +
          field("或填写受信任的 HTTPS 预览地址", "url", "", "https://…") +
          info(room.checked_preview?.path
            ? "检查已验证 " + room.checked_preview.path + "。选用其他文件前请重新运行检查。"
            : "手动绑定后需核对页面。更换内容会重新验收。外部链接内容无法锁定。"),
        button("bind", "保存并预览", "major"),
      );
      break;
    case "bind":
      await commit("preview", { source: value("url") || value("source") });
      break;
    case "publish": {
      if (!room.preview) throw Error("请先绑定实际版本。");
      const clients = users((x) => x.role === "client");
      if (!clients.length) throw Error("先在成员页邀请客户。");
      show(
        "制作客户验收单",
        select("接收人", "to", clients, room.board.assigned.client?.id) +
          field("对外标题", "name") +
          info(room.checked_preview?.path
            ? "已验证 " + room.checked_preview.path + "。请核对可以公开的结果。"
            : room.preview.url ? "外部地址内容无法锁定。请核对当前版本与实测结果。" : "此页面由团队手动核对。请确认交付内容。") +
          i.delivery.rows
            .map(
              (x) =>
                field("条件 " + x.index, "txt" + x.index, x.expected) +
                field("实测结果", "out" + x.index, money(x.measurement)),
            )
            .join(""),
        button("proof", "预览对外内容", "major"),
      );
      break;
    }
    case "proof":
      outgoing = { title: value("name"), to: value("to"), items: publicItems() };
      if (!outgoing.title || outgoing.items.some((x) => !x.text || !x.result))
        throw Error("请补齐标题、条件和结果。");
      show(
        "确认交给 " + room.members.find((x) => x.id === outgoing.to).name,
        `<h2>${esc(outgoing.title)}</h2>` +
          outgoing.items.map((x) => line(x.text, x.result)).join("") +
          info("包含上方文字和当前版本的体验入口。"),
        button("backProof", "返回修改") + button("send", "交给客户", "major"),
      );
      break;
    case "backProof":
      await action("publish");
      $("#name").value = outgoing.title;
      $("#to").value = outgoing.to;
      for (const x of outgoing.items) {
        $("#txt" + x.index).value = x.text;
        $("#out" + x.index).value = x.result;
      }
      break;
    case "send":
      await commit("publish", outgoing, "客户现在可以体验并反馈");
      break;
    case "reply": {
      const pkt = room.delivery.packet,
        items = pkt.items.map((r, n) => ({
          index: r.index,
          outcome: $(`input[name="cl${n}"]:checked`)?.value,
          note: value("c" + n),
        }));
      if (items.some((x) => !x.outcome || (x.outcome === "changes" && !x.note)))
        throw Error("请逐项确认，并说明退回原因。");
      await commit("reply", { share_id: pkt.share_id, items }, "反馈已送达");
      break;
    }
    case "finish":
      show("确认归档", info("归档后本轮记录将只读。"), button("archive", "归档当前版本", "major"));
      break;
    case "archive":
      await commit("finish", {}, "已归档");
      break;
  }
}
document.addEventListener("click", async (e) => {
  const el = e.target.closest("button[data-act]");
  if (!el || acting) return;
  acting = true;
  el.disabled = true;
  $("#error").textContent = "";
  try {
    await action(el.dataset.act, el.dataset.id);
  } catch (error) {
    fail(error);
  } finally {
    acting = false;
    el.disabled = false;
  }
});
enter().catch(login);
