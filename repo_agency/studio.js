// Local-only administration views. The offline export has no token or private library.
const studio = (() => {
  const views = {
    agent: agentsView,
    library: libraryView,
    workflow: workflowView,
    backlog: backlogView,
    schedule: scheduleView,
  };
  const captions = {
    agent: "创建项目专家，定义职责、触发条件和工具偏好。",
    library: "管理项目资料，按角色提供给任务书。",
    workflow: "编排开发前的工作和交付前的签核。",
    backlog: "分配独立 Git 工作区，跟踪多项需求。",
    schedule: "查看本轮调用、用量和历史执行表现。",
  };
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
  const note = (msg) => `<p class="st-callout">${html(msg)}</p>`;
  const controls = (...items) => `<div class="st-actions">${items.join("")}</div>`;
  const actions = new Map();
  let buttonId = 0;
  function button(label, fn, primary = false, glyph = "") {
    const id = ++buttonId;
    actions.set(id, fn);
    return `<button data-studio="${id}" class="${primary ? "primary" : ""}">${glyph ? icon(glyph) : ""}${html(label)}</button>`;
  }
  const add = (label, fn) => button(label, fn, true, "plus");
  const item = (title, desc, buttons = "", status = "") =>
    `<div class="st-item"><article><h3>${html(title)}</h3><p>${html(desc)}</p></article>${status ? tag(status) : ""}${buttons}</div>`;
  const tiles = (body) => `<div class="st-grid">${body}</div>`;
  const tile = (body) => `<section class="st-tile">${body}</section>`;
  const metrics = (arr) =>
    `<div class="st-grid metrics">${arr.map(([k, v, n]) => tile(`<p>${html(k)}</p><strong>${html(v)}</strong><small>${html(n)}</small>`)).join("")}</div>`;
  const overline = (t) => `<span class="st-kicker">${html(t)}</span>`;
  const checked = (id) =>
    Array.from(document.querySelectorAll("#st-" + id + " input:checked"), (e) => e.value);
  const choices = (id, a, v = []) =>
    a.length
      ? `<div class="st-checks" id="st-${id}">${a.map(([k, n]) => `<label><input type="checkbox" value="${html(k)}" ${v.includes(k) ? "checked" : ""}>${html(n)} · ${html(k)}</label>`).join("")}</div>`
      : "<p>在「技能与知识」中添加后可选。</p>";
  const ask = (title, details, fn, label = "确认") =>
    modal(title, `<p>${html(details)}</p>`, button(label, fn, true));
  const post = (action, body) => api("/studio/" + domain, { action, data: body, revision });
  async function save(action, body, message = "已保存到本地项目") {
    const result = await post(action, body);
    $("dialog").close();
    if (domain === "agent") {
      filter = "";
      scope = "all";
    }
    try {
      paint(await api("/state"));
    } catch {
      toast("已保存，重新读取项目时出错，请刷新");
      return;
    }
    toast(message);
    return result;
  }
  function setHeading(ops) {
    $("#heading").innerHTML =
      `<div><div class="title"><h1>${pages[domain]}</h1></div><p>${captions[domain]}</p></div>${ops}`;
  }
  async function open(key) {
    const id = ++seq;
    domain = key;
    setHeading("");
    $("#app").innerHTML = empty("读取本地项目…");
    try {
      const response = await api("/studio/" + key);
      if (id !== seq || current() !== key) return;
      model = response.data;
      revision = response.revision;
      actions.clear();
      views[key]();
    } catch (e) {
      if (id === seq && current() === key) $("#app").innerHTML = empty(e.message);
    }
  }
  document.addEventListener("click", async (ev) => {
    const b = ev.target.closest("button[data-studio]");
    if (!b || !token || saving) return;
    const fun = actions.get(Number(b.dataset.studio));
    if (!fun) return;
    generation++;
    b.disabled = saving = true;
    $("#feedback").textContent = "";
    try {
      await fun();
    } catch (err) {
      if ($("dialog").open) $("#feedback").textContent = err.message;
      else toast(err.message);
    } finally {
      b.disabled = saving = false;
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
    setHeading(
      controls(
        button("导入角色", importRole),
        button("一句话创建", describe),
        add("新建角色", () => editRole({})),
      ),
    );
    const team = model.team,
      mine = model.roles.filter((r) => r.source !== "builtin" || r.version);
    $("#app").innerHTML =
      `<section class="st-feature">${overline("PROJECT TEAM　/　" + team.length)}<div class="st-split"><article><h2>${team.length ? html(byName(team)) : "为下一轮选好固定评审"}</h2><p>风险评审按需求自动加入。团队模板额外指定每轮参与的专家。</p></article>${controls(button("选择模板", teamTemplates), button("编辑成员", editTeam), button("导入团队", importTeam), team.length ? button("导出团队", exportTeam) : "")}</div></section>
    <div class="st-split"><h2>角色目录 <span id="st-count" class="sub"></span></h2><p>项目已配置 ${mine.length} 位</p></div>
    <div class="st-filter"><input id="st-filter" type="search" aria-label="搜索角色" placeholder="搜索角色名、关键词或 ID" value="${html(filter)}"><select aria-label="筛选角色" id="st-scope">${options(
      [
        ["all", "全部角色"],
        ["mine", "本项目配置"],
        ["builtin", "内置角色"],
        ["disabled", "已停用"],
      ],
      scope,
    )}</select></div><div id="st-results"></div>`;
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
      for (const k of actions.keys()) if (k > start) actions.delete(k);
      filter = $("#st-filter").value;
      scope = val("scope");
      const results = (scope === "mine" ? mine : model.roles)
        .filter(
          (r) =>
            (scope !== "builtin" || r.source === "builtin") &&
            (scope !== "disabled" || !r.enabled) &&
            [role(r.id), r.name, r.id, r.description, ...r.keywords]
              .join(" ")
              .toLowerCase()
              .includes(filter.toLowerCase()),
        )
        .sort((a, b) => rank(b) - rank(a));
      $("#st-count").textContent = "· " + results.length;
      $("#st-results").innerHTML = results.length
        ? tiles(
            results
              .slice(0, count)
              .map((r) =>
                tile(`<div class="st-split">${overline({ project: "PROJECT", markdown: "MARKDOWN", builtin: "BUILT-IN" }[r.source] + "　/　V" + r.version)}<span class="st-tag">${!r.enabled ? "已停用" : html(modes.find((m) => m[0] === r.mode)?.[1])}</span></div>
       <div class="st-avatar"><span class="st-face">${html(r.name.slice(0, 1))}</span><div><h2>${html(r.name)}</h2><small>${html(r.id)}</small></div></div>
       <p>${html(r.description)}</p>
       ${r.skills.length + r.knowledge.length || r.runtime ? `<small>${r.skills.length} 项技能 · ${r.knowledge.length} 份资料 · ${html(r.runtime || "跟随执行器")}</small>` : ""}
       ${controls(
         button(r.source === "project" ? "编辑" : "配置", () => editRole(r)),
         button(r.enabled ? "停用" : "启用", () =>
           ask(r.enabled ? "停用角色" : "启用角色", r.name + " · 修改角色会让当前迭代的旧证据失效。", () =>
             save(r.enabled ? "disable" : "enable", { id: r.id }),
           ),
         ),
         r.version ? button("版本", () => history(r)) : "",
       )}`),
              )
              .join(""),
          ) + (results.length > count ? button("显示更多", () => search(count + 24)) : "")
        : empty("没有匹配的角色");
    }
    $("#st-filter").oninput = () => search();
    $("#st-scope").onchange = () => search();
    search();
  }
  function describe() {
    modal(
      "一句话创建角色",
      `<p>用本地规则生成草稿。用引号标出希望匹配的业务词。</p>${area("brief", "你希望谁来做什么？", "", "例如，支付对账专家，负责检查「退款」和「重复扣款」，关注 billing/*.py。", 5)}`,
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
    modal(
      "导入角色",
      `<p>仅提取角色文字。确认前不会写入，权限和工具需重新选择。</p>${select("format", "格式", ["auto", "markdown", "agency", "claude", "codex", "dsh"], "auto")}${model.discovered.length ? select("found", "已发现的项目角色", [["", "从文件或文本导入"], ...model.discovered.map((r) => [r.path, r.path])], "") : ""}${textUpload("text", "本机文件", ".md,.json,.toml,.txt")}${area("text", "或粘贴原文", "", "# 审计专家\n核对资金变动与审计日志。", 5)}${field("rid", "指定角色 ID（可选）")}`,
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
    modal(
      fixed ? "配置角色 · " + r.name : "创建项目角色",
      warnings.map(note).join("") +
        (editable
          ? pair(
              field("id", "角色 ID", r.id, "billing-auditor", fixed ? "readonly" : ""),
              field("name", "名称", r.name, "计费审计员"),
            ) +
            field("desc", "简短介绍", r.description) +
            area("body", "角色职责与输出要求", r.body, "说明需要检查的内容，以及交付的证据。", 5)
          : note(r.description)) +
        select("mode", "工作范围", modes, r.mode || "review") +
        pair(
          area("keywords", "触发词", join(r.keywords), "退款，重复扣款", 2),
          area("paths", "文件匹配", join(r.paths), "billing/*.py", 2),
        ) +
        area("acceptance", "触发后的验收要求", r.acceptance, "设置触发词或文件匹配时必填", 2) +
        `<details ${r.skills?.length || r.knowledge?.length ? "open" : ""}><summary>绑定技能、知识和工具</summary><p>仅选择可随任务书发给执行器的资料。</p>${material("skills", "技能")}${material("knowledge", "项目知识")}${field("tools", "工具标识（逗号分隔，不授予权限）", r.tools?.join(", "))}</details>
      <details ${r.runtime ? "open" : ""}><summary>执行器和模型偏好</summary>${pair(select("runtime", "执行器", [["", "跟随本次执行"], "native", "codex", "claude", "dsh", "adapter"], r.runtime), field("model", "模型", r.model))}<p>需在命令行显式允许此路由。native 和 dsh 由宿主选择模型。</p></details>` +
        (active ? note("保存会使当前迭代的旧证据失效。") : ""),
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
    modal(
      "角色版本 · " + r.name,
      x.versions
        .reverse()
        .map((v) =>
          item(
            "v" + v.version + " · " + (v.name || r.name),
            v.time || "默认配置",
            v.version === r.version
              ? "当前"
              : button("查看", () =>
                  modal(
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
    modal(
      "团队模板",
      note("选择后替换后续迭代的常驻评审。调整配置会使当前证据过期。") +
        model.templates
          .map((t) =>
            item(
              t.name,
              t.description + " · " + byName(t.roles),
              button("应用", () => save("template", { id: t.id })),
            ),
          )
          .join(""),
    );
  }
  function editTeam() {
    const roster = model.roles.filter((r) => r.enabled && r.mode !== "build").map((r) => [r.id, r.name]);
    modal(
      "编辑常驻评审",
      "<p>最多 32 位，取消全部勾选可清空团队。</p>" + choices("team", roster, model.team),
      button("保存成员", () => save("team", { roles: checked("team") }), true),
    );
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
    modal(
      "导入团队包",
      textUpload("pack", "选择团队 JSON", ".json") + area("pack", "或粘贴 JSON", "", "", 6),
      button(
        "核对成员",
        async () => {
          const pack = JSON.parse(val("pack"));
          const x = await post("import", { pack });
          modal(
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
    setHeading(
      controls(
        button("发现项目技能", discover),
        add("添加资料", () => resourceForm({})),
      ),
    );
    $("#app").innerHTML =
      note("已绑定的内容会放进该角色的任务书，可能发往你选择的模型。请排除密钥、隐私和未审阅的指令。") +
      [
        ["skills", "技能", "例如 API 兼容性检查步骤"],
        ["knowledge", "项目知识", "例如席位计费口径与例外"],
      ]
        .map(([k, n, h]) => {
          const rows = model.items.filter((i) => i.kind === k);
          return panel(
            n + " · " + rows.length,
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
              .join("") || empty(h),
            button("添加", () => resourceForm({ kind: k })),
          );
        })
        .join("") +
      link("agent", "打开 Agent 中心绑定角色");
  }
  function discover() {
    modal(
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
          .join("") || empty("未发现宿主技能文件。")),
    );
  }
  function resourceForm(r, preview = false) {
    const fixed = r.id && !preview;
    modal(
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
        "<p>每份最多 32 KiB。更新后需重新核对当前迭代。</p>",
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
  const steps = (t) =>
    `<div class="st-track">${[...t.before.map((r) => r.name), "开发", "独立评审", "实际验证", ...t.after.map((r) => r.name)].map((s) => `<span>${html(s)}</span>`).join(" → ")}</div>`;
  function workflowView() {
    setHeading(controls(add("新建工作流", () => flowForm({ before: [], after: [] }))));
    const a = model.active,
      g = a?.gate;
    $("#app").innerHTML =
      (a
        ? `<section class="st-feature">${overline("CURRENT / " + a.template.name)}<div class="st-split"><article><h2>${html(g?.name || zh[a.phase] || a.phase)}</h2><p>${html(g ? (g.role ? role(g.role) : "人工确认") + " · " + g.goal : "本轮按创建时的流程执行")}</p></article>${
            g
              ? controls(
                  button("复制步骤任务书", async () => copy((await post("brief", {})).brief)),
                  button("登记确认", () => approve(g), true),
                )
              : link("overview", "查看进度")
          }</div>${steps(a.template)}</section>` +
          (a.approvals.length
            ? panel(
                "历次确认记录",
                a.approvals.map((e) => item(e.name + " · " + e.by, e.note + " · " + e.time)).join(""),
              )
            : "")
        : note("新建需求时选择模板。创建后固定本轮流程，编辑模板只影响未来需求。")) +
      `<h2>工作流模板</h2>` +
      tiles(
        model.templates
          .map((t) => {
            const builtin = model.builtin.includes(t.id);
            return tile(
              overline(builtin ? "BUILT-IN" : "PROJECT") +
                `<h2>${html(t.name)}</h2>${steps(t)}<p>${html(t.reviewers.length ? "额外必审 · " + byName(t.reviewers) : "使用项目评审规则")}</p><small>${t.max_reworks ? "超过 " + t.max_reworks + " 轮返工需授权" : "不限返工轮次"}</small>` +
                controls(
                  button("复制为新模板", () => flowForm({ ...t, id: "", name: t.name + " · 副本" })),
                  builtin ? "" : button("编辑", () => flowForm(t)),
                  builtin
                    ? ""
                    : button("删除", () =>
                        ask("删除工作流", t.name, () => save("delete", { id: t.id }), "删除"),
                      ),
                ),
            );
          })
          .join(""),
      );
  }
  function approve(g) {
    modal(
      g.name,
      note(g.goal) +
        "<p>先核对任务书、交接记录和实际证据。仅记录已经完成的工作。</p>" +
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
    modal(
      t.id ? "编辑工作流" : "创建工作流",
      pair(
        field("id", "流程 ID", t.id, "launch", t.id ? "readonly" : ""),
        field("name", "流程名称", t.name),
      ) +
        section("before", "开发前 · 拖动或点击箭头排序") +
        note("开发 → 独立评审 → 实际验证 · 必须保留") +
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
        `<input aria-label="步骤名称" placeholder="步骤名称" value="${html(r.name)}"><select aria-label="负责人">${options([["", "人工确认"], ...entries(data.catalog).map(([id, x]) => [id, x.name + " · " + id])], r.role)}</select><textarea aria-label="步骤要求" placeholder="该步骤的交付物和验收要求" rows="2">${html(r.goal)}</textarea>`;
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
  function backlogView() {
    setHeading(
      controls(
        button("并行上限", () =>
          modal(
            "同时占用的工作区",
            field("limit", "需求数 · 1 至 8", model.limit, "", 'type="number" min="1" max="8"'),
            button("保存", () => save("limit", { limit: Number(val("limit")) }), true),
          ),
        ),
        button("导入需求", importRequests),
        add("加入需求", () => queue({})),
      ),
    );
    const items = model.items;
    $("#app").innerHTML =
      metrics([
        ["待开始", items.filter((r) => r.status === "queued").length, "按优先级排列"],
        ["工作区", model.active + " / " + model.limit, "含待合入需求"],
        ["已合入", items.filter((r) => r.status === "merged").length, model.branch || "本地项目"],
        ["有阻塞", items.filter((r) => r.blockers.length).length, "文件、资源或分支"],
      ]) +
      (!model.git ? note("可先录入需求。启动并行工作区需要已有提交的 Git 分支。") : "") +
      panel(
        "需求列表",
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
                        "将在本地新建分支和迭代，不启动模型。工作流 · " +
                          (data.workflows.find((w) => w.id === (r.workflow || "quick"))?.name ||
                            r.workflow) +
                          "。" +
                          r.request,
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
                    "进行中的需求须先在子工作区中止或完成。取消仅释放名额，保留工作区和历史。" + r.request,
                    () => save("cancel", { id: r.id }),
                    "确认取消",
                  ),
                ),
              );
            return item(
              "P" + r.priority + "　" + r.request,
              [
                r.id,
                r.source,
                r.paths.join(" · "),
                r.phase !== r.status ? zh[r.phase] || r.phase : "",
                ...r.blockers,
              ]
                .filter(Boolean)
                .join("　"),
              controls(...actions),
              r.status,
            );
          })
          .join("") || empty("把独立需求加入列表，指定文件后即可检查冲突。"),
        button("刷新进度", () => open("backlog")),
      );
  }
  function queue(r) {
    modal(
      r.id ? "更新需求" : "加入需求池",
      area("request", "需求目标", r.request) +
        flowField(r.workflow) +
        select("priority", "优先级", ["1", "2", "3", "4", "5"], String(r.priority || 3)) +
        area("paths", "独占的可写文件 · 每行一个", join(r.paths), "billing.py\ntest_billing.py") +
        area("criteria", "验收条件 · 每行一条", join(r.criteria)),
      button(
        r.id ? "保存" : "加入",
        () =>
          save(r.id ? "edit" : "add", {
            id: r.id,
            request: val("request"),
            paths: lines("#st-paths"),
            criteria: lines("#st-criteria"),
            workflow: $("#flowChoice").value,
            priority: Number(val("priority")),
          }),
        true,
      ),
    );
  }
  function importRequests() {
    modal(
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
    modal(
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
      cap = (n) => (n ? "上限 " + n : "不限");
    setHeading(controls(button("预算与隐私", budget, true)));
    const route = (r) => role(r.role) + " · " + r.runtime + (r.model ? " / " + r.model : "");
    $("#app").innerHTML =
      metrics([
        ["调用次数", u.calls, cap(b.max_calls)],
        ["Token", u.tokens.toLocaleString(), cap(b.max_tokens)],
        ["费用（USD）", money(u.cost_usd), b.max_cost_usd ? "上限 " + money(b.max_cost_usd) : "不限"],
        ["峰值并发", u.peak_jobs, cap(b.max_jobs)],
      ]) +
      note(
        `${model.restricted ? "仅允许 native 或可信适配器。" : ""}本轮有 ${u.estimated_calls} 次 Token 估算、${u.estimated_cost_calls} 次金额估算、${u.unknown_cost_calls} 次未计价。仅统计框架调度的调用，实际费用以服务商账单为准。`,
      ) +
      panel(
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
          .join("") || empty("本轮暂无调度记录"),
      ) +
      `<div class="grid2">${panel("历史执行表现", model.performance.map((r) => item(route(r), r.successes + "/" + r.calls + " 次调用成功 · 平均 " + r.avg_ms + " ms")).join("") || empty())}${panel("路由建议", model.recommendations.map((r) => item(route(r), r.reason)).join("") || empty("积累成功记录后提供建议"))}</div>`;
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
    modal(
      "预算与隐私",
      note("按迭代在调用前预估，不能中断单次超额生成。次数、Token、金额上限填 0 表示不限。") +
        `<div class="st-fields">${fields.map(([k, n]) => field(k, n, b[k], "", 'type="number" min="0" step="any"')).join("")}</div><label><input type="checkbox" id="st-local" ${b.local_only ? "checked" : ""}>仅允许 native 或可信适配器</label><p>请自行核对宿主和适配器的数据去向。本设置无法阻断宿主联网。</p>` +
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
  return { open, has: (id) => Object.hasOwn(views, id), flowField };
})();
