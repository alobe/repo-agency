"""Offline requirements previews use only the supplied bytes."""

import io
import json
from pathlib import Path
import unittest
import zipfile

from repo_agency.documents import SUPPORTED, read


def package(parts):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, xml in parts.items():
            archive.writestr(path, xml)
    return data.getvalue()


class DocumentsTest(unittest.TestCase):
    def test_markdown(self):
        md = """版本 1.0
# 账单导出
- 无关信息
- [ ] 金额保留两位小数
## 3. 验收标准：
1. 支持 CSV 格式
- 金额保留两位小数
~~~
- [x] This is a code sample
~~~
## 后续计划
- PDF
"""
        got = read("设计/需求.MD", md.encode("utf-8-sig"))
        self.assertEqual(got["kind"], "text")
        self.assertEqual(got["title"], "账单导出")
        self.assertEqual(got["criteria"], ["金额保留两位小数", "支持 CSV 格式"])
        self.assertFalse(got["truncated"])

    def test_only_explicit_and_complete_criteria(self):
        lines = ["# Export", "## Acceptance Criteria"] + [f"* Check {i}" for i in range(15)]
        self.assertEqual(
            read("spec.md", "\n".join(lines).encode())["criteria"], [f"Check {i}" for i in range(12)]
        )
        got = read("spec.txt", ("a" * 15988 + "\n- [ ] partly shown").encode())
        self.assertEqual(len(got["text"]), 16000)
        self.assertEqual(got["criteria"], [])
        self.assertTrue(got["truncated"])
        self.assertIn("截断", got["note"])

    def test_structured_json(self):
        spec = {"title": "奖励计算", "criteria": ["费率 0.15%", None, "费率 0.15%"], "rate": 0.0015}
        got = read("rules.json", json.dumps(spec, ensure_ascii=False).encode())
        self.assertEqual(got["title"], "奖励计算")
        self.assertEqual(got["criteria"], ["费率 0.15%"])
        self.assertEqual(json.loads(got["text"]), spec)
        self.assertFalse(read("rules.json", b"[" * 1600)["text"])

    def test_text_encodings_and_delimited_data(self):
        for ext, data, encoding in (
            ("txt", "文本需求", "utf-16"),
            ("csv", '金额,"6,700.00"', "gbk"),
            ("tsv", "价格\t=B1*C1", "utf-8"),
        ):
            with self.subTest(ext=ext):
                got = read("rules." + ext, data.encode(encoding))
                self.assertEqual(got["text"], data)
                self.assertEqual(got["kind"], "text" if ext == "txt" else "sheet")
                self.assertFalse(got["criteria"])

    def test_html(self):
        page = """<head><title>internal</title><style>internal</style></head>
            <h1>Invoices &amp; payments</h1><script src="file:///tmp">internal</script>
            <div hidden><div>internal</div><img>internal</div>
            <p aria-hidden="true">internal</p><p style="display: none">internal</p>
            <template>internal</template><p>Amount <b>due</b></p>
            <h2>Acceptance Criteria</h2><ul><li>Disabled during export</li></ul>"""
        got = read("wireframe.htm", page.encode())
        self.assertEqual(got["title"], "Invoices & payments")
        self.assertIn("Amount due", got["text"])
        self.assertNotIn("internal", got["text"])
        self.assertEqual(got["criteria"], ["Disabled during export"])

    def test_docx(self):
        doc = """<w:document xmlns:w="urn:word"><w:body>
            <w:p><w:r><w:t>支付</w:t></w:r><w:r><w:t>流程</w:t></w:r></w:p>
            <w:tbl><w:tr><w:tc><w:p><w:r><w:t>验收条件</w:t><w:br/>
            <w:t>1、自动退款</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
            <w:p><w:pPr><w:numPr><w:numId w:val="1"/></w:numPr></w:pPr>
            <w:r><w:t>回写订单</w:t></w:r></w:p>
            <w:p><w:pPr><w:pStyle w:val="ListBullet"/></w:pPr>
            <w:r><w:t>发送通知</w:t></w:r></w:p>
            </w:body></w:document>"""
        got = read("PRD.docx", package({"word/document.xml": doc, "word/comments.xml": "private"}))
        self.assertEqual(got["title"], "支付流程")
        self.assertEqual(got["criteria"], ["自动退款", "回写订单", "发送通知"])
        self.assertNotIn("private", got["text"])

    def test_pptx(self):
        def slide(n):
            return f'<a:sld xmlns:a="urn:presentation"><a:p><a:r><a:t>Slide {n}</a:t></a:r></a:p></a:sld>'

        data = package(
            {
                "ppt/slides/slide10.xml": slide(10),
                "ppt/slides/slide2.xml": slide(2),
                "ppt/notesSlides/notesSlide2.xml": slide(99),
            }
        )
        self.assertEqual(read("flow.pptx", data)["text"], "Slide 2\nSlide 10")

    def test_xlsx(self):
        parts = {
            "xl/workbook.xml": """<workbook xmlns:r="urn:rels"><sheets>
                <sheet name="佣金明细" r:id="a"/>
                <sheet name="private" state="hidden" r:id="b"/>
                <sheet name="private" r:id="c"/>
                <sheet name="private" r:id="d"/>
                </sheets></workbook>""",
            "xl/_rels/workbook.xml.rels": """<Relationships>
                <Relationship Id="a" Target="/xl/worksheets/sheet3.xml"/>
                <Relationship Id="b" Target="worksheets/sheet2.xml"/>
                <Relationship Id="c" Target="worksheets/sheet2.xml" TargetMode="External"/>
                <Relationship Id="d" Target="worksheets/../private.xml"/>
                </Relationships>""",
            "xl/sharedStrings.xml": '<sst xmlns="urn:ss"><si><r><t>费</t></r><r><t>率</t></r></si></sst>',
            "xl/worksheets/sheet3.xml": """<worksheet xmlns="urn:ss"><sheetData>
                <row><c r="A1" t="s"><v>0</v></c><c r="A2" t="inlineStr"><is><t>金额</t></is></c></row>
                <row><c r="B1"><v>0.05</v></c><c r="B2"><f>B1*100</f><v>5</v></c><c r="B3"><f>B2+1</f></c></row>
                <row hidden="1"><c r="A3" t="str"><v>private</v></c></row></sheetData></worksheet>""",
        }
        got = read("rules.xlsx", package(parts))
        self.assertEqual(
            got["text"], "[佣金明细]\nA1 费率\nA2 金额\nB1 0.05\nB2 =B1*100（缓存值 5）\nB3 =B2+1"
        )
        self.assertIn("未重新计算", got["note"])

    def test_xlsx_repeated_shared_string(self):
        parts = {
            "xl/sharedStrings.xml": "<sst><si><t>" + "费" * 4000 + "</t></si></sst>",
            "xl/worksheets/sheet1.xml": "<worksheet><row>"
            + '<c t="s"><v>0</v></c>' * 1000
            + "</row></worksheet>",
        }
        got = read("sample.xlsx", package(parts))
        self.assertTrue(got["truncated"])
        self.assertEqual(len(got["text"]), 16000)

    def test_originals_only(self):
        for ext in (".fig", ".sketch", ".rp", ".pdf", ".svg", ".png", ".webp", ".xls", ".doc"):
            self.assertIn(ext, SUPPORTED)
            got = read("mockup" + ext, b"<script>untrusted</script>")
            self.assertFalse(got["text"])
            self.assertIn("原件", got["note"])

    def test_example_documents_agree(self):
        path = Path(__file__).resolve().parents[1] / "examples" / "requirements"
        examples = {p.suffix: read(p.name, p.read_bytes()) for p in path.iterdir() if p.suffix in SUPPORTED}
        self.assertEqual(len(examples[".md"]["criteria"]), 7)
        self.assertIn("缓存值 32.26", examples[".xlsx"]["text"])
        self.assertIn("32.26", examples[".html"]["text"])
        self.assertIn("32.26", examples[".md"]["text"])

    def test_office_truncation_at_line_break(self):
        doc = "<doc><p><t>" + "a" * 16000 + "</t></p><p><t>later</t></p></doc>"
        got = read("file.docx", package({"word/document.xml": doc}))
        self.assertEqual(len(got["text"]), 16000)
        self.assertTrue(got["truncated"])

    def test_invalid_and_unsafe_documents(self):
        dtd = '<!DOCTYPE root [<!ENTITY v "payload">]><root><p><t>&v;</t></p></root>'
        long_ns = '<a xmlns="' + "x" * 513 + '"><p><t>ignored</t></p></a>'
        for raw in (
            dtd,
            dtd.encode("utf-16"),
            long_ns,
            "<a>" * 100 + "</a>" * 100,
            "x" * (4 * 1024 * 1024 + 1),
        ):
            got = read("file.docx", package({"word/document.xml": raw}))
            self.assertFalse(got["text"])
            self.assertIn("原件", got["note"])
        for path, data in (
            ("file.docx", b"PK\x01\x02" * 2050),
            ("file.xlsx", b"invalid"),
            ("file.txt", b"binary\x00content"),
            ("file.md", b"x" * (8 * 1024 * 1024 + 1)),
        ):
            got = read(path, data)
            self.assertFalse(got["text"])
            self.assertIn("原件", got["note"])
