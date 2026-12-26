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
  // Line icons are local so both live and exported views need no network assets.
  const paths = {
    spark: "M10 3Q10 10 3 11q7 1 7 9 1-8 8-9-7-1-8-8ZM19 2v5m-2.5-2.5h5m-2 11v5m-2.5-2.5h5",
    upload: "M4 14v6h16v-6M12 15V3m-5 5 5-5 5 5",
    download: "M4 15v5h16v-5M12 3v12m-5-5 5 5 5-5",
    pencil: "m4 16 12-12q1.5-1.5 3 0l1 1q1.5 1.5 0 3L8 20l-5 1ZM14 6l4 4",
    find: "M17 10a7 7 0 1 0-14 0 7 7 0 0 0 14 0Zm-2 5 6 6",
    layout: "M3 4h8v16H3zM15 4h6v6h-6zM15 14h6v6h-6z",
    circle: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm0-10v5m0-9v.3",
    pause: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM10 9v6m4-6v6",
    play: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM10 8.5l5 3.5-5 3.5Z",
    tune: "M3 7h4m5 0h9M3 17h9m5 0h4M12 7a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Zm5 10a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    ledger: "M5 3h14v18l-3.5-2.2-3.5 2.2-3.5-2.2L5 21ZM9 8h6m-6 4h3m3 0h.25",
    store: "M4 6a8 3 0 0 1 16 0v12a8 3 0 0 1-16 0ZM4 6a8 3 0 0 0 16 0M4 12a8 3 0 0 0 16 0",
    plug: "M4 3h6v6H4zM14 15h6v6h-6zM7 9v6q0 3 3 3h4m3-3V9q0-3-3-3h-4",
    lab: "M8 3h8M10 3v6L4 19q-1 2 1 2h14q2 0 1-2L14 9V3M8 13h8",
    bot: "M5 7h14q2 0 2 2v9q0 2-2 2H5q-2 0-2-2V9q0-2 2-2Zm4 5v3m6-3v3M12 7V3m-1 0h2",
    layers: "m3 7 9-4 9 4-9 4Zm0 5 9 4 9-4M3 17l9 4 9-4",
    route:
      "M5 8a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Zm14 13a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM7.5 5.5H17a3.25 3.25 0 0 1 0 6.5H7a3.25 3.25 0 1 0 0 6.5h9.5",
    pulse: "M2 12h5l3-8 4 16 3-8h5",
    coin: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Zm3-12h-4a1.5 1.5 0 1 0 0 3h2a1.5 1.5 0 1 1 0 3H9m3-8v2m0 6v2",
    charts: "M4 19V9m5 10V4m5 15v-7m5 7V6",
    ok: "m5 12 4 4 10-10",
    done: "M21 12a9 9 0 1 1-9-9q3 0 5 1.6M8 11l3.5 3.5L21 5",
    tray: "M3 13 6 5h12l3 8v6H3Zm0 0h5l1.5 2h5l1.5-2h5",
    skill: "m12 2 9 5v10l-9 5-9-5V7Zm0 10L3 7m9 5 9-5m-9 5v10",
    bin: "M3 6h18m-12 0V3h6v3M5 6l1 15h12l1-15m-9 4v7m4-7v7",
    arrow: "M4 12h16m-6-6 6 6-6 6",
  };
  const mark = (key) =>
    Object.hasOwn(paths, key)
      ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[key]}"/></svg>`
      : icon(key);
  const glyphs = {
    导入角色: "upload",
    一句话创建: "spark",
    选择模板: "layout",
    编辑成员: "users",
    导入团队: "upload",
    导出团队: "download",
    编辑: "pencil",
    配置: "tune",
    停用: "pause",
    启用: "play",
    版本: "history",
    发现项目技能: "find",
    添加: "plus",
    查看与编辑: "pencil",
    删除: "bin",
    复制为新模板: "copy",
    复制步骤任务书: "copy",
    登记确认: "ok",
    并行上限: "tune",
    导入需求: "upload",
    交接与进度: "route",
    开始: "play",
    刷新进度: "reload",
    预算与隐私: "tune",
    生成草稿: "spark",
    确认已完成: "ok",
  };
  const badge = (name, tone = "") => `<span class="st-face ${tone}">${mark(name)}</span>`;
  const amount = (n) => `<span class="st-count">${html(n)}</span>`;
  const blank = (key, title, detail) =>
    `<div class="st-empty">${badge(key)}<h3>${html(title)}</h3><p>${html(detail)}</p></div>`;
  const block = (title, key, body, action = "", count) =>
    `<div class="panel st-block"><div class="panelhead"><h2>${mark(key)}${html(title)}${count == null ? "" : amount(count)}</h2>${action}</div>${body}</div>`;
  function show(title, body, ops) {
    modal(title, `<div class="st-form">${body}</div>`, ops);
    $("#body").scrollTop = 0;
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
  const note = (msg, key = "circle") => `<div class="st-callout">${mark(key)}<p>${html(msg)}</p></div>`;
  const controls = (...items) => `<div class="st-actions">${items.join("")}</div>`;
  const actions = new Map();
  let buttonId = 0;
  function button(label, fn, primary = false, glyph = glyphs[label]) {
    const id = ++buttonId;
    actions.set(id, fn);
    return `<button data-studio="${id}" class="st-action ${primary ? "primary" : ""}">${glyph ? mark(glyph) : ""}${html(label)}</button>`;
  }
  const add = (label, fn) => button(label, fn, true, "plus");
  const item = (title, desc, buttons = "", status = "", glyph = "") =>
    `<div class="st-item">${glyph ? badge(glyph) : ""}<article><h3>${html(title)}</h3>${desc ? `<p>${html(desc)}</p>` : ""}</article>${status ? tag(status) : ""}${buttons}</div>`;
  const tiles = (body, kind = "") => `<div class="st-grid ${kind}">${body}</div>`;
  const tile = (body, kind = "") => `<article class="st-tile ${kind}">${body}</article>`;
  const metrics = (arr) =>
    tiles(
      arr
        .map(([label, value, sub, glyph, tone]) =>
          tile(
            `<div class="st-metric">${badge(glyph, tone)}${html(label)}</div><strong>${html(value)}</strong><small>${html(sub)}</small>`,
          ),
        )
        .join(""),
      "st-metrics",
    );
  const overline = (t, key) => `<span class="st-kicker">${mark(key)}${html(t)}</span>`;
  const checked = (id) =>
    Array.from(document.querySelectorAll("#st-" + id + " input:checked"), (e) => e.value);
  const choices = (id, a, v = []) =>
    a.length
      ? `<div class="st-checks" id="st-${id}">${a.map(([k, n]) => `<label><input type="checkbox" value="${html(k)}" ${v.includes(k) ? "checked" : ""}>${html(n)} · ${html(k)}</label>`).join("")}</div>`
      : "<p>在「技能与知识」中添加后可选。</p>";
  const ask = (title, details, fn, label = "确认") =>
    show(title, `<p>${html(details)}</p>`, button(label, fn, true));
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
  // The lines share the same anchor, so the artwork scales with the two banners.
  const art = `<svg class="st-orbit" aria-hidden="true" viewBox="0 0 480 240" fill="none">
    <g transform="translate(290 123) rotate(-25)" stroke="currentColor">
      ${[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => `<ellipse rx="209" ry="${78 + i * 4}" transform="rotate(${i * 5})" opacity="${0.75 - i * 0.045}"/>`).join("")}
      <g fill="white"><circle cx="-209" cy="0" r="3"/><circle cx="-165" cy="-48" r="2"/><circle cx="138" cy="68" r="3"/></g>
    </g></svg>`;
  function avatar(r) {
    const key = r.id + " " + r.name;
    if (/billing|payment|finance|计费|财务/.test(key)) return badge("ledger");
    if (/data|migration|sql|数据/.test(key)) return badge("store", "st-blue");
    if (/api|platform|接口/.test(key)) return badge("plug", "st-rose");
    if (/security|identity|安全|审计/.test(key)) return badge("check", "st-iris");
    if (/test|qa-|测试/.test(key)) return badge("lab", "st-blue");
    if (/^engineering-ai-|automation|智能/.test(key)) return badge("bot");
    if (/design|设计/.test(key)) return badge("pencil", "st-rose");
    if (/engineering-|开发/.test(key)) return badge("code", "st-iris");
    return badge("agent");
  }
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
    $("#app").innerHTML = `<div class="st-feature">${art}
      <div class="st-split"><article>${overline("常驻评审团队" + (team.length ? " · " + team.length + " 位" : ""), "users")}
        <h2 title="${html(byName(team))}">${team.length ? html(byName(team.slice(0, 3))) + (team.length > 3 ? " 等" : "") : "为下一轮选好固定评审"}</h2>
        <p>常驻成员每轮评审，其他专家按风险自动加入。</p>
      </article>${controls(button("选择模板", teamTemplates), button("编辑成员", editTeam), button("导入团队", importTeam), team.length ? button("导出团队", exportTeam) : "")}</div></div>
    <div class="st-split st-directory"><div class="st-name"><h2>角色目录 <span id="st-count" class="st-count" aria-live="polite"></span></h2><p>项目已配置 ${mine.length} 位</p></div>
    <div class="st-filter"><div class="st-find">${mark("find")}<input id="st-filter" type="search" aria-label="搜索角色" placeholder="搜索角色名、关键词或 ID" value="${html(filter)}"></div><select aria-label="筛选角色" id="st-scope">${options(
      [
        ["all", "全部角色"],
        ["mine", "本项目配置"],
        ["builtin", "内置角色"],
        ["disabled", "已停用"],
      ],
      scope,
    )}</select></div></div><div id="st-results"></div>`;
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
      $("#st-count").textContent = results.length;
      $("#st-results").innerHTML = results.length
        ? tiles(
            results
              .slice(0, count)
              .map((r) =>
                tile(
                  `<div class="st-avatar">${avatar(r)}<div><h3>${html(r.name)}</h3><small title="${html(r.id)}">${html(r.id)}</small></div></div>
       <div class="st-labels">
         <span class="st-tag ${r.source === "builtin" ? "" : "st-purple"}">${{ project: "项目角色", markdown: "Markdown", builtin: "内置角色" }[r.source]}${r.version ? " · v" + html(r.version) : ""}</span>
         <span class="st-tag ${r.enabled ? "" : "st-amber"}">${!r.enabled ? "已停用" : html(modes.find((m) => m[0] === r.mode)?.[1])}</span>
         ${team.includes(r.id) ? `<span class="st-tag st-purple">${mark("users")}常驻</span>` : ""}
       </div>
       <p class="st-description" title="${html(r.description)}">${html(r.description)}</p>
       ${r.skills.length + r.knowledge.length || r.runtime ? `<small class="st-bindings">${[r.skills.length ? r.skills.length + " 项技能" : "", r.knowledge.length ? r.knowledge.length + " 份资料" : "", r.runtime].filter(Boolean).map(html).join(" · ")}</small>` : ""}
       ${controls(
         button(r.source === "project" ? "编辑" : "配置", () => editRole(r)),
         button(r.enabled ? "停用" : "启用", () =>
           ask(r.enabled ? "停用角色" : "启用角色", r.name + " · 修改角色会让当前迭代的旧证据失效。", () =>
             save(r.enabled ? "disable" : "enable", { id: r.id }),
           ),
         ),
         r.version ? button("版本", () => history(r)) : "",
       )}`,
                  "st-role",
                ),
              )
              .join(""),
          ) + (results.length > count ? button("显示更多", () => search(count + 24)) : "")
        : blank("find", "没有匹配的角色", "换个关键词，或选择「全部角色」重新搜索。");
    }
    $("#st-filter").oninput = () => search();
    $("#st-scope").onchange = () => search();
    search();
  }
  function describe() {
    show(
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
    show(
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
    show(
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
    const roster = model.roles
      .filter((r) => r.enabled && r.mode !== "build")
      .map((r) => [r.id, r.name])
      .sort(([a], [b]) => Number(model.team.includes(b)) - Number(model.team.includes(a)));
    show(
      "编辑常驻评审",
      `<p>最多 32 位，取消全部勾选可清空团队。</p><div class="st-find">${mark("find")}<input id="st-member" type="search" aria-label="搜索成员" placeholder="搜索角色名或 ID"></div>` +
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
      $("#st-selection").textContent = `已选 ${checked("team").length} 位 · 匹配 ${shown} 位`;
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
    setHeading(
      controls(
        button("发现项目技能", discover),
        add("添加资料", () => resourceForm({})),
      ),
    );
    $("#app").innerHTML =
      note("绑定的资料会随任务书发给所选执行器。请移除密钥、隐私和未审阅的指令。", "check") +
      '<div class="st-columns">' +
      [
        ["skills", "技能", "例如 API 兼容性检查步骤"],
        ["knowledge", "项目知识", "例如席位计费口径与例外"],
      ]
        .map(([k, n, h]) => {
          const rows = model.items.filter((i) => i.kind === k);
          const key = k === "skills" ? "skill" : "library";
          return block(
            n,
            key,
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
                  "",
                  "file",
                ),
              )
              .join("") || blank(key, "还没有" + n, h + "。"),
            button("添加", () => resourceForm({ kind: k })),
            rows.length,
          );
        })
        .join("") +
      '</div><div class="st-jump">' +
      link("agent", "打开 Agent 中心绑定角色") +
      mark("arrow") +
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
          .join("") ||
          blank("find", "未发现宿主技能文件", "也可以使用「添加资料」上传已有的 Markdown 文件。")),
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
  function steps(t, current = "") {
    const stages = [
      ...t.before.map((r, i) => ["before-" + i, r.name]),
      ["build", "开发"],
      ["review", "独立评审"],
      ["verify", "实际验证"],
      ...t.after.map((r, i) => ["after-" + i, r.name]),
    ];
    return `<div class="st-track">${stages.map(([id, s], i) => `<span${id === current ? ' aria-current="step"' : ""}>${i ? mark("more") : ""}<b>${html(s)}</b></span>`).join("")}</div>`;
  }
  function workflowView() {
    setHeading(controls(add("新建工作流", () => flowForm({ before: [], after: [] }))));
    const a = model.active,
      g = a?.gate;
    $("#app").innerHTML =
      (a
        ? `<div class="st-feature">${art}<div class="st-split"><article>${overline("当前流程 · " + a.template.name, "route")}<h2>${html(g?.name || zh[a.phase] || a.phase)}</h2><p>${html(g ? (g.role ? role(g.role) : "人工确认") + " · " + g.goal : "本轮按创建时的流程执行")}</p></article>${
            g
              ? controls(
                  button("复制步骤任务书", async () => copy((await post("brief", {})).brief)),
                  button("登记确认", () => approve(g), true),
                )
              : link("overview", "查看进度")
          }</div>${steps(a.template, g?.step || a.phase)}</div>` +
          (a.approvals.length
            ? block(
                "历次确认记录",
                "history",
                a.approvals.map((e) => item(e.name + " · " + e.by, e.note + " · " + e.time)).join(""),
              )
            : "")
        : note("新建需求时可选择模板。创建后固定本轮流程，编辑模板只影响未来需求。", "route")) +
      `<div class="st-name"><h2>工作流模板 ${amount(model.templates.length)}</h2></div>` +
      tiles(
        model.templates
          .map((t) => {
            const builtin = model.builtin.includes(t.id);
            return tile(
              `<div class="st-split"><div class="st-avatar">${badge({ saas: "layers", quick: "bolt", quality: "check" }[t.id] || "route", builtin ? "st-iris" : "")}<h3>${html(t.name)}</h3></div><span class="st-tag ${builtin ? "" : "st-purple"}">${builtin ? "内置" : "项目"}</span></div>${steps(t)}<p>${html(t.reviewers.length ? "额外必审 · " + byName(t.reviewers) : "使用项目评审规则")}</p><small>${t.max_reworks ? "超过 " + t.max_reworks + " 轮返工需授权" : "不限返工轮次"}</small>` +
                controls(
                  button("复制为新模板", () => flowForm({ ...t, id: "", name: t.name + " · 副本" })),
                  builtin ? "" : button("编辑", () => flowForm(t)),
                  builtin
                    ? ""
                    : button("删除", () =>
                        ask("删除工作流", t.name, () => save("delete", { id: t.id }), "删除"),
                      ),
                ),
              "st-flow",
            );
          })
          .join(""),
        "st-flows",
      );
  }
  function approve(g) {
    show(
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
    show(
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
          show(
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
        ["待开始", items.filter((r) => r.status === "queued").length, "按优先级排列", "clock"],
        ["工作区", model.active + " / " + model.limit, "含待合入需求", "layers", "st-blue"],
        [
          "已合入",
          items.filter((r) => r.status === "merged").length,
          model.branch || "本地项目",
          "done",
          "st-iris",
        ],
        ["有阻塞", items.filter((r) => r.blockers.length).length, "文件、资源或分支", "warn", "st-amber"],
      ]) +
      (!model.git ? note("可先录入需求。启动并行工作区需要已有提交的 Git 分支。") : "") +
      block(
        "需求列表",
        "tray",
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
            const status = { active: "st-blue", delivered: "st-iris", merged: "st-purple" }[r.status] || "";
            return `<div class="st-item st-backlog">
              <span class="st-priority ${r.priority < 3 ? "st-amber" : ""}">P${html(r.priority)}</span>
              <article><h3>${html(r.request)}</h3>
              <div class="st-meta"><span>${html(r.id)}</span><span>${r.source === "local" ? "本地" : html(r.source)}</span>
              ${r.paths.map((p) => `<code>${html(p)}</code>`).join("")}
              ${r.phase !== r.status ? `<span>${html(zh[r.phase] || r.phase)}</span>` : ""}</div>
              ${r.blockers.map((b) => `<p class="st-blocked">${mark("warn")}${html(b)}</p>`).join("")}
              </article>
              <span class="st-tag ${status}">${r.status === "merged" ? mark("ok") : ""}${html(zh[r.status] || r.status)}</span>
              ${controls(...actions)}
            </div>`;
          })
          .join("") || blank("tray", "需求池还是空的", "加入或导入独立需求，指定文件后即可检查冲突。"),
        button("刷新进度", () => open("backlog")),
        items.length,
      );
  }
  function queue(r) {
    show(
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
      cap = (n) => (n ? "上限 " + n : "不限");
    setHeading(controls(button("预算与隐私", budget, true)));
    const estimates = u.calls
      ? `本轮有 ${u.estimated_calls} 次 Token 估算、${u.estimated_cost_calls} 次金额估算、${u.unknown_cost_calls} 次未计价。`
      : "";
    const route = (r) => role(r.role) + " · " + r.runtime + (r.model ? " / " + r.model : "");
    $("#app").innerHTML =
      metrics([
        ["调用次数", u.calls, cap(b.max_calls), "pulse"],
        ["Token", u.tokens.toLocaleString(), cap(b.max_tokens), "layers", "st-blue"],
        [
          "费用（USD）",
          money(u.cost_usd),
          b.max_cost_usd ? "上限 " + money(b.max_cost_usd) : "不限",
          "coin",
          "st-iris",
        ],
        ["峰值并发", u.peak_jobs, cap(b.max_jobs), "charts", "st-rose"],
      ]) +
      note(
        `${model.restricted ? "仅允许 native 或可信适配器。" : ""}${estimates}仅统计框架调度的调用，实际费用以服务商账单为准。`,
      ) +
      block(
        "最近调用",
        "pulse",
        model.recent
          .map((r) =>
            item(
              route(r),
              [r.task, r.time, r.tokens + " tokens", money(r.cost_usd), r.duration_ms + " ms"].join(" · "),
              "",
              { success: "pass", failed: "fail", reserved: "running" }[r.status] || r.status,
              "bot",
            ),
          )
          .join("") ||
          blank("pulse", "本轮暂无调度记录", "框架调度执行器后，将在此显示调用时间、用量和结果。"),
      ) +
      `<div class="st-columns">${block("历史执行表现", "history", model.performance.map((r) => item(route(r), r.successes + "/" + r.calls + " 次调用成功 · 平均 " + r.avg_ms + " ms")).join("") || blank("charts", "暂无执行样本", "有调用记录后，可比较成功率与平均耗时。"))}${block("路由建议", "route", model.recommendations.map((r) => item(route(r), r.reason)).join("") || blank("route", "暂时没有建议", "积累成功记录后，按角色推荐合适的执行器。"))}</div>`;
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
