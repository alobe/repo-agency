"""Bounded, offline text previews of untrusted requirements. Input is bytes, never paths."""

import io
import json
import posixpath
import re
import zipfile
import zlib
from html.parser import HTMLParser
from pathlib import PurePath
from xml.etree import ElementTree as ET

_KINDS = {
    "text": ".txt .md .markdown .json",
    "document": ".docx .pptx .doc .ppt",
    "sheet": ".csv .tsv .xlsx .xls",
    "prototype": ".html .htm .fig .sketch .xd .rp .drawio .vsdx .pen .xmind",
    "image": ".png .jpg .jpeg .gif .webp .bmp .tif .tiff .svg .avif .heic",
    "pdf": ".pdf",
}
_EXTENSIONS = {ext: kind for kind, extensions in _KINDS.items() for ext in extensions.split()}
SUPPORTED = frozenset(_EXTENSIONS)
_LIMIT = 16_000
_MIB = 1024 * 1024
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\ud800-\udfff]")


def _decode(raw):
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030")
    if "\0" in text:
        raise ValueError("binary")
    return text


class _Page(HTMLParser):
    """Collect static page text without evaluating scripts or fetching resources."""

    _skip = {"head", "title", "style", "script", "template", "noscript", "iframe", "object", "svg"}
    _void = set("area base br col embed hr img input link meta param source track wbr".split())
    _blocks = set(
        "p div br h1 h2 h3 h4 h5 h6 tr li section article header footer dt dd details summary".split()
    )

    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        style = "".join((attr.get("style") or "").lower().split())
        if (
            self.hidden
            or tag in self._skip
            or "hidden" in attr
            or attr.get("aria-hidden") == "true"
            or "display:none" in style
            or "visibility:hidden" in style
        ):
            if tag not in self._void:
                self.hidden.append(tag)
        elif tag in self._blocks:
            self.parts.append("\n- " if tag == "li" else "\n")
        elif tag in {"td", "th"}:
            self.parts.append("\t")

    def handle_endtag(self, tag):
        if self.hidden:
            if self.hidden[-1] == tag:
                self.hidden.pop()
        elif tag in self._blocks:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _page(text):
    page = _Page()
    page.feed(text)
    page.close()
    return "\n".join(line.strip() for line in "".join(page.parts).splitlines() if line.strip())


class _Tree(ET.TreeBuilder):
    """Reject DTDs before processing any entity declarations."""

    def __init__(self):
        super().__init__()
        self.depth = self.count = 0

    def doctype(self, *args):
        raise ValueError("DTD")

    def start_ns(self, prefix, uri):
        if len(uri) > 512:
            raise ValueError("XML namespace")

    def start(self, tag, attrs):
        self.depth += 1
        self.count += 1 + len(attrs)
        if self.depth > 64 or self.count > 100_000:
            raise ValueError("XML complexity")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)


def _xml(archive, path):
    with archive.open(path) as f:
        raw = f.read(4 * _MIB + 1)
    if len(raw) > 4 * _MIB:
        raise ValueError("XML size")
    # Decode before parsing so a declaration cannot select an arbitrary codec.
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return ET.fromstring(raw.decode(encoding), parser=ET.XMLParser(target=_Tree()))


def _runs(node):
    values = []
    for elem in node.iter():
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "t":
            values.append(elem.text or "")
        elif tag in ("tab", "br"):
            values.append("\t" if tag == "tab" else "\n")
    return "".join(values)


def _sheets(archive):
    """Resolve only internal worksheet parts. Never dereference a URL or arbitrary path."""
    refs = {}
    relationships = "xl/_rels/workbook.xml.rels"
    if relationships in archive.namelist():
        for rel in _xml(archive, relationships):
            if rel.get("TargetMode", "Internal") == "Internal":
                refs[rel.get("Id")] = posixpath.join("xl", rel.get("Target", "")).lstrip("/")
    if "xl/workbook.xml" not in archive.namelist():
        for path in sorted(archive.namelist()):
            if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", path):
                yield path, posixpath.basename(path)[:-4]
        return
    for idx, sheet in enumerate(_xml(archive, "xl/workbook.xml").iterfind(".//{*}sheet"), 1):
        if sheet.get("state", "visible") != "visible":
            continue
        rid = next((v for k, v in sheet.attrib.items() if k.endswith("}id")), None)
        path = refs.get(rid, "") if rid else f"xl/worksheets/sheet{idx}.xml"
        if re.fullmatch(r"xl/worksheets/[\w.-]+\.xml", path):
            yield path, sheet.get("name", f"Sheet{idx}")


