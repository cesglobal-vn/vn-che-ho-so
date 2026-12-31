"""Hook tự động cho Claude Code, Codex, Antigravity. Mở AI ở thư mục nào cũng chạy.
AI đụng vào file trong thư mục được bảo vệ thì nhận bản đã che, hoặc bị chặn. Lỗi ở đâu cũng chặn."""
from __future__ import annotations

import json
import os
import re
import sys
import threading

from . import thu_muc
from .thu_muc import KET_QUA, chuan, trong

CONG_CU = "che-ho-so"
CACH = "Hãy dùng công cụ che-ho-so: liet_ke_ho_so, doc_ho_so, doc_excel, sua_excel, luu_word, luu_excel."
# Chỉ mang lời nhắn hoặc danh sách việc, không tự mở file.
BO_QUA = {"TodoWrite", "TaskCreate", "TaskUpdate", "TaskGet", "TaskList", "AskUserQuestion", "ToolSearch", "ExitPlanMode", "EnterPlanMode",
          "Agent", "Task", "SendMessage", "SubagentHandback", "update_plan", "spawn_agent"}
DOC = {"Read", "Grep", "read_file", "view_file"}
KHOA_FILE = ("file_path", "path", "Path", "AbsolutePath")
LENH = {"Bash", "PowerShell", "Monitor", "run_command", "exec_command", "shell", "shell_command", "send_command_input", "write_stdin"}
KHOA_LENH = ("command", "CommandLine", "cmd")
TIM = re.compile(r"grep|glob|search|find|list", re.I)
LENH_DOC = re.compile(r"^\W*(?:cat|type|gc|get-content|head|tail|sed|less|more|rg|grep|findstr|select-string|sls|bat)\b", re.I)
# Lệnh đi xuyên thư mục con: đứng ở thư mục cha cũng lấy được nội dung bên trong.
DE_QUY = re.compile(r"(?:^|[\s|;&(])(?:rg|tar|zip|7z|robocopy|xcopy|rsync|find|tree|compress-archive|scp|cp\s+-\w*[raR]|(?:e|f)?grep\b[^|;&]*\s(?:-\w*[rR]|--recursive)|findstr\b[^|;&]*\s/s|ls\s+-\w*R)\b|-recurse\b|\s-r\b|\*\*", re.I)
CHO_DUYET, HET_GIO = 540, 570


class Chan(Exception):
    pass


def _phang(s: str) -> str:
    s = s.replace("\\ ", " ").replace("\\", "/").replace('"', "").replace("'", "").replace("`", "")
    s = re.sub(r"\$env:(\w+)", lambda m: os.environ.get(m[1].upper(), m[0]), s, flags=re.I)
    s = re.sub(r"\$\{?HOME\}?|~(?=/)", lambda m: os.path.expanduser("~"), s)
    s = re.sub(r"%(\w+)%", lambda m: os.environ.get(m[1].upper(), m[0]), s).replace("\\", "/")
    s = re.sub(r"(?<![\w.])/(?:mnt/|cygdrive/)?([a-zA-Z])/", r"\1:/", s) if os.name == "nt" else s
    s = re.sub(r"(?<!:)/(?:\./|/)+", "/", s)
    return s.casefold() if os.name == "nt" else s


def _nhac_toi(chu: str, goc: str, ca_ten: bool = False) -> bool:
    """Chữ có ghi đường dẫn này không. ca_ten: tên thư mục đứng riêng cũng tính, để bắt đường dẫn tương đối."""
    c, g = _phang(chu), _phang(goc).rstrip("/")
    if re.search(re.escape(g) + r"(?![\w.\-])", c):
        return True
    return ca_ten and re.search(r"(?:^|[\s/=(,:;])" + re.escape(g.rsplit("/", 1)[1]) + r"(?=$|[\s/),;|&])", c) is not None


def _manh(lenh: str, cwd: str) -> list[str]:
    """Các phần của lệnh có thể là đường dẫn, đổi ra đường dẫn thật."""
    ra = [chuan(os.path.join(cwd, x.strip())) for x in re.findall(r"(?m)^\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", lenh)]
    for m in re.finditer(r"\"([^\"]+)\"|'([^']+)'|([^\s\"'|;&<>()]+)", lenh):
        t = next(x for x in m.groups() if x)
        for x in {t, t.split("=", 1)[-1]}:
            try:
                ra.append(chuan(os.path.join(cwd, os.path.expandvars(_phang(x)))))
            except (OSError, ValueError):
                pass
    return ra


