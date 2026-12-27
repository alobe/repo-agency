// Local-only administration views. The offline export has no token or private library.
const studio = (() => {
  const views = {
    agent: agentsView,
    library: libraryView,
    workflow: workflowView,
    backlog: backlogView,
    schedule: scheduleView,
  };
  const blank = (title) => `<p class="st-empty">${html(title)}</p>`;
  const block = (title, body, action = "") =>
    `<div class="panel st-block"><div class="panelhead"><h2>${html(title)}</h2>${action}</div>${body}</div>`;
  function show(title, body, ops) {
    modal(title, `<div class="st-form">${body}</div>`, ops);
  }
  let model,
    revision,
    domain,
    seq = 0,
    filter = "",
    scope = "all";
  const val = (id) => $("#st-" + id).value.trim();
  const list = (id) =>
    val(id)
      .split(/[\n,，]/)
      .map((v) => v.trim())
      .filter(Boolean);
  const join = (a) => a?.join("\n") || "";
  const field = (id, label, v = "", hint = "", attr = "") =>
    `<label>${html(label)}<input id="st-${id}" value="${html(v)}" placeholder="${html(hint)}" ${attr}></label>`;
  const area = (id, label, v = "", hint = "", rows = 3) =>
    `<label>${html(label)}<textarea rows="${rows}" id="st-${id}" placeholder="${html(hint)}">${html(v)}</textarea></label>`;
  const options = (a, current) =>
    a
      .map((o) => {
        const [v, n] = Array.isArray(o) ? o : [o, o];
        return `<option value="${html(v)}" ${v === current ? "selected" : ""}>${html(n)}</option>`;
      })
      .join("");
  const select = (id, n, a, v) =>
    `<label>${html(n)}<select id="st-${id}">${options(a, v)}</select></label>`;
  const flowField = (v) =>
    `<label for="flowChoice">工作流</label><select id="flowChoice">${options(
      data.workflows.map((w) => [w.id, w.name]),
      v,
    )}</select>`;
  const pair = (a, b) => `<div class="st-fields">${a}${b}</div>`;
  const note = (msg) => `<p class="st-note">${html(msg)}</p>`;
  const controls = (...items) => `<div class="st-actions">${items.join("")}</div>`;
  const actions = new Map();
  let buttonId = 0,
    roleLimit = 12;
  function button(label, fn, primary = false, glyph = "") {
    const id = ++buttonId;
    actions.set(id, fn);
    return `<button data-studio="${id}" class="st-action${primary ? " primary" : ""}">${glyph ? icon(glyph) : ""}${html(label)}</button>`;
  }
  const add = (label, fn) => button(label, fn, true, "plus");
  const statusText = (status) => (status ? tag(status) : "");
  const item = (title, desc, buttons = "", status = "") =>
    `<div class="st-item${buttons ? " st-open" : ""}"><article><h3>${html(title)}</h3>${desc ? `<p>${html(desc)}</p>` : ""}</article>${statusText(status)}${buttons}</div>`;
  const metrics = (arr) =>
    `<dl class="st-metrics">${arr
      .map(
        ([label, value, sub]) =>
          `<div><dt>${html(label)}</dt><dd>${html(value)}${sub ? `<small>${html(sub)}</small>` : ""}</dd></div>`,
      )
      .join("")}</dl>`;
  const checked = (id) =>
    Array.from(document.querySelectorAll("#st-" + id + " input:checked"), (e) => e.value);
  const choices = (id, a, v = []) =>
    a.length
      ? `<div class="st-checks" id="st-${id}">${a.map(([k, n]) => `<label><input type="checkbox" value="${html(k)}" ${v.includes(k) ? "checked" : ""}>${html(n)} · ${html(k)}</label>`).join("")}</div>`
      : "<p>在「技能与知识」中添加后可选。</p>";
  const ask = (title, details, fn, label = "确认") =>
    show(title, `<p>${html(details)}</p>`, button(label, fn, true));
  const post = (action, body) => api("/studio/" + domain, { action, data: body, revision });
  async function save(action, body, message = "已保存") {
    const result = await post(action, body);
    $("dialog").close();
    if (
      domain === "agent" &&
      ((action === "save" && !model.roles.some((r) => r.id === body.id)) || action === "import")
    ) {
      roleLimit = 12;
      filter = "";
      scope = "all";
    }
    try {
      paint(await api("/state"));
    } catch {
      toast("已保存，请刷新查看");
      return;
    }
    toast(message);
    return result;
  }
  // Render the actual toolbar up front so narrow screens reserve the correct height.
  function toolbar(key) {
    const groups = {
      agent: () =>
        controls(
          button("导入角色", importRole),
          button("一句话创建", describe),
          add("新建角色", () => editRole({})),
        ),
      library: () =>
        controls(
          button("发现项目技能", discover),
          add("添加资料", () => resourceForm({})),
        ),
      workflow: () => controls(add("新建工作流", () => flowForm({ before: [], after: [] }))),
      backlog: () =>
        controls(
          button("并行上限", concurrency),
          button("导入需求", importRequests),
          add("加入需求", () => queue({})),
        ),
      schedule: () => controls(button("预算与隐私", budget, true)),
    };
    $("#heading").innerHTML = `<h1 data-st-page="${key}">${pages[key]}</h1>${groups[key]()}`;
  }
  async function open(key) {
    const id = ++seq;
    const refresh = $("#heading h1")?.dataset.stPage === key && $("#app").dataset.loaded === key;
    domain = key;
    if (!refresh) {
      actions.clear();
      delete $("#app").dataset.loaded;
      toolbar(key);
      $("#heading .st-actions").inert = true;
      $("#app").innerHTML = skeleton();
    }
    try {
      const response = await api("/studio/" + key);
      if (id !== seq || current() !== key) return;
      if (refresh && (response.revision === revision || $("dialog").open)) return;
      const focused = document.activeElement;
      const row = focused.closest("[data-st-row]");
      const index = row && Array.from(row.querySelectorAll("button")).indexOf(focused);
      const pos = focused.selectionStart;
      if (refresh) {
        // Toolbar handlers use the current model and can keep their original focus.
        const keep = new Set(
          Array.from(document.querySelectorAll("#heading [data-studio]"), (b) => Number(b.dataset.studio)),
        );
        for (const k of actions.keys()) if (!keep.has(k)) actions.delete(k);
      }
      model = response.data;
      revision = response.revision;
      views[key]();
      $("#app").dataset.loaded = key;
      $("#heading .st-actions").inert = false;
      if (refresh && !focused.isConnected) {
        const next = row
          ? document
              .querySelector(`[data-st-row="${CSS.escape(row.dataset.stRow)}"]`)
              ?.querySelectorAll("button")[index]
          : document.getElementById(focused.id);
        next?.focus({ preventScroll: true });
        if (pos != null && next) next.setSelectionRange(pos, focused.selectionEnd);
      }
    } catch (e) {
      if (id !== seq || current() !== key) return;
      if (refresh) toast(e.message);
      else $("#app").innerHTML = empty(e.message);
    }
  }
  document.addEventListener("click", async (ev) => {
    // Keep links, secondary controls and text selection independent of row activation.
    if (
      !ev.target.closest("button, a, input, label, select, textarea") &&
      !window.getSelection()?.toString()
    ) {
      const row = ev.target.closest(".st-open");
      if (row) {
        const target = row.querySelector("button");
        target?.focus({ preventScroll: true });
        target?.click();
        return;
      }
    }
    const b = ev.target.closest("button[data-studio]");
    if (!b || !token || saving) return;
    const fun = actions.get(Number(b.dataset.studio));
    if (!fun) return;
    generation++;
    saving = true;
    b.setAttribute("aria-busy", "true");
    $("#feedback").textContent = "";
    try {
      await fun();
    } catch (err) {
      if ($("dialog").open) $("#feedback").textContent = err.message;
      else toast(err.message);
    } finally {
      b.removeAttribute("aria-busy");
      saving = false;
    }
  });
  function textUpload(id, label, accept = "") {
    return `<label>${html(label)}<input type="file" accept="${accept}" id="st-upload" data-output="st-${id}"></label>`;
  }
  document.addEventListener("change", async (ev) => {
    const input = ev.target;
    if (input.id !== "st-upload" || !input.files.length) return;
    const target = document.getElementById(input.dataset.output);
    try {
      if (input.files[0].size > 1024 * 1024) throw Error("文件应在 1 MiB 以内。");
      target.value = await input.files[0].text();
    } catch (e) {
      $("#feedback").textContent = e.message;
    }
  });
  const modes = [
    ["review", "只读评审"],
    ["build", "仅开发"],
    ["both", "开发和评审"],
  ];
  const byName = (a) => a.map(role).join("、");
  function agentsView() {
    const team = model.team,
      mine = model.roles.filter((r) => r.source !== "builtin" || r.version);
    $("#app").innerHTML = `<div class="st-team st-open" data-st-row="@team">
      <article><h2>常驻评审</h2><p title="${html(byName(team))}">${team.length ? html(byName(team.slice(0, 3))) + (team.length > 3 ? " 等 " + team.length + " 人" : "") : "按需求选择评审员"}</p></article>
      ${controls(button("编辑成员", editTeam), button("选择模板", teamTemplates), button("导入团队", importTeam), team.length ? button("导出团队", exportTeam) : "")}
    </div>
    <div class="st-directory"><div class="st-filter">
      <input id="st-filter" type="search" aria-label="搜索角色" placeholder="搜索角色、关键词或 ID" value="${html(filter)}">
      <select aria-label="筛选角色" id="st-scope">${options(
        [
          ["all", "全部角色"],
          ["mine", "本项目配置"],
          ["builtin", "内置角色"],
          ["writable", "可开发"],
          ["readonly", "仅评审"],
          ["disabled", "已停用"],
        ],
        scope,
      )}</select><span id="st-count" aria-live="polite"></span>
    </div><div id="st-results" class="panel st-block"></div></div>`;
    const rank = (r) =>
      r.source !== "builtin" || r.version
        ? 4
        : team.includes(r.id)
          ? 3
          : r.division === "engineering" || r.id.startsWith("engineering-")
            ? 2
            : r.id.startsWith("testing-")
              ? 1
              : 0;
    const start = buttonId;
    function search(count = 12) {
      roleLimit = count;
      for (const k of actions.keys()) if (k > start) actions.delete(k);
      filter = $("#st-filter").value;
      scope = val("scope");
      const results = (scope === "mine" ? mine : model.roles)
        .filter(
          (r) =>
            (scope !== "builtin" || r.source === "builtin") &&
            (scope !== "disabled" || !r.enabled) &&
            (scope !== "writable" || (r.enabled && r.effective_mode !== "review")) &&
            (scope !== "readonly" || (r.enabled && r.effective_mode === "review")) &&
            [role(r.id), r.label, r.evidence, r.name, r.id, r.description, ...r.keywords]
              .join(" ")
              .toLowerCase()
              .includes(filter.toLowerCase()),
        )
        .sort((a, b) => rank(b) - rank(a));
      $("#st-count").textContent = results.length + " 个角色";
      $("#st-results").innerHTML =
        results
          .slice(0, count)
          .map((r) => {
            const meta = [
              { project: "项目角色", markdown: "Markdown" }[r.source],

              team.includes(r.id) ? "常驻" : "",
              r.skills.length ? r.skills.length + " 项技能" : "",
              r.knowledge.length ? r.knowledge.length + " 份资料" : "",
              r.runtime,
            ]
              .filter(Boolean)
              .join(" · ");
            return `<div class="st-item st-open st-role" data-st-row="${html(r.id)}">
          <article><h3>${html(r.label || r.name)} ${meta ? `<small>${html(meta)}</small>` : ""}</h3>
            <p title="${html(r.name + " · " + r.id)}">${html(r.evidence || r.description || r.id)}</p>
          </article>
          ${r.enabled ? `<span class="st-status">${html(modes.find(([m]) => m === r.effective_mode)?.[1])}</span>` : '<span class="st-status st-exception">已停用</span>'}
          ${controls(
            button(r.source === "project" ? "编辑" : "配置", () => editRole(r)),
            r.version ? button("版本", () => history(r)) : "",
            button(r.enabled ? "停用" : "启用", () =>
              ask(
                r.enabled ? "停用角色" : "启用角色",
                r.name + (active ? " · 修改后需重新验收。" : ""),
                () => save(r.enabled ? "disable" : "enable", { id: r.id }),
              ),
            ),
          )}
        </div>`;
          })
          .join("") + (results.length > count ? button("显示更多", () => search(count + 24)) : "") ||
        blank("没有匹配的角色");
    }
    $("#st-filter").oninput = () => search();
    $("#st-scope").onchange = () => search();
    search(roleLimit);
  }
  function describe() {
    show(
      "一句话创建角色",
      `<p>用引号标出触发词。</p>${area("brief", "你希望谁来做什么？", "", "例如，支付对账专家，负责检查「退款」和「重复扣款」，关注 billing/*.py。", 5)}`,
      button(
        "生成草稿",
        async () => {
          const x = await post("suggest", { text: val("brief") });
          await editRole(x.role, x.warnings);
        },
        true,
      ),
    );
  }
  function importRole() {
    show(
      "导入角色",
      `<p>只导入文字，权限和工具需重新选择。</p>${select("format", "格式", ["auto", "markdown", "agency", "claude", "codex", "dsh"], "auto")}${model.discovered.length ? select("found", "已发现的项目角色", [["", "从文件或文本导入"], ...model.discovered.map((r) => [r.path, r.path])], "") : ""}${textUpload("text", "本机文件", ".md,.json,.toml,.txt")}${area("text", "或粘贴原文", "", "# 审计专家\n核对资金变动与审计日志。", 5)}${field("rid", "指定角色 ID（可选）")}`,
      button(
        "预览角色",
        async () => {
          const src = $("#st-found")?.value ? { path: val("found") } : { text: val("text") };
          const x = await post("preview", {
            format: val("format"),
            ...src,
            ...(val("rid") ? { id: val("rid") } : {}),
          });
          await editRole(x.role, x.warnings);
        },
        true,
      ),
    );
  }
  async function editRole(r, warnings = []) {
    const lib = (await api("/studio/library")).data.items;
    const fixed = !!r.source,
      editable = !fixed || r.source === "project";
    const material = (k, n) =>
      `<label>${n}</label>${choices(
        k,
        lib.filter((x) => x.kind === k).map((x) => [x.id, x.name]),
        r[k],
      )}`;
    show(
      fixed ? "配置角色 · " + r.name : "创建项目角色",
      warnings.map(note).join("") +
        (editable
          ? pair(
              field("id", "角色 ID", r.id, "billing-auditor", fixed ? "readonly" : ""),
              field("name", "名称", r.name, "计费审计员"),
            ) +
            field("desc", "简短介绍", r.description) +
            area("body", "角色职责与输出要求", r.body, "说明需要检查的内容，以及交付的证据。", 5)
          : note(r.id + " · " + (r.evidence || r.description))) +
        select("mode", "工作范围", modes, r.mode || "review") +
        (r.effective_mode && r.effective_mode !== r.mode ? note("项目规则已限制为仅评审。") : "") +
        pair(
          area("keywords", "触发词", join(r.keywords), "退款，重复扣款", 2),
          area("paths", "文件匹配", join(r.paths), "billing/*.py", 2),
        ) +
        area("acceptance", "触发后的验收要求", r.acceptance, "设置触发词或文件匹配时必填", 2) +
        `<details ${r.skills?.length || r.knowledge?.length ? "open" : ""}><summary>绑定技能、知识和工具</summary><p>资料会随任务书发给执行器。</p>${material("skills", "技能")}${material("knowledge", "项目知识")}${field("tools", "工具标识（逗号分隔，不授予权限）", r.tools?.join(", "))}</details>
      <details ${r.runtime ? "open" : ""}><summary>执行器和模型偏好</summary>${pair(select("runtime", "执行器", [["", "跟随本次执行"], "native", "codex", "claude", "dsh", "adapter"], r.runtime), field("model", "模型", r.model))}<p>需在命令行授权。native 和 dsh 由宿主选模型。</p></details>` +
        (active ? note("保存后需重新验收。") : ""),
      button(
        "保存角色",
        () => {
          const id = editable ? val("id") : r.id;
          if (!fixed && model.roles.some((x) => x.id === id)) throw Error("ID 已存在，请换用其他名称。");
          return save("save", {
            id,
            ...(editable ? { name: val("name"), description: val("desc"), body: val("body") } : {}),
            mode: val("mode"),
            keywords: list("keywords"),
            paths: list("paths"),
            acceptance: val("acceptance"),
            tools: list("tools"),
            skills: checked("skills"),
            knowledge: checked("knowledge"),
            runtime: val("runtime"),
            model: val("model"),
          });
        },
        true,
      ),
    );
  }
  async function history(r) {
    const x = await post("history", { id: r.id });
    show(
      "角色版本 · " + r.name,
      x.versions
        .reverse()
        .map((v) =>
          item(
            "v" + v.version + " · " + (v.name || r.name),
            (v.time || "默认配置") + (v.version === r.version ? " · 当前版本" : ""),
            v.version === r.version
              ? ""
              : button("查看", () =>
                  show(
                    "恢复为 v" + v.version,
                    `<pre>${html(JSON.stringify(v, null, 2))}</pre>`,
                    button("确认恢复", () => save("rollback", { id: r.id, version: v.version }), true),
                  ),
                ),
          ),
        )
        .join(""),
    );
  }
  function teamTemplates() {
    show(
      "团队模板",
      note("应用后会替换常驻评审。" + (active ? "当前迭代需重新验收。" : "")) +
        model.templates
          .map(
            (t, i) =>
              `<label class="st-option"><input type="radio" name="team" value="${html(t.id)}" ${i === 0 ? "checked" : ""}><span>${html(t.name)}<small>${html(t.description + " · " + byName(t.roles))}</small></span></label>`,
          )
          .join(""),
      button("应用", () => save("template", { id: $("#body input[name=team]:checked").value }), true),
    );
  }
  function editTeam() {
    const roster = model.roles
      .filter((r) => r.enabled && r.mode !== "build")
      .map((r) => [r.id, r.label || r.name])
      .sort(([a], [b]) => Number(model.team.includes(b)) - Number(model.team.includes(a)));
    show(
      "编辑常驻评审",
      `<div class="st-find"><input id="st-member" type="search" aria-label="搜索成员" placeholder="搜索角色名或 ID"></div>` +
        choices("team", roster, model.team) +
        `<p id="st-selection" aria-live="polite"></p>`,
      button("保存成员", () => save("team", { roles: checked("team") }), true),
    );
    const refresh = () => {
      const query = val("member").toLowerCase();
      let shown = 0;
      for (const row of document.querySelectorAll("#st-team label")) {
        row.hidden = !row.textContent.toLowerCase().includes(query);
        if (!row.hidden) shown++;
      }
      $("#st-selection").textContent = `已选 ${checked("team").length} / 32 · 匹配 ${shown} 位`;
    };
    $("#st-member").oninput = refresh;
    if ($("#st-team")) $("#st-team").onchange = refresh;
    refresh();
  }
  async function exportTeam() {
    const pack = await post("export", { roles: model.team });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(pack, null, 2)], { type: "application/json" }));
    a.download = "repo-agency-team.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  function importTeam() {
    show(
      "导入团队包",
      textUpload("pack", "选择团队 JSON", ".json") + area("pack", "或粘贴 JSON", "", "", 6),
      button(
        "核对成员",
        async () => {
          const pack = JSON.parse(val("pack"));
          const x = await post("import", { pack });
          show(
            "确认团队和角色定义",
            x.warnings.map(note).join("") + `<pre>${html(JSON.stringify(x.roles, null, 2))}</pre>`,
            button("应用团队", () => save("import", { pack, apply: true }), true),
          );
        },
        true,
      ),
    );
  }

  function libraryView() {
    $("#app").innerHTML =
      [
        ["skills", "技能"],
        ["knowledge", "项目知识"],
      ]
        .map(([k, n]) => {
          const rows = model.items.filter((i) => i.kind === k);
          return block(
            n,
            rows
              .map((r) =>
                item(
                  r.name,
                  r.id + " · " + (byName(r.used_by) || "未绑定"),
                  controls(
                    button("查看与编辑", () => resourceForm(r)),
                    button("删除", () =>
                      ask("删除本地资料", r.name, () => save("delete", { kind: k, id: r.id }), "删除"),
                    ),
                  ),
                ),
              )
              .join("") || blank("暂无" + n),
            button("添加", () => resourceForm({ kind: k })),
          );
        })
        .join("") +
      '<div class="st-jump">' +
      link("agent", "绑定角色") +
      "</div>";
  }
  function discover() {
    show(
      "从项目导入技能",
      note("只复制 SKILL.md 文字，不安装依赖或运行脚本。") +
        (model.discovered
          .map((path) =>
            item(
              path,
              "",
              button("预览", async () => resourceForm(await post("preview", { path }), true)),
            ),
          )
          .join("") || blank("未找到 SKILL.md 文件")),
    );
  }
  function resourceForm(r, preview = false) {
    const fixed = r.id && !preview;
    show(
      fixed ? "编辑资料" : "添加资料",
      (fixed
        ? note(r.kind + " / " + r.id)
        : pair(
            select(
              "kind",
              "分类",
              [
                ["skills", "技能"],
                ["knowledge", "项目知识"],
              ],
              r.kind || "knowledge",
            ),
            field("id", "资料 ID", r.id, "billing-rules"),
          )) +
        textUpload("text", "从文件填充（可选）", ".md,.txt") +
        area("text", "Markdown 正文", r.text, "# 席位计费口径\n停用账户不占用席位。", 9) +
        "<p>最多 32 KiB。资料会发给执行器，请删除密钥和隐私信息。更新后需重新验收。</p>",
      button(
        "保存资料",
        () => {
          const id = fixed ? r.id : val("id"),
            kind = fixed ? r.kind : val("kind");
          if (!fixed && model.items.some((i) => i.id === id && i.kind === kind))
            throw Error("该 ID 已存在，请通过编辑更新。");
          return save("save", { id, kind, text: val("text") });
        },
        true,
      ),
    );
  }
  function steps(t, current = "") {
    const stages = [
      ...t.before.map((r, i) => ["before-" + i, r.name]),
      ["build", "开发"],
      ["review", "独立评审"],
      ["verify", "实际验证"],
      ...t.after.map((r, i) => ["after-" + i, r.name]),
    ];
    return `<div class="st-track">${stages.map(([id, s], i) => `<span${id === current ? ' aria-current="step"' : ""}>${i ? icon("more") : ""}<b>${html(s)}</b></span>`).join("")}</div>`;
  }
  function workflowView() {
    const a = model.active,
      g = a?.gate;
    const currentFlow = a
      ? `<div class="st-current st-open" data-st-row="@active">
      <div class="st-split">
        <article><h2>${html(a.template.name)}</h2>
          <p>${html(g ? (g.role ? role(g.role) : "人工确认") + " · " + g.goal : zh[a.phase] || a.phase)}</p>
        </article>
        ${
          g
            ? controls(
                button("登记确认", () => approve(g), true),
                button("复制步骤任务书", async () => copy((await post("brief", {})).brief)),
              )
            : link("overview", "查看进度")
        }
      </div>${steps(a.template, g?.step || a.phase)}
    </div>`
      : "";
    const approvals = a?.approvals.length
      ? block(
          "确认记录",
          a.approvals.map((e) => item(e.name + " · " + e.by, e.note + " · " + e.time)).join(""),
        )
      : "";
    $("#app").innerHTML =
      currentFlow +
      approvals +
      block(
        "工作流模板",
        model.templates
          .map((t) => {
            const builtin = model.builtin.includes(t.id);
            const copyFlow = button("复制为新模板", () =>
              flowForm({ ...t, id: "", name: t.name + " · 副本" }),
            );
            const meta = [
              builtin ? "内置" : "",
              t.reviewers.length ? "必审 " + byName(t.reviewers) : "",
              t.max_reworks ? "返工超过 " + t.max_reworks + " 轮需授权" : "",
            ]
              .filter(Boolean)
              .join(" · ");
            return `<div class="st-item st-open st-flow" data-st-row="${html(t.id)}">
          <article><h3>${html(t.name)} <small>${html(meta)}</small></h3>${steps(t)}</article>
          ${
            builtin
              ? controls(copyFlow)
              : controls(
                  button("编辑", () => flowForm(t)),
                  copyFlow,
                  button("删除", () =>
                    ask("删除工作流", t.name, () => save("delete", { id: t.id }), "删除"),
                  ),
                )
          }
        </div>`;
          })
          .join(""),
      );
  }
  function approve(g) {
    show(
      g.name,
      note(g.goal) +
        "<p>请核对证据，只确认已完成的工作。</p>" +
        field("by", "实际负责人", "", "姓名或独立标识") +
        area("note", "结论和证据", "", "已验证的内容、依据与待决事项", 5),
      button(
        "确认已完成",
        () => save("approve", { by: val("by"), note: val("note"), at: g.at }, "已记录本步骤"),
        true,
      ),
    );
  }
  function flowForm(t) {
    const section = (key, label) =>
      `<div class="st-rule st-split"><h3>${label}</h3>${add("添加步骤", () => insert(key, {}))}</div><div id="st-${key}"></div>`;
    const collect = (k) =>
      Array.from($("#st-" + k).children, (el) => ({
        name: el.querySelector("input").value.trim(),
        goal: el.querySelector("textarea").value.trim(),
        role: el.querySelector("select").value,
      }));
    show(
      t.id ? "编辑工作流" : "创建工作流",
      pair(
        field("id", "流程 ID", t.id, "launch", t.id ? "readonly" : ""),
        field("name", "流程名称", t.name),
      ) +
        section("before", "开发前") +
        note("固定步骤 · 开发、独立评审、实际验证") +
        section("after", "交付前") +
        field("reviewers", "额外必审角色 ID（逗号分隔）", t.reviewers?.join(", ")) +
        field("max", "返工上限（0 表示不限）", t.max_reworks || 0, "", 'type="number" min="0" max="20"'),
      button(
        "保存工作流",
        () => {
          if (!t.id && model.templates.some((x) => x.id === val("id"))) throw Error("流程 ID 已存在。");
          return save("save", {
            id: val("id"),
            name: val("name"),
            before: collect("before"),
            after: collect("after"),
            reviewers: list("reviewers"),
            max_reworks: Number(val("max")),
          });
        },
        true,
      ),
    );
    let moving;
    function insert(k, r) {
      const target = $("#st-" + k),
        el = document.createElement("section");
      el.className = "st-tile";
      el.draggable = true;
      el.innerHTML =
        controls(
          button("↑ 上移", () => {
            if (el.previousElementSibling) target.insertBefore(el, el.previousElementSibling);
          }),
          button("↓ 下移", () => {
            if (el.nextElementSibling) target.insertBefore(el.nextElementSibling, el);
          }),
          button("移除", () => el.remove()),
        ) +
        `<input aria-label="步骤名称" placeholder="步骤名称" value="${html(r.name)}"><select aria-label="负责人">${options([["", "人工确认"], ...entries(data.catalog).map(([id, x]) => [id, (x.label || x.name) + " · " + id])], r.role)}</select><textarea aria-label="步骤要求" placeholder="该步骤的交付物和验收要求" rows="2">${html(r.goal)}</textarea>`;
      el.ondragstart = (e) => {
        moving = el;
        e.dataTransfer.setData("text/plain", "step");
      };
      el.ondragend = () => {
        moving = null;
      };
      el.ondragover = (e) => {
        if (moving?.parentElement === target) {
          e.preventDefault();
          el.classList.add("drag");
        }
      };
      el.ondragleave = () => el.classList.remove("drag");
      el.ondrop = (e) => {
        e.preventDefault();
        el.classList.remove("drag");
        if (moving && moving !== el && moving.parentElement === target)
          target.insertBefore(
            moving,
            e.clientY > el.getBoundingClientRect().top + el.offsetHeight / 2 ? el.nextElementSibling : el,
          );
      };
      target.append(el);
    }
    for (const k of ["before", "after"]) t[k].forEach((r) => insert(k, r));
  }
  function concurrency() {
    show(
      "并行上限",
      field("limit", "工作区数量（1 至 8）", model.limit, "", 'type="number" min="1" max="8"'),
      button("保存", () => save("limit", { limit: Number(val("limit")) }), true),
    );
  }
  function backlogView() {
    const items = model.items;
    const stats = [
      "工作区 " + model.active + " / " + model.limit,
      "排队 " + items.filter((r) => r.status === "queued").length,
      "已合入 " + items.filter((r) => r.status === "merged").length,
      model.branch && "分支 " + model.branch,
    ].filter(Boolean);
    $("#app").innerHTML =
      (!model.git ? note("启动工作区需要有提交记录的 Git 分支。") : "") +
      block(
        stats.join("　"),
        items
          .map((r) => {
            const actions = [];
            if (r.status === "queued") {
              actions.push(button("编辑", () => queue(r)));
              if (!r.blockers.length)
                actions.push(
                  button(
                    "开始",
                    () =>
                      ask(
                        "创建独立工作区",
                        "新建本地分支和迭代，不启动模型。工作流 · " +
                          (data.workflows.find((w) => w.id === (r.workflow || "quick"))?.name ||
                            r.workflow) +
                          (r.require_customer
                            ? "，需逐条验收及客户签回。"
                            : r.acceptance
                              ? "，需逐条验收。"
                              : "。") +
                          r.request +
                          (r.materials?.length ? "。" + sharingText(r.share_materials) : ""),
                        () => save("start", { id: r.id }),
                        "创建工作区",
                      ),
                    true,
                  ),
                );
            }
            if (r.workspace) actions.push(button("交接与进度", () => showWork(r)));
            if (["queued", "active", "delivered"].includes(r.status))
              actions.push(
                button("取消", () =>
                  ask(
                    "取消需求",
                    (r.workspace ? "请先结束子工作区任务。取消后保留工作区和历史。" : "") + r.request,
                    () => save("cancel", { id: r.id }),
                    "确认取消",
                  ),
                ),
              );
            return `<div class="st-item st-backlog${actions.length ? " st-open" : ""}" data-st-row="${html(r.id)}">
              <span class="st-priority">P${html(r.priority)}</span>
              <article><h3>${html(r.request)}</h3>
              <p>${html([r.id, r.require_customer ? "需客户签回" : r.acceptance ? "逐条验收" : "", r.source === "local" ? "" : r.source, r.materials?.length ? r.materials.length + " 份资料" : "", r.paths.join(", "), r.phase !== r.status ? zh[r.phase] || r.phase : ""].filter(Boolean).join(" · "))}</p>
              ${r.blockers.map((b) => `<p class="st-blocked">${html(b)}</p>`).join("")}
              </article>
              ${statusText(r.status)}
              ${actions.length ? controls(...actions) : ""}
            </div>`;
          })
          .join("") || blank("暂无需求"),
        button("刷新进度", () => open("backlog")),
      );
  }
  async function queue(r, initial = {}) {
    if (r.materials?.length) initial = await api("/intake", { action: "read", item: r.id });
    beginIntake(initial);
    show(
      r.id ? "更新需求" : "加入需求池",
      composer(r.request, "st-") +
        `<div id="d-questions"></div><label for="st-criteria">验收条件 <span class="sub" id="criteriaCount"></span></label>
          <textarea rows="4" id="st-criteria">${html(join(r.criteria))}</textarea>
          <label class="d-opt"><input type="checkbox" id="st-acceptance" ${r.acceptance || r.wantAcceptance || r.require_customer ? "checked disabled" : ""}>归档前逐条验收</label>
          <label class="d-opt"><input type="checkbox" id="st-requireCustomer" ${r.require_customer ? "checked disabled" : ""}>归档前需客户确认</label>` +
        pair(
          `<div>${flowField(r.workflow)}</div>`,
          select("priority", "优先级", ["1", "2", "3", "4", "5"], String(r.priority || 3)),
        ) +
        area("paths", "独占的可写文件 · 每行一个", join(r.paths), "billing.py\ntest_billing.py", 2),
      button(
        r.id ? "保存" : "加入",
        async () =>
          save(r.id ? "edit" : "add", {
            decisions: await Delivery.decisions(),
            id: r.id,
            request: val("request"),
            acceptance: $("#st-acceptance").checked,
            require_customer: $("#st-requireCustomer").checked,
            paths: lines("#st-paths"),
            criteria: lines("#st-criteria"),
            workflow: $("#flowChoice").value,
            priority: Number(val("priority")),
            ...intakeFields(),
          }),
        true,
      ),
    );
    $("#d-questions").initialDecisions = r.decisions || [];
    bindIntake("st-");
    $("#st-request").focus();
  }
  function importRequests() {
    show(
      "导入需求",
      select(
        "source",
        "来源",
        [
          ["json", "标准 JSON"],
          ["github", "GitHub Issues"],
          ["jira", "Jira"],
          ["feishu", "飞书多维表格"],
        ],
        "json",
      ) +
        textUpload("json", "本地 JSON 文件", ".json") +
        area("json", "导出的 JSON 数据", "", '[{"request":"改进导出","paths":["export.py"]}]', 6),
      button(
        "导入待办",
        async () => {
          const x = await save("import", { source: val("source"), items: JSON.parse(val("json")) });
          if (x) toast("已导入 " + x.imported + "，跳过 " + x.skipped);
        },
        true,
      ),
    );
  }
  function showWork(r) {
    const cmd = "python3 .agency/agency.pyz backlog ";
    const suggestion =
      r.status === "delivered"
        ? r.base === model.head
          ? "merge"
          : "refresh"
        : r.phase === "finished" && r.status === "active"
          ? "deliver"
          : "";
    const text =
      "在 " +
      r.workspace +
      " 接续 " +
      r.iteration +
      "。先用 python3 .agency/agency.pyz progress 查看进度，按 agency-iterate 要求完成实现、独立评审和检查，不提交、推送或合入。";
    show(
      "工作区 · " + r.id,
      `<p>${html(r.request)}</p><pre>${html(r.branch + "\n" + r.workspace)}</pre>` +
        (r.progress
          ? ["tasks", "reviews", "checks"]
              .map((k, i) =>
                Object.entries(r.progress[k])
                  .map(([key, status]) => item(key, ["开发", "评审", "验收"][i], "", status))
                  .join(""),
              )
              .join("")
          : "") +
        (suggestion
          ? `<p>核对差异后，可在主工作区显式执行</p><pre>${html(cmd + suggestion + " --id " + r.id)}</pre>`
          : ""),
      r.status === "active" && !["finished", "abandoned"].includes(r.phase)
        ? button("复制给编程工具", () => copy(text), true)
        : "",
    );
  }
  const money = (v) => (v == null ? "未计价" : "$" + Number(v.toFixed(6)));
  function scheduleView() {
    const u = model.usage,
      b = model.budget,
      cap = (n) => (n ? "上限 " + n : "");
    const estimates = [
      u.estimated_calls && u.estimated_calls + " 次估算 Token",
      u.estimated_cost_calls && u.estimated_cost_calls + " 次估算费用",
      u.unknown_cost_calls && u.unknown_cost_calls + " 次未计价",
    ]
      .filter(Boolean)
      .join("，");
    const route = (r) => role(r.role) + " · " + r.runtime + (r.model ? " / " + r.model : "");
    $("#app").innerHTML =
      metrics([
        ["调用次数", u.calls, cap(b.max_calls)],
        ["Token", u.tokens.toLocaleString(), cap(b.max_tokens)],
        ["费用（USD）", money(u.cost_usd), b.max_cost_usd ? "上限 " + money(b.max_cost_usd) : ""],
        ["峰值并发", u.peak_jobs, cap(b.max_jobs)],
      ]) +
      note(
        `${model.restricted ? "仅允许 native 或可信适配器。" : ""}${estimates ? estimates + "。" : ""}仅统计框架调度的调用，费用以账单为准。`,
      ) +
      block(
        "最近调用",
        model.recent
          .map((r) =>
            item(
              route(r),
              [r.task, r.time, r.tokens + " tokens", money(r.cost_usd), r.duration_ms + " ms"].join(" · "),
              "",
              { success: "pass", failed: "fail", reserved: "running" }[r.status] || r.status,
            ),
          )
          .join("") || blank("本轮暂无调用"),
      ) +
      (model.performance.length
        ? block(
            "历史表现",
            model.performance
              .map((r) =>
                item(route(r), r.successes + "/" + r.calls + " 次调用成功 · 平均 " + r.avg_ms + " ms"),
              )
              .join(""),
          )
        : "") +
      (model.recommendations.length
        ? block("路由建议", model.recommendations.map((r) => item(route(r), r.reason)).join(""))
        : "");
  }
  function budget() {
    const b = model.budget;
    const fields = [
      ["max_calls", "调用次数"],
      ["max_jobs", "并发数（1 至 4）"],
      ["max_tokens", "Token 上限"],
      ["reserve_tokens", "每次预留输出 Token"],
      ["max_cost_usd", "金额上限（USD）"],
      ["usd_per_million", "每百万 Token 单价（USD）"],
    ];
    show(
      "预算与隐私",
      note("调用前预估，无法中断超额生成。次数、Token、金额填 0 表示不限。") +
        `<div class="st-fields">${fields.map(([k, n]) => field(k, n, b[k], "", 'type="number" min="0" step="any"')).join("")}</div><label><input type="checkbox" id="st-local" ${b.local_only ? "checked" : ""}>仅允许 native 或可信适配器</label><p>此设置无法阻止宿主联网。</p>` +
        area("sensitive_paths", "敏感路径（每行一个匹配规则）", join(b.sensitive_paths), "secrets/*", 2) +
        area("sensitive_roles", "敏感角色 ID", join(b.sensitive_roles), "", 2),
      button(
        "保存策略",
        () =>
          save("budget", {
            ...Object.fromEntries(fields.map(([k]) => [k, Number(val(k))])),
            local_only: $("#st-local").checked,
            sensitive_paths: lines("#st-sensitive_paths"),
            sensitive_roles: lines("#st-sensitive_roles"),
          }),
        true,
      ),
    );
  }
  return { open, has: (id) => Object.hasOwn(views, id), flowField, queue };
})();
