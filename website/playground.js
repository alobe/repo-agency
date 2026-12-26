"use strict";

// All planning state is ephemeral. Insert visitor text as text nodes, including in copied plans.
(() => {
  const request = $("#request");
  const files = $("#paths");
  const copy = $("#copy-plan");
  const presets = [...document.querySelectorAll("[data-example]")];
  const samples = [
    [
      "按租户统计有效席位，同一用户跨项目只计费一次。",
      "Count active seats per tenant. Bill a user just once across projects.",
    ],
    [
      "为订单列表增加分页 API 和前端页面，并补充端到端测试。",
      "Add a paginated API for orders, build the frontend and cover it with an end-to-end test.",
    ],
    [
      "增加数据导出接口，只允许有权限的用户下载，个人信息必须脱敏。",
      "Add a data export API, check permissions and redact personal data.",
    ],
  ];
  // Localized role label, suggested work in each language, and the English review check.
  const reviewer = (name, check) => [name, null, null, check];
  const briefs = {
    identity: [
      "身份与权限",
      "划定访问范围，落实身份与权限校验。",
      "Enforce identity and access boundaries.",
      "Test allowed and denied access, including cross-tenant access where relevant.",
    ],
    billing: [
      "计费与支付",
      "实现计费规则，防止重试或重复记录导致多扣款。",
      "Implement billing rules and guard against duplicate charges.",
      "Check amounts and usage at the boundaries. Repeat a request to rule out double billing.",
    ],
    privacy: reviewer("隐私保护", "Use synthetic data to check visible fields, recipients and retention."),
    security: reviewer(
      "应用安全",
      "Test rejection of invalid inputs and verify that errors expose no credentials.",
    ),
    migration: [
      "数据库可靠性",
      "安排数据变更、兼容处理和恢复步骤。",
      "Plan compatible data changes and recovery steps.",
      "Verify compatibility, migration order and recovery on test data.",
    ],
    api: [
      "接口开发",
      "约定请求字段、返回格式和异常响应。",
      "Define requests, response fields and error handling.",
      "Test normal and boundary inputs, errors and client compatibility.",
    ],
    frontend: [
      "前端开发",
      "实现页面交互，处理加载、空白和错误状态。",
      "Implement the UI, including loading, empty and error states.",
      "Exercise the main interaction and edge cases. Attach UI test evidence.",
    ],
    i18n: [
      "国际化",
      "适配语言或时区，补齐缺省时的显示逻辑。",
      "Support target locales or time zones and fallback behavior.",
      "Compare target and default locales or time zones. Check missing settings.",
    ],
    performance: reviewer(
      "性能测试",
      "Use the same load and data size. Record conditions and measurements.",
    ),
    delivery: [
      "构建与交付",
      "整理构建与发布配置，准备回退步骤。",
      "Prepare build and release configuration with rollback steps.",
      "Check the build or delivery configuration and document local checks and rollback.",
    ],
    testing: [
      "自动化测试",
      "补上能复现问题、验证修复的回归用例。",
      "Add regression tests to reproduce the issue and verify the fix.",
      "Confirm the test detects the regression. Record commands and pass/fail evidence.",
    ],
    docs: [
      "技术文档",
      "同步使用说明、示例与限制。",
      "Update usage instructions, examples and limits.",
      "Check links and examples against the implementation. Flag any untested examples.",
    ],
    accessibility: reviewer(
      "无障碍评审",
      "Use the keyboard to check focus order, accessible names and error feedback. List untested assistive tools.",
    ),
    reliability: reviewer(
      "可靠性评审",
      "Simulate failure and recovery. Check metrics, alerts and gaps in monitoring.",
    ),
    idempotency: [
      "后端开发",
      "处理并发、乱序和重试，避免重复执行。",
      "Handle concurrency, out-of-order events and retries without repeating side effects.",
      "Replay concurrent and out-of-order events after interruption. Check state, deduplication keys and side effects.",
    ],
    "model-quality": reviewer(
      "模型质量评审",
      "Compare fixed, anonymized examples with the baseline. Record missing answers, bad citations and access violations.",
    ),
    backend: [
      "后端开发",
      "落实服务端业务逻辑，核对边界条件。",
      "Implement server-side behavior and check edge cases.",
    ],
    writer: [
      "实现工程师",
      "核对涉及的代码，用最小改动实现需求并补回归测试。",
      "Locate the affected code, make a focused change and add a regression test.",
    ],
    reviewer: [
      "代码评审",
      "独立核对需求与实际变更，指出可复现的问题。",
      "Independently compare changes with the request and report reproducible issues.",
    ],
  };
  const byRule = new Map(agencyRules.map((item) => [item.id, item]));
  const byRole = new Map(agencyRules.map((item) => [item.role, item]));
  for (const [id, value] of Object.entries(agencyDefaults)) byRole.set(value.role, { ...value, id });
  function title(role) {
    const info = byRole.get(role);
    return pair(briefs[info.id]?.[0] || info.name, info.name);
  }
  function node(type, text, cls) {
    const element = document.createElement(type);
    if (cls) element.className = cls;
    if (text) element.textContent = text;
    return element;
  }
  function parseFiles() {
    const paths = [
      ...new Set(
        files.value
          .split(/\r?\n/)
          .map((v) => v.trim())
          .filter(Boolean)
          .map((v) => v.replaceAll("\\", "/").replace(/^(\.\/)+/, "")),
      ),
    ];
    if (paths.length > 12)
      throw Error(pair("最多填写 12 个不同的文件路径。", "Use at most 12 different paths."));
    const names = [];
    for (const path of paths) {
      const key = path.normalize("NFC").toLowerCase();
      if (
        path.length > 600 ||
        /[\x00-\x1f:*?]/.test(path) ||
        key
          .split("/")
          .some(
            (p) =>
              !p ||
              p.endsWith(".") ||
              p.endsWith(" ") ||
              [".git", ".agency", ".agents", ".claude", ".dsh"].includes(p),
          )
      ) {
        throw Error(
          pair(
            "请填写具体的相对文件路径，例如 src/orders.ts。",
            "Use a relative file path such as src/orders.ts.",
          ),
        );
      }
      if (names.some((n) => key === n || key.startsWith(n + "/") || n.startsWith(key + "/")))
        throw Error(
          pair(
            "文件路径存在重叠，请检查大小写与目录。",
            "Check for overlapping paths or conflicting capitalization.",
          ),
        );
      names.push(key);
    }
    return paths;
  }
  function batches(tasks) {
    const waves = [],
      done = new Set();
    while (done.size < tasks.length) {
      const wave = tasks.filter((t) => !done.has(t.id) && t.depends.every((k) => done.has(k)));
      if (!wave.length)
        throw Error(pair("请在项目内核对任务依赖。", "Check task dependencies in the project."));
      waves.push(wave);
      for (const t of wave) done.add(t.id);
    }
    return waves;
  }
  function reason(hit) {
    return [
      hit.indices?.length && pair("验收 " + hit.indices.join("、"), "Criteria " + hit.indices.join(", ")),
      hit.term && pair("关键词「" + hit.term + "」", "Keyword “" + hit.term + "”"),
      hit.path && pair("路径 " + hit.path, "Path " + hit.path),
    ]
      .filter(Boolean)
      .join(" · ");
  }
  let copyTimer,
    clipText = "",
    chosen = null,
    linked = false,
    showExample = true;
  function draw() {
    const summary = $("#plan-summary"),
      out = $("#plan-body"),
      error = $("#brief-error");
    const input = (linked ? $("#intake-goal") : request).value.trim();
    const sample = !linked && !input && showExample && !files.value.trim();
    const goal = sample ? pair(...samples[0]) : input;
    const criteria = linked ? requestBrief.rows($("#intake-checks").value) : [];
    $("#free-brief").hidden = linked;
    $("#linked-brief").hidden = !linked;
    $("#linked-goal").textContent = linked ? goal : "";
    $("#linked-criteria").replaceChildren(...criteria.map((text) => node("li", text)));
    const wrap = $("#file-options");
    $("#jump-plan").textContent = sample
      ? pair("查看示例分工", "View sample plan")
      : pair("查看分工", "View team plan");
    $("#char-count").textContent = request.value.length + " / 2000";
    $("#path-count").textContent = "";
    error.textContent = "";
    clearTimeout(copyTimer);
    copy.textContent = pair("复制方案", "Copy plan");
    $("#copy-feedback").textContent = "";
    $("#manual-copy").hidden = true;
    $("#manual-copy").value = "";
    summary.replaceChildren();
    const expanded = new Set([...out.querySelectorAll("details[open]")].map((el) => el.dataset.id));
    out.replaceChildren();
    clipText = "";
    copy.disabled = true;
    presets.forEach((button, i) => button.setAttribute("aria-pressed", String(i === chosen)));
    $("#plan-title").textContent = sample
      ? pair("示例分工", "Sample plan")
      : pair("建议分工", "Suggested team");
    if (!goal) {
      summary.textContent = pair("输入需求或选择示例。", "Enter a request or select an example.");
      return;
    }
    let paths;
    try {
      paths = parseFiles();
    } catch (err) {
      error.textContent = err.message;
      summary.textContent = pair("请先修正文件路径。", "Check the paths before previewing.");
      wrap.open = true;
      return;
    }
    if (paths.length)
      $("#path-count").textContent = pair(
        paths.length + " 个文件",
        paths.length + " file" + (paths.length === 1 ? "" : "s"),
      );
    const { hits, tasks } = previewRoute(goal, paths);
    const waves = batches(paths.length ? tasks : suggestTasks(hits));
    const reviews = [{ ...agencyDefaults.reviewer, id: "reviewer" }, ...previewReviews(hits, criteria)];
    const summaryText = paths.length
      ? pair("根据路径", "By path")
      : reviews.length > 1
        ? pair("根据关键词", "By keyword")
        : pair("默认分工", "Default roles");
    const count = waves.flat().length;
    const stats = pair(
      count + " 项任务 · " + reviews.length + " 项评审",
      count +
        " task" +
        (count === 1 ? "" : "s") +
        " · " +
        reviews.length +
        " review" +
        (reviews.length === 1 ? "" : "s"),
    );
    summary.append(node("strong", stats), node("span", summaryText));
    if (sample) out.append(node("p", goal, "sample-goal"));
    const lines = [pair("需求", "Request"), goal];
    if (criteria.length)
      lines.push("", pair("验收条件", "Acceptance criteria"), ...criteria.map((c, i) => i + 1 + ". " + c));
    lines.push("", summaryText + " · " + stats);
    waves.forEach((wave, i) => {
      const label =
        (i === 0 ? pair("先做", "Start") : pair("接着做", "Then")) +
        (wave.length > 1 ? pair(" · 可并行", " · In parallel") : "");
      const section = node("section", null, "wave");
      section.append(node("h4", label));
      lines.push("", label);
      for (const t of wave) {
        const info = byRole.get(t.role);
        const hit = hits.find((h) => h.role === t.role && (h.term || t.paths.includes(h.path)));
        const detail = briefs[hit?.id || info.id];
        const brief = detail?.[1] ? pair(detail[1], detail[2]) : info.name;
        const meta = t.paths.length ? t.paths.join(" · ") : hit ? reason(hit) : "";
        const row = node(meta ? "details" : "div", null, "assignment");
        const head = node("span", null, "role-line");
        head.append(node("strong", title(t.role)), node("code", t.id));
        if (t.depends.length)
          head.append(node("span", pair("等待 ", "After ") + t.depends.join(", "), "dependency"));
        if (meta) {
          row.dataset.id = t.role;
          if (expanded.has(t.role)) row.open = true;
          const summary = node("summary");
          const info = node("span");
          info.append(head, node("span", brief, "role-brief"));
          summary.append(info);
          row.append(summary, node("span", meta, "evidence"));
        } else row.append(head, node("span", brief, "role-brief"));
        section.append(row);
        lines.push(
          "- " + [...head.children].map((el) => el.textContent).join(" ") + " (" + t.role + ")",
          "  " + brief,
          ...(meta ? ["  " + meta] : []),
        );
      }
      out.append(section);
    });
    const label = pair("独立评审与验收", "Independent reviews and checks");
    const review = node("details", null, "review-list");
    review.dataset.id = "reviews";
    if (linked || expanded.has("reviews")) review.open = true;
    review.append(
      node("summary", label),
      node("p", pair("评审与开发由不同的人执行。", "Reviewers must be independent of implementers.")),
    );
    lines.push("", label);
    for (const item of reviews) {
      const info = byRule.get(item.id);
      const check =
        item.id === "reviewer"
          ? pair(briefs.reviewer[1], briefs.reviewer[2])
          : pair(info.acceptance, briefs[item.id]?.[3] || info.acceptance);
      const row = node("div", null, "review-row");
      row.append(node("strong", title(item.role)));
      if (item.id !== "reviewer") row.append(node("span", reason(item), "evidence"));
      row.append(node("p", check));
      review.append(row);
      lines.push("- " + title(item.role) + " (" + item.role + ")", "  " + check);
      if (item.indices?.length) lines.push("  " + reason(item));
    }
    const last = pair(
      "核对真实依赖并安排独立评审，所有必需检查通过后再归档。",
      "Check real dependencies and assign independent reviewers. Archive only after the required checks pass.",
    );
    out.append(review);
    clipText = lines.concat("", last).join("\n");
    copy.disabled = false;
  }
  function loadExample(i) {
    chosen = i;
    showExample = false;
    request.value = pair(...samples[i]);
    draw();
  }
  for (const [i, btn] of presets.entries()) btn.addEventListener("click", () => loadExample(i));
  request.addEventListener("input", () => {
    chosen = null;
    showExample = false;
    draw();
  });
  files.addEventListener("input", () => {
    showExample = false;
    draw();
  });
  $("#clear-brief").onclick = () => {
    chosen = null;
    showExample = false;
    request.value = "";
    files.value = "";
    draw();
    request.focus();
  };
  function viewPlan() {
    if ($("#brief-error").textContent && (linked || request.value.trim())) {
      files.focus();
      return;
    }
    if (!linked && !request.value.trim() && !showExample) {
      request.focus();
      $("#brief-error").textContent = pair(
        "请先填写需求，或选择一个示例。",
        "Enter a request or choose an example.",
      );
      return;
    }
    $("#plan").focus({ preventScroll: true });
    $("#plan").scrollIntoView({ block: "start" });
  }
  $("#jump-plan").onclick = viewPlan;
  $("#intake-jump").onclick = () => {
    if (!intakeDraft(true).markdown) return;
    linked = true;
    draw();
    $("#playground").scrollIntoView({ block: "start" });
    $("#unlink-brief").focus({ preventScroll: true });
  };
  $("#unlink-brief").onclick = () => {
    linked = false;
    draw();
    request.focus();
  };
  function unlink() {
    if (linked) {
      linked = false;
      draw();
    }
  }
  $("#intake").addEventListener("input", unlink);
  $("#intake-fill").addEventListener("click", unlink);
  $("#intake-example").addEventListener("click", unlink);
  copy.onclick = async () => {
    const text = clipText;
    if (!text) return;
    const field = $("#manual-copy");
    try {
      await navigator.clipboard.writeText(text);
      if (text === clipText) {
        field.hidden = true;
        $("#copy-feedback").textContent = "";
        copy.textContent = pair("已复制", "Copied");
        clearTimeout(copyTimer);
        copyTimer = setTimeout(() => {
          copy.textContent = pair("复制方案", "Copy plan");
        }, 2000);
      }
    } catch {
      if (text !== clipText) return;
      field.hidden = false;
      field.value = text;
      field.focus();
      field.select();
      $("#copy-feedback").textContent = pair("请手动复制下方已选中文本。", "Copy the selected text below.");
    }
  };
  function translate() {
    request.placeholder = pair(
      "例如，导出用户列表时隐藏手机号。",
      "For example, mask phone numbers in exported user lists.",
    );
    $("#manual-copy").setAttribute("aria-label", pair("手动复制方案", "Copy plan manually"));
    if (chosen !== null) request.value = pair(...samples[chosen]);
    draw();
  }
  $("#lang").addEventListener("click", translate);
  translate();
})();
