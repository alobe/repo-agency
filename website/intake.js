"use strict";

// Mirror repo_agency.documents._suggest. Text inside a source block cannot become a criterion.
const requestBrief = (() => {
  const checkHeading =
    /^(?:\d+[.)、]\s*)?(?:验收(?:条件|标准|要求|准则)|acceptance(?: criteria| tests?)?)\s*[:：]?\s*$/i;
  const questionHeading = /^(?:待确认问题|待确认|待澄清|open questions)\s*[:：]?$/i;
  const bullet = /^(?:[-*+•]|\d+[.)、])\s+/;
  const checkbox = /^\[[ xX]\]\s*/;
  const rows = (text) =>
    text
      .split(/\r\n|[\n\r\u2028\u2029]/)
      .map((s) => s.trim())
      .filter(Boolean);
  const length = (text) => [...text].length;
  const unique = (lines) => [...new Set(lines)];

  // Preserve what was said. Recognise a price alongside its date or billing
  // action. Never calculate a price or turn a question into an expected result.
  const price = /(?:\d(?:[\d,.]{0,28}\d)?\s*(?:元(?!素|数据)|美元|人民币|CNY|USD|EUR|GBP)|[$¥￥€£]\s*\d)/i;
  const bill =
    /(?:\d{1,2}\s*[号日]|[次当]天|[次当]日|升级|应付|应补|补差|计费|实收|退款|补收|收费|charge|costs?|refund|prorat|upgrade|bill)/i;
  function chatPrice(line) {
    let month;
    const items = [];
    for (const part of line.split(/[；;。]/)) {
      let text = part.trim();
      const date = /(\d{1,2}\s*月)\s*\d{1,2}\s*[日号]/.exec(text);
      if (date) month = date[1];
      if (
        !price.test(text) ||
        !bill.test(text) ||
        /[？?]|(?:可能|大约|约为|猜测|maybe|approximately|either)/i.test(text)
      )
        continue;
      if (month && /^\d{1,2}\s*[号日]/.test(text)) text = month + " " + text;
      items.push(text);
    }
    return items;
  }

  function suggest(text) {
    let section = "",
      goal = "",
      first = "",
      fenced = false;
    const checks = [],
      questions = [];
    for (const line of rows(text)) {
      if (/^(?:~~~|```)/.test(line)) {
        fenced = !fenced;
        continue;
      }
      if (fenced) continue;
      const heading = line
        .replace(/^#+\s*/, "")
        .replace(/^\*\*|\*\*$/g, "")
        .trim();
      if (checkHeading.test(heading)) {
        section = "checks";
        continue;
      }
      if (questionHeading.test(heading)) {
        section = "questions";
        continue;
      }
      if (/^(?:目标|需求|标题|goal|request)\s*[:：]?$/i.test(heading)) {
        section = "goal";
        continue;
      }
      if (/^#+\s/.test(line)) {
        section = "";
        if (/^#\s/.test(line)) goal ||= heading;
        continue;
      }
      const item = line.replace(bullet, "");
      const typed = /^(?:目标|需求|标题|goal|request)\s*[:：]\s*(.+)$/i.exec(line);
      const check = /^(?:验收(?:条件|标准)?|check|acceptance)\s*[:：]\s*(.+)$/i.exec(item);
      const question = /^(?:待确认(?:问题)?|问|Q|question)\s*[:：]\s*(.+)$/i.exec(item);
      const spoken = item.replace(/^[\p{L}\d_. -]{1,24}\s*[:：]\s*(?=\S)/u, "");
      if (section === "goal") {
        goal ||= typed ? typed[1] : item;
        section = "";
      } else if (typed) {
        goal ||= typed[1];
        section = "";
      } else if (question || (section === "questions" && item !== line) || /[?？]$/.test(item)) {
        questions.push(question ? question[1] : section === "questions" ? item : spoken);
      } else if (check || checkbox.test(item) || (section === "checks" && item !== line)) {
        checks.push(check ? check[1] : item.replace(checkbox, ""));
      } else {
        section = "";
        if (item === line && length(spoken) <= 120) first ||= spoken;
        checks.push(...chatPrice(spoken));
      }
    }
    return { goal: goal || first, checks: unique(checks), questions: unique(questions) };
  }

  function build({ goal, checks, questions, source, include }, english) {
    const t = (zh, en) => (english ? en : zh);
    // Reject oversize pastes before splitting them into arrays. The importer
    // reads at most 16,000 code points, which can occupy 32,000 UTF-16 units.
    for (const [field, value] of [
      ["goal", goal],
      ["checks", checks],
      ["questions", questions],
      ["source", include ? source : ""],
    ]) {
      if (value.length > 32000)
        return { field, reason: t("内容过长，请删减后再试。", "Shorten the text before exporting.") };
    }
    const title = goal.trim();
    const items = rows(checks);
    const pending = rows(questions);
    const notes = include ? source.trim() : "";
    const fail = (field, reason) => ({ field, reason });
    if (!title || length(title) > 120 || /^[#*|-]|\*$/.test(title) || checkHeading.test(title)) {
      return fail(
        "goal",
        t(
          "请用 1–120 个字写明目标，省略标题标记。",
          "Enter a goal of 1–120 characters without heading markers.",
        ),
      );
    }
    if (!items.length || items.length > 12) {
      return fail("checks", t("请填写 1–12 条验收条件，每行一条。", "Enter 1–12 criteria, one per line."));
    }
    if (items.some((s) => length(s) > 600 || checkbox.test(s))) {
      return fail(
        "checks",
        t(
          "每条最多 600 字，请去掉行首的复选框。",
          "Use up to 600 characters per criterion. Omit checkbox markers.",
        ),
      );
    }
    if (pending.length > 256 || pending.some((q) => length(q) > 600)) {
      return fail(
        "questions",
        t(
          "请将待确认问题拆分到 256 条以内，每条最多 600 字。",
          "Use up to 256 questions, each at most 600 characters.",
        ),
      );
    }
    if (unique(items).length !== items.length) {
      return fail(
        "checks",
        t("验收条件有重复，请合并或区分。", "Combine or distinguish duplicate criteria."),
      );
    }
    for (const [key, lines] of [
      ["goal", [title]],
      ["checks", items],
      ["questions", pending],
    ]) {
      if (
        lines.some((s) =>
          /[\u0000-\u001f\u007f-\u009f\u2028\u2029\ud800-\udfff]|<[a-z!/?]|!\s*\[/iu.test(s),
        )
      ) {
        return fail(
          key,
          t(
            "目标、条件和问题请使用纯文本，去掉控制字符、HTML 和图片标记。",
            "Use plain text without control characters, HTML or image markup.",
          ),
        );
      }
    }
    const parts = [
      "# " + title,
      "## " + t("验收条件", "Acceptance criteria"),
      ...items.map((s) => "- " + s),
    ];
    if (pending.length)
      parts.push(
        "## " + t("待确认问题", "Open questions"),
        ...pending.map((s) => t("- 问：", "- Q: ") + s),
      );
    if (notes) {
      // Prefix every line, even one containing a closing fence or an injected checkbox.
      const quoted = notes
        .split(/\r\n|[\r\n\u000b\u000c\u001c-\u001e\u0085\u2028\u2029]/)
        .map((s) => "| " + s);
      parts.push("## " + t("原始说明", "Source notes"), "~~~text", ...quoted, "~~~");
    }
    const markdown = parts.join("\n") + "\n";
    if (length(markdown) > 16000 || markdown.includes("\0"))
      return fail(
        notes ? "source" : "questions",
        t(
          "文件含无效字符或超过 16,000 字。请删减内容或取消附上原文。",
          "Invalid text or over 16,000 characters. Shorten it or exclude the notes.",
        ),
      );
    return { markdown };
  }
  return { suggest, build, rows };
})();

function intakeDraft(validate = false) {
  const data = requestBrief.build(
    {
      goal: $("#intake-goal").value,
      checks: $("#intake-checks").value,
      questions: $("#intake-questions").value,
      source: $("#intake-source").value,
      include: !!$("#intake-include").checked,
    },
    en,
  );
  if (validate && !data.markdown) {
    $("#intake-error").textContent = data.reason;
    $("#intake-" + data.field).focus();
  }
  return data;
}

if (typeof document !== "undefined") {
  const field = (name) => $("#intake-" + name);
  const source = field("source"),
    goal = field("goal"),
    checks = field("checks"),
    questions = field("questions"),
    include = field("include"),
    result = field("result");
  const file = field("file"),
    example = field("example");
  let sample = false;

  function refresh() {
    const notes = !!source.value.trim();
    include.disabled = !notes;
    field("fill").disabled = !notes;
    example.disabled = !sample && (notes || [goal, checks, questions].some((n) => !!n.value.trim()));
    example.textContent = sample ? pair("清空示例", "Clear example") : pair("填入示例", "Try an example");
    if (!notes) include.checked = false;
    field("error").textContent = "";
    const data = intakeDraft();
    field("body").textContent = data.markdown || data.reason;
  }

  function fill() {
    if (source.value.length > 64000) {
      result.textContent = pair(
        "原文过长，请分段提取或直接填表。",
        "Extract shorter sections or fill in the brief directly.",
      );
      return;
    }
    const suggestion = requestBrief.suggest(source.value);
    if (!goal.value.trim()) goal.value = suggestion.goal;
    for (const [node, lines] of [
      [checks, suggestion.checks],
      [questions, suggestion.questions],
    ]) {
      const existing = new Set(requestBrief.rows(node.value));
      const extra = lines.filter((s) => s && !existing.has(s));
      if (extra.length) node.value = [node.value.trimEnd(), ...extra].filter(Boolean).join("\n");
    }
    result.textContent =
      suggestion.goal || suggestion.checks.length || suggestion.questions.length
        ? pair(
            "已保留原有内容，请核对目标、条件和问题。",
            "Existing entries kept. Check the goal, criteria and questions.",
          )
        : pair(
            "没有找到明确的条目，请直接填写。",
            "No explicit entries found. Fill in the brief directly.",
          );
    refresh();
  }

  function resetSource() {
    sample = false;
    include.checked = false;
    result.textContent = "";
    refresh();
  }

  function localize() {
    source.placeholder = pair(
      "粘贴聊天记录或需求文档。例如，6 月 21 日升级，补 30 元。",
      "Paste notes or a chat, for example, an upgrade on June 21 costs $30.",
    );
    goal.placeholder = pair("例如，订阅升级按剩余天数补差价", "Example: Prorate subscription upgrades");
    checks.placeholder = pair(
      "例如，6 月 21 日升级，按剩余 10 天计费",
      "Example: Bill 10 days on a June 21 upgrade",
    );
    questions.placeholder = pair("例如，降级时退还差价吗？", "Example: Are downgrades refunded?");
    result.textContent = "";
    refresh();
  }
  example.onclick = () => {
    if (example.disabled) return;
    if (sample) {
      for (const node of [source, goal, checks, questions]) node.value = "";
      resetSource();
      return;
    }
    source.value = pair(
      "目标：订阅升级按剩余天数补差价\n验收条件\n- 月差价 90 元，6 月 21 日升级时补 30 元。\n- 6 月 30 日升级只收 3 元。\n待确认问题\n- 如果降级，退还差价吗？",
      "Goal: Prorate subscription upgrades\nAcceptance criteria\n- A June 21 upgrade costs $30 for a $90 monthly difference.\n- A June 30 upgrade costs $3.\nOpen questions\n- Are downgrades refunded?",
    );
    resetSource();
    sample = true;
    fill();
  };
  source.addEventListener("input", resetSource);
  field("fill").onclick = fill;
  for (const node of [goal, checks, questions])
    node.addEventListener("input", () => {
      sample = false;
      refresh();
    });
  include.addEventListener("input", refresh);
  field("read").onclick = () => file.click();
  file.onchange = async () => {
    const selected = file.files[0];
    file.value = "";
    if (!selected) return;
    try {
      if (selected.size > 64000 || !/\.(?:md|txt|markdown)$/i.test(selected.name)) throw Error();
      const text = new TextDecoder("utf-8", { fatal: true }).decode(await selected.arrayBuffer());
      if (!text.trim() || text.includes("\0")) throw Error();
      source.value = [source.value, text].filter(Boolean).join("\n");
      resetSource();
      result.textContent = pair("已追加原文。可编辑后提取。", "Notes appended. Edit before extracting.");
    } catch {
      result.textContent = pair(
        "请选择不超过 64 KB 的 UTF-8 Markdown 或 TXT 纯文本。",
        "Choose a UTF-8 Markdown or TXT file up to 64 KB.",
      );
    }
  };
  field("download").onclick = () => {
    const data = intakeDraft(true);
    if (!data.markdown) return;
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([data.markdown], { type: "text/markdown;charset=utf-8" }));
    link.download = "requirement.md";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  $("#lang").addEventListener("click", localize);
  localize();
}
