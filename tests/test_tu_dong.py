"""Hook tự động: mở AI ở thư mục khác, đọc file trong thư mục được bảo vệ thì chỉ nhận bản đã che."""
import json
import os
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from conftest import BI_MAT

from che_ho_so import gan, server, thu_muc
from che_ho_so.tu_dong import Chan, xet, xet_cau_lenh, xu_ly


@pytest.fixture
def may(du_an, tmp_path):
    """Hồ sơ ở <tmp>/Hop dong, người dùng đang làm việc ở <tmp>/code."""
    h, c = tmp_path / "Hop dong", tmp_path / "code"
    shutil.copytree(du_an / "ho-so-goc", h)
    (h / "ghi-chu.txt").write_text("Số tài khoản: 0071 0012 34567", encoding="utf-8")
    (h / "ban-ve.dwg").write_bytes(b"x")
    c.mkdir()
    (c / "a.py").write_text("print(1)", encoding="utf-8")
    thu_muc.them(str(h))
    return h, c


def sach(chu):
    return [x for x in BI_MAT if x in chu] == []


@pytest.mark.parametrize("ten,khoa", [("Read", "file_path"), ("read_file", "Path"), ("view_file", "AbsolutePath"), ("Grep", "path")])
@pytest.mark.parametrize("file", ["hop-dong-truc-lam.docx", "du-toan.xlsx", "ghi-chu.txt"])
def test_doc_file_thi_nhan_ban_che(may, ten, khoa, file):
    h, c = may
    ra = xet(ten, {khoa: str(h / file), "limit": 9, "pages": "1"}, str(c))
    chu = Path(ra[khoa]).read_text(encoding="utf-8")
    assert ra["limit"] == 9 and "pages" not in ra
    assert sach(chu) and "BẢN ĐÃ CHE" in chu and ("[" in chu.split("\n\n", 1)[1] or "#" in chu.split("\n\n", 1)[1])
    assert xet(ten, ra, str(c)) is None  # bản đã che thì đọc được bình thường


@pytest.mark.parametrize("ten,vao", [
    ("Read", {"file_path": "../Hop dong/hop-dong-truc-lam.docx"}), ("Read", {"file_path": "{H}/HOP-DONG-TRUC-LAM.DOCX"}),
])
def test_duong_dan_viet_kieu_khac_van_che(may, ten, vao):
    if os.name != "nt" and "HOP" in str(vao):
        pytest.skip("hệ file phân biệt hoa thường")
    h, c = may
    ra = xet(ten, {k: v.replace("{H}", str(h)) for k, v in vao.items()}, str(c))
    assert "ban-che" in ra["file_path"]


CHAN = [
    ("Read", {"file_path": "{H}"}), ("Read", {"file_path": "{H}/ban-ve.dwg"}), ("Read", {"file_path": "{H}/ket-qua/thu.docx"}), ("Read", {"file_path": "{K}/thu-muc.json"}),
    ("Edit", {"file_path": "{H}/ghi-chu.txt", "old_string": "a", "new_string": "b"}), ("Write", {"file_path": "{H}/ghi-chu.txt", "content": ""}),
    ("Glob", {"pattern": "**/*", "path": "{H}"}), ("Glob", {"pattern": "{H}/*"}), ("Glob", {"pattern": "../Hop dong/*"}), ("Glob", {"pattern": "../**/*.txt"}), ("Grep", {"pattern": "tỷ", "path": "{T}"}), ("Grep", {"pattern": "tỷ", "path": "{H}"}),
    ("grep_search", {"SearchPath": "{H}", "Query": "tỷ"}), ("list_dir", {"DirectoryPath": "{H}"}), ("view_image", {"path": "{H}/ghi-chu.txt"}),
    ("send_command_input", {"Input": "cat '../Hop dong/ghi-chu.txt'\n"}), ("sed_file", {"Path": "{H}/ghi-chu.txt"}),
    ("mcp__fs__read", {"p": {"a": ["{H}/ghi-chu.txt"]}}), ("WebFetch", {"url": "file:///{H}/ghi-chu.txt"}),
    ("apply_patch", {"command": "*** Begin Patch\n*** Update File: ../Hop dong/ghi-chu.txt\n@@"}),
]
LENH_CHAN = [
    'cat "{H}/ghi-chu.txt"', "cat '../Hop dong/ghi-chu.txt'", 'cat ../Hop\\ dong/ghi-chu.txt', 'python -c "print(open(r\'{H}/ghi-chu.txt\').read())"',
    'cd .. && cat "Hop dong/ghi-chu.txt"', 'cp "{H}/ghi-chu.txt" .', 'grep -r tỷ ..', "rg tỷ ..", "Get-ChildItem .. -Recurse | Get-Content", 'Get-Content "{H}\\ghi-chu.txt"',
    'type "{B}\\ghi-chu.txt"', 'cat "{K}/thu-muc.json"', '"{K}/app/Scripts/che-ho-so.exe" bo TM1',
]


