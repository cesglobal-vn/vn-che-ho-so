import json
from pathlib import Path

import pytest

from che_ho_so import mo_hinh

CHU = """Dự kỳ: Phan Minh Tưởng Tượng (TVGS), Đỗ Giả (kỹ thuật B). Bà Lê Thị Ví Dụ ký biên bản.
Tưởng Tượng nhắc nhà thầu chậm 6 ngày."""


def test_loc_bo_trung_va_bo_danh_xung():
    goi = [{"loai": "TEN_NGUOI", "gia_tri": x} for x in ("Phan Minh Tưởng Tượng", "Bà Lê Thị Ví Dụ", "Đỗ Giả", "Đỗ Giả", "TVGS")]
    ra = mo_hinh.loc(CHU, [{"loai": "TEN_NGUOI", "gia_tri": "Lê Thị Ví Dụ"}], goi, ["TVGS"])
    assert [x["gia_tri"] for x in ra] == ["Phan Minh Tưởng Tượng", "Đỗ Giả"]


def test_chia_khuc_khong_mat_tu():
    chu = " ".join(f"từ{i}" for i in range(500)) + "\ndòng hai\n" * 3
    co = {t.span() for k in mo_hinh._khuc(chu) for t in k}
    assert co == {t.span() for t in mo_hinh.TU.finditer(chu)}
    assert all(len(k) <= mo_hinh.MOI_KHUC for k in mo_hinh._khuc(chu))


@pytest.fixture
def model_that(monkeypatch):
    monkeypatch.setenv("CHE_HO_SO_MODEL", str(Path.home() / ".che-ho-so" / "model" / "gliner-pii-q8w"))
    if not mo_hinh.co_san():
        pytest.skip("máy chưa tải model")


def test_model_bat_ten_dung_mot_minh(model_that):
    ra, _ = mo_hinh.mo().communicate(CHU.encode())
    co = " ".join(x["gia_tri"] for x in json.loads(ra))
    assert "Phan Minh Tưởng Tượng" in co and "Đỗ Giả" in co


def test_ca_chuoi_co_model(model_that, du_an):
    from che_ho_so import viec

    (du_an / "ho-so-goc" / "bien-ban-hop.md").write_text(CHU, encoding="utf-8")
    r = viec.doc_da_che(du_an, "bien ban hop")["noi_dung"]
    assert "Phan Minh" not in r and "Đỗ Giả" not in r and "6 ngày" in r
