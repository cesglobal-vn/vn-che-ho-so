"""Danh sách thư mục được bảo vệ ở mọi nơi trên máy. Chỉ dùng thư viện chuẩn vì hook nạp file này ở mỗi lần gọi công cụ."""
from __future__ import annotations

import json
import os
from pathlib import Path

KET_QUA = "ket-qua"


def goc_kho() -> Path:
    return Path(os.environ.get("CHE_HO_SO_KHO") or Path.home() / ".che-ho-so")


def chuan(p: str | Path) -> str:
    """Đường dẫn thật, đã gỡ đường tắt, tên ngắn 8.3 và khác biệt hoa thường."""
    s = os.path.normcase(os.path.realpath(os.path.expanduser(str(p))))
    return s[4:] if s.startswith("\\\\?\\") and s[5:6] == ":" else s


def trong(p: str, goc: str) -> bool:
    return p == goc or p.startswith(goc.rstrip(os.sep) + os.sep)


def xem() -> dict[str, str]:
    """{'TM1': đường dẫn}. File hỏng thì báo lỗi để hook chặn, không coi như chưa bảo vệ gì."""
    f = goc_kho() / "thu-muc.json"
    if not f.exists():
        return {}
    d = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(d, dict) or not all(isinstance(v, str) and v for v in d.values()):
        raise ValueError
    return d


def _ghi(d: dict[str, str]) -> None:
    f = goc_kho() / "thu-muc.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    tam = f.with_suffix(".tam")
    tam.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tam, f)


def them(duong: str) -> str:
    p = Path(duong).expanduser().resolve()
    if not p.is_dir():
        raise ValueError("Không có thư mục này.")
    c = chuan(p)
    if p.parent == p or trong(chuan(Path.home()), c) or trong(chuan(goc_kho()), c):
        raise ValueError("Thư mục quá rộng. Hãy chọn đúng thư mục chứa hồ sơ, không chọn cả ổ đĩa hay thư mục người dùng.")
    d = xem()
    for k, v in d.items():
        if trong(c, chuan(v)):
            return k
        if trong(chuan(v), c):
            raise ValueError(f"Bên trong đã có {k} đang được bảo vệ. Hãy bỏ {k} trước.")
    k = f"TM{1 + max((int(x[2:]) for x in d), default=0)}"
    _ghi({**d, k: str(p)})
    return k


def bo(ma_hoac_duong: str) -> str:
    d = xem()
    for k, v in d.items():
        if k == ma_hoac_duong.upper() or chuan(v) == chuan(ma_hoac_duong):
            _ghi({a: b for a, b in d.items() if a != k})
            return k
    raise ValueError("Thư mục này chưa được bảo vệ.")


def thuoc(p: str | Path) -> tuple[str, Path] | None:
    c = chuan(p)
    for k, v in xem().items():
        if trong(c, chuan(v)):
            return k, Path(v)
    return None
