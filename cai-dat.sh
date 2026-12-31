#!/bin/sh
# Cài CES DocShield trên macOS cho Claude Code, Codex, Antigravity. Chưa thử trên máy Mac thật.
set -eu
DU_AN="${1:-$HOME/ho-so-an-toan}"
NOI="$HOME/.che-ho-so"
NGUON="${NGUON:-https://github.com/cesglobal-vn/ces-docshield/archive/refs/heads/main.zip}"
UV="$(command -v uv || true)"
[ -n "$UV" ] || UV="$HOME/.local/bin/uv"
[ -x "$UV" ] || curl -LsSf https://astral.sh/uv/install.sh | sh
export UV_PYTHON_INSTALL_DIR="$NOI/python" PYTHONUTF8=1
PY="$NOI/app/bin/python"
[ -x "$PY" ] || "$UV" venv -q --managed-python --python 3.12 "$NOI/app"
"$UV" pip install -q --python "$PY" --reinstall-package che-ho-so "che-ho-so[model] @ $NGUON"
"$PY" -m che_ho_so.lenh tai-ocr || echo "Chưa tải được bộ đọc chữ, chưa đọc được file scan."
"$PY" -m che_ho_so.lenh tai-model || echo "Chưa tải được model, công cụ vẫn dùng được bằng quy tắc."
[ -f "$DU_AN/.mcp.json" ] || "$PY" -m che_ho_so.lenh cai "$DU_AN"
"$PY" -m che_ho_so.lenh kiem-tra "$DU_AN"
if [ -n "${BAO_VE:-}" ]; then
  "$PY" -m che_ho_so.lenh them "$BAO_VE"
  "$PY" -m che_ho_so.lenh gan-hook
fi
