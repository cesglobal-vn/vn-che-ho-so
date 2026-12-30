"""Tìm thông tin nhạy cảm bằng quy tắc theo ngữ cảnh. Chỉ dùng thư viện chuẩn vì hook cũng gọi file này."""
from __future__ import annotations

import re
from typing import NamedTuple


class Doan(NamedTuple):
    dau: int
    cuoi: int
    loai: str


HOA = "[A-ZĐÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ]"
TU = rf"{HOA}[\w&\-]*(?:\.\w+)*"
CACH = r"[ \t\u00a0]+"
CUM = rf"{TU}(?:{CACH}(?:{TU}|\d+)){{0,7}}"
LOAI_CTY = (
    r"(?:Tổng công ty|[Cc]ông ty|[Cc]ty|Ban QLDA|Ban quản lý(?: dự án)?|Liên danh|Tập đoàn|Ngân hàng"
    r"|Doanh nghiệp(?: tư nhân)?|Hợp tác xã|Xí nghiệp|Trung tâm|Sở|UBND)"
)
DEM = (
    r"(?i:số \d+|cổ phần|trách nhiệm hữu hạn|một thành viên|TNHH|MTV|CP|dự án|và|đầu tư|tư vấn|xây dựng|xây lắp"
    r"|thương mại|dịch vụ|sản xuất|thiết kế|phát triển|kỹ thuật|công nghệ|kinh doanh|bất động sản"
    r"|cơ điện|địa ốc|vật liệu|nội thất|cơ khí|hạ tầng|giao thông|thủy lợi|kiến trúc|kết cấu|môi trường|năng lượng"
    r"|phòng cháy chữa cháy|nhà ở|đô thị|khu công nghiệp|xuất nhập khẩu|sản xuất thương mại)"
)
SO_CHU = r"(?:một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)"
DON_VI = r"(?:tỷ|tỉ|triệu|nghìn|ngàn|đồng)"