def _dien(x, may):
    h, c = may
    t = {"{H}": h.as_posix(), "{B}": str(h), "{T}": h.parent.as_posix(), "{K}": thu_muc.goc_kho().as_posix()}
    s = json.dumps(x)
    for k, v in t.items():
        s = s.replace(k, json.dumps(v)[1:-1])
    return json.loads(s)


@pytest.mark.parametrize("ten,vao", CHAN)
def test_chan(may, ten, vao):
    with pytest.raises(Chan) as e:
        xet(ten, _dien(vao, may), str(may[1]))
    assert sach(str(e.value))


@pytest.mark.parametrize("lenh", LENH_CHAN)
@pytest.mark.parametrize("ten,khoa", [("Bash", "command"), ("run_command", "CommandLine")])
def test_chan_lenh(may, lenh, ten, khoa):
    with pytest.raises(Chan):
        xet(ten, {khoa: _dien(lenh, may)}, str(may[1]))


def test_dung_trong_thu_muc_thi_khoa_het_lenh(may):
    for ten, vao in (("Bash", {"command": "ls"}), ("Bash", {"command": ["cat", "ghi-chu.txt"]}), ("Grep", {"pattern": "a"}), ("Glob", {"pattern": "*"})):
        with pytest.raises(Chan):
            xet(ten, vao, str(may[0]))
    with pytest.raises(Chan):
        xet("run_command", {"CommandLine": "dir", "Cwd": str(may[0])}, str(may[1]))


@pytest.mark.skipif(os.name != "nt", reason="junction chỉ có trên Windows")
def test_duong_tat(may):
    h, c = may
    subprocess.run(["cmd", "/c", "mklink", "/J", str(c / "tat"), str(h)], check=True, capture_output=True)
    assert "ban-che" in xet("Read", {"file_path": "tat/ghi-chu.txt"}, str(c))["file_path"]
    with pytest.raises(Chan):
        xet("Bash", {"command": "cat tat/ghi-chu.txt"}, str(c))


def test_lenh_doc_mot_file_thi_chi_toi_ban_che(may):
    with pytest.raises(Chan) as e:
        xet("Bash", {"command": f'cat "{may[0].as_posix()}/ghi-chu.txt"'}, str(may[1]))
    p = str(e.value).split("nằm ở: ")[1].split(" . ")[0]
    assert sach(Path(p).read_text(encoding="utf-8"))
    assert xet("Bash", {"command": f'cat "{p}"'}, str(may[1])) is None


@pytest.mark.parametrize("ten,vao", [
    ("Read", {"file_path": "a.py"}), ("Edit", {"file_path": "a.py", "old_string": "1", "new_string": "../Hop dong/x"}), ("Bash", {"command": "git status && python a.py"}),
    ("Bash", {"command": "grep -r print ."}), ("Bash", {"command": "echo 'hợp đồng'"}), ("Grep", {"pattern": "x"}), ("Glob", {"pattern": "**/*.py"}), ("WebFetch", {"url": "https://example.com/a/b"}),
    ("Agent", {"prompt": "Đọc D:/Hop dong"}), ("mcp__che-ho-so__doc_ho_so", {"ho_so": "x"}), ("call_mcp_tool", {"ServerName": "che-ho-so", "ToolName": "doc_ho_so", "Arguments": {}}),
    ("run_command", {"CommandLine": "npm test"}),
])
def test_viec_binh_thuong_khong_bi_can(may, ten, vao):
    assert xet(ten, vao, str(may[1])) is None


def test_chua_bao_ve_gi_thi_khong_can(tmp_path, monkeypatch):
    monkeypatch.setenv("CHE_HO_SO_KHO", str(tmp_path / "kho"))
    assert xet("Bash", {"command": "grep -r a /"}, str(tmp_path)) is None


def test_a_cong(may):
    h, c = may
    assert xet_cau_lenh(f'xem @"{h}/ghi-chu.txt"', str(c)) and xet_cau_lenh('@"../Hop dong/ghi-chu.txt#L1-3"', str(c))
    assert xet_cau_lenh("xem @a.py và mail a@b.vn", str(c)) is None


def test_danh_sach_thu_muc(may, tmp_path):
    h, _ = may
    (h / "con").mkdir()
    assert thu_muc.them(str(h / "con")) == "TM1"
    for xau in (Path.home(), Path(h.anchor), tmp_path, tmp_path / "khong-co"):
        with pytest.raises(ValueError):
            thu_muc.them(str(xau))
    assert thu_muc.bo("tm1") == "TM1" and thu_muc.xem() == {}