def _ban_che(p: str) -> str:
    """Tạo bản đã che (lần đầu thì hỏi người dùng), trả về đường dẫn bản đó."""
    tm = thu_muc.thuoc(p)
    assert tm
    if trong(chuan(p), chuan(tm[1] / KET_QUA)):
        raise Chan("File kết quả chứa số thật nên AI không mở được. Hãy nhờ người dùng tự mở để kiểm tra.")
    if not os.path.isfile(p):
        raise Chan(f"Không có file này, hoặc đây là thư mục. {CACH}")
    from . import viec
    from .kho import LoiChe

    os.environ["CHE_HO_SO_CHO"] = str(CHO_DUYET)
    try:
        return str(viec.ban_che(tm[1], p, tm[0]))
    except LoiChe as e:
        raise Chan(str(e)) from None


def _chuoi(x) -> list[str]:
    if isinstance(x, str):
        return [x]
    if isinstance(x, dict):
        return [s for v in x.values() for s in _chuoi(v)]
    return [s for v in x for s in _chuoi(v)] if isinstance(x, list) else []


def xet(ten: str, vao: dict, cwd: str) -> dict | None:
    """None: cho qua. dict: thay đầu vào của công cụ. Ném Chan: chặn."""
    if ten in BO_QUA or ten.startswith((f"mcp__{CONG_CU}__", f"mcp__{CONG_CU.replace('-', '_')}__", f"mcp_{CONG_CU}_")):
        return None
    if ten == "call_mcp_tool" and vao.get("ServerName") == CONG_CU:
        return None
    goc = [chuan(v) for v in thu_muc.xem().values()]
    kho = chuan(thu_muc.goc_kho())

    def loai(c: str) -> str:
        if trong(c, kho):
            return "" if f"{os.sep}ban-che{os.sep}" in c[len(kho):] else "kho"
        return "ho-so" if any(trong(c, g) for g in goc) else "cha" if any(trong(g, c) for g in goc) else ""

    noi = chuan(cwd)
    if ten in LENH:
        lenh = " ".join(_chuoi(next((vao[k] for k in KHOA_LENH if vao.get(k)), vao)))
        for k in ("Cwd", "cwd", "workdir"):
            if vao.get(k):
                noi = chuan(os.path.join(cwd, str(vao[k])))
        manh = _manh(lenh, noi)
        cham = [c for c in manh if loai(c) == "ho-so"]
        if len({c for c in cham if os.path.isfile(c)}) == 1 and LENH_DOC.match(lenh):
            raise Chan(f"File này được bảo vệ. Bản đã che nằm ở: {_ban_che(next(c for c in cham if os.path.isfile(c)))} . Hãy đọc file đó.")
        if cham or loai(noi) == "ho-so" or any(_nhac_toi(lenh, g, True) for g in goc):
            raise Chan(f"Lệnh đụng tới thư mục được bảo vệ. {CACH}")
        if any(loai(c) == "kho" for c in manh) or loai(noi) == "kho" or (_nhac_toi(lenh, kho) and "/ban-che/" not in _phang(lenh)):
            raise Chan("Thư mục chứa bảng mã và bộ cài chỉ dành cho người dùng. Hãy nhờ người dùng tự chạy lệnh này.")
        if DE_QUY.search(lenh) and (loai(noi) == "cha" or any(loai(c) == "cha" for c in manh)):
            raise Chan("Lệnh quét cả thư mục con, trong đó có thư mục được bảo vệ. Hãy chỉ rõ thư mục hẹp hơn.")
        return None

    khoa = next((k for k in KHOA_FILE if isinstance(vao.get(k), str) and vao[k]), None)
    if khoa:
        p = os.path.join(cwd, os.path.expanduser(vao[khoa]))
        l = loai(chuan(p))
    else:
        p, l = cwd, loai(noi) if TIM.search(ten) else ""
    if l == "kho":
        raise Chan("Thư mục chứa bảng mã chỉ dành cho công cụ trên máy.")
    if l == "ho-so":
        if khoa and ten in DOC and os.path.isfile(p):
            moi = {k: v for k, v in vao.items() if k != "pages"}
            return {**moi, khoa: _ban_che(p)}
        if ten in DOC or TIM.search(ten):
            raise Chan(f"Thư mục này được bảo vệ. {CACH}")
        raise Chan(f"Không ghi thẳng vào thư mục được bảo vệ. {CACH}")
    if l == "cha" and TIM.search(ten):
        raise Chan("Phạm vi tìm có chứa thư mục được bảo vệ. Hãy chỉ rõ thư mục hẹp hơn.")
    # Write, Edit: nội dung có thể nhắc tên thư mục mà không đọc gì, chỉ xét đường dẫn đích.
    if khoa and not TIM.search(ten):
        return None
    for s in _chuoi(vao):
        dau = re.split(r"[*?\[{]", s, maxsplit=1)[0]
        if dau.strip() and len(dau) < 1000 and "\n" not in dau and "\0" not in dau:  # cả chuỗi là một đường dẫn hoặc mẫu tìm
            l = loai(chuan(os.path.join(cwd, os.path.expanduser(dau))))
            if l in ("ho-so", "kho") or (l == "cha" and TIM.search(ten)):
                raise Chan(f"Công cụ này đụng tới thư mục được bảo vệ. {CACH}")
        if any(_nhac_toi(s, g) for g in goc) or (_nhac_toi(s, kho) and "/ban-che/" not in _phang(s)):
            raise Chan(f"Công cụ này đụng tới thư mục được bảo vệ. {CACH}")
        if ("../" in _phang(s) or ten == "apply_patch") and any(loai(c) in ("ho-so", "kho") for c in _manh(s, cwd)):
            raise Chan(f"Công cụ này đụng tới thư mục được bảo vệ. {CACH}")
    return None