# (loại, mẫu, không phân biệt hoa thường). Có nhóm thì chỉ che nhóm.
_MAU: list[tuple[str, str, bool]] = [
    ("EMAIL", r"(?<!\w)[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+", False),
    ("TAI_KHOAN", r"(?:số tài khoản|tài khoản|STK|TK)(?: số)?\s*[:：]?\s*(\d(?:[ .\-]?\d){5,18})(?!\d)", True),
    ("MST", r"(?:mã số thuế|mã số doanh nghiệp|MST|MSDN)\s*[:：]?\s*(\d{10}(?:-\d{3})?)", True),
    ("CCCD", r"(?:CCCD|CMND|căn cước(?: công dân)?|hộ chiếu)(?: số)?\s*[:：]?\s*([A-Z]?\d[\d ]{6,14}\d)", True),
    ("CCCD", r"(?<![\d.,])0\d{11}(?![\d.,]?\d)", False),
    ("DIEN_THOAI", r"(?<![\d.,])(?:\+84|0)[ .\-]?\d{2,3}(?:[ .\-]?\d{3,4}){2}(?![.,]?\d)", False),
    ("SO_HOP_DONG", r"(?:hợp đồng|HĐ|phụ lục|PLHĐ)[^\n:]{0,40}?(?:số|ký hiệu)\s*[:：]?\s*([\w\-./]*\d[\w\-./]*\w)", True),
    ("SO_HOP_DONG", r"(?<![\w/])(?=[\w./\-]*\d)(?=[\w./\-]*(?:HĐ|HD|PLHĐ|BB|QĐ|GPXD))[\w]+(?:[/.\-]\w+)+", False),
    ("SO_HOP_DONG", r"(?:^|\n)\s*số\s*[:：]\s*([\w\-./]*\d[\w\-./]*\w)", True),
    ("SO_HOP_DONG", r"(?:ký hiệu|mã gói thầu|mã dự án)\s*[:：]?\s*([\w\-./]*\d[\w\-./]*\w)", True),
    ("SO_TIEN", r"(?<![\d.,])\d{1,3}(?:([.,])\d{3})(?:\1\d{3})+(?:[.,]\d{1,2})?(?![.,]?\d)", False),
    ("SO_TIEN", r"(?<![\d.,])\d+(?:[.,]\d+)*\s*(?:tỷ|tỉ|triệu)(?!\w)(?:\s+\d+(?:[.,]\d+)?\s*(?:triệu|nghìn|ngàn)?(?!\w))?", True),
    ("SO_TIEN", r"(?<![\d.,])\d+(?:[.,]\d+)*(?=\s*(?:đ|đồng|VNĐ|VND|USD)(?!\w))", True),
    ("SO_TIEN", r"(?<![\w.,])\d{7,}(?!\w|[.,]\d)", False),
    ("SO_TIEN", rf"(?<!\w){SO_CHU}(?:\s+(?:{SO_CHU}|mươi|mốt|tư|lăm|linh|lẻ|rưỡi|trăm|{DON_VI})(?!\w),?)*\s+(?:tỷ|tỉ|triệu|đồng)(?!\w)(?:\s+(?:{SO_CHU}|mươi|mốt|tư|lăm|linh|lẻ|rưỡi|trăm|{DON_VI})(?!\w),?)*(?:\s+chẵn)?", True),
    ("TEN_DON_VI", rf"(?<!\w){LOAI_CTY}(?:{CACH}{DEM})*{CACH}{CUM}", False),
    ("TEN_DON_VI", rf"(?<!\w)(?:CÔNG TY|TỔNG CÔNG TY|TẬP ĐOÀN|LIÊN DANH|NGÂN HÀNG)(?:{CACH}{TU})+", False),
    ("TEN_DON_VI", rf"(?:[Bb]ên [A-D]|[Cc]hủ đầu tư|[Nn]hà thầu(?: chính| phụ)?|[Tt]ư vấn giám sát|[Đđ]ơn vị thi công)(?: là)?\s*(?:\([^)\n]*\)\s*)?[:：]?\s*(?:là\s+)?((?:{DEM}{CACH})*{CUM})", False),
    ("TEN_NGUOI", rf"(?<!\w)(?:[Ôô]ng|[Bb]à|[Aa]nh|[Cc]hị|[Cc]hú|KS\.?|ThS\.?|KTS\.?|TS\.?)(?:/[Bb]à)?\s*[:：]?{CACH}({CUM})", False),
    ("TEN_NGUOI", rf"(?:[Đđ]ại diện(?: bởi)?|[Nn]gười (?:ký|lập|liên hệ|đại diện)|[Cc]hỉ huy trưởng|[Gg]iám đốc)\s*[:：]\s*(?:[Ôô]ng|[Bb]à)?\s*({CUM})", False),
    ("CONG_TRINH", rf"(?<!\w)(?:[Cc]ông trình|[Dd]ự án|[Gg]ói thầu)(?: số \w+)?\s*[:：]?\s*({CUM}(?:{CACH}[\w\-]+){{0,8}})", False),
    ("CONG_TRINH", rf"(?<!\w)(?:[Cc]hung cư|[Tt]òa nhà|[Cc]ao ốc|[Kk]hu (?:đô thị|nhà ở|dân cư|công nghiệp|nghỉ dưỡng)|[Kk]hách sạn|[Bb]ệnh viện|[Tt]rường (?:học|mầm non|tiểu học|THCS|THPT|đại học)|[Nn]hà máy|[Nn]hà mẫu|[Bb]iệt thự){CACH}{CUM}", False),
    ("DIA_CHI", r"(?:địa chỉ|địa điểm(?: xây dựng)?|trụ sở(?: chính)?)(?: [^\n:]{0,15})?\s*[:：]\s*([^\n;|]+)", True),
    ("DIA_CHI", rf"(?<!\w)(?:số\s+)?\d+[\w/]*\s+(?:đường|phố)\s+{CUM}(?:,\s*{CUM})*", False),
]
# Bản scan hay đọc sai ký tự nên che rộng tay hơn: mọi chuỗi từ 6 chữ số, mọi thứ giống email hoặc địa chỉ web.
# Sai một dấu trong "Cổ phần" là mất tên công ty, nên sau "Công ty", "Bên A" thì che trọn tới dấu câu.
_MAU_QUET: list[tuple[str, str, bool]] = [
    ("TEN_DON_VI", r"(?<!\w)(?:c[ôoồốổ]ng ty|cty|t[ậaâ]p đo[àaá]n|li[êe]n danh|ban ql[dđ]a)\s[^,;:()\n]{3,90}", True),
    ("TEN_DON_VI", r"(?<!\w)(?:b[êe]n [a-d]|ch[ủuú] đ[ầaâấ]u t[ưu]|nh[àaá] th[ầaâấ]u)\s*[:：]\s*([^,;()\n]{3,90})", True),
    ("TEN_NGUOI", r"(?<!\w)(?:[ôo]ng|b[àaá])(?:/b[àaá])?\s*[:：]?\s+((?-i:[^\W\d_a-zà-ỹ])\w*(?:\s+(?-i:[^\W\d_a-zà-ỹ])\w*){1,5})", True),
    ("EMAIL", r"\S*@\S*\w", False),
    ("EMAIL", r"[^\s,;]+\.(?:vn|com|net|org|edu|gov)(?!\w)", True),
    ("KHAC", r"(?<![\w/.\-])(?!\d{1,2}[/.\-]\d{1,2}[/.\-]\d{4}(?!\w))(?=(?:\D{0,2}\d){6})[\dOolIS§|(][\dOolIS§|()., /\-]{4,}[\dOolIS§|)]", False),
]
QUY_TAC_QUET = [(loai, re.compile(m, re.I if i else 0)) for loai, m, i in _MAU_QUET]
QUY_TAC = [(loai, re.compile(m, re.I if i else 0)) for loai, m, i in _MAU]
# Từ mở đầu bằng chữ hoa nhưng là từ thường, không phải tên riêng.
BO_QUA = re.compile(
    r"^(?:Bên|Chủ|Nhà|Hai|Các|Theo|Và|Có|Đã|Phải|Được|Sẽ|Không|Là|Ông|Bà|Căn|Điều|Số|Hợp|Giá|Ngày|Mục|Khoản|A|B|C|TNHH|CP)$"
)
SO_CO_DINH = {"EMAIL", "TAI_KHOAN", "MST", "CCCD", "DIEN_THOAI", "SO_HOP_DONG", "SO_TIEN"}


