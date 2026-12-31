"""Lệnh: che-ho-so (chạy MCP server) và che-ho-so cai <thư mục> (tạo dự án có khóa)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .viec import GOC, KET_QUA, LAM_VIEC

HUONG_DAN = f"""# Dự án có che hồ sơ

- Hồ sơ gốc ở `{GOC}/` bị khóa. Đọc bằng công cụ `doc_ho_so`, không dùng Read, Bash hay PowerShell.
- Nội dung đọc được có mã như `[SO_TIEN_1]`. Giữ nguyên mã, không đoán và không hỏi giá trị thật.
- Lưu kết quả bằng `luu_word` hoặc `luu_excel`; công cụ tự trả số thật vào file trong `{KET_QUA}/`.
- Excel: số tiền hiện là `#`. Đọc bằng `doc_excel`, viết công thức theo địa chỉ ô rồi gọi `sua_excel`; file gốc giữ nguyên.
- Cần tính tiền từ Word, PDF: viết công thức Excel, ví dụ `=[SO_TIEN_1]*0.2`. Không tự tính từ mã.
- File nháp không chứa thông tin thật đặt ở `{LAM_VIEC}/`.
"""


def cai(thu_muc: str) -> None:
    g = Path(thu_muc).resolve()
    dung = [p for p in (g / ".claude" / "settings.json", g / ".mcp.json", g / "CLAUDE.md") if p.exists()]
    if dung:
        sys.exit("Đã có sẵn: " + ", ".join(p.name for p in dung) + ". Hãy chọn thư mục mới để không ghi đè cài đặt của anh chị.")
    for t in (GOC, KET_QUA, LAM_VIEC, ".claude"):
        (g / t).mkdir(parents=True, exist_ok=True)
    may = Path(sys.executable).as_posix()
    hook = [{"hooks": [{"type": "command", "command": may, "args": ["-m", "che_ho_so.khoa"], "timeout": 20, "onFailure": "block"}]}]
    cai_dat = {
        "enabledMcpjsonServers": ["che-ho-so"],
        "permissions": {
            "allow": ["mcp__che-ho-so__liet_ke_ho_so", "mcp__che-ho-so__doc_ho_so", "mcp__che-ho-so__doc_excel", "mcp__che-ho-so__sua_excel", "mcp__che-ho-so__luu_word", "mcp__che-ho-so__luu_excel"],
            "deny": ["Bash", "PowerShell", "Monitor", "WebFetch", f"Read(./{GOC}/**)", f"Read(./{KET_QUA}/**)", "Read(~/.che-ho-so/**)"],
        },
        "hooks": {"PreToolUse": [{"matcher": "*", **hook[0]}], "UserPromptSubmit": hook},
    }
    mcp = {"mcpServers": {"che-ho-so": {"command": may, "args": ["-m", "che_ho_so.lenh"], "env": {"CHE_HO_SO_DU_AN": g.as_posix()}}}}
    (g / ".claude" / "settings.json").write_text(json.dumps(cai_dat, indent=2), encoding="utf-8")
    (g / ".mcp.json").write_text(json.dumps(mcp, indent=2), encoding="utf-8")
    (g / "CLAUDE.md").write_text(HUONG_DAN, encoding="utf-8")
    print(f"Xong. Bỏ hồ sơ vào {g / GOC}, rồi mở thư mục {g} bằng Claude Code.")


def _tu_dong(lenh: str, doi: list[str]) -> None:
    from . import gan, thu_muc

    try:
        if lenh == "them":
            print(f"Đã bảo vệ {thu_muc.them(doi[0])}. Hãy chắc rằng đã gắn hook: che-ho-so gan-hook")
        elif lenh == "bo":
            print(f"Đã thôi bảo vệ {thu_muc.bo(doi[0])}. Hồ sơ và bảng mã giữ nguyên.")
        elif lenh == "ds":
            print("\n".join(f"{k}  {v}" for k, v in thu_muc.xem().items()) or "Chưa có thư mục nào được bảo vệ.")
        else:
            du_an = None
            if "--du-an" in doi:
                i = doi.index("--du-an")
                du_an = Path(doi[i + 1]).resolve()
                doi = doi[:i] + doi[i + 2 :]
            chon = doi or [c for c in gan.CONG_CU if gan._noi(c, None)[0].parent.is_dir()]
            if la := [c for c in chon if c not in gan.CONG_CU]:
                raise ValueError(f"Không biết {la[0]}. Chọn trong: {', '.join(gan.CONG_CU)}")
            if not chon:
                raise ValueError("Không thấy công cụ AI nào trên máy. Ghi rõ tên: " + ", ".join(gan.CONG_CU))
            for c in chon:
                for f in (gan.gan if lenh == "gan-hook" else gan.go)(c, du_an):
                    print(f"[{'ĐÃ GẮN' if lenh == 'gan-hook' else 'ĐÃ GỠ'}] {c}: {f}")
            print("Bản cài đặt cũ nằm trong _backup cạnh từng file. Hãy mở phiên mới.")
            if lenh == "gan-hook" and "codex" in chon:
                print("Codex: gõ /hooks trong phiên mới và đồng ý tin cậy hook che-ho-so, nếu không hook sẽ không chạy.")
    except (ValueError, IndexError) as e:
        sys.exit(f"Lỗi: {e}" if str(e) and not isinstance(e, IndexError) else "Thiếu thư mục.")


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in ("them", "bo", "ds", "gan-hook", "go-hook"):
        return _tu_dong(sys.argv[1], sys.argv[2:])
    if len(sys.argv) == 3 and sys.argv[1] == "cai":
        cai(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "kiem-tra":
        from .kiem_tra import main as kiem

        kiem(sys.argv[2])
    elif sys.argv[1:] == ["tai-ocr"]:
        from .ocr import tai as tai_ocr

        tai_ocr()
    elif sys.argv[1:] == ["tai-model"]:
        from .mo_hinh import tai

        tai()
    elif len(sys.argv) == 1:
        from .server import main as chay

        chay()
    else:
        sys.exit("Cách dùng: che-ho-so them|bo <thư mục> | che-ho-so ds | che-ho-so gan-hook|go-hook [claude codex antigravity] [--du-an <thư mục>] | che-ho-so cai <thư mục dự án> | che-ho-so kiem-tra <thư mục dự án> | che-ho-so tai-ocr | che-ho-so tai-model")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
