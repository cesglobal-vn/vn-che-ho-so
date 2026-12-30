"""Bảng đối chiếu mã và giá trị thật. Nằm ngoài thư mục dự án, chỉ công cụ trên máy đọc."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import time
from pathlib import Path

from .nhan_dien import Doan, gop, mau_gia_tri, tim

MA = re.compile(r"\[([A-Z][A-Z_]*_\d+)\]")


class LoiChe(Exception):
    """Lỗi có nội dung an toàn: không bao giờ chứa dữ liệu gốc."""


def goc_kho() -> Path:
    return Path(os.environ.get("CHE_HO_SO_KHO") or Path.home() / ".che-ho-so")


def _khoa_gia_tri(v: str) -> str:
    v = " ".join(v.split())
    so = re.sub(r"[ .,\-]", "", v)
    return so if so.isdigit() and len(so) >= 6 else v.casefold()


class Kho:
    def __init__(self, du_an: Path):
        ten = hashlib.sha256(os.path.normcase(str(du_an.resolve())).encode()).hexdigest()[:16]
        self.thu_muc = goc_kho() / ten
        self.thu_muc.mkdir(parents=True, exist_ok=True)
        self.file = self.thu_muc / "bang-ma.json"
        self.du_an = du_an

    @contextlib.contextmanager
    def mo(self):
        """Mở bảng để đọc và ghi. Khóa file để hai tác vụ cùng lúc không cấp trùng mã."""
        khoa = self.thu_muc / "dang-ghi.lock"
        het = time.time() + 15
        while True:
            try:
                os.close(os.open(khoa, os.O_CREAT | os.O_EXCL))
                break
            except (FileExistsError, PermissionError):
                with contextlib.suppress(OSError):
                    if time.time() - khoa.stat().st_mtime > 60:
                        khoa.unlink()
                        continue
                if time.time() > het:
                    raise LoiChe("Bảng mã đang bận, hãy thử lại.")
                time.sleep(0.05)
        try:
            b = self._doc()
            yield b
            tam = self.file.with_suffix(".tam")
            tam.write_text(json.dumps(b, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tam, self.file)
        finally:
            with contextlib.suppress(OSError):
                khoa.unlink()

    def _doc(self) -> dict:
        if not self.file.exists():
            return {"du_an": str(self.du_an), "ma": {}, "khong_che": [], "da_duyet": {}, "ho_so": {}}
        try:
            return json.loads(self.file.read_text(encoding="utf-8"))
        except ValueError as e:
            raise LoiChe("Bảng mã bị hỏng nên công cụ dừng lại, không gửi nội dung nào.") from e

    def xem(self) -> dict:
        return self._doc()


def ma_cua(b: dict, loai: str, gia_tri: str) -> str:
    k = _khoa_gia_tri(gia_tri)
    for m, v in b["ma"].items():
        if _khoa_gia_tri(v) == k:
            return f"[{m}]"
    n = 1 + max((int(m.rsplit("_", 1)[1]) for m in b["ma"] if m.rsplit("_", 1)[0] == loai), default=0)
    b["ma"][f"{loai}_{n}"] = " ".join(gia_tri.split())
    return f"[{loai}_{n}]"


def tim_het(chu: str, b: dict, chi_so: bool = False, quet: bool = False) -> list[Doan]:
    """Quy tắc cộng với mọi giá trị đã duyệt trước đó, trừ chỗ người dùng nói không cần che."""
    ds = tim(chu, chi_so, quet)
    for m, v in b["ma"].items():
        loai = m.rsplit("_", 1)[0]
        ds += [Doan(*x.span(), loai) for x in mau_gia_tri(v).finditer(chu)]
    bo = {_khoa_gia_tri(v) for v in b["khong_che"]}
    return gop([d for d in ds if _khoa_gia_tri(chu[d.dau : d.cuoi]) not in bo])


def che(chu: str, ds: list[Doan], b: dict) -> str:
    # Chữ có sẵn dạng [ABC_1] trong hồ sơ sẽ bị hiểu nhầm là mã khi khôi phục.
    if MA.search(chu):
        raise LoiChe("Hồ sơ có sẵn chữ trùng dạng mã, ví dụ [ABC_1]. Hãy sửa hồ sơ rồi thử lại.")
    ra, vt = [], 0
    for d in ds:
        ra += [chu[vt : d.dau], ma_cua(b, d.loai, chu[d.dau : d.cuoi])]
        vt = d.cuoi
    ra.append(chu[vt:])
    xong = "".join(ra)
    kiem_tra(xong, b)
    return xong


def kiem_tra(da_che: str, b: dict) -> None:
    """Quét lại lần cuối: còn bất kỳ giá trị nào trong bảng mã thì dừng."""
    tron = MA.sub("\u0000", da_che)
    bo = {_khoa_gia_tri(v) for v in b["khong_che"]}
    for m, v in b["ma"].items():
        if _khoa_gia_tri(v) not in bo and mau_gia_tri(v).search(tron):
            raise LoiChe(f"Kiểm tra lần cuối còn sót giá trị của mã [{m}], công cụ không gửi nội dung.")


def khoi_phuc(chu: str, b: dict) -> str:
    la = sorted({m for m in MA.findall(chu) if m not in b["ma"]})
    if la:
        raise LoiChe("Có mã không tồn tại trong bảng: " + ", ".join(f"[{m}]" for m in la) + ". Hãy dùng đúng mã trong hồ sơ.")
    return MA.sub(lambda m: b["ma"][m.group(1)], chu)


def thanh_so(v: str) -> int | float | None:
    """'12.500.000.000 đồng' hoặc '3,2 tỷ' thành số để Excel tính được."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)*)\s*(tỷ|tỉ|triệu|nghìn|ngàn)?\s*(?:đ|đồng|VNĐ|VND)?\s*", v, re.I)
    if not m:
        return None
    s, dv = m.group(1), (m.group(2) or "").lower()
    if re.fullmatch(r"\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*", s) and not dv:
        so: float = int(re.sub(r"[.,]", "", s))
    elif s.count(".") + s.count(",") <= 1:
        so = float(s.replace(",", "."))
    else:
        return None
    so *= {"tỷ": 10**9, "tỉ": 10**9, "triệu": 10**6, "nghìn": 1000, "ngàn": 1000}.get(dv, 1)
    return int(round(so)) if abs(so - round(so)) < 1e-6 else so
