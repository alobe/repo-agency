// Both composers use the same decision records. The server independently
// derives and validates all required choices before it admits a task.
const Requirements = (() => {
  let seq = 0;
  function read(node) {
    if (!node) return [];
    return [...node.querySelectorAll(".rq-item")].map((row) => ({
      id: row.dataset.rq,
      question: row.querySelector(".rq-title")?.value.trim() ?? row.dataset.prompt,
      answer: row.querySelector(".rq-write, .rq-choice input:checked")?.value.trim() || "",
      optional: row.querySelector(".rq-optional")?.checked || false,
      replaces: [...row.querySelectorAll(".rq-ref:checked")].map((e) => Number(e.value)),
    }));
  }
  function mount(node, suggestions = [], decisions = [], criteria = []) {
    if (typeof node === "string") node = document.querySelector(node);
    if (!node) return;
    const english = node.closest("[lang]")?.lang?.startsWith("en");
    const t = (zh, en) => (english ? en : zh);
    const initial = new Map((decisions || []).map((e) => [e.id, e]));
    const rows = [...suggestions];
    for (const d of initial.values()) {
      if (d.id?.startsWith("manual:") && !rows.some((r) => r.id === d.id))
        rows.push({ id: d.id, question: d.question });
    }
    function element(parent, tag, cls, title) {
      const el = document.createElement(tag);
      if (cls) el.className = cls;
      if (title) el.textContent = title;
      if (tag === "button") el.type = "button";
      parent.append(el);
      return el;
    }
    function check(parent, cls, value, checked) {
      const el = element(parent, "input", cls);
      el.type = "checkbox";
      el.checked = checked;
      el.value = value;
      return el;
    }
    function write(parent, cls, label, initialValue) {
      const el = element(parent, "input", cls);
      el.setAttribute("aria-label", label);
      el.maxLength = 600;
      el.value = initialValue;
      return el;
    }
    const previous = document.activeElement;
    const focused = node.contains(previous) ? previous.closest(".rq-item")?.dataset.rq : null;
    const cursor = focused ? [previous.selectionStart, previous.selectionEnd] : null;
    node.replaceChildren();
    const wrap = element(node, "div", "rq-wrap");
    const list = element(wrap, "div", "rq-list");
    const add = element(wrap, "button", "rq-add", t("添加待确认问题", "Add question"));
    const prefix = "rq-" + ++seq + "-";
    function create(q, index) {
      const custom = q.id.startsWith("manual:");
      const old = initial.get(q.id);
      const fixed = !!q.replaces?.length;
      const refs = fixed ? q.replaces : old?.replaces || [];
      const answer = old?.answer || "";
      const row = element(list, "section", "rq-item");
      row.dataset.rq = q.id;
      row.dataset.prompt = q.question;
      row.setAttribute("aria-label", q.question || t("新增问题", "New question"));
      if (custom && !q.inherited) {
        const label = t("需要决定什么？", "Question");
        write(element(row, "label", "", label), "rq-title", label, q.question);
      } else {
        const head = element(row, "div", "rq-question", q.question);
        if (q.required) element(head, "small", "", t("需确认", "Required"));
      }
      if (q.sources?.length) element(row, "div", "rq-source", q.sources.join("，"));
      if (q.choices?.length) {
        for (const opt of q.choices) {
          const label = element(row, "label", "rq-choice");
          const radio = element(label, "input");
          radio.type = "radio";
          radio.name = prefix + index;
          radio.value = opt.value;
          radio.checked = answer === opt.value;
          const copy = element(label, "span", "", opt.label);
          for (const c of opt.criteria || []) if (c !== opt.label) element(copy, "small", "", c);
        }
      } else {
        const input = write(row, "rq-write", q.question || t("决议", "Decision"), answer);
        input.id = "answer-" + index;
        input.placeholder = t("写下可验证的决定", "Record a verifiable decision");
      }
      const foot = element(row, "div", "rq-foot");
      if (!q.required) {
        const label = element(foot, "label");
        check(label, "rq-optional", "optional", old?.optional ?? !custom);
        label.append(t("可留空", "Optional"));
      }
      if (criteria.length && (!q.inherited || fixed)) {
        const details = element(foot, "details", "rq-refs");
        element(
          details,
          "summary",
          "",
          fixed ? t("将替换条件 ", "Replaces ") + refs.join("、") : t("替换已有条件", "Replace criteria"),
        );
        criteria.forEach((c, i) => {
          if (fixed && !refs.includes(i + 1)) return;
          const label = element(details, "label");
          check(label, "rq-ref", i + 1, refs.includes(i + 1)).disabled = fixed;
          element(label, "span", "", i + 1 + ". " + c);
        });
      }
      if (custom && !q.inherited) {
        element(foot, "button", "rq-remove", t("移除", "Remove")).onclick = () => {
          row.remove();
          add.focus();
        };
      }
      if (!foot.children.length) foot.remove();
      return row;
    }
    rows.forEach(create);
    let count = rows.length;
    add.onclick = () => {
      const id = "manual:" + (crypto.randomUUID?.() || Date.now() + "-" + ++seq);
      const row = create({ id, question: "" }, count++);
      row.querySelector(".rq-title").focus();
    };
    if (focused) {
      const target = [...list.children].find((e) => e.dataset.rq === focused);
      const next = target?.querySelector(
        previous.classList.contains("rq-title") ? ".rq-title" : ".rq-write",
      );
      if (next && cursor[0] !== null) {
        next.focus({ preventScroll: true });
        next.setSelectionRange(...cursor);
      }
    }
  }
  return { mount, read };
})();
