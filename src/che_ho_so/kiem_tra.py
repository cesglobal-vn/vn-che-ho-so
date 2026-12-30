"""Lệnh kiem-tra: chạy thử từng phần trên máy người dùng, báo bằng lời dễ hiểu."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

MAU = "Số hợp đồng: 88/2026/HĐTC, giá trị 12.500.000.000 đồng. Dự kỳ: Phan Minh Tưởng Tượng, Đỗ Giả."


def _hook(cai: dict, du_an: Path, su_kien: str, vao: dict) -> dict:
    h = cai["hooks"][su_kien][0]["hooks"][0]
    r = subprocess.run([h["command"], *h["args"]], input=json.dumps({"hook_event_name": su_kien, "cwd": str(du_an), **vao}).encode(), capture_output=True, timeout=30)
    if r.returncode != 0:
        raise RuntimeError
    return json.loads(r.stdout) if r.stdout.strip() else {}


def _khoa(du_an: Path) -> None:
    cai = json.loads((du_an / ".claude" / "settings.json").read_text(encoding="utf-8"))
    chan = _hook(cai, du_an, "PreToolUse", {"tool_name": "Read", "tool_input": {"file_path": str(du_an / "ho-so-goc" / "a.docx")}})
    assert chan["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert _hook(cai, du_an, "PreToolUse", {"tool_name": "mcp__che-ho-so__liet_ke_ho_so", "tool_input": {}}) == {}
    assert _hook(cai, du_an, "UserPromptSubmit", {"prompt": "@ho-so-goc/a.docx"})["decision"] == "block"


def _che() -> None:
    from .kho import che, khoi_phuc, tim_het

    b = {"ma": {}, "khong_che": []}
    ra = che(MAU, tim_het(MAU, b), b)
    assert "12.500" not in ra and "88/2026" not in ra and khoi_phuc(ra, b) == MAU


def _cua_so() -> None:
    import tkinter

    g = tkinter.Tk()
    g.withdraw()
    g.destroy()


def _server(du_an: Path) -> None:
    m = json.loads((du_an / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["che-ho-so"]
    assert Path(m["command"]).is_file()
    assert subprocess.run([m["command"], "-c", "import che_ho_so.server, docx, openpyxl, pypdfium2"], capture_output=True, timeout=60).returncode == 0


def _model() -> bool:
    from . import mo_hinh

    if not mo_hinh.co_san():
        return False
    ra, _ = mo_hinh.mo().communicate(MAU.encode(), timeout=120)
    return any("Đỗ Giả" in x["gia_tri"] for x in json.loads(ra))


def _ocr() -> bool:
    from PIL import Image, ImageDraw, ImageFont

    from . import ocr

    if not ocr.co_san():
        return False
    a = Image.new("RGB", (1400, 300), "white")
    ImageDraw.Draw(a).text((60, 100), "HD 88/2026", font=ImageFont.load_default(72), fill="black")
    return "88/2026" in ocr.doc_anh([(a, 300)])[0]["chu"]


def chay(du_an: Path) -> int:
    dat = True
    for ten, f in (("Che và trả lại số thật", _che), ("Khóa hồ sơ gốc", lambda: _khoa(du_an)), ("Công cụ cho Claude", lambda: _server(du_an)), ("Cửa sổ duyệt", _cua_so)):
        try:
            f()
            print(f"[ĐẠT] {ten}")
        except Exception as e:
            dat = False
            print(f"[LỖI] {ten} ({type(e).__name__})")
    try:
        co = _model()
    except Exception:
        co = False
    try:
        doc = _ocr()
    except Exception:
        doc = False
    print("[ĐẠT] Đọc file scan" if doc else "[BỎ QUA] Chưa đọc được file scan, các loại file khác vẫn dùng được.")
    print("[ĐẠT] Model tìm thêm" if co else "[BỎ QUA] Model tìm thêm chưa có hoặc không chạy được, công cụ chỉ dùng quy tắc.")
    if dat:
        print(f"\nDùng được. Bỏ hồ sơ vào {du_an / 'ho-so-goc'}\nMở phiên MỚI trong Claude Code tại thư mục {du_an}, đồng ý tin cậy thư mục và bật che-ho-so.")
    else:
        print("\nCHƯA DÙNG ĐƯỢC. Đừng bỏ hồ sơ thật vào thư mục này.")
    return 0 if dat else 1


def main(thu_muc: str) -> None:
    sys.exit(chay(Path(thu_muc).resolve()))
