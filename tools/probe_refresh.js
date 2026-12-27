// Exercise the packaged event handler against a controlled DOM and delayed API.
// Real keyboard, network, record persistence and archived previews run in check_hub.py.
"use strict";
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(0, "utf8");

async function observe() {
  const nodes = new Map();
  function element(id) {
    if (!nodes.has(id)) {
      const attributes = new Map();
      nodes.set(id, {
        value: "", innerHTML: "", textContent: "", open: false, disabled: false,
        close() { this.open = false; },
        setAttribute(key, val) { attributes.set(key, val); },
        getAttribute(key) { return attributes.get(key); },
        removeAttribute(key) { attributes.delete(key); },
        addEventListener() {},
        querySelectorAll() { return []; },
      });
    }
    return nodes.get(id);
  }
  const modal = element("dialog"), page = element("#page");
  let click, release, writes = 0, failure = "", arrived;
  const reading = new Promise(resolve => { arrived = resolve; });
  const realm = vm.createContext({
    sessionStorage: { getItem() {}, removeItem() {} },
    history: { replaceState() {} }, location: { hash: "" }, URLSearchParams,
    setTimeout() {}, clearTimeout() {}, setInterval() {}, clearInterval() {},
    document: {
      querySelector: element, querySelectorAll: () => [],
      addEventListener(type, handler) { if (type === "click") click = handler; },
    },
    async fetch(url, options) {
      const { op } = JSON.parse(options.body);
      if (op === "verify") writes++;
      else if (op === "view") {
        if (failure === "hold") {
          arrived();
          await new Promise(resolve => { release = resolve; });
        }
      } else throw Error("Unexpected method " + op);
      const ok = failure !== op;
      return { ok, status: ok ? 200 : 503, json: async () => ok ? { role: "qa" } : { error: "请求中断" } };
    },
  });
  vm.runInContext(source, realm, { filename: "hub.js" });
  await new Promise(setImmediate);
  // The view renderer has its own real browser check. Keep the real save, refresh and event dispatch.
  vm.runInContext('sid = "fixture"; pid = "sample"; room = {}; projectView = () => { page.innerHTML = "updated"; };', realm);
  function press(act) {
    const button = { dataset: { act, id: "1" } };
    return click({ target: { closest: () => button } });
  }
  const result = { allow: {}, deny: {}, recover: {} };
  modal.open = true;
  element("#actual").value = "27 元";
  element("#evidence").value = "试算 21 日";
  failure = "verify";
  await press("pass");
  result.deny.input_retained = modal.open && element("#actual").value === "27 元" &&
    element("#evidence").value === "试算 21 日" && element("#error").textContent === "请求中断";
  failure = "hold";
  writes = 0;
  const saved = press("pass");
  await reading;
  result.deny.waiting_for_view = modal.open;
  result.deny.pending_indicated = modal.getAttribute("aria-busy") === "true";
  await press("pass");
  result.deny.duplicate_blocked = writes === 1;
  release();
  await saved;
  result.allow.saved_once = writes === 1;
  result.allow.current_visible = page.innerHTML === "updated";
  result.allow.form_closed = !modal.open && modal.getAttribute("aria-busy") !== "true";

  modal.open = true;
  failure = "view";
  page.innerHTML = "previous";
  element("#notice").textContent = "";
  writes = 0;
  await press("pass");
  result.recover.saved_explained = !modal.open && /已保存/.test(page.innerHTML);
  result.recover.refresh_available = page.innerHTML.includes('data-act="refresh"');
  failure = "";
  await press("refresh");
  result.recover.reloaded = page.innerHTML === "updated";
  result.recover.write_count = writes;
  return result;
}

observe().then(result => process.stdout.write(JSON.stringify(result))).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
