"""Ghi Word từ markdown đơn giản và ghi Excel."""
from __future__ import annotations

import re
from pathlib import Path


def word(md: str, p: Path) -> None:
    import docx
    from docx.oxml.ns import qn
    from docx.shared import Pt

    t = docx.Document()
    for ten in ("Normal", "Heading 1", "Heading 2", "Heading 3"):
        f = t.styles[ten].font
        f.name = "Times New Roman"
        t.styles[ten].element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Times New Roman")
    t.styles["Normal"].font.size = Pt(13)

    def chu(doan, s: str) -> None:
        for x in re.split(r"(\*\*.+?\*\*|(?<![\w*])\*[^*\s][^*]*\*(?![\w*]))", s):
            if x.startswith("**") and len(x) > 4:
                doan.add_run(x[2:-2]).bold = True
            elif x.startswith("*") and x.endswith("*") and len(x) > 2:
                doan.add_run(x[1:-1]).italic = True
            elif x:
                doan.add_run(x)

    dong, i = md.splitlines(), 0
    while i < len(dong):
        d = dong[i].rstrip()
        if d.lstrip().startswith("|"):
            bang = []
            while i < len(dong) and dong[i].lstrip().startswith("|"):
                h = [c.strip() for c in dong[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in h):
                    bang.append(h)
                i += 1
            if bang:
                b = t.add_table(len(bang), max(map(len, bang)))
                b.style = "Table Grid"
                for r, h in enumerate(bang):
                    for c, v in enumerate(h):
                        chu(b.cell(r, c).paragraphs[0], f"**{v}**" if r == 0 and v and "**" not in v else v)
                t.add_paragraph()
            continue
        if m := re.match(r"(#{1,3})\s+(.*)", d):
            chu(t.add_heading(level=len(m[1])), m[2])
        elif m := re.match(r"\s*[-*]\s+(.*)", d):
            chu(t.add_paragraph(style="List Bullet"), m[1])
        elif m := re.match(r"\s*\d+[.)]\s+(.*)", d):
            chu(t.add_paragraph(style="List Number"), m[1])
        elif d.strip():
            chu(t.add_paragraph(), d)
        i += 1
    t.save(str(p))


def excel(sheets: dict[str, list[list]], p: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    for ten, hang in sheets.items():
        ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "-", ten)[:31] or "Sheet")
        rong: dict[int, int] = {}
        for h in hang:
            ws.append(h)
            for c, v in enumerate(h, 1):
                rong[c] = min(60, max(rong.get(c, 10), len(str(v)) + 3 if not str(v).startswith("=") else 16))
        for o in ws[1] if hang else []:
            o.font = Font(bold=True)
        for h in ws.iter_rows():
            for o in h:
                if isinstance(o.value, (int, float)) or (isinstance(o.value, str) and o.value.startswith("=")):
                    o.number_format = "#,##0.##" if isinstance(o.value, float) else "#,##0"
        for c, r in rong.items():
            ws.column_dimensions[get_column_letter(c)].width = r
    wb.save(p)
