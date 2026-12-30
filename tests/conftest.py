import json

import docx
import pytest
from openpyxl import Workbook

HOP_DONG = """HỢP ĐỒNG THI CÔNG (dữ liệu giả lập)
Số hợp đồng: 88/2026/HĐTC-MH
Bên A: Công ty Cổ phần Đầu tư Sông Mây, địa chỉ: 12/4 đường Hoa Sứ, Thủ Đức
Bên B: Cty TNHH Cơ điện Trúc Lâm, MST: 0312345678
Đại diện: ông Nguyễn Văn Mẫu, CCCD 079123456789, điện thoại 0901 234 567, email mau@vidu.vn
Số tài khoản: 0071 0012 34567
Giá trị hợp đồng: 12.500.000.000 đồng (mười hai tỷ năm trăm triệu đồng). Tạm ứng 20%.
Thời gian thi công 180 ngày. Bê tông móng M300: 245,6 m3."""
BI_MAT = ["88/2026/HĐTC-MH", "Sông Mây", "Hoa Sứ", "Trúc Lâm", "0312345678", "Nguyễn Văn Mẫu", "079123456789",
          "0901 234 567", "mau@vidu.vn", "0071 0012 34567", "12.500.000.000", "12500000000", "mười hai tỷ", "1.450.000", "1450000"]
GIU_LAI = ["20%", "180 ngày", "M300", "245,6 m3"]


@pytest.fixture
def du_an(tmp_path, monkeypatch):
    monkeypatch.setenv("CHE_HO_SO_KHO", str(tmp_path / "kho"))
    monkeypatch.setenv("CHE_HO_SO_TU_DUYET", "1")
    g = tmp_path / "du-an"
    for t in ("ho-so-goc", "ket-qua", "lam-viec"):
        (g / t).mkdir(parents=True)
    d = docx.Document()
    for x in HOP_DONG.splitlines():
        d.add_paragraph(x)
    b = d.add_table(2, 2)
    for i, v in enumerate(["Hạng mục", "Đơn giá", "Bê tông móng", "1.450.000 đ"]):
        b.cell(i // 2, i % 2).text = v
    d.save(g / "ho-so-goc" / "hop-dong-truc-lam.docx")
    w = Workbook()
    s = w.active
    s.title = "Dự toán"
    s.append(["Công tác", "Khối lượng", "Đơn giá", "Thành tiền"])
    s.append(["Bê tông móng", 245.6, 1450000, "=B2*C2"])
    s.append(["Giá trị hợp đồng", None, None, 12500000000])
    w.save(g / "ho-so-goc" / "du-toan.xlsx")
    return g


def het_chu(x) -> str:
    return json.dumps(x, ensure_ascii=False)
