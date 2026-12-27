"use strict";
const $ = (s) => document.querySelector(s);
let en = false,
  stage = 1,
  selectedTask = null,
  windows = false;
const pair = (zh, english) => (en ? english : zh);
const labels = {
  ready: ["可开始", "Ready"],
  waiting: ["等待依赖", "Waiting"],
  active: ["进行中", "Running"],
  done: ["完成", "Done"],
  pending: ["待处理", "Pending"],
  fix: ["需返工", "Rework"],
  stale: ["需重审", "Expired"],
  passed: ["通过", "Passed"],
};
const scenes = [
  [
    ["按文件分工", "Assign files"],
    ["同一租户内，每位用户只计费一次。", "Count each user once per tenant."],
    [0, 0, 0],
    ["ready", "ready", "waiting", "pending", "pending"],
  ],
  [
    ["并行开发", "Work in parallel"],
    ["权限和计费各用一个工作树，合并后再测试。", "Merge access and billing changes before testing."],
    [0, 0, 0],
    ["active", "active", "waiting", "pending", "pending"],
  ],
  [
    ["计费评审未通过", "Billing review failed"],
    ["同一用户加入两个项目时，系统会重复计费。", "A user in two projects gets billed twice."],
    [3, 2, 0],
    ["done", "done", "done", "fix", "pending"],
  ],
  [
    ["修复重复计费", "Fix double billing"],
    ["保留权限改动，修正计费逻辑后重跑测试。", "Keep the access change. Fix billing and rerun tests."],
    [1, 0, 0],
    ["done", "active", "waiting", "stale", "pending"],
  ],
  [
    ["核对计费结果", "Check the result"],
    [
      "同一用户加入两个项目，只计一个席位。测试登记依据，客户核对本版本。",
      "One user in two projects counts as one seat. QA records the evidence. The client reviews this version.",
    ],
    [3, 3, 1],
    ["done", "done", "done", "passed", "passed"],
  ],
];
const roles = [
  [
    "身份与权限",
    "Access",
    "access.py",
    "只允许查询当前租户的成员。",
    "Limit access to members of the current tenant.",
  ],
  [
    "计费与支付",
    "Billing",
    "billing.py",
    "按用户去重，排除停用账号。",
    "Count unique active users across projects.",
  ],
  [
    "自动化测试",
    "Tests",
    "test_service.py",
    "覆盖跨项目、跨租户和停用账号。",
    "Test multiple projects, tenants and disabled users.",
  ],
  [
    "独立评审",
    "Review",
    null,
    "由三位评审员分别核对代码、权限和计费。",
    "Check code, access and billing independently.",
  ],
  [
    "项目检查",
    "Checks",
    "unit",
    "对最终代码运行单元测试。",
    "Run unit tests against the reviewed changes.",
  ],
];
function select(container, index) {
  document
    .querySelectorAll(container + " button")
    .forEach((el, i) => el.setAttribute("aria-pressed", String(i === index)));
}
function showTask(index) {
  selectedTask = index;
  document.querySelectorAll(".task").forEach((row, i) => {
    row.setAttribute("aria-pressed", String(i === index));
  });
  const role = roles[index];
  const [title, body] = scenes[stage];
  $("#story-title").textContent = role ? pair(role[0], role[1]) : pair(...title);
  $("#story-text").textContent = role ? pair(role[3], role[4]) : pair(...body);
}
function render() {
  const [, , counts, statuses] = scenes[stage];
  select("#phases", stage);
  $("#next").textContent = stage === 4 ? pair("重新演示", "Start over") : pair("下一阶段", "Next stage");
  $("#meters").innerHTML = counts
    .map((n, i) => {
      const total = i === 2 ? 1 : 3;
      return `<div>${pair(["开发", "评审", "检查"][i], ["Build", "Review", "Checks"][i])}<b>${n} / ${total}</b></div>`;
    })
    .join("");
  $("#tasks").innerHTML = roles
    .map(([zh, english, file], i) => {
      const status = statuses[i];
      return `<button class="task" aria-controls="story"><strong>${pair(zh, english)}</strong><code>${file || pair("代码、权限、计费", "Code, access, billing")}</code><span class="status ${status === "stale" ? "fix" : status}">${pair(...labels[status])}</span></button>`;
    })
    .join("");
  document.querySelectorAll(".task").forEach((row, i) => {
    row.onclick = () => showTask(i === selectedTask ? null : i);
  });
  showTask(selectedTask);
}
let timer;
function command() {
  clearTimeout(timer);
  select("#platform", Number(windows));
  $("#cmd").textContent = windows
    ? 'py -3 "$HOME\\Downloads\\repo-agency.pyz" ui'
    : "python3 ~/Downloads/repo-agency.pyz ui";
  $("#copy").textContent = pair("复制命令", "Copy");
}
const menu = $("#menu");
function toggleMenu(open) {
  menu.setAttribute("aria-expanded", String(open));
}
menu.onclick = () => toggleMenu(menu.getAttribute("aria-expanded") !== "true");
document.addEventListener("click", (event) => {
  if (!menu.contains(event.target)) toggleMenu(false);
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && menu.getAttribute("aria-expanded") === "true") {
    toggleMenu(false);
    menu.focus();
  }
});
$("header").addEventListener("focusout", (event) => {
  if (event.relatedTarget && !$("header").contains(event.relatedTarget)) toggleMenu(false);
});
const translated = [...document.querySelectorAll("[data-en]")].map((n) => [n, n.innerHTML]);
const title = document.title;
function language() {
  document.documentElement.lang = pair("zh-CN", "en");
  document.title = pair(title, "Repo Agency · Coordinate development and client sign-off");
  $("#phases").setAttribute("aria-label", pair("示例阶段", "Workflow"));
  $("#platform").setAttribute("aria-label", pair("操作系统", "Operating system"));
  $("#sections").setAttribute("aria-label", pair("导航", "Navigation"));
  menu.setAttribute("aria-label", pair("导航菜单", "Navigation menu"));
  $("#lang").textContent = pair("EN", "中文");
  $("#lang").setAttribute("aria-label", pair("Switch to English", "切换为中文"));
  $("#guide").href = "https://github.com/alobe/repo-agency/blob/main/" + pair("README.md", "README.en.md");
  for (const [el, zh] of translated) el.innerHTML = pair(zh, el.dataset.en);
  command();
  render();
}
$("#lang").onclick = () => {
  en = !en;
  language();
};
document.querySelectorAll("#phases button").forEach(
  (b, i) =>
    (b.onclick = () => {
      stage = i;
      selectedTask = null;
      render();
    }),
);
$("#next").onclick = () => {
  stage = (stage + 1) % scenes.length;
  selectedTask = null;
  render();
};
document.querySelectorAll("#platform button").forEach(
  (b, i) =>
    (b.onclick = () => {
      windows = i === 1;
      command();
    }),
);
async function copyText(source) {
  try {
    await navigator.clipboard.writeText(source.textContent.trim().replace(/\s+/g, " "));
    return pair("已复制", "Copied");
  } catch {
    const details = source.closest("details");
    if (details) details.open = true;
    const range = document.createRange();
    range.selectNodeContents(source);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    return pair("手动复制", "Select text");
  }
}
$("#copy").onclick = async () => {
  $("#copy").textContent = await copyText($("#cmd"));
  clearTimeout(timer);
  timer = setTimeout(command, 2200);
};
document.querySelectorAll("[data-copy]").forEach((button) => {
  let reset;
  const output = button.querySelector("[aria-live]");
  const original = output.textContent;
  button.onclick = async () => {
    output.textContent = await copyText($("#" + button.dataset.copy));
    clearTimeout(reset);
    reset = setTimeout(() => {
      output.textContent = pair(original, output.dataset.en);
    }, 2200);
  };
});
language();
