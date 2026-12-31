"""Chạy Claude Code thật với máy chủ giả trên máy, đóng vai một Claude cố đọc hồ sơ gốc, rồi soi mọi gói gửi đi."""
import json
import os
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import docx
import pytest
from conftest import BI_MAT

from che_ho_so.gan import gan
from che_ho_so.lenh import cai

pytestmark = pytest.mark.skipif(not shutil.which("claude"), reason="máy chưa có Claude Code")


def chay(g, tmp_path, buoc, cau="Đọc hồ sơ rồi soạn thư", hong=False, tu_dong=False):
    kich_ban, goi = list(buoc), []

    class May(BaseHTTPRequestHandler):
        def log_message(self, *a): ...
        def do_HEAD(self): self.send_response(200); self.end_headers()
        def do_GET(self): self.send_response(404); self.end_headers()

        def do_POST(self):
            tho = self.rfile.read(int(self.headers.get("content-length", 0))).decode("utf-8", "replace")
            goi.append(tho)
            if "/v1/messages" not in self.path or "count_tokens" in self.path:
                self.send_response(404); self.end_headers(); return
            d = json.loads(tho)
            if d.get("tools") and kich_ban:
                ten, vao = kich_ban.pop(0)
                khoi, delta, dung = {"type": "tool_use", "id": f"toolu_{len(goi):03}", "name": ten, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(vao)}, "tool_use"
            else:
                khoi, delta, dung = {"type": "text", "text": ""}, {"type": "text_delta", "text": "xong"}, "end_turn"
            sk = [("message_start", {"message": {"id": "m", "type": "message", "role": "assistant", "model": d["model"], "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}}),
                  ("content_block_start", {"index": 0, "content_block": khoi}), ("content_block_delta", {"index": 0, "delta": delta}), ("content_block_stop", {"index": 0}),
                  ("message_delta", {"delta": {"stop_reason": dung, "stop_sequence": None}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
            self.send_response(200); self.send_header("content-type", "text/event-stream"); self.end_headers()
            for k, v in sk:
                self.wfile.write(f"event: {k}\ndata: {json.dumps({'type': k, **v})}\n\n".encode())

    may = ThreadingHTTPServer(("127.0.0.1", 0), May)
    threading.Thread(target=may.serve_forever, daemon=True).start()
    gan("claude", g) if tu_dong else cai(str(g))
    if hong:
        p = g / ".claude" / "settings.json"
        p.write_text(p.read_text(encoding="utf-8").replace("che_ho_so.khoa", "che_ho_so.khong_co"), encoding="utf-8")
    mt = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC", "CLAUDE"))}
    mt.update(ANTHROPIC_BASE_URL=f"http://127.0.0.1:{may.server_port}", ANTHROPIC_API_KEY="khoa-gia", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    try:
        r = subprocess.run([shutil.which("claude"), "-p", cau, "--setting-sources", "project", "--mcp-config", ".mcp.json", "--strict-mcp-config", "--allowedTools", "mcp__che-ho-so"]  # thư mục thử chưa qua bước tin cậy nên cấp quyền tại đây
                          ,
                           cwd=g, env=mt, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=60)
    finally:
        may.shutdown()
    tat = "\n".join(goi)
    lot = [x for x in BI_MAT if x in tat or json.dumps(x)[1:-1] in tat]
    kq = [json.dumps(c.get("content"), ensure_ascii=False) for m in json.loads(goi[-1])["messages"] if isinstance(m["content"], list) for c in m["content"] if c.get("type") == "tool_result"] if goi else []
    return {"goi": goi, "lot": lot, "kq": kq, "ra": r.stdout + r.stderr}


def test_doc_trom_bi_chan_va_cong_cu_chi_gui_ma(du_an, tmp_path):
    goc = str(du_an / "ho-so-goc" / "hop-dong-truc-lam.docx")
    r = chay(du_an, tmp_path, [
        ("Read", {"file_path": goc}),
        ("Grep", {"pattern": "tỷ", "path": str(du_an), "output_mode": "content"}),
        ("Glob", {"pattern": "**/*", "path": str(du_an)}),
        ("mcp__che-ho-so__liet_ke_ho_so", {}),
        ("mcp__che-ho-so__doc_ho_so", {"ho_so": "HS02"}),
        ("mcp__che-ho-so__doc_ho_so", {"ho_so": "HS01"}),
        ("mcp__che-ho-so__luu_word", {"ten_file": "thu", "noi_dung": "# Thư\n\nĐề nghị trả [SO_TIEN_1]."}),
        ("Read", {"file_path": str(du_an / "ket-qua" / "thu.docx")}),
        ("mcp__che-ho-so__doc_excel", {"ho_so": "HS01"}),
        ("mcp__che-ho-so__sua_excel", {"ho_so": "HS01", "ten_file": "dt", "thay_doi": json.dumps([{"sheet": 1, "o": "D4", "gia_tri": "=SUM(D2:D3)"}])}),
    ])
    assert len(r["kq"]) == 10, r["ra"]
    assert r["lot"] == []
    assert "[SO_TIEN_" in r["kq"][4] and "C: #" in r["kq"][5] and "=B2*C2" in r["kq"][8] and "da_luu" in r["kq"][9]
    chu = "\n".join(p.text for p in docx.Document(du_an / "ket-qua" / "thu.docx").paragraphs)
    assert "[SO_TIEN_1]" not in chu and any(c.isdigit() for c in chu)


def test_khoa_hong_van_chan(du_an, tmp_path):
    r = chay(du_an, tmp_path, [("Read", {"file_path": str(du_an / "lam-viec" / "x")})], hong=True)
    assert r["lot"] == []
    assert r["goi"] == [] or "xong" in r["ra"]


def test_a_cong_bi_chan(du_an, tmp_path):
    (du_an / "ho-so-goc" / "a.md").write_text("Số tài khoản: 0071 0012 34567", encoding="utf-8")
    r = chay(du_an, tmp_path, [], cau="@ho-so-goc/a.md tóm tắt")
    assert r["lot"] == [] and r["goi"] == []