def _cells(archive):
    shared = []
    if "xl/sharedStrings.xml" in archive.namelist():
        shared = [_runs(s).strip() for s in _xml(archive, "xl/sharedStrings.xml").findall("{*}si")]
    seen = set()
    for path, name in _sheets(archive):
        if path in seen:
            continue
        seen.add(path)
        yield f"[{name}]"
        for row in _xml(archive, path).iterfind(".//{*}row"):
            if row.get("hidden") in ("1", "true"):
                continue
            for cell in row.findall("{*}c"):
                value = cell.findtext("{*}v", "")
                if cell.get("t") == "s":
                    if len(value) > 6 or not value.isdecimal() or int(value) >= len(shared):
                        raise ValueError("shared string")
                    value = shared[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = _runs(cell)
                formula = cell.findtext("{*}f")
                if formula:
                    value = "=" + formula + (f"（缓存值 {value}）" if value else "")
                if value:
                    yield (cell.get("r", "") + " " + value).strip()


def _office(ext, raw):
    # Never extract ZIP members to disk. Bound the directory before ZipFile allocates entries.
    if raw.count(b"PK\x01\x02") > 2048:
        raise ValueError("ZIP directory")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        if (
            len(set(archive.namelist())) != len(members)
            or sum(m.file_size for m in members) > 24 * _MIB
            or any(m.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for m in members)
            or any(m.flag_bits & 1 for m in members)
        ):
            raise ValueError("unsupported archive")
        if ext == ".xlsx":
            yield from _cells(archive)
            return
        paths = ["word/document.xml"]
        if ext == ".pptx":
            paths = sorted(
                (p for p in archive.namelist() if re.fullmatch(r"ppt/slides/slide[0-9]+\.xml", p)),
                key=lambda p: int(p[16:-4]),
            )
        for path in paths:
            root = _xml(archive, path)
            if ext == ".pptx" and root.get("show") in ("0", "false"):
                continue
            for para in root.iterfind(".//{*}p"):
                style = para.find("{*}pPr/{*}pStyle")
                styled_list = style is not None and any(
                    value.startswith(("ListNumber", "ListBullet")) for value in style.attrib.values()
                )
                bullet = styled_list or para.find("{*}pPr/{*}numPr") is not None
                yield ("- " if bullet else "") + _runs(para)


def _excerpt(lines):
    # A shared string may be referenced millions of times in a small spreadsheet.
    out = []
    size = 0
    for line in lines:
        if not line.strip():
            continue
        out.append(line[: _LIMIT + 1])
        size += len(line) + (1 if len(out) > 1 else 0)
        if size > _LIMIT:
            break
    return "\n".join(out)


_ACCEPT = re.compile(
    r"^(?:\d+[.)、]\s*)?(?:验收(?:条件|标准|要求|准则)|acceptance(?: criteria| tests?)?)\s*[:：]?\s*$", re.I
)
_ITEM = re.compile(r"^(?:[-*+•]|\d+[.)、])\s*(.+)$")


def _suggest(text):
    """Only checkboxes and explicit acceptance lists are candidates, never arbitrary bullets."""
    title = fallback = ""
    items = []
    accepting = fenced = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(("~~~", "```")):
            fenced = not fenced
            continue
        if fenced or not line:
            continue
        heading = line.lstrip("# ").strip("* ")
        if _ACCEPT.fullmatch(heading):
            accepting = True
            continue
        match = _ITEM.fullmatch(line)
        body = match[1].strip() if match else line
        if re.match(r"^\[[ xX]\]\s*", body):
            items.append(body[3:].strip())
        elif match and accepting:
            items.append(body)
        elif not match:
            accepting = False
            if len(heading) <= 120 and not heading.startswith(("-", "|")):
                if line.startswith("# ") and not title:
                    title = heading
                if not fallback:
                    fallback = heading
    return title or fallback, items


def _structured(text):
    data = json.loads(text)
    if not isinstance(data, dict):
        return "", []
    title = next(
        (data[k] for k in ("title", "标题", "name", "request") if isinstance(data.get(k), str)), ""
    )
    for key in ("criteria", "acceptanceCriteria", "acceptance_criteria", "验收条件", "验收标准"):
        if isinstance(data.get(key), list):
            return title, [x for x in data[key] if isinstance(x, str)]
    return title, []


def read(name: str, data: bytes) -> dict:
    """Return a preview and suggested fields. A failed read never invents document content."""
    ext = PurePath(name).suffix.lower()
    kind = _EXTENSIONS.get(ext, "attachment")
    result = dict(kind=kind, text="", note="", title="", criteria=[], truncated=False)
    try:
        title, items = "", []
        if len(data) > 8 * _MIB:
            raise ValueError("size")
        if ext in (".docx", ".xlsx", ".pptx"):
            text = _excerpt(_office(ext, data))
            result["note"] = (
                "仅提取可见工作表的单元格、公式和缓存值，未重新计算。"
                if ext == ".xlsx"
                else "仅提取正文，不含图片和批注。"
            )
        elif ext in (".html", ".htm"):
            source = _decode(data)
            text = _page(source[: 512 * 1024])
            result["note"] = "仅提取静态文字，未运行页面。"
            result["truncated"] = len(source) > 512 * 1024
        elif kind == "text" or ext in (".csv", ".tsv"):
            text = _decode(data)
            if ext == ".json" and len(text) <= _LIMIT:
                title, items = _structured(text)
        else:
            result["note"] = "仅保留原件，未提取正文。"
            return result
        result["truncated"] = result["truncated"] or len(text) > _LIMIT
        text = _CONTROL.sub("", text[:_LIMIT])
        if not text.strip():
            result["note"] = "未找到可读正文，请查看原件。"
            return result
        if result["truncated"]:
            result["note"] += "预览已截断，请核对原件。"
        if ext not in (".json", ".pptx") and kind != "sheet":
            title, items = _suggest(text.rpartition("\n")[0] if result["truncated"] else text)
        criteria = dict.fromkeys(_CONTROL.sub("", x).strip() for x in items)
        result.update(
            text=text.strip("\r\n"),
            title=_CONTROL.sub("", title).strip().split("\n")[0][:120],
            criteria=[x for x in criteria if x and len(x) <= 600][:12],
        )
    except (
        ValueError,
        LookupError,
        OSError,
        ET.ParseError,
        zipfile.BadZipFile,
        zlib.error,
        RuntimeError,
        EOFError,
        AssertionError,
    ):
        result["note"] = "文件格式、编码或大小不支持预览，请查看原件。"
    return result
