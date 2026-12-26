"use strict";

// Mirror roles.route and planner.automatic for the bundled rules. There is no
// repository in this preview, so only the planner's built-in dependency edges apply.
function previewRoute(request, paths = [], rules = agencyRules) {
  // Fold Latin forms which Python casefold expands to ASCII, including ligatures.
  const fold = (s) =>
    s.toLowerCase().replace(/[ßŉſǰẖ-ẚﬀ-ﬆ]/gu, (c) => c.toUpperCase().toLowerCase());
  const normalize = (s) =>
    fold(s).replace(/[\p{White_Space}\u001c-\u001f_-]+/gu, " ").replace(/^ | $/g, "");
  const text = normalize(request);
  const word = /[a-z0-9]/;
  const ascii = /[\x00-\x7f]/;
  function hasKeyword(keyword) {
    const term = normalize(keyword);
    if (!term) return false;
    let at = text.indexOf(term);
    while (at !== -1) {
      const left = ascii.test(term[0]) && word.test(text.charAt(at - 1));
      const right = ascii.test(term[term.length - 1]) && word.test(text.charAt(at + term.length));
      if (!left && !right) return true;
      at = text.indexOf(term, at + 1);
    }
    return false;
  }

  // The bundled glob patterns only use '*'. Like fnmatchcase it spans slashes.
  // Match literal chunks, never interpreting the visitor's text as a pattern.
  const pathKey = (s) => fold(s.replace(/\\/g, "/").replace(/^\.\//, ""));
  function matches(value, parts) {
    if (parts.length === 1) return value === parts[0];
    const last = parts[parts.length - 1];
    if (!value.startsWith(parts[0]) || !value.endsWith(last)) return false;
    let offset = parts[0].length;
    for (let i = 1; i < parts.length - 1; i++) {
      const next = value.indexOf(parts[i], offset);
      if (next < 0) return false;
      offset = next + parts[i].length;
    }
    return offset <= value.length - last.length;
  }

  const files = [...new Set(paths)].map((path) => ({ path, key: pathKey(path) }));
  const hits = [];
  for (const rule of rules) {
    const term = rule.keywords.find(hasKeyword) || "";
    const patterns = [];
    for (const glob of rule.paths) {
      const pattern = pathKey(glob.trim());
      patterns.push(pattern.split(/\*+/));
      if (pattern.startsWith("**/")) patterns.push(pattern.slice(3).split(/\*+/));
    }
    let path = "";
    for (const file of files) {
      if (!patterns.some((parts) => matches(file.key, parts))) continue;
      if (!path) path = file.path;
      if (!file.rule) file.rule = rule;
    }
    if (term || path) hits.push({ id: rule.id, role: rule.role, term, path });
  }

  const roleFor = (id) => agencyRules.find((rule) => rule.id === id).role;
  function classify(file) {
    const lower = file.path.toLowerCase();
    if (/(^|[._/-])(tests?|spec|__tests__|e2e)([._/-]|$)/.test(lower)) {
      return ["tests", roleFor("testing")];
    }
    if (file.rule) return [file.rule.id, file.rule.role];
    const name = lower.slice(lower.lastIndexOf("/") + 1);
    if (/.\.(md|rst)$/.test(name)) return ["docs", roleFor("docs")];
    if (/.\.(py|go|java|rs|rb|cs|php)$/.test(name)) return ["backend", agencyDefaults.backend.role];
    return ["code", agencyDefaults.writer.role];
  }

  const groups = new Map();
  for (const file of files) {
    const [kind, role] = classify(file);
    const folder = file.path.slice(0, file.path.lastIndexOf("/") + 1);
    const key = folder + kind;
    if (!groups.has(key)) groups.set(key, { id: "t" + (groups.size + 1), kind, role, paths: [] });
    groups.get(key).paths.push(file.path);
  }
  const work = [...groups.values()];
  const downstream = (kind) => kind === "tests" || kind === "docs";
  const tasks = work.map(({ id, kind, role, paths }) => {
    const depends = work
      .filter((other) =>
        downstream(kind) ? !downstream(other.kind) : kind === "frontend" && other.kind === "api",
      )
      .map((other) => other.id)
      .sort();
    return { id, role, paths, depends };
  });
  return { hits, tasks };
}
