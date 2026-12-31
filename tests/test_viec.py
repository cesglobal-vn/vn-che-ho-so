import json
import os
from concurrent.futures import ThreadPoolExecutor

import docx
import pytest
from conftest import BI_MAT, GIU_LAI, HOP_DONG, het_chu
from openpyxl import load_workbook

from che_ho_so import duyet, viec
from che_ho_so.kho import Kho, LoiChe, che, khoi_phuc, ma_cua, thanh_so, tim_het


def test_word_da_che_het_va_giu_so_ky_thuat(du_an):
    r = viec.doc_da_che(du_an, "trúc lâm")
    assert [x for x in BI_MAT if x in het_chu(r)] == []
    assert [x for x in GIU_LAI if x not in r["noi_dung"]] == []


def test_excel_che_tien_giu_khoi_luong(du_an):
    assert viec.doc_da_che(du_an, "du toan")["loai"] == "excel"
    r = viec.doc_excel(du_an, "du toan")
    assert [x for x in BI_MAT if x in het_chu(r)] == []
    assert "245,6" not in r["noi_dung"] and "=B2*C2" in r["noi_dung"]


def test_excel_khong_dua_so_vao_bang_ma(du_an):
    viec.doc_da_che(du_an, "du toan")
    assert not any(m.startswith("SO_TIEN") for m in Kho(du_an).xem()["ma"])


def test_ten_file_khong_lo(du_an):
    assert "truc" not in het_chu(viec.liet_ke(du_an))


def test_luu_word_co_so_that(du_an):
    r = viec.doc_da_che(du_an, "trúc lâm")
    k = viec.luu_word(du_an, "thu-nhac.docx", "# Thư nhắc\n\n" + r["noi_dung"])
    chu = "\n".join(p.text for p in docx.Document(du_an / k["da_luu"]).paragraphs)
    assert "12.500.000.000 đồng" in chu and "Trúc Lâm" in chu and "[SO_" not in chu
    assert [x for x in BI_MAT if x in het_chu(k)] == []


def test_luu_excel_so_tinh_duoc(du_an):
    viec.doc_da_che(du_an, "trúc lâm")
    ma = next(m for m, v in Kho(du_an).xem()["ma"].items() if v.replace(".", "") == "12500000000")
    k = viec.luu_excel(du_an, "tam-ung", json.dumps({"Tạm ứng": [["Mục", "Tiền"], ["Giá trị", f"[{ma}]"], ["Tạm ứng", f"=[{ma}]*0.2"], ["Tỷ lệ", "0.2"], ["Mã", "0312"]]}))
    s = load_workbook(du_an / k["da_luu"])["Tạm ứng"]
    assert s["B4"].value == 0.2 and s["B5"].value == "0312"
    assert s["B2"].value == 12500000000 and s["B3"].value == "=12500000000*0.2"


def test_ma_la_thi_khong_luu(du_an):
    with pytest.raises(LoiChe):
        viec.luu_word(du_an, "x", "Trả [SO_TIEN_99]")
    assert not list((du_an / "ket-qua").iterdir())


def test_khong_ghi_de_ket_qua(du_an):
    a, b = (viec.luu_word(du_an, "x", "chữ")["da_luu"] for _ in range(2))
    assert a != b


def test_khong_ghi_ra_ngoai_ket_qua(du_an):
    assert viec.luu_word(du_an, "..\\..\\x", "chữ")["da_luu"] == "ket-qua/x.docx"


def test_nguoi_dung_tu_choi_thi_khong_gui(du_an, monkeypatch):
    def tu_choi(*a):
        raise LoiChe("Người dùng chưa đồng ý")
    monkeypatch.setattr(duyet, "hoi", tu_choi)
    with pytest.raises(LoiChe):
        viec.doc_da_che(du_an, "trúc lâm")


def test_them_va_bo_cho_che(du_an, monkeypatch):
    def hoi(ten, chu, muc, luu_y, khong_che, anh=None, nghi_ngo=None, chu_ai=""):
        return {"che": muc + [{"loai": "KHAC", "gia_tri": "Tạm ứng 20%"}], "khong_che": []}
    monkeypatch.setattr(duyet, "hoi", hoi)
    assert "20%" not in viec.doc_da_che(du_an, "trúc lâm")["noi_dung"]
    monkeypatch.setattr(duyet, "hoi", lambda *a: pytest.fail("hồ sơ đã duyệt không được hỏi lại"))
    viec.doc_da_che(du_an, "trúc lâm")


def test_ten_moi_nhan_ra_duoc_che_o_moi_cho(du_an):
    d = docx.Document()
    d.add_paragraph("HLG cử người giám sát. Gọi tắt là “HLG”.")
    d.save(du_an / "ho-so-goc" / "ten-tat.docx")
    viec.doc_da_che(du_an, "ten tat")
    with Kho(du_an).mo() as b:
        b["ma"].clear()  # như hồ sơ đã duyệt bằng bản cũ, chưa có quy tắc này
    assert "HLG" not in viec.doc_da_che(du_an, "ten tat")["noi_dung"]


