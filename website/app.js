"use strict";
const $ = (s) => document.querySelector(s);
let en = false,
  stage = 1,
  windows = false;
const pair = (zh, english) => (en ? english : zh);
const labels = {
  ready: ["就绪", "Ready"],
  waiting: ["等待依赖", "Waiting"],
  active: ["执行中", "Running"],
  done: ["已完成", "Done"],
  pending: ["待处理", "Pending"],
  fix: ["需返工", "Rework"],
  stale: ["已失效", "Expired"],
  passed: ["通过", "Passed"],
};
const scenes = [
  [
    ["从文件依赖开始分工", "Plan from file dependencies"],
    [
      "目标是同一租户下的有效用户只计费一次。权限和计费各有负责人，测试依赖两边的结果。",
      "Bill each active user once per tenant. Assign access and billing separately. The test task needs both results.",
    ],
    [0, 0, 0],
    ["ready", "ready", "waiting", "pending", "pending"],
  ],
  [
    ["权限和计费，可以同时开发", "Build two changes in parallel"],
    [
      "两位助手各自在独立的 Git 工作树里修改文件。权限和计费互不依赖，等两边都完成，再跑集成测试。",
      "Two agents work on separate files in isolated Git worktrees. Integration tests wait for both changes.",
    ],
    [0, 0, 0],
    ["active", "active", "waiting", "pending", "pending"],
  ],
  [
    ["三位评审，检查同一版代码", "Review the same code"],
    [
      "实现完成后，代码和权限评审已通过。计费评审发现一名用户加入两个项目会多计一个席位，要求返工。",
      "Code and access reviews pass. The billing reviewer finds that a user in two projects is counted twice and requests a fix.",
    ],
    [3, 2, 0],
    ["done", "done", "done", "fix", "pending"],
  ],
  [
    ["重开计费，保留权限成果", "Reopen only affected work"],
    [
      "计费和依赖它的测试需要重做。权限代码仍然有效。修改后要重新评审，旧版本的通过记录不能用于归档。",
      "Reopen billing and its downstream tests. Keep the access change. The updated code needs fresh reviews before it can be archived.",
    ],
    [1, 0, 0],
    ["done", "active", "waiting", "stale", "pending"],
  ],
  [
    ["证据齐全，再归档", "Archive with evidence"],
    [
      "去重逻辑通过了独立复审，项目测试也已通过。检查交接记录，确认本轮目标和验收条件都已满足，就可以归档。",
      "Fresh reviews approve the fix, and the project tests pass. Read the handoff and confirm the acceptance criteria before archiving.",
    ],
    [3, 3, 1],
    ["done", "done", "done", "passed", "passed"],
  ],
];
const roles = [
  ["身份与权限", "Access", "access.py"],
  ["计费与支付", "Billing", "billing.py"],
  ["自动化测试", "Tests", "test_service.py"],
  ["独立评审", "Review", null],
  ["项目验收", "Checks", "unit"],
];
function select(container, index) {
  document
    .querySelectorAll(container + " button")
    .forEach((el, i) => el.setAttribute("aria-pressed", String(i === index)));
}
function render() {
  const [title, body, counts, statuses] = scenes[stage];
  select("#phases", stage);
  $("#story-title").textContent = pair(...title);
  $("#story-text").textContent = pair(...body);
  $("#next").textContent = stage === 4 ? pair("重新演示", "Start over") : pair("下一阶段", "Next stage");
  $("#meters").innerHTML = counts
    .map((n, i) => {
      const total = i === 2 ? 1 : 3;
      return `<div>${pair(["开发", "评审", "验收"][i], ["Build", "Review", "Checks"][i])}<b>${n} / ${total}</b><i style="--value:${(n / total) * 100}%"></i></div>`;
    })
    .join("");
  $("#tasks").innerHTML = roles
    .map(([zh, english, file], i) => {
      const status = statuses[i];
      return `<div class="task"><strong>${pair(zh, english)}</strong><code>${file || pair("代码 · 权限 · 计费", "Code · Access · Billing")}</code><span class="status ${status === "passed" ? "done" : status === "stale" ? "fix" : status}">${pair(...labels[status])}</span></div>`;
    })
    .join("");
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
  document.title = pair(title, "Repo Agency · Coordinate coding agents in your repository");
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
      render();
    }),
);
$("#next").onclick = () => {
  stage = (stage + 1) % scenes.length;
  render();
};
document.querySelectorAll("#platform button").forEach(
  (b, i) =>
    (b.onclick = () => {
      windows = i === 1;
      command();
    }),
);
$("#copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("#cmd").textContent);
    $("#copy").textContent = pair("已复制", "Copied");
  } catch {
    const range = document.createRange();
    range.selectNodeContents($("#cmd"));
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    $("#copy").textContent = pair("请手动复制", "Copy manually");
  }
  clearTimeout(timer);
  timer = setTimeout(command, 2200);
};
language();
