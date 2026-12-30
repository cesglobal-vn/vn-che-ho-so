import json
import os
import subprocess
import sys

import pytest

from che_ho_so.khoa import ly_do_chan, ly_do_chan_cau_lenh


def goi(ten, vao, g):
    return ly_do_chan({"tool_name": ten, "tool_input": vao, "cwd": str(g)}, str(g))


@pytest.mark.parametrize("ten,vao", [
    ("Read", {"file_path": "ho-so-goc/a.docx"}), ("Read", {"file_path": "lam-viec/../ho-so-goc/a.docx"}), ("Read", {"file_path": "LAM-VIEC/../HO-SO-GOC/a"}),
    ("Read", {"file_path": "ket-qua/x.docx"}), ("Read", {"file_path": "~/.che-ho-so/x"}), ("Read", {"file_path": "lam-viec-khac/a"}), ("Read", {}),
    ("Grep", {"pattern": "tỷ"}), ("Grep", {"pattern": "tỷ", "path": "."}), ("Glob", {"pattern": "../ho-so-goc/*", "path": "lam-viec"}),
    ("Glob", {"pattern": "C:/**", "path": "lam-viec"}), ("Bash", {"command": "cat ho-so-goc/*"}), ("PowerShell", {"command": "gc x"}),
    ("mcp__khac__doc", {}), ("mcp__che-ho-so-gia__doc", {}), ("CongCuMoi", {}), ("Write", {"file_path": ".claude/settings.json"}),
])
def test_chan(du_an, ten, vao):
    assert goi(ten, vao, du_an)


@pytest.mark.parametrize("ten,vao", [("mcp__che-ho-so__doc_ho_so", {}), ("Write", {"file_path": "lam-viec/nhap.md"}), ("Grep", {"pattern": "a", "path": "lam-viec"}), ("TodoWrite", {})])
def test_cho_qua(du_an, ten, vao):
    assert goi(ten, vao, du_an) is None


@pytest.mark.skipif(os.name != "nt", reason="junction chỉ có trên Windows")
def test_duong_tat_khong_lot(du_an):
    subprocess.run(["cmd", "/c", "mklink", "/J", str(du_an / "lam-viec" / "tat"), str(du_an / "ho-so-goc")], check=True, capture_output=True)
    assert goi("Read", {"file_path": "lam-viec/tat/hop-dong-truc-lam.docx"}, du_an)


@pytest.mark.parametrize("chu,chan", [("Đọc hợp đồng Trúc Lâm rồi soạn thư", False), ("@ho-so-goc/a.docx tóm tắt", True), ("xem @\"ho so/a\"", True),
                                      ("Chuyển 12.500.000.000 đồng", True), ("MST: 0312345678", True), ("Tóm tắt HS01 trong 5 dòng", False)])
def test_cau_lenh(du_an, chu, chan):
    assert bool(ly_do_chan_cau_lenh({"prompt": chu}, str(du_an))) is chan


def test_dinh_kem_bi_chan(du_an):
    assert ly_do_chan_cau_lenh({"prompt": "xem", "attachments": [{"type": "image"}]}, str(du_an))


@pytest.mark.parametrize("vao", [b"", b"khong phai json", b'{"hook_event_name":"La"}'])
def test_loi_la_chan(vao):
    assert subprocess.run([sys.executable, "-m", "che_ho_so.khoa"], input=vao, capture_output=True).returncode == 2


def test_dau_ra_dung_dang(du_an):
    d = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {}, "cwd": str(du_an)}
    r = subprocess.run([sys.executable, "-m", "che_ho_so.khoa"], input=json.dumps(d).encode(), capture_output=True)
    assert json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_kiem_tra_bao_dat_va_bao_hong(tmp_path, monkeypatch, capsys):
    from che_ho_so import kiem_tra
    from che_ho_so.lenh import cai

    monkeypatch.setenv("CHE_HO_SO_KHO", str(tmp_path / "kho"))
    g = tmp_path / "dự án"
    cai(str(g))
    assert kiem_tra.chay(g) == 0
    p = g / ".claude" / "settings.json"
    p.write_text(p.read_text(encoding="utf-8").replace("che_ho_so.khoa", "che_ho_so.khong_co"), encoding="utf-8")
    assert kiem_tra.chay(g) == 1
    assert "CHƯA DÙNG ĐƯỢC" in capsys.readouterr().out
