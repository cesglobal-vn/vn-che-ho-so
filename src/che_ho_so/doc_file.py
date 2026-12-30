"""Đọc Word, Excel, PDF có chữ, văn bản thuần thành chữ. Không gửi ảnh, không đoán bản scan."""
from __future__ import annotations

import datetime
from pathlib import Path

from .kho import LoiChe

DUOI = {".docx", ".xlsx", ".xlsm", ".pdf", ".txt", ".md", ".csv"}


def doc(p: Path) -> tuple[str, list[str]]:
    """Trả về (nội dung, các lưu ý về phần không đọc được)."""
    d = p.suffix.lower()
    if d not in DUOI:
        raise LoiChe(f"Chưa hỗ trợ loại file {d or 'không có đuôi'}. Dùng Word .docx, Excel .xlsx, PDF có chữ, .txt, .md, .csv.")
    if d == ".docx":
        return _word(p)
    if d in (".xlsx", ".xlsm"):
        return _excel(p)
    if d == ".pdf":
        return _pdf(p)
    tho = p.read_bytes()
    for ma in ("utf-8-sig", "utf-16" if tho[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp1258"):
        try:
            return tho.decode(ma), []
        except UnicodeDecodeError:
            continue
    raise LoiChe("Không đọc được bảng mã chữ của file. Hãy lưu lại dạng UTF-8.")


def _word(p: Path) -> tuple[str, list[str]]:
    import docx
    from docx.table import Table

    t = docx.Document(str(p))
    ra: list[str] = []

    def khoi(noi) -> None:
        for x in noi.iter_inner_content():
            if isinstance(x, Table):
                for h in x.rows:
                    o, truoc = [], None
                    for c in h.cells:
                        if c._tc is not truoc:
                            o.append(" ".join(c.text.split()))
                        truoc = c._tc
                    ra.append("| " + " | ".join(o) + " |")
                ra.append("")
            elif x.text.strip():
                kieu = (x.style.name if x.style is not None else "") or ""
                ra.append(("#" * int(kieu[-1]) + " " if kieu.startswith("Heading ") and kieu[-1].isdigit() else "") + x.text)

    for s in t.sections:
        for phan in (s.header, s.footer):
            if not phan.is_linked_to_previous:
                khoi(phan)
    khoi(t)
    luu_y = []
    xml = t.element.xml
    if "<w:drawing" in xml or "<w:pict" in xml:
        luu_y.append("File có hình hoặc hộp chữ, phần này không được đọc.")
    if "<w:ins " in xml or "<w:del " in xml:
        luu_y.append("File có chỉnh sửa theo dõi (track changes) chưa chấp nhận, có thể thiếu chữ.")
    if any("comments" in r.reltype or "footnotes" in r.reltype for r in t.part.rels.values()):
        luu_y.append("Ghi chú và chú thích cuối trang không được đọc.")
    return "\n".join(ra), luu_y


def chu_o(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.strftime("%d/%m/%Y")
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, int) and abs(v) >= 1000:
        # Viết có dấu chấm để số tiền trong Excel được nhận ra như trong văn bản.
        return f"{v:,}".replace(",", ".")
    if isinstance(v, float):
        return f"{v:.6f}".rstrip("0").replace(".", ",")
    return " ".join(str(v).split())


COT_TIEN = ("đơn giá", "thành tiền", "giá trị", "số tiền", "tổng tiền", "tạm ứng", "thanh toán", "chi phí", "lương", "công nợ")


def _excel(p: Path) -> tuple[str, list[str]]:
    from openpyxl import load_workbook

    so, ct = load_workbook(p, data_only=True), load_workbook(p, data_only=False)
    ra, luu_y = [], []
    for ws in so.worksheets:
        if ws.sheet_state != "visible":
            luu_y.append("Có sheet ẩn, không đọc.")
            continue
        ra.append(f"## Sheet: {ws.title}")
        cot_tien: set[int] = set()
        for h in ws.iter_rows():
            o = []
            for c in h:
                v = c.value
                goc = ct[ws.title][c.coordinate].value
                if isinstance(v, str) and any(k in v.lower() for k in COT_TIEN):
                    cot_tien.add(c.column)
                t = chu_o(v)
                if not t and isinstance(goc, str) and goc.startswith("="):
                    t = "(chưa tính)"
                la_so = isinstance(v, (int, float)) and not isinstance(v, bool)
                if la_so and v and (c.column in cot_tien or abs(v) >= 100_000):
                    t += " đồng"
                if t:
                    ct_chu = f" {{{goc}}}" if isinstance(goc, str) and goc.startswith("=") else ""
                    o.append(f"{c.coordinate}: {t}{ct_chu}")
            if o:
                ra.append(" | ".join(o))
        ra.append("")
    return "\n".join(ra), sorted(set(luu_y))


def _pdf(p: Path) -> tuple[str, list[str]]:
    import pypdfium2 as pdfium

    t = pdfium.PdfDocument(str(p))
    try:
        trang = [t[i].get_textpage().get_text_bounded().replace("\r\n", "\n") for i in range(len(t))]
    finally:
        t.close()
    trong = [i + 1 for i, x in enumerate(trang) if len(x.strip()) < 20]
    if len(trong) == len(trang):
        raise LoiChe("PDF là bản scan, không có chữ để đọc. Công cụ không gửi ảnh cho Claude.")
    luu_y = [f"Trang {', '.join(map(str, trong))} không có chữ (có thể là ảnh scan), không đọc."] if trong else []
    return "\n".join(f"--- Trang {i + 1} ---\n{x}" for i, x in enumerate(trang)), luu_y
