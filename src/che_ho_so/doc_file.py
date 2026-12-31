"""Đọc Word, Excel, PDF, ảnh scan, văn bản thuần thành chữ. Ảnh chỉ được đọc trên máy, không gửi đi."""
from __future__ import annotations

import re
import unicodedata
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
    ep: list = field(default_factory=list)  # (đầu, cuối, loại) bắt buộc che
    chu_ai: str = ""  # phần đưa cho model tìm tên, trống là toàn bộ
    bang: list | None = None  # các sheet Excel


def doc(p: Path) -> BanDoc:
    b = _doc(p)
    b.chu, b.ep = _tach_dau(unicodedata.normalize("NFC", b.chu))
    return b


def _doc(p: Path) -> BanDoc:
    d = p.suffix.lower()
    if d not in DUOI:
        raise LoiChe(f"Chưa hỗ trợ loại file {d or 'không có đuôi'}. Dùng Word .docx, Excel .xlsx, PDF, ảnh .jpg .png .tif, .txt, .md, .csv.")
    if d == ".docx":
        return BanDoc(*_word(p))
    if d in (".xlsx", ".xlsm"):
        from .bang_tinh import chu_cho_model, chu_day_du, doc_bang

        bang, luu_y = doc_bang(p)
        return BanDoc(chu_day_du(bang), luu_y, chu_ai=chu_cho_model(bang), bang=bang)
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
    from docx.oxml.ns import qn

    t = docx.Document(str(p))
    kieu = {x.style_id: x.name or "" for x in t.styles}
    ra: list[str] = []
    danh_so = False

    def chu(el) -> str:
        """Mọi chữ trong một đoạn, kể cả chữ mới chèn và hộp chữ; bỏ chữ đã xóa và bản chép dự phòng của hộp chữ."""
        o = []
        for x in el.iter(qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr"), qn("w:noBreakHyphen")):
            if any(a.tag.endswith("}Fallback") for a in x.iterancestors()):
                continue
            o.append((x.text or "") if x.tag == qn("w:t") else "-" if x.tag == qn("w:noBreakHyphen") else " ")
        return "".join(o)

    def cac(el):
        for x in el:
            if x.tag in (qn("w:p"), qn("w:tbl")):
                yield x
            elif x.tag in (qn("w:sdt"), qn("w:ins"), qn("w:customXml"), qn("w:sdtContent")):
                yield from cac(x)

    def hang(tbl) -> list[list[str]]:
        kq = []
        for tr in tbl.iter(qn("w:tr")):
            if next(tr.iterancestors(qn("w:tbl"))) is not tbl:
                continue  # hàng của bảng lồng, đã nằm trong ô chứa nó
            h = []
            for tc in tr.iter(qn("w:tc")):
                if next(tc.iterancestors(qn("w:tr"))) is not tr:
                    continue
                pr = tc.find(qn("w:tcPr"))
                gop = pr.find(qn("w:vMerge")) if pr is not None else None
                rong = pr.find(qn("w:gridSpan")) if pr is not None else None
                noi = " ".join(" ".join(chu(x) for x in tc.iter(qn("w:p"))).split()).replace("|", "/")
                # Ô gộp dọc chỉ ghi một lần để không bị cộng đôi; ô gộp ngang chừa chỗ để cột không lệch.
                h += ["" if gop is not None and gop.get(qn("w:val")) != "restart" else noi]
                h += [""] * (int(rong.get(qn("w:val"))) - 1 if rong is not None else 0)
            kq.append(h)
        return kq

    def khoi(noi) -> None:
        nonlocal danh_so
        for x in cac(noi):
            if x.tag == qn("w:tbl"):
                ra.extend("| " + " | ".join(h) + " |" for h in _che_cot_tien(hang(x)))
                ra.append("")
                continue
            c = chu(x)
            if c.strip():
                pr = x.find(qn("w:pPr"))
                st = pr.find(qn("w:pStyle")) if pr is not None else None
                ten = kieu.get(st.get(qn("w:val")), "") if st is not None else ""
                danh_so |= pr is not None and pr.find(qn("w:numPr")) is not None
                cap = ten[-1] if ten.lower().startswith("heading ") and ten[-1:].isdigit() else ""
                ra.append(("#" * int(cap) + " " if cap else "") + c)

    da = set()
    for s in t.sections:
        for phan in (s.first_page_header, s.even_page_header, s.header, s.first_page_footer, s.even_page_footer, s.footer):
            if not phan.is_linked_to_previous and phan.part.partname not in da:
                da.add(phan.part.partname)
                khoi(phan._element)
    khoi(t.element.body)
    luu_y = []
    xml = t.element.xml
    if "<a:blip" in xml or "<v:imagedata" in xml:
        luu_y.append("File có hình, phần này không được đọc.")
    if "<w:ins " in xml or "<w:del " in xml:
        luu_y.append("File có chỉnh sửa theo dõi (track changes): đọc theo bản đã chấp nhận hết chỉnh sửa.")
    if any("comments" in r.reltype or "footnotes" in r.reltype for r in t.part.rels.values()):
        luu_y.append("Ghi chú và chú thích cuối trang không được đọc.")
    if danh_so:
        luu_y.append("File đánh số điều khoản tự động nên số thứ tự có thể không hiện trong nội dung đọc được.")
    return "\n".join(ra), luu_y


# Đánh dấu đoạn bắt buộc che ngay trong chữ, để chuẩn hóa Unicode xong vị trí vẫn đúng.
DAU, CUOI = "\ue000", "\ue001"


def _che_cot_tien(bang: list[list[str]]) -> list[list[str]]:
    """Bảng có cột tiền thì mọi số đều che, trừ cột STT và khối lượng."""
    from .bang_tinh import CHU_LA_SO, TIEN, CotHien, _nfc

    # Bảng không có dòng tiêu đề thì không biết cột nào là tiền, nên cũng che hết số.
    co_tieu_de = bang and not any(CHU_LA_SO.match(o) for o in bang[0])
    if co_tieu_de and not any(len(o) <= 60 and TIEN.search(_nfc(o)) for h in bang[:4] for o in h):
        return bang
    cot, ra = CotHien(), []
    for r, h in enumerate(bang):
        for c, o in enumerate(h):
            if o and not CHU_LA_SO.match(o):
                rong = 1  # tiêu đề gộp ngang áp cho cả các cột trống theo sau nó
                while r < 3 and c + rong < len(h) and not h[c + rong] and rong < 6:
                    rong += 1
                for k in range(rong if TIEN.search(_nfc(o)) or rong < len(h) - c else 1):
                    cot.tieu_de(r, c + k + 1, _nfc(o))
        moi = []
        for c, o in enumerate(h):
            so = re.sub(r"\D", "", o)
            if CHU_LA_SO.match(o) and "%" not in o and not (c == 0 and len(so) <= 3) and not re.fullmatch(r"\(\d{1,2}\)", o):
                if cot.hien(c + 1, float(so)):
                    o = re.sub(r"(?<=\d)\.(?=\d{3})", "_", o)
                else:
                    o = re.sub(r"\d[\d., ]*(?<=\d)", lambda m: DAU + m[0] + CUOI, o, count=1)
            moi.append(o)
        ra.append(moi)
    return ra


def _tach_dau(chu: str) -> tuple[str, list[tuple[int, int, str]]]:
    ra, ep, dai, mo = [], [], 0, None
    for x in re.split(f"([{DAU}{CUOI}])", chu):
        if x == DAU:
            mo = dai
        elif x == CUOI:
            if mo is not None:
                ep.append((mo, dai, "SO_TIEN"))
            mo = None
        else:
            ra.append(x)
            dai += len(x)
    return "".join(ra), ep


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
    chu = "\n".join(f"--- Trang {i} ---\n{x}" for i, x in trang)
    gia = re.search(r"đơn giá|thành tiền", unicodedata.normalize("NFC", chu), re.I)
    if gia:
        from .bang_tinh import SO_RIENG

        # PDF không còn cột. Dòng có từ hai số trở lên trong tài liệu có bảng giá thì che mọi số từ 3 chữ số.
        chu = "\n".join(SO_RIENG.sub(lambda m: DAU + m[0] + CUOI, d) if len(re.findall(r"(?<!\w)\d[\d.,]*", d)) >= 2 else d for d in chu.split("\n"))
    return BanDoc(chu, ["PDF có bảng giá: số có một hoặc hai chữ số không tự che, cần xem kỹ."] if gia else [])