def test_bang_ma_hong_thi_dung(du_an):
    k = Kho(du_an)
    k.file.write_text("{hong", encoding="utf-8")
    with pytest.raises(LoiChe):
        viec.doc_da_che(du_an, "HS01")


def test_nhieu_tac_vu_cung_luc_khong_trung_ma(du_an):
    def mot(i):
        with Kho(du_an).mo() as b:
            return ma_cua(b, "SO_TIEN", f"{i + 1}.000.000 đồng")
    with ThreadPoolExecutor(8) as p:
        ra = list(p.map(mot, range(24)))
    assert len(set(ra)) == 24


@pytest.mark.parametrize("v", ["12,5 tỷ", "12.500.000.000", "12,500,000,000", "12500000000", "850.000 đồng", "850 triệu", "ba tỷ hai trăm triệu đồng",
                               "15/HĐXD-2026", "MH-TC/2026/HĐ", "+84 901 234 567", "CÔNG TY CỔ PHẦN TRÚC LÂM", "ông Trần  Văn Giả"])
def test_cac_dang_viet(v):
    b = {"ma": {}, "khong_che": []}
    chu = f"Theo thỏa thuận {v}, hai bên thống nhất."
    ra = che(chu, tim_het(chu, b), b)
    assert v.replace("ông ", "") not in ra and "[" in ra
    assert " ".join(khoi_phuc(ra, b).split()) == " ".join(chu.split())


@pytest.mark.parametrize("v", ["245,6 m3", "ngày 05/3/2026", "180 ngày", "D16 a200", "12.450 kg", "TCVN 5574:2018", "Điều 12", "0,1%"])
def test_khong_che_so_ky_thuat(v):
    b = {"ma": {}, "khong_che": []}
    chu = f"Yêu cầu {v} theo thiết kế."
    assert che(chu, tim_het(chu, b), b) == chu


@pytest.mark.parametrize("v,so", [("12.500.000.000 đồng", 12500000000), ("3,2 tỷ", 3200000000), ("875 triệu", 875000000), ("1450000,5", 1450000.5), ("ba tỷ", None)])
def test_thanh_so(v, so):
    assert thanh_so(v) == so


def _pdf(p, chu):
    from fpdf import FPDF
    f = FPDF()
    f.add_page()
    if chu:
        f.add_font("A", fname="C:/Windows/Fonts/arial.ttf")
        f.set_font("A", size=11)
        f.multi_cell(0, 7, chu)
    f.output(str(p))


@pytest.mark.skipif(os.name != "nt", reason="dùng phông chữ của Windows")
def test_pdf_co_chu(du_an):
    _pdf(du_an / "ho-so-goc" / "ban-pdf.pdf", HOP_DONG)
    r = viec.doc_da_che(du_an, "ban pdf")
    assert [x for x in BI_MAT if x in het_chu(r)] == []
    assert "180 ngày" in r["noi_dung"]


def test_scan_chua_co_bo_doc_thi_bao_ro(du_an, monkeypatch):
    monkeypatch.setenv("CHE_HO_SO_OCR", str(du_an))
    _pdf(du_an / "ho-so-goc" / "ban-quet.pdf", "")
    with pytest.raises(LoiChe, match="tai-ocr"):
        viec.doc_da_che(du_an, "ban quet")


@pytest.mark.parametrize("v", ["công ty Xây lắp số 9 Tân Tiến", "Chung cư Hoa Nắng", "Nhà thầu Tân Tiến"])
def test_ten_rieng_khac(v):
    b = {"ma": {}, "khong_che": []}
    assert v.split()[-1] not in che(f"Tại {v}, hai bên", tim_het(f"Tại {v}, hai bên", b), b)


def test_nho_lua_chon_cho_ho_so_sau(du_an, monkeypatch):
    """Phần Ghi nhớ trong README: chỗ thêm tay và chỗ bỏ chọn được áp dụng cho hồ sơ kế tiếp."""
    from che_ho_so import duyet, viec

    hoi = []

    def gia(ten, chu, muc, luu_y, khong_che, *a):
        hoi.append([m["gia_tri"] for m in muc])
        if len(hoi) > 1:
            return {"che": muc, "khong_che": []}
        return {"che": [m for m in muc if "0901" not in m["gia_tri"]] + [{"loai": "KHAC", "gia_tri": "Kế hoạch Hướng Dương"}], "khong_che": ["0901 234 567"]}

    monkeypatch.setattr(duyet, "hoi", gia)
    g = du_an / "ho-so-goc"
    (g / "mot.txt").write_text("Kế hoạch Hướng Dương, điện thoại 0901 234 567", encoding="utf-8")
    (g / "hai.txt").write_text("Biên bản Kế hoạch Hướng Dương, điện thoại 0901 234 567", encoding="utf-8")
    dau = viec.doc_da_che(du_an, str(g / "mot.txt"))["noi_dung"]
    sau = viec.doc_da_che(du_an, str(g / "hai.txt"))["noi_dung"]
    viec.doc_da_che(du_an, str(g / "hai.txt"))
    assert dau.startswith("[KHAC_1]") and "[KHAC_1]" in sau and "0901 234 567" in sau
    assert len(hoi) == 2 and "Kế hoạch Hướng Dương" in hoi[1] and "0901 234 567" not in hoi[1]
