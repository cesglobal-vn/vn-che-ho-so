"""Các việc của công cụ: liệt kê, đọc bản đã che, lưu kết quả có số thật."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from . import duyet
from .doc_file import ANH, DUOI, BanDoc, doc
from .kho import MA, Kho, LoiChe, che, khoi_phuc, thanh_so, tim_het

GOC, KET_QUA, LAM_VIEC = "ho-so-goc", "ket-qua", "lam-viec"
MOI_LAN = 24_000


def _khong_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def _cac_file(du_an: Path) -> list[Path]:
    g = du_an / GOC
    return sorted(p for p in g.rglob("*") if p.is_file() and p.suffix.lower() in DUOI and not p.name.startswith(("~$", ".")))


def _gan_ma(du_an: Path, b: dict) -> dict[str, Path]:
    hs = b["ho_so"]
    for p in _cac_file(du_an):
        t = p.relative_to(du_an / GOC).as_posix()
        if t not in hs.values():
            hs[f"HS{1 + max((int(k[2:]) for k in hs), default=0):02d}"] = t
    return {k: du_an / GOC / t for k, t in hs.items() if (du_an / GOC / t).is_file()}


def liet_ke(du_an: Path) -> list[dict]:
    with Kho(du_an).mo() as b:
        return [
            {"ma": k, "loai": p.suffix.lower()[1:], "kb": max(1, p.stat().st_size // 1024),
             "da_duyet": hashlib.sha256(p.read_bytes()).hexdigest() in b["da_duyet"]}
            for k, p in _gan_ma(du_an, b).items()
        ]


def chon(du_an: Path, tu_khoa: str) -> tuple[str, Path]:
    with Kho(du_an).mo() as b:
        hs = _gan_ma(du_an, b)
    if not hs:
        raise LoiChe(f"Thư mục {GOC} chưa có hồ sơ nào.")
    k = tu_khoa.strip().upper()
    if k in hs:
        return k, hs[k]
    tu = [t for t in _khong_dau(tu_khoa).split() if t not in ("file", "ho", "so")]
    diem = {m: sum(t in _khong_dau(p.stem).split() for t in tu) for m, p in hs.items()}
    cao = max(diem.values())
    nhat = [m for m, d in diem.items() if d == cao]
    if cao == 0 or len(nhat) > 1:
        raise LoiChe("Chưa xác định được hồ sơ. Các mã có thể chọn: " + ", ".join(nhat if cao else hs))
    return nhat[0], hs[nhat[0]]


def _doc_co_nho(kho: Kho, p: Path, van_tay: str) -> BanDoc:
    """Đọc scan mất vài giây mỗi trang nên giữ lại chữ đã đọc, cùng chỗ với bảng mã."""
    if p.suffix.lower() not in ANH | {".pdf"}:
        return doc(p)
    f = kho.thu_muc / "chu-tu-scan" / f"{van_tay}.json"
    if f.is_file():
        return BanDoc(**json.loads(f.read_text(encoding="utf-8")))
    d = doc(p)
    if d.quet:
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(vars(d), ensure_ascii=False), encoding="utf-8")
    return d


def doc_da_che(du_an: Path, ho_so: str, phan: int = 1) -> dict:
    ma, p = chon(du_an, ho_so)
    van_tay = hashlib.sha256(p.read_bytes()).hexdigest()
    kho = Kho(du_an)
    ban = _doc_co_nho(kho, p, van_tay)
    chu, luu_y = unicodedata.normalize("NFC", ban.chu), ban.luu_y
    b = kho.xem()
    if van_tay not in b["da_duyet"]:
        thay, muc = set(), []
        for d in tim_het(chu, b, quet=ban.quet):
            v = " ".join(chu[d.dau : d.cuoi].split())
            if v.casefold() not in thay:
                thay.add(v.casefold())
                muc.append({"loai": d.loai, "gia_tri": v})
        kq = duyet.hoi(p.name, chu, muc, luu_y, b["khong_che"], str(p) if ban.quet else None, ban.nghi_ngo)
        with kho.mo() as b:
            from .kho import _khoa_gia_tri, ma_cua

            bat = {_khoa_gia_tri(m["gia_tri"]) for m in kq["che"]}
            b["khong_che"] = [v for v in b["khong_che"] if _khoa_gia_tri(v) not in bat]
            b["khong_che"] += [v for v in kq["khong_che"] if v not in b["khong_che"]]
            for m in kq["che"]:
                ma_cua(b, m["loai"], m["gia_tri"])
            b["da_duyet"][van_tay] = {"ho_so": ma, "so_muc": len(kq["che"])}
    with kho.mo() as b:
        da_che = che(chu, tim_het(chu, b, quet=ban.quet), b)
    khuc = _chia(da_che)
    if not 1 <= phan <= len(khuc):
        raise LoiChe(f"Hồ sơ có {len(khuc)} phần, không có phần {phan}.")
    return {"ho_so": ma, "phan": phan, "tong_so_phan": len(khuc), "luu_y": luu_y, "noi_dung": khuc[phan - 1]}


def _chia(s: str) -> list[str]:
    ra, nay = [], ""
    for d in s.splitlines(keepends=True):
        if nay and len(nay) + len(d) > MOI_LAN:
            ra.append(nay)
            nay = ""
        nay += d
    return ra + [nay] if nay or not ra else ra


def _duong_ra(du_an: Path, ten: str, duoi: str) -> Path:
    ten = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", Path(ten.replace("\\", "/")).name).strip(" .")
    ten = re.sub(rf"\.(?:docx|xlsx|md)$", "", ten, flags=re.I) or "ket-qua"
    tm = du_an / KET_QUA
    tm.mkdir(exist_ok=True)
    p, i = tm / f"{ten}{duoi}", 2
    while p.exists():
        p, i = tm / f"{ten}_{i}{duoi}", i + 1
    return p


def luu_word(du_an: Path, ten: str, noi_dung: str) -> dict:
    from .xuat import word

    b = Kho(du_an).xem()
    that = khoi_phuc(noi_dung, b)
    ten = MA.sub(lambda m: m.group(1), ten)
    p = _duong_ra(du_an, ten, ".docx")
    word(that, p)
    return {"da_luu": f"{KET_QUA}/{p.name}", "so_ma_da_khoi_phuc": len(MA.findall(noi_dung))}


def luu_excel(du_an: Path, ten: str, cac_sheet: str) -> dict:
    from .xuat import excel

    b = Kho(du_an).xem()
    try:
        d = json.loads(cac_sheet)
        assert isinstance(d, dict) and d and all(isinstance(h, list) for v in d.values() for h in v)
    except (ValueError, AssertionError, TypeError):
        raise LoiChe('Dữ liệu phải là JSON dạng {"Tên sheet": [["A1","B1"],["A2","B2"]]}.') from None

    def o(v):
        if not isinstance(v, str):
            return v
        m = MA.fullmatch(v.strip())
        if m and m.group(1).startswith("SO_TIEN") and m.group(1) in b["ma"]:
            so = thanh_so(b["ma"][m.group(1)])
            return khoi_phuc(v, b) if so is None else so
        if v.startswith("="):
            def thay(m):
                so = thanh_so(b["ma"].get(m.group(1), ""))
                if so is None:
                    raise LoiChe(f"Mã [{m.group(1)}] không phải số tiền nên không dùng được trong công thức.")
                return str(so)
            return MA.sub(thay, v)
        if re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?%?", v.strip()):  # "0.2" phải là số để công thức chạy
            t = v.strip()
            so = float(t.rstrip("%")) / (100 if t.endswith("%") else 1)
            return int(so) if so.is_integer() else so
        return khoi_phuc(v, b)

    that = {khoi_phuc(k, b): [[o(x) for x in h] for h in v] for k, v in d.items()}
    p = _duong_ra(du_an, MA.sub(lambda m: m.group(1), ten), ".xlsx")
    excel(that, p)
    return {"da_luu": f"{KET_QUA}/{p.name}", "so_ma_da_khoi_phuc": len(MA.findall(cac_sheet))}
