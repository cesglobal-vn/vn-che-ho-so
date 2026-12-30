"""Đọc Word, Excel, PDF, ảnh scan, văn bản thuần thành chữ. Ảnh chỉ được đọc trên máy, không gửi đi."""
from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from pathlib import Path

from .kho import LoiChe

ANH = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
DUOI = {".docx", ".xlsx", ".xlsm", ".pdf", ".txt", ".md", ".csv"} | ANH


@dataclass
class BanDoc:
    chu: str
    luu_y: list[str] = field(default_factory=list)
    quet: bool = False
    nghi_ngo: list[str] = field(default_factory=list)


def doc(p: Path) -> BanDoc:
    d = p.suffix.lower()
    if d not in DUOI:
        raise LoiChe(f"Chưa hỗ trợ loại file {d or 'không có đuôi'}. Dùng Word .docx, Excel .xlsx, PDF, ảnh .jpg .png .tif, .txt, .md, .csv.")
    if d == ".docx":
        return BanDoc(*_word(p))
    if d in (".xlsx", ".xlsm"):
        return BanDoc(*_excel(p))
    if d == ".pdf":
        return _pdf(p)
    if d in ANH:
        return _scan([(1, "")], lambda i: _mo_anh(p, i), _so_trang_anh(p))
    tho = p.read_bytes()
    for ma in ("utf-8-sig", "utf-16" if tho[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp1258"):
        try:
            return BanDoc(tho.decode(ma))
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


def _mo_anh(p: Path, trang: int):
    from PIL import Image, ImageOps

    a = Image.open(p)
    a.seek(trang - 1)
    dpi = float((a.info.get("dpi") or (0, 0))[0])
    a = ImageOps.exif_transpose(a).convert("RGB")
    if not 100 <= dpi <= 1200:  # ảnh chụp điện thoại không ghi DPI đúng: coi như chụp trọn một trang A4
        dpi = min(a.size) / 8.27
    return a, dpi


def _so_trang_anh(p: Path) -> int:
    from PIL import Image

    with Image.open(p) as a:
        return getattr(a, "n_frames", 1)


def anh_trang(p: Path, trang: int, dpi: int = 300):
    """Ảnh một trang để đọc chữ hoặc để cửa sổ duyệt cho người dùng đối chiếu."""
    if p.suffix.lower() in ANH:
        return _mo_anh(p, trang)[0]
    import pypdfium2 as pdfium

    t = pdfium.PdfDocument(str(p))
    try:
        return t[trang - 1].render(scale=dpi / 72).to_pil().convert("RGB")
    finally:
        t.close()


def _scan(trang: list[tuple[int, str]], mo, tong: int | None = None) -> BanDoc:
    """Trang nào không có chữ thì đọc từ ảnh. trang: (số trang, chữ có sẵn)."""
    from .ocr import doc_anh

    if tong:
        trang = [(i + 1, "") for i in range(tong)]
    can = [i for i, x in trang if len(x.strip()) < 20]
    kq = dict(zip(can, doc_anh((mo(i) for i in can))))
    luu_y = [f"Trang {', '.join(map(str, can))} đọc từ ảnh scan, chữ và số có thể sai. Cần đối chiếu với bản gốc."]
    kem = [i for i in can if kq[i]["tin"] < 75 or len(kq[i]["chu"].strip()) < 20]
    if kem:
        luu_y.append(f"Trang {', '.join(map(str, kem))} quá mờ hoặc gần như không có chữ, kết quả không đáng tin.")
    return BanDoc(
        "\n".join(f"--- Trang {i} ---\n{kq[i]['chu'] if i in kq else x}" for i, x in trang),
        luu_y, True, sorted({w for k in kq.values() for w in k["nghi_ngo"]}),
    )


def _pdf(p: Path) -> BanDoc:
    import pypdfium2 as pdfium

    t = pdfium.PdfDocument(str(p))
    try:
        trang = [(i + 1, t[i].get_textpage().get_text_bounded().replace("\r\n", "\n")) for i in range(len(t))]
    finally:
        t.close()
    if any(len(x.strip()) < 20 for _, x in trang):
        return _scan(trang, lambda i: (anh_trang(p, i), 300))
    return BanDoc("\n".join(f"--- Trang {i} ---\n{x}" for i, x in trang))
