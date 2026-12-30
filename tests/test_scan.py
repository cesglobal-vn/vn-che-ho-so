import os
import re
from pathlib import Path

import pytest
from conftest import HOP_DONG, het_chu

from che_ho_so import ocr, viec
from che_ho_so.kho import che, tim_het

pytestmark = pytest.mark.skipif(os.name != "nt", reason="dùng phông chữ của Windows")


def ve(dpi=200, nghieng=0.0, mo=0.5, nhieu=10, moc=False):
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    s = dpi / 72
    rong, cao = int(595 * s), int(842 * s)
    anh = Image.new("RGB", (rong, cao), (250, 249, 245))
    d, f, y = ImageDraw.Draw(anh), ImageFont.truetype("C:/Windows/Fonts/times.ttf", int(13 * s)), 60 * s
    for dong in HOP_DONG.splitlines():
        nay = ""
        for w in dong.split():
            if d.textlength(f"{nay} {w}", font=f) > rong - 120 * s:
                d.text((60 * s, y), nay, font=f, fill=(25, 25, 30))
                y, nay = y + 20 * s, w
            else:
                nay = f"{nay} {w}".strip()
        d.text((60 * s, y), nay, font=f, fill=(25, 25, 30))
        y += 22 * s
    if moc:
        lop = Image.new("RGBA", anh.size, (0, 0, 0, 0))
        q, x, z, r = ImageDraw.Draw(lop), 250 * s, 170 * s, 55 * s
        q.ellipse((x - r, z - r, x + r, z + r), outline=(200, 30, 40, 170), width=int(3 * s))
        anh = Image.alpha_composite(anh.convert("RGBA"), lop).convert("RGB")
    anh = anh.rotate(nghieng, fillcolor=(250, 249, 245), resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(mo * s / 2.8))
    a = np.asarray(anh).astype(float) + np.random.default_rng(1).normal(0, nhieu, (cao, rong, 1))
    return Image.fromarray(a.clip(0, 255).astype("uint8"))


@pytest.fixture
def co_ocr(monkeypatch):
    monkeypatch.setenv("CHE_HO_SO_OCR", str(Path.home() / ".che-ho-so" / "model" / "tesseract"))
    if not ocr.co_san():
        pytest.skip("máy chưa tải bộ đọc chữ")


def test_scan_co_moc_nghieng(co_ocr, du_an):
    a = ve(nghieng=1.2, moc=True)
    a.save(du_an / "ho-so-goc" / "ban-quet.pdf", resolution=200)
    a.save(du_an / "ho-so-goc" / "anh-chup.jpg", quality=85)
    for ten in ("ban quet", "anh chup"):
        r = viec.doc_da_che(du_an, ten)
        chu = het_chu(r)
        for x in ("Sông Mây", "Trúc Lâm", "0312345678", "Văn Mẫu", "0791", "0901", "vidu", "0071", "12.500.000", "88/2026"):
            assert x not in chu, x
        assert "180 ngày" in r["noi_dung"] and any("scan" in x for x in r["luu_y"])
        assert not re.search(r"\\d{6}", r["noi_dung"])


def test_doc_lai_khong_quet_lai(co_ocr, du_an, monkeypatch):
    ve().save(du_an / "ho-so-goc" / "ban-quet.pdf", resolution=200)
    a = viec.doc_da_che(du_an, "ban quet")
    monkeypatch.setattr(ocr, "doc_anh", lambda *_: pytest.fail("phải dùng chữ đã lưu"))
    assert viec.doc_da_che(du_an, "ban quet") == a


@pytest.mark.parametrize("v", ["mau(2vidu.vn", "mau(@vidu.vn", "0071 0012 334§67", "12.500.000.OOO", "O7912345678S", "079 1234 567 89", "Công ty Cô phẩn Đâu tư Sông Mây", "Bên A: Cong ty Co phan Song May"])
def test_quy_tac_noi_rong_cho_scan(v):
    b = {"ma": {}, "khong_che": []}
    chu = f"Theo {v} ghi ở trên"
    assert v not in che(chu, tim_het(chu, b, quet=True), b)


@pytest.mark.parametrize("v", ["ngày 14/11/2026", "245,6 m3", "180 ngày", "Điều 12", "M300"])
def test_scan_giu_so_ky_thuat(v):
    b = {"ma": {}, "khong_che": []}
    assert che(f"Theo {v} ghi", tim_het(f"Theo {v} ghi", b, quet=True), b) == f"Theo {v} ghi"
