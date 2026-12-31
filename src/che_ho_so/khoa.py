"""Hook của Claude Code. Mặc định chặn, chỉ cho qua công cụ che hồ sơ và file trong thư mục lam-viec.
Hỏng ở đâu cũng thoát mã 2, tức là chặn."""
from __future__ import annotations

import json
import os
import re
import sys

LAM_VIEC = "lam-viec"
CHO_QUA = {"TodoWrite", "TaskCreate", "TaskUpdate", "TaskGet", "TaskList", "AskUserQuestion", "ToolSearch", "ExitPlanMode",
           "EnterPlanMode", "Agent", "Task", "SubagentHandback"}
FILE = {"Read": "file_path", "Write": "file_path", "Edit": "file_path", "NotebookEdit": "notebook_path", "Grep": "path", "Glob": "path"}
CACH = "Hãy dùng công cụ che-ho-so: liet_ke_ho_so, doc_ho_so, doc_excel, sua_excel, luu_word, luu_excel."


def ly_do_chan(d: dict, du_an: str) -> str | None:
    ten, vao = d.get("tool_name") or "", d.get("tool_input") or {}
    if ten.startswith("mcp__che-ho-so__") or ten in CHO_QUA:
        return None
    if ten in FILE:
        p = vao.get(FILE[ten])
        if not p:
            return f"{ten} phải ghi rõ đường dẫn trong thư mục {LAM_VIEC}. {CACH}"
        if ten == "Glob" and ".." in str(vao.get("pattern", "")):
            return "Mẫu tìm không được đi ra ngoài thư mục làm việc."
        if ten == "Glob" and re.match(r"^(?:[A-Za-z]:|[\\/~])", str(vao.get("pattern", ""))):
            return "Mẫu tìm không được là đường dẫn tuyệt đối."
        # realpath để đường tắt (symlink, junction) trong lam-viec không dẫn ra hồ sơ gốc
        that = os.path.normcase(os.path.realpath(os.path.join(d.get("cwd") or du_an, os.path.expanduser(str(p)))))
        cho = os.path.normcase(os.path.realpath(os.path.join(du_an, LAM_VIEC)))
        if that == cho or that.startswith(cho + os.sep):
            return None
        return f"Dự án này chỉ cho mở trực tiếp file trong {LAM_VIEC}. {CACH}"
    return f"Dự án này khóa công cụ {ten[:60]} để hồ sơ gốc không bị đọc thẳng. {CACH}"


def ly_do_chan_cau_lenh(d: dict, du_an: str) -> str | None:
    from pathlib import Path

    from .kho import Kho, tim_het

    chu = d.get("prompt") or ""
    if d.get("attachments"):
        return "File đính kèm đi thẳng tới Claude, không qua bước che. Hãy bỏ file vào thư mục ho-so-goc rồi nhờ Claude đọc."
    if re.search(r'(?:^|[\s("\'])@["\'\w./\\~]', chu):
        return "Gọi file bằng @ sẽ gửi thẳng nội dung, không qua bước che. Hãy viết: Đọc hồ sơ ..."
    if tim_het(chu, Kho(Path(du_an)).xem(), chi_so=True):
        return "Câu lệnh có số liệu hoặc tên cần che. Hãy bỏ phần đó, gọi hồ sơ bằng mã HS01 hoặc vài từ trong tên file."
    return None


def main() -> None:
    try:
        d = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        du_an = os.environ.get("CLAUDE_PROJECT_DIR") or d["cwd"]
        su_kien = d["hook_event_name"]
        if su_kien == "PreToolUse":
            ly_do = ly_do_chan(d, du_an)
            if ly_do:
                ra = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": ly_do}}
                sys.stdout.buffer.write(json.dumps(ra).encode())
        elif su_kien == "UserPromptSubmit":
            ly_do = ly_do_chan_cau_lenh(d, du_an)
            if ly_do:
                ra = {"decision": "block", "reason": ly_do, "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "suppressOriginalPrompt": True}}
                sys.stdout.buffer.write(json.dumps(ra).encode())
        else:
            raise ValueError
    except Exception as e:
        sys.stderr.buffer.write(f"Khóa hồ sơ gặp lỗi {type(e).__name__} nên đã chặn để an toàn.".encode())
        sys.exit(2)


if __name__ == "__main__":
    main()
