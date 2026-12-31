"""Gắn và gỡ hook, công cụ MCP cho Claude Code, Codex, Antigravity. Sao lưu file cài đặt trước khi sửa, không đụng mục của công cụ khác."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

TEN, DAU = "che-ho-so", "che_ho_so.tu_dong"
CONG_CU = ("claude", "codex", "antigravity")


def _may() -> str:
    return Path(sys.executable).as_posix()


def _noi(cong_cu: str, du_an: Path | None) -> tuple[Path, Path]:
    """(file hook, file khai báo MCP). du_an: chỉ gắn cho một dự án thay vì cả máy."""
    nha = Path.home()
    if cong_cu == "claude":
        if du_an:
            return du_an / ".claude" / "settings.json", du_an / ".mcp.json"
        rieng = os.environ.get("CLAUDE_CONFIG_DIR")
        return (Path(rieng) / "settings.json", Path(rieng) / ".claude.json") if rieng else (nha / ".claude" / "settings.json", nha / ".claude.json")
    if cong_cu == "codex":
        g = du_an / ".codex" if du_an else Path(os.environ.get("CODEX_HOME") or nha / ".codex")
        return g / "hooks.json", g / "config.toml"
    g = du_an / ".agents" if du_an else nha / ".gemini" / "config"
    return g / "hooks.json", g / "mcp_config.json"


def _doc(f: Path) -> dict:
    if not f.exists() or not f.read_text(encoding="utf-8-sig").strip():
        return {}
    try:
        d = json.loads(f.read_text(encoding="utf-8-sig"))
        assert isinstance(d, dict)
        return d
    except (ValueError, AssertionError):
        raise ValueError(f"File cài đặt không đúng dạng JSON nên không sửa: {f}") from None


def _luu(f: Path, chu: str) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists():
        if f.read_text(encoding="utf-8-sig") == chu:
            return
        luu = f.parent / "_backup"
        luu.mkdir(exist_ok=True)
        shutil.copy2(f, luu / f"{f.stem}_{time.strftime('%y%m%d-%H%M%S')}{f.suffix}")
    tam = f.with_name(f.name + ".tam")
    tam.write_text(chu, encoding="utf-8")
    os.replace(tam, f)


def _json(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, indent=2) + "\n"


def _bo_hook(d: dict) -> None:
    """Chỉ bỏ đúng hook của công cụ này trong dạng cài đặt của Claude Code và Codex."""
    hooks = d.get("hooks") or {}
    for sk in list(hooks):
        con = []
        for nhom in hooks[sk]:
            giu = [h for h in nhom.get("hooks", []) if DAU not in json.dumps(h)]
            if giu or not nhom.get("hooks"):
                con.append({**nhom, "hooks": giu} if "hooks" in nhom else nhom)
        if con:
            hooks[sk] = con
        else:
            del hooks[sk]
    if "hooks" in d and not hooks:
        del d["hooks"]


def _toml_bo(chu: str) -> str:
    return re.sub(rf"(?ms)^\[mcp_servers\.{TEN}(?:\.[^\]]*)?\]\n.*?(?=^\[|\Z)", "", chu)


def gan(cong_cu: str, du_an: Path | None = None) -> list[Path]:
    f, m = _noi(cong_cu, du_an)
    d, may = _doc(f), _may()
    mcp = {"command": may, "args": ["-m", "che_ho_so.lenh"]}
    if cong_cu == "antigravity":
        # Trên Windows, Antigravity chạy hook qua cmd.exe nên chỉ để một cặp nháy quanh đường dẫn Python.
        d[TEN] = {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": f'"{may}" -m {DAU} antigravity', "timeout": 600}]}]}
    else:
        _bo_hook(d)
        if cong_cu == "claude":
            h = {"type": "command", "command": may, "args": ["-m", DAU, "claude"], "timeout": 600, "onFailure": "block"}
        else:
            h = {"type": "command", "command": f'"{may}" -m {DAU} codex', "timeout": 600}
            if os.name == "nt":
                h["commandWindows"] = f'& "{may}" -m {DAU} codex'
        hooks = d.setdefault("hooks", {})
        hooks.setdefault("PreToolUse", []).append({"matcher": "*", "hooks": [h]})
        hooks.setdefault("UserPromptSubmit", []).append({"hooks": [h]})
    if cong_cu == "codex":
        cu = _toml_bo(m.read_text(encoding="utf-8-sig") if m.exists() else "").rstrip()
        chu = f'{cu}\n\n[mcp_servers.{TEN}]\ncommand = {json.dumps(may)}\nargs = ["-m", "che_ho_so.lenh"]\ntool_timeout_sec = 600\n'.lstrip()
    else:
        k = _doc(m)
        if cong_cu == "antigravity":
            mcp["timeoutSeconds"] = 600
        k.setdefault("mcpServers", {})[TEN] = mcp
        chu = _json(k)
    _luu(m, chu)
    _luu(f, _json(d))
    return [f, m]


def go(cong_cu: str, du_an: Path | None = None) -> list[Path]:
    f, m = _noi(cong_cu, du_an)
    if f.exists():
        d = _doc(f)
        if cong_cu == "antigravity":
            d.pop(TEN, None)
        else:
            _bo_hook(d)
        _luu(f, _json(d))
    if m.exists():
        if cong_cu == "codex":
            _luu(m, _toml_bo(m.read_text(encoding="utf-8-sig")))
        else:
            k = _doc(m)
            (k.get("mcpServers") or {}).pop(TEN, None)
            _luu(m, _json(k))
    return [x for x in (f, m) if x.exists()]
