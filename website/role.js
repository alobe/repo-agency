"use strict";

(() => {
  const fields = ["name", "id", "terms", "check", "example"].map((key) => $("#role-" + key));
  let edited = false,
    draft;
  const result = $("#role-result"),
    download = $("#role-download");
  function reset() {
    const sample = [
      pair("退款审计员", "Refund reviewer"),
      "refund-auditor",
      pair("退款，重复扣款", "refund, duplicate charge"),
      pair(
        "检查重复退款是否被拦截，核对余额和流水。",
        "Verify the balance, ledger and rejection evidence for repeated refunds on one order.",
      ),
      pair("订单支持部分退款和原路退回", "Support a partial refund to the original payment method"),
    ];
    fields.forEach((f, i) => {
      f.value = sample[i];
    });
    edited = false;
    update();
  }
  function update() {
    const [name, id, terms, check, example] = fields.map((f) => f.value.trim());
    const keywords = [
      ...new Set(
        terms
          .split(/[,，]/)
          .map((s) => s.trim())
          .filter(Boolean),
      ),
    ];
    let error = "";
    if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id) || id === "build")
      error = pair(
        "ID 只用小写字母、数字和单个连字符。build 为保留名。",
        "Use lowercase letters, numbers and single hyphens. Avoid build.",
      );
    else if (
      !name ||
      !check ||
      !keywords.length ||
      keywords.length > 32 ||
      keywords.some((s) => /^[\s_-]+$/.test(s))
    )
      error = pair(
        "请填写名称、检查要求和 1 至 32 个有效触发词。",
        "Add a name, a check and 1–32 valid keywords.",
      );
    download.disabled = !!error;
    const hit = error ? null : previewRoute(example, [], [{ id, keywords, role: id, paths: [] }]).hits[0];
    result.textContent =
      error ||
      (hit
        ? pair("匹配「" + hit.term + "」", "Matched “" + hit.term + "”.")
        : pair("未匹配触发词。", "No match."));
    result.className = hit ? "matched" : "";
    draft = error
      ? null
      : { schema: "repo-agency/team-v1", roles: [{ id, name, keywords, body: check, acceptance: check }] };
  }
  fields.forEach((field) =>
    field.addEventListener("input", () => {
      edited = true;
      update();
    }),
  );
  $("#lang").addEventListener("click", () => (edited ? update() : reset()));
  $("#role-reset").onclick = reset;
  download.onclick = () => {
    update();
    if (!draft) return;
    const a = document.createElement("a");
    a.download = draft.roles[0].id + ".json";
    a.href = URL.createObjectURL(new Blob([JSON.stringify(draft, null, 2)], { type: "application/json" }));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  reset();
})();
