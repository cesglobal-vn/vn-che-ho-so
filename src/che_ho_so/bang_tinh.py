"""Đọc Excel cho Claude: hiện chữ, công thức và địa chỉ ô. Sheet có chữ về tiền thì mọi con số thành #, trừ số thứ tự.
Sheet không có chữ về tiền thì hiện thêm số ở cột có tiêu đề đúng là khối lượng, số lượng."""
from __future__ import annotations

import datetime
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

AN = "#"
# Tiêu đề có từ về tiền thì luôn giấu, kể cả khi có thêm từ về khối lượng.
TIEN = re.compile(
    r"giá|tiền|chi phí|kinh phí|lương|công nợ|thanh toán|quyết toán|tạm ứng|lợi nhuận|doanh thu|vốn|thuế|phạt|bảo lãnh"
    r"|(?<!\w)(?:đg|đ\.g|dg|vnđ|vnd|đồng|usd|triệu|tỷ|tỉ|vat|vl|nc|mtc)(?!\w)", re.I)
# Dò cả sheet: thấy một trong các chữ này là giấu hết số, không đoán cột nào an toàn.
CO_TIEN = re.compile(TIEN.pattern + r"|(?<!\w)(?:price|amount|cost|total|payment|salary|vat|usd|eur|\$|tr|trđ|nợ|phí|tạm tính|chiết khấu|giảm trừ)(?!\w)|\$|₫", re.I)
KL_DUNG = re.compile(r"(?:kl|sl|khối lượng|số lượng|quantity|qty|k\.lượng|s\.lượng)(?:\s*(?:hợp đồng|thiết kế|thực hiện|thực tế|nghiệm thu|kỳ này|kỳ trước|lũy kế|còn lại|tổng))?(?:\s*\((?:kg|tấn|m|m2|m3|md|cái|bộ|cây)\))?", re.I)
KHOI_LUONG = re.compile(
    r"khối lượng|số lượng|trọng lượng|hao phí|định mức|kích thước|diện tích|thể tích|chiều (?:dài|rộng|cao|dày)|đường kính"
    r"|(?<!\w)(?:kl|sl|k\.lượng|s\.lượng|dài|rộng|cao|dày|số (?:thanh|cấu kiện|ck|tầng|cọc|bộ))(?!\w)", re.I)
THU_TU = re.compile(r"^\s*(?:stt|tt|số tt|số thứ tự|no\.?)\s*$", re.I)
DON_VI_TIEN = re.compile(r"^\s*(?:đ|đồng|vnđ|vnd|triệu(?: đồng)?|tỷ(?: đồng)?|usd|1\.?000 ?đ(?:ồng)?)\s*$", re.I)
CHU_LA_SO = re.compile(r"^[\s(+\-]*\d[\d\s.,]*\)?\s*(?:%|đ|đồng|vnđ|vnd|usd|triệu|tỷ)?(?:\s*/\s*\w+)?\s*$", re.I)


# Số đứng riêng từ 3 chữ số trong câu chữ, ví dụ "giá từ 480 lên 520". Giữ năm và số hiệu tiêu chuẩn.
SO_RIENG = re.compile(r"(?<![\w.,/:\-])(?<!TCVN )(?<!QCVN )(?!(?:19|20)\d\d(?!\d))\d{3,}(?:[.,]\d+)*(?![\w/:\-]|[.,]\d)")


@dataclass
class Trang:
    so: int
    ten: str
    hang: list[tuple[int, str]]
    cot_hien: list[str]


def _nfc(v) -> str:
    return " ".join(unicodedata.normalize("NFC", str(v)).replace("|", "/").split())