def tim(chu: str, chi_so: bool = False, quet: bool = False) -> list[Doan]:
    ra = []
    for loai, mau in QUY_TAC + (QUY_TAC_QUET if quet else []):
        if chi_so and loai not in SO_CO_DINH:
            continue
        for m in mau.finditer(chu):
            nhom = 1 if mau.groups and loai != "SO_TIEN" and m.group(1) else 0
            dau, cuoi = m.span(nhom)
            while cuoi > dau and chu[cuoi - 1] in " \t.,;:-–|(\u00a0":
                cuoi -= 1
            if cuoi - dau < 2 or BO_QUA.match(chu[dau:cuoi]):
                continue
            ra.append(Doan(dau, cuoi, loai))
    return gop(ra)


def gop(ds: list[Doan]) -> list[Doan]:
    """Đoạn chồng nhau thì nối lại, lấy loại của đoạn dài nhất."""
    ra: list[Doan] = []
    for d in sorted(ds, key=lambda x: (x.dau, -x.cuoi)):
        if ra and d.dau < ra[-1].cuoi:
            t = ra[-1]
            loai = t.loai if t.cuoi - t.dau >= d.cuoi - d.dau else d.loai
            ra[-1] = Doan(t.dau, max(t.cuoi, d.cuoi), loai)
        else:
            ra.append(d)
    return ra


def mau_gia_tri(v: str) -> re.Pattern:
    """Mẫu tìm lại một giá trị đã biết, bỏ qua hoa thường và khác biệt về dấu cách, dấu phân cách số."""
    v = v.strip()
    so = re.sub(r"[ .,\-]", "", v)
    if so.isdigit() and len(so) >= 6:
        p = r"[ .,\-]?".join(so)
        return re.compile(rf"(?<!\d){p}(?!\d)")
    if so.isdigit():
        # Số ngắn như 850 chỉ che khi đi kèm đơn vị tiền, tránh che nhầm khối lượng.
        return re.compile(rf"(?<![\d.,]){re.escape(v)}(?=\s*(?:đ|đồng|VNĐ|VND)(?!\w))", re.I)
    p = r"\s+".join(re.escape(x) for x in v.split())
    return re.compile(rf"(?<!\w){p}(?!\w)", re.I)