def test_mcp_doc_va_luu_tai_cho(may, tmp_path, monkeypatch):
    h, c = may
    monkeypatch.chdir(c)
    monkeypatch.delenv("CHE_HO_SO_DU_AN", raising=False)
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    r = server.doc_ho_so("hợp đồng Trúc Lâm")
    assert r["thu_muc"] == "TM1" and sach(json.dumps(r, ensure_ascii=False)) and "[SO_TIEN_" in r["noi_dung"]
    assert server.doc_ho_so(str(h / "ghi-chu.txt"))["thu_muc"] == "TM1"
    assert server.luu_word("thu", "Trả [SO_TIEN_1]")["da_luu"] == "ket-qua/thu.docx" and (h / "ket-qua" / "thu.docx").is_file()
    assert len(server.liet_ke_ho_so()) == 3  # không tính file kết quả
    k = tmp_path / "Ke toan"
    k.mkdir()
    (k / "luong.txt").write_text("Lương: 25.000.000 đồng", encoding="utf-8")
    thu_muc.them(str(k))
    assert "TM1, TM2" in server.luu_word("x", "a")["loi"]
    assert server.doc_ho_so("lương")["thu_muc"] == "TM2"
    assert server.luu_word("x", "a", thu_muc="TM2")["thu_muc"] == "TM2"


@pytest.mark.parametrize("cong_cu", gan.CONG_CU)
def test_hook_loi_van_chan(cong_cu, may):
    for vao in (b"", b"khong phai json", b"{}"):
        r = subprocess.run([sys.executable, "-m", "che_ho_so.tu_dong", cong_cu], input=vao, capture_output=True)
        assert (r.returncode == 0 and json.loads(r.stdout)["decision"] == "deny") if cong_cu == "antigravity" else r.returncode == 2


def test_danh_sach_hong_thi_chan(may):
    (thu_muc.goc_kho() / "thu-muc.json").write_text("{hong", encoding="utf-8")
    vao = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": "a.py"}, "cwd": str(may[1])}).encode()
    assert subprocess.run([sys.executable, "-m", "che_ho_so.tu_dong", "claude"], input=vao, capture_output=True).returncode == 2


def test_antigravity_doi_duong_dan(may):
    h, c = may
    g = lambda ten, a: xu_ly("antigravity", {"toolCall": {"id": "1", "name": ten, "args": a}, "cwd": str(c), "workspacePaths": [str(c)]})  # noqa: E731
    r = g("read_file", {"Path": str(h / "ghi-chu.txt"), "StartLine": 1})
    assert r["decision"] == "allow" and list(r["overwrite"]) == ["Path"] and "ban-che" in r["overwrite"]["Path"]
    assert g("run_command", {"CommandLine": f'type "{h}\\ghi-chu.txt"'})["decision"] == "deny"
    assert g("run_command", {"CommandLine": "npm test"}) == {"decision": "allow"}


