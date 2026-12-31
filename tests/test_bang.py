import os

import docx
import pytest
from conftest import het_chu
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from che_ho_so import viec
from che_ho_so.kho import che, tim_het


def _doc(du_an, d):
    d.save(du_an / "ho-so-goc" / "bang-gia.docx")
    return viec.doc_da_che(du_an, "bang gia")["noi_dung"]


def test_don_gia_trong_bang_word(du_an):
    d = docx.Document()
    b = d.add_table(5, 5)
    hang = [["STT", "Công tác", "Khối lượng", "Đơn giá", "Thành tiền"], ["1", "Thợ hồ bậc 3", "12", "450.000/công", "5.400.000"],
            ["2", "Đinh", "1.250,5", "18.750", "23.446.875"], ["3", "Sơn", "95", "85,5", "850"], ["", "Tổng cộng", "", "", "23.500.000"]]
    for r, h in enumerate(hang):
        for c, v in enumerate(h):
            b.cell(r, c).text = v
    s = _doc(du_an, d)
    for v in ("450.000", "18.750", "85,5", "850", "23.446", "5.400", "23.500"):
        assert v not in s, v
    assert "| 1 | Thợ hồ bậc 3 | 12 |" in s and "1_250,5" in s and "/công" in s
    k = viec.luu_word(du_an, "x", s)
    o = docx.Document(du_an / k["da_luu"]).tables[0]
    assert [[c.text for c in h.cells] for h in o.rows] == hang


def test_bang_thong_tin_va_ten_viet_gon(du_an):
    d = docx.Document()
    d.sections[0].different_first_page_header_footer = True
    d.sections[0].first_page_header.paragraphs[0].text = "Hoa Nắng Xanh"
    d.add_paragraph("CÔNG TRÌNH: PEARL GIẢ LẬP")
    d.add_paragraph("Bên A: Công ty Cổ phần Đầu tư Hoa Nắng Xanh (HNX), sau đây gọi tắt là HNX INVEST, website hoanangxanh.vn")
    b = d.add_table(3, 2)
    for r, (x, y) in enumerate([("Địa chỉ", "45 Lê Giả, Tân An"), ("Người đại diện", "Võ Văn Tưởng"), ("Số CCCD", "079 123 456 321")]):
        b.cell(r, 0).text, b.cell(r, 1).text = x, y
    d.add_paragraph("Ngô Thị Tượng xác nhận khối lượng. HNX thanh toán 1 250 450 000 đồng.")
    d.element.body.insert(0, parse_xml(f'<w:sdt {nsdecls("w")}><w:sdtContent><w:p><w:r><w:t>Nội dung trong ô điều khiển</w:t></w:r></w:p></w:sdtContent></w:sdt>'))
    s = _doc(du_an, d)
    for v in ("Hoa Nắng Xanh", "PEARL", "HNX", "hoanangxanh", "Lê Giả", "Tân An", "Võ Văn", "321", "Ngô Thị", "450 000"):
        assert v not in s, v
    assert "Nội dung trong ô điều khiển" in s and "xác nhận khối lượng" in s


@pytest.mark.parametrize("s,v", [("Tên viết tắt | GIẢ INVEST", "INVEST"), ("gọi là “Bên A” và “GLP”", "GLP"), ("tại tầng 8, tòa Pearl Giả, 561A Điện Giả Phủ, Bình Giả.", "Giả"),
                                 ("Ban QLDA huyện Phú Giả", "Phú Giả"), ("giá 450.000\nm3 kế tiếp", "450.000")])
def test_ten_va_dia_chi_kieu_khac(s, v):
    b = {"ma": {}, "khong_che": []}
    assert v not in che(s, tim_het(s, b), b)


@pytest.mark.parametrize("v", ["18tr", "1ty2", "350k", "650 nghìn", "95 ngàn", "5 củ", "$4500", "850000", "giá 45,1", "455/công", "3.500.000 ca máy"])
def test_cach_viet_tien_doi_thuong(v):
    b = {"ma": {}, "khong_che": []}
    s = f"Anh Ba báo {v} là chốt."
    ra = che(s, tim_het(s, b), b)
    assert v not in ra and "[SO_TIEN_1]" in ra


def test_so_tien_cuoi_dong_khong_nuot_dong_sau():
    b = {"ma": {}, "khong_che": []}
    s = "10 | trả 25 triệu\n11 | việc khác"
    assert che(s, tim_het(s, b), b) == "10 | trả [SO_TIEN_1]\n11 | việc khác"


def test_bang_khong_co_tieu_de(du_an):
    d = docx.Document()
    b = d.add_table(2, 3)
    for i, v in enumerate(["Gạch", "15", "450", "Sơn", "38", "12,5"]):
        b.cell(i // 3, i % 3).text = v
    s = _doc(du_an, d)
    assert not any(f"| {v} |" in s for v in ("15", "450", "38", "12,5"))


def test_o_gop_doc_khong_lap_so(du_an):
    d = docx.Document()
    b = d.add_table(3, 2)
    b.cell(0, 0).text, b.cell(0, 1).text = "Việc", "Thành tiền"
    b.cell(1, 0).text, b.cell(2, 0).text = "Đào", "Đắp"
    b.cell(1, 1).merge(b.cell(2, 1)).text = "9.000.000"
    assert _doc(du_an, d).count("[SO_TIEN_1]") == 1


@pytest.mark.skipif(os.name != "nt", reason="dùng phông chữ của Windows")
def test_bang_gia_pdf(du_an):
    from test_viec import _pdf

    _pdf(du_an / "ho-so-goc" / "gia.pdf", "Công tác ĐVT KL Đơn giá Thành tiền\nXây tường m3 12,5 450.000 5.625.000\nĐinh kg 3 18.750 56.250")
    r = viec.doc_da_che(du_an, "gia")
    for v in ("450.000", "5.625", "18.750", "56.250"):
        assert v not in het_chu(r), v
    assert "Xây tường" in r["noi_dung"] and "bảng giá" in " ".join(r["luu_y"])


@pytest.mark.parametrize("v", ["Bên B", "1.250.000 kg", "TCVN 4453:1995", "12.450 kg", "1.250 m2", "Quyết định 15", "sau đây gọi tắt là Bên A", "Hồ sơ thiết kế", "Hà Nội", "Cao độ 3,2", "Từ ngày 05/01/2027"])
def test_khong_che_du(v):
    b = {"ma": {}, "khong_che": []}
    s = f"Theo {v} ghi trong hồ sơ."
    assert che(s, tim_het(s, b), b) == s