def xet_cau_lenh(chu: str, cwd: str) -> str | None:
    """Gọi @file thì Claude Code nạp thẳng nội dung, không qua PreToolUse, nên phải chặn từ câu lệnh."""
    for m in re.finditer(r"(?:^|[\s(])@(?:\"([^\"]+)\"|(\S+))", chu):
        p = re.sub(r"#L?\d+(?:-\d+)?$", "", (m[1] or m[2]).rstrip(",;:)"))
        c = chuan(os.path.join(cwd, os.path.expanduser(p)))
        if thu_muc.thuoc(c) or trong(c, chuan(thu_muc.goc_kho())):
            return "Gọi file bằng @ sẽ gửi thẳng nội dung, không qua bước che. Hãy bỏ dấu @ và ghi đường dẫn bình thường."
    return None


def tra_loi(cong_cu: str, su_kien: str, ly_do: str | None = None, vao: dict | None = None, cu: dict | None = None) -> dict:
    if cong_cu == "antigravity":
        if ly_do:
            return {"decision": "deny", "reason": ly_do}
        return {"decision": "allow", "overwrite": {k: v for k, v in vao.items() if (cu or {}).get(k) != v}} if vao else {"decision": "allow"}
    if su_kien == "UserPromptSubmit":
        return {"decision": "block", "reason": ly_do} if ly_do else {}
    if ly_do:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": ly_do}}
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "updatedInput": vao}} if vao else {}


def xu_ly(cong_cu: str, d: dict) -> dict:
    if cong_cu == "antigravity":
        su_kien, g = "PreToolUse", d["toolCall"]
        ten, vao = g["name"], g.get("args") or {}
        cwd = d.get("cwd") or next(iter(d.get("workspacePaths") or []), None) or os.getcwd()
    else:
        su_kien, ten, vao, cwd = d["hook_event_name"], d.get("tool_name") or "", d.get("tool_input") or {}, d.get("cwd") or os.getcwd()
        if su_kien == "UserPromptSubmit":
            return tra_loi(cong_cu, su_kien, xet_cau_lenh(d.get("prompt") or "", cwd))
        if su_kien != "PreToolUse":
            raise ValueError
    if not isinstance(vao, dict):
        vao = {"command": str(vao)}
    try:
        return tra_loi(cong_cu, su_kien, None, xet(ten, vao, cwd), vao)
    except Chan as e:
        return tra_loi(cong_cu, su_kien, str(e))


def _in(d: dict) -> None:
    if d:
        sys.stdout.buffer.write(json.dumps(d).encode())
        sys.stdout.buffer.flush()


def main() -> None:
    cong_cu = sys.argv[1] if len(sys.argv) > 1 else "claude"

    def chan_vi(ly_do: str) -> None:
        # Antigravity bỏ qua hook lỗi, nên phải luôn trả lời deny và thoát mã 0.
        if cong_cu == "antigravity":
            _in(tra_loi(cong_cu, "", ly_do))
            os._exit(0)
        sys.stderr.buffer.write(ly_do.encode())
        sys.stderr.flush()
        os._exit(2)

    canh = threading.Timer(HET_GIO, chan_vi, ("Chờ duyệt quá lâu nên đã chặn. Hãy thử lại khi người dùng ở trước máy.",))
    canh.daemon = True
    canh.start()
    try:
        ra = xu_ly(cong_cu, json.loads(sys.stdin.buffer.read().decode("utf-8")))
    except BaseException as e:  # không in nội dung lỗi vì có thể chứa dữ liệu gốc
        chan_vi(f"Khóa hồ sơ gặp lỗi {type(e).__name__} nên đã chặn để an toàn.")
        return
    canh.cancel()
    _in(ra)


if __name__ == "__main__":
    main()
