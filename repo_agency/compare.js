// Previews live only in the current dialog. Only the explicit text append touches the record.
const ImageCompare = (() => {
  const types = ["image/png", "image/jpeg", "image/webp"];
  const picker = (id, title) => `
    <div class="cmp-slot" id="cmp-${id}">
      <input type="file" accept="${types.join(",")}" aria-label="${title}" hidden>
      <div class="actions">
        <button type="button" class="cmp-pick">选择${title}</button>
        <button type="button" class="cmp-remove" aria-label="移除${title}" hidden>移除</button>
      </div>
      <bdi></bdi>
    </div>`;
  function html() {
    return `<details id="compare">
      <summary>对照设计与实测截图</summary>
      <p>图片仅在浏览器预览，不上传、不保存。登记时只保存写入的文字，含文件名。</p>
      <p>选择图片或聚焦对应按钮后粘贴。支持 PNG、JPEG、WebP，每张最多 8 MiB。</p>
      <div class="cmp-pair">${picker("design", "设计图")}${picker("actual", "实测图")}</div>
      <div class="cmp-pair cmp-images">
        <div id="cmp-reference"></div>
        <button type="button" id="cmp-target" aria-label="在实测图标记位置" aria-describedby="cmp-help" hidden></button>
      </div>
      <div id="cmp-annotate" hidden>
        <small id="cmp-help">点按实测图标记位置，也可聚焦图片后用方向键移动，按住 Shift 快移。</small>
        <div class="actions">
          <output id="cmp-position"></output>
          <button type="button" id="cmp-clear" hidden>清除标记</button>
          <button type="button" id="cmp-size" aria-pressed="false">放大查看</button>
        </div>
        <label for="cmp-note">核对意见</label>
        <textarea id="cmp-note" rows="2" maxlength="1200" placeholder="如：确认按钮遮住了金额小数位"></textarea>
        <button type="button" id="cmp-append">写入核查依据</button>
      </div>
      <div id="cmp-message" role="status"></div>
    </details>`;
  }
  function bind() {
    const root = document.querySelector("#compare");
    if (!root) return;
    const get = (s) => root.querySelector(s);
    const target = get("#cmp-target"),
      clear = get("#cmp-clear"),
      note = get("#cmp-note");
    const say = (message) => (get("#cmp-message").textContent = message);
    const position = get("#cmp-position");
    const mark = document.createElement("span");
    let point;
    function place(x, y) {
      const percent = (v) => Math.max(0, Math.min(100, Math.round(v * 10) / 10));
      point = x == null ? null : [percent(x), percent(y)];
      clear.hidden = !point;
      say("");
      mark.remove();
      position.textContent = point ? `距左 ${point[0]}% · 距顶 ${point[1]}%` : "";
      if (point) {
        mark.style.left = point[0] + "%";
        mark.style.top = point[1] + "%";
        target.append(mark);
      }
    }
    clear.onclick = () => {
      place();
      target.focus();
    };
    target.onclick = (e) => {
      if (!e.detail) return place(...(point || [50, 50]));
      const box = target.getBoundingClientRect();
      place(((e.clientX - box.left) * 100) / box.width, ((e.clientY - box.top) * 100) / box.height);
    };
    target.onkeydown = (e) => {
      const step = e.shiftKey ? 10 : 1;
      const dx = e.key === "ArrowRight" ? step : e.key === "ArrowLeft" ? -step : 0;
      const dy = e.key === "ArrowDown" ? step : e.key === "ArrowUp" ? -step : 0;
      if (!dx && !dy) return;
      e.preventDefault();
      const [x, y] = point || [50, 50];
      place(x + dx, y + dy);
    };
    get("#cmp-size").onclick = (e) => {
      const large = root.classList.toggle("cmp-large");
      e.currentTarget.setAttribute("aria-pressed", String(large));
      e.currentTarget.textContent = large ? "恢复并排" : "放大查看";
    };
    function wire(slot, preview, title) {
      const input = slot.querySelector("input"),
        name = slot.querySelector("bdi");
      const pick = slot.querySelector(".cmp-pick"),
        remove = slot.querySelector(".cmp-remove");
      let version = 0;
      function reset() {
        version++;
        preview.replaceChildren();
        name.textContent = "";
        remove.hidden = true;
        get("#cmp-annotate").hidden = target.hidden = !target.firstChild;
        place();
      }
      function load(file) {
        if (!file) return;
        reset();
        if (!types.includes(file.type) || !file.size || file.size > 8 * 1024 * 1024)
          return say("请选择不超过 8 MiB 的 PNG、JPEG 或 WebP 图片。");
        const reader = new FileReader(),
          current = version;
        reader.onerror = () => {
          if (current === version) say(title + "读取失败，请换一张图片。");
        };
        reader.onload = async () => {
          if (current !== version || !root.isConnected) return;
          const img = new Image();
          img.alt = title;
          img.src = reader.result;
          try {
            await img.decode();
          } catch {
            return reader.onerror();
          }
          if (current !== version || !root.isConnected) return;
          name.textContent = file.name.replace(/[\p{Cc}\p{Cf}]/gu, "") || title;
          preview.append(img);
          remove.hidden = false;
          if (preview === target) get("#cmp-annotate").hidden = target.hidden = false;
        };
        reader.readAsDataURL(file);
      }
      pick.onclick = () => input.click();
      input.onchange = () => {
        load(input.files[0]);
        input.value = "";
      };
      slot.onpaste = (e) => {
        const file = e.clipboardData?.files[0];
        if (!file) return;
        e.preventDefault();
        load(file);
      };
      remove.onclick = () => {
        reset();
        pick.focus();
      };
      return name;
    }
    const design = wire(get("#cmp-design"), get("#cmp-reference"), "设计图");
    const actual = wire(get("#cmp-actual"), target, "实测图");
    get("#cmp-append").onclick = () => {
      if (!design.textContent || !actual.textContent) return say("请先选择设计图和实测图。");
      if (!point) return say("请先在实测图上标记位置。");
      if (!note.value.trim()) {
        note.focus();
        return say("请填写核对意见。");
      }
      const evidence = document.querySelector("#d-evidence");
      const line = `设计图「${design.textContent}」对照实测图「${actual.textContent}」（${position.textContent}）\n${note.value.trim()}`;
      const next = evidence.value + (evidence.value ? "\n" : "") + line;
      if (evidence.maxLength >= 0 && next.length > evidence.maxLength)
        return say("核查依据超过字数限制，请精简后再写入。");
      evidence.value = next;
      evidence.dispatchEvent(new Event("input", { bubbles: true }));
      note.value = "";
      place();
      say("已写入核查依据。请核对文字，再登记验收结果。");
    };
  }
  return { html, bind };
})();