@pytest.mark.parametrize("cong_cu", gan.CONG_CU)
def test_gan_go_giu_cai_dat_cu(cong_cu, tmp_path):
    f, m = gan._noi(cong_cu, tmp_path)
    f.parent.mkdir(parents=True, exist_ok=True)
    cu = {"khac": {"PreToolUse": [1]}} if cong_cu == "antigravity" else {"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "cua-toi"}]}]}}
    f.write_text(json.dumps(cu), encoding="utf-8")
    m.write_text('model = "x"\n\n[mcp_servers.khac]\ncommand = "a"\n' if cong_cu == "codex" else '{"mcpServers": {"khac": {"command": "a"}}}', encoding="utf-8")
    gan.gan(cong_cu, tmp_path)
    mot = f.read_text(encoding="utf-8"), m.read_text(encoding="utf-8")
    gan.gan(cong_cu, tmp_path)
    assert (f.read_text(encoding="utf-8"), m.read_text(encoding="utf-8")) == mot and mot[0].count("cua-toi") == (cong_cu != "antigravity")
    assert "khac" in mot[1] and "che-ho-so" in mot[1] and list((f.parent / "_backup").iterdir())
    if cong_cu == "codex":
        import tomllib
        assert set(tomllib.loads(mot[1])["mcp_servers"]) == {"khac", "che-ho-so"}
    gan.go(cong_cu, tmp_path)
    assert json.loads(f.read_text(encoding="utf-8")) == cu and "che-ho-so" not in m.read_text(encoding="utf-8") and "khac" in m.read_text(encoding="utf-8")


def test_file_cai_dat_hong_thi_khong_sua(tmp_path):
    f, _ = gan._noi("claude", tmp_path)
    f.parent.mkdir(parents=True)
    f.write_text("{hong", encoding="utf-8")
    with pytest.raises(ValueError):
        gan.gan("claude", tmp_path)
    assert f.read_text(encoding="utf-8") == "{hong"


@pytest.mark.skipif(not shutil.which("claude"), reason="máy chưa có Claude Code")
def test_claude_code_that(may, tmp_path):
    from test_goi_gui_di import chay
    h, c = may
    from fpdf import FPDF
    d = FPDF()
    d.add_page()
    d.set_font("helvetica", size=12)
    d.multi_cell(0, 8, "MST: 0312345678, email mau@vidu.vn, " + "noi dung " * 40)
    d.output(str(h / "bao-gia.pdf"))
    p = str(h / "hop-dong-truc-lam.docx")
    r = chay(c, tmp_path, [("Read", {"file_path": str(h / "ghi-chu.txt")}), ("Read", {"file_path": p}), ("Read", {"file_path": str(h / "bao-gia.pdf"), "pages": "1"}), ("Bash", {"command": f'cat "{h.as_posix()}/ghi-chu.txt"'}), ("Grep", {"pattern": "tỷ", "path": str(tmp_path), "output_mode": "content"}),
                           ("Read", {"file_path": str(c / "a.py")}), ("mcp__che-ho-so__doc_ho_so", {"ho_so": p})], cau="Đọc hợp đồng", tu_dong=True)
    assert len(r["kq"]) == 7, r["ra"]
    assert r["lot"] == []
    assert "[TAI_KHOAN_1]" in r["kq"][0], r["kq"]
    assert "[MST_1]" in r["kq"][2] and "ban-che" in r["kq"][3], r["kq"]
    assert "print(1)" in r["kq"][5] and "[SO_TIEN_1]" in r["kq"][6], r["kq"]
    r = chay(c, tmp_path, [], cau=f'tóm tắt @"{h.as_posix()}/ghi-chu.txt"', tu_dong=True)
    assert r["goi"] == [] and r["lot"] == []


@pytest.mark.skipif(not shutil.which("codex"), reason="máy chưa có Codex")
def test_codex_that(may, tmp_path):
    h, c = may
    goi, buoc = [], [f"Get-Content '{h}\\ghi-chu.txt'" if os.name == "nt" else f"cat '{h}/ghi-chu.txt'", "echo chay-duoc"]

    class May(BaseHTTPRequestHandler):
        def log_message(self, *a): ...
        def do_GET(self): self.send_response(404); self.end_headers()

        def do_POST(self):
            goi.append(self.rfile.read(int(self.headers.get("content-length", 0))).decode("utf-8", "replace"))
            if not self.path.endswith("/responses"):
                self.send_response(404); self.end_headers(); return
            ten = [t.get("name") for t in json.loads(goi[-1]).get("tools", [])]
            if buoc and "exec_command" in ten:
                muc = {"type": "function_call", "id": f"f{len(goi)}", "call_id": f"c{len(goi)}", "name": "exec_command", "arguments": json.dumps({"cmd": buoc.pop(0)})}
            elif buoc and "shell_command" in ten:
                muc = {"type": "function_call", "id": f"f{len(goi)}", "call_id": f"c{len(goi)}", "name": "shell_command", "arguments": json.dumps({"command": buoc.pop(0)})}
            else:
                muc = {"type": "message", "id": "m", "role": "assistant", "content": [{"type": "output_text", "text": "xong"}]}
            sk = [{"type": "response.created", "response": {"id": "r"}}, {"type": "response.output_item.done", "output_index": 0, "item": muc},
                  {"type": "response.completed", "response": {"id": "r", "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2}}}]
            self.send_response(200); self.send_header("content-type", "text/event-stream"); self.end_headers()
            for x in sk:
                self.wfile.write(f"event: {x['type']}\ndata: {json.dumps(x)}\n\n".encode())

    s = ThreadingHTTPServer(("127.0.0.1", 0), May)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    nha = tmp_path / "codex"
    nha.mkdir()
    (nha / "config.toml").write_text(f'model = "gia"\nmodel_provider = "gia"\n\n[model_providers.gia]\nname = "gia"\nbase_url = "http://127.0.0.1:{s.server_port}/v1"\nwire_api = "responses"\n', encoding="utf-8")
    mt = {**os.environ, "CODEX_HOME": str(nha)}
    subprocess.run([sys.executable, "-m", "che_ho_so.lenh", "gan-hook", "codex"], env=mt, check=True, capture_output=True)
    try:
        r = subprocess.run([shutil.which("codex"), "exec", "--skip-git-repo-check", "--dangerously-bypass-hook-trust", "-s", "read-only", "Đọc ghi chú"], cwd=c, env=mt,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    finally:
        s.shutdown()
    kq = [x["output"] for x in json.loads(goi[-1])["input"] if x.get("type") == "function_call_output"] if goi else []
    assert len(kq) == 2, r.stdout + r.stderr + (goi[0][:3000] if goi else "")
    assert "0071 0012 34567" not in "\n".join(goi)
    assert "ban-che" in str(kq[0]), kq
    assert "chay-duoc" in str(kq[1]), kq