def _so(v) -> str:
    """Dấu _ để số khối lượng lớn không bị quy tắc tìm số tiền nhận nhầm."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, int):
        return f"{v:_}"
    s = f"{v:_.6f}".rstrip("0").replace(".", ",")
    return s + "0" if re.search(r",\d{3}$", s) else s  # 245,613 dễ đọc nhầm thành hai trăm bốn mươi lăm nghìn


def _cong_thuc(f: str) -> str:
    """Giấu hằng số viết thẳng trong công thức, ví dụ =62.5*1.08."""
    from openpyxl.formula import Tokenizer

    try:
        ra = []
        for t in Tokenizer(f).items:
            la_so = t.type == "OPERAND" and t.subtype == "NUMBER"
            ra.append(AN if la_so and float(t.value) not in (0, 1, 2, 100, 1000) else t.value)
        return "=" + "".join(ra)
    except Exception:
        return "=(công thức không đọc được)"


class CotHien:
    """Theo dõi tiêu đề gần nhất phía trên từng cột. Không rõ là cột gì thì coi như cột tiền."""

    def __init__(self) -> None:
        self.c: dict[int, list] = {}

    def tieu_de(self, hang: int, cot: int, chu: str) -> None:
        if len(chu) > 60:
            return
        tien = bool(TIEN.search(chu))
        if tien and re.match(r"(?:khối lượng|kl)(?!\w)", chu, re.I) and not re.search(r"giá|tiền", chu, re.I):
            tien = False  # "Khối lượng thanh toán" vẫn là khối lượng
        kl = len(chu) <= 40 and bool(KHOI_LUONG.search(chu))
        tt = cot <= 3 and bool(THU_TU.match(chu))
        if not (tien or kl or tt):
            return
        cu = self.c.get(cot)
        if tt or (cu and cu[3]):  # cột đã ghi STT thì là STT, dù phía trên có tên bảng "Chi phí..."
            self.c[cot] = [hang, False, False, True]
            return
        if cu and hang - cu[0] <= 4:  # tiêu đề nhiều dòng: gộp lại, có tiền là giấu
            self.c[cot] = [hang, cu[1] or tien, cu[2] or kl, False]
        else:
            self.c[cot] = [hang, tien, kl, False]

    def hien(self, cot: int, v) -> bool:
        x = self.c.get(cot)
        if not x or x[1]:
            return False
        return x[2] or (x[3] and float(v).is_integer() and 0 <= v < 10_000)


def doc_bang(p: Path) -> tuple[list[Trang], list[str]]:
    from openpyxl import load_workbook
    from openpyxl.utils import get_column_letter

    so, ct = load_workbook(p, data_only=True), load_workbook(p)
    ra, luu_y = [], set()
    for ws in ct.worksheets:
        if ws.sheet_state != "visible":
            luu_y.add("Có sheet ẩn, không đọc.")
            continue
        gia_tri = so[ws.title]
        rong = ws.max_column
        gop: dict[tuple[int, int], int] = {}  # ô đầu của vùng gộp ngang -> số cột
        for r in ws.merged_cells.ranges:
            n = r.max_col - r.min_col + 1
            if 1 < n <= 8 and n < 0.8 * rong:  # rộng hơn là tên bảng, không phải tiêu đề cột
                gop[r.min_row, r.min_col] = n
        cot, hang, hien = CotHien(), [], set()
        chu_sheet = [_nfc(ws.title)] + [_nfc(c.value) for h in ws.iter_rows() for c in h if isinstance(c.value, str) and not c.value.startswith("=")]
        co_tien = any(CO_TIEN.search(x) for x in chu_sheet)
        co_tien = co_tien or any("₫" in (c.number_format or "") or "$" in (c.number_format or "") for h in ws.iter_rows(max_row=200) for c in h if c.value is not None and not isinstance(c.value, str))
        dung: dict[int, int] = {}  # cột có tiêu đề đúng là khối lượng -> dòng tiêu đề
        for h in ws.iter_rows():
            co = [c for c in h if c.value is not None]
            if not co:
                continue
            r = co[0].row
            for c in co:
                if isinstance(c.value, str) and not c.value.startswith("="):
                    t = _nfc(c.value)
                    if KL_DUNG.fullmatch(t):
                        dung[c.column] = r
                    elif c.column in dung and len(t) <= 40:
                        del dung[c.column]  # có tiêu đề khác chen vào thì không chắc nữa
                    for k in range(gop.get((r, c.column), 1)):
                        cot.tieu_de(r, c.column + k, t)
            dong_tien = any(isinstance(c.value, str) and DON_VI_TIEN.match(_nfc(c.value)) for c in co)
            o = []
            for c in co:
                v, chu_cot = c.value, get_column_letter(c.column)
                f = ""
                if c.data_type == "f":
                    f = " " + _cong_thuc(v if isinstance(v, str) else "=" + str(getattr(v, "text", "") or "").lstrip("="))
                    v = gia_tri.cell(r, c.column).value
                if isinstance(v, bool) or v is None:
                    t = "" if v is None else str(v).upper()
                elif isinstance(v, (int, float)):
                    stt = bool(cot.c.get(c.column, [0, 0, 0, False])[3]) and cot.hien(c.column, v)
                    thay = stt or (not co_tien and not dong_tien and c.column in dung)
                    if thay and not stt:
                        hien.add(chu_cot)
                    t = _so(v) if thay else AN
                elif isinstance(v, (datetime.datetime, datetime.date)):
                    t = v.strftime("%d/%m/%Y")
                elif isinstance(v, (datetime.time, datetime.timedelta)):
                    t = AN
                else:
                    t = _nfc(v)
                    if CHU_LA_SO.match(t) and not (c.column <= 3 and re.fullmatch(r"\d{1,2}(?:\.\d{1,2})*\.?", t)):
                        t = AN
                    elif co_tien:
                        t = SO_RIENG.sub(AN, t)
                o.append(f"{chu_cot}: {t}{f}".rstrip())
            hang.append((r, f"{r} | " + " | ".join(o)))
        if ws._charts or ws._images:
            luu_y.add("File có biểu đồ hoặc hình, phần này không được đọc nhưng vẫn giữ nguyên khi sửa.")
        ra.append(Trang(len(ra) + 1, _nfc(ws.title), hang, sorted(hien, key=lambda x: (len(x), x))))
    mo = [f"sheet {t.so} cột {', '.join(t.cot_hien)}" for t in ra if t.cot_hien]
    luu_y.add("Mọi con số đã được giấu thành #" + (", trừ số thứ tự và khối lượng ở " + "; ".join(mo) if mo else "") + ".")
    return ra, sorted(luu_y)


def chu_day_du(cac: list[Trang]) -> str:
    return "\n".join(x for t in cac for x in (f"## Sheet {t.so}: {t.ten}", *(d for _, d in t.hang), ""))


def chu_cho_model(cac: list[Trang]) -> str:
    """Tên riêng nằm ở đầu và cuối sheet. Đọc cả nghìn dòng tên công tác thì chậm mà không thêm được gì."""
    return "\n".join(
        x for t in cac
        for x in (t.ten, *(re.sub(r"\b[A-Z]{1,3}: |#", "", d) for _, d in (t.hang if len(t.hang) <= 60 else t.hang[:40] + t.hang[-20:])))
    )
