"""Các việc của công cụ: liệt kê, đọc bản đã che, lưu kết quả có số thật."""
from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path

from . import duyet, thu_muc
from .doc_file import ANH, DUOI, BanDoc, doc
from .kho import MA, Kho, LoiChe, _khoa_gia_tri, che, khoi_phuc, ma_cua, thanh_so, tim_het
from .nhan_dien import ten_rieng

GOC, KET_QUA, LAM_VIEC = "ho-so-goc", "ket-qua", "lam-viec"
MOI_LAN = 24_000


def _khong_dau(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).strip()


def goc_ho_so(du_an: Path) -> Path:
    """Dự án riêng thì hồ sơ nằm trong ho-so-goc; thư mục được bảo vệ tại chỗ thì chính nó là nơi chứa hồ sơ."""
    c = thu_muc.chuan(du_an)
    return du_an if any(thu_muc.chuan(v) == c for v in thu_muc.xem().values()) else du_an / GOC


def _cac_file(du_an: Path) -> list[Path]:
    g = goc_ho_so(du_an)
    return sorted(p for p in g.rglob("*") if p.is_file() and p.suffix.lower() in DUOI and not p.name.startswith(("~$", "."))
                  and (g != du_an or p.relative_to(g).parts[0] != KET_QUA))


def _gan_ma(du_an: Path, b: dict) -> dict[str, Path]:
    hs, g = b["ho_so"], goc_ho_so(du_an)
    for p in _cac_file(du_an):
        t = p.relative_to(g).as_posix()
        if t not in hs.values():
            hs[f"HS{1 + max((int(k[2:]) for k in hs), default=0):02d}"] = t
    return {k: g / t for k, t in hs.items() if (g / t).is_file()}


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
        raise LoiChe("Thư mục chưa có hồ sơ nào đọc được.")
    k = tu_khoa.strip().upper()
    if k in hs:
        return k, hs[k]
    if re.search(r"[\\/]", tu_khoa):
        c = thu_muc.chuan(os.path.join(goc_ho_so(du_an), tu_khoa.strip()))
        for m, p in hs.items():
            if thu_muc.chuan(p) == c:
                return m, p
        raise LoiChe("Không có hồ sơ này, hoặc loại file chưa đọc được. Đọc được: " + ", ".join(sorted(DUOI)))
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


_NHO: dict[str, BanDoc] = {}  # Excel lớn mở mất vài giây, mà Claude đọc nhiều lần liên tiếp


def _ban_da_duyet(du_an: Path, ho_so: str) -> tuple[str, Path, Kho, BanDoc]:
    """Đọc file và bảo đảm người dùng đã duyệt đúng nội dung này."""
    ma, p = chon(du_an, ho_so)
    van_tay = hashlib.sha256(p.read_bytes()).hexdigest()
    kho = Kho(du_an)
    if van_tay not in _NHO:
        if len(_NHO) >= 4:
            _NHO.pop(next(iter(_NHO)))
        _NHO[van_tay] = _doc_co_nho(kho, p, van_tay)
    ban = _NHO[van_tay]
    chu, luu_y = ban.chu, ban.luu_y
    b = kho.xem()
    if van_tay not in b["da_duyet"]:
        thay, muc = set(), []
        for d in tim_het(chu, b, quet=ban.quet, ep=ban.ep):
            v = " ".join(chu[d.dau : d.cuoi].split())
            for x in (v, ten_rieng(v) if d.loai == "TEN_DON_VI" else None):
                if x and x.casefold() not in thay:
                    thay.add(x.casefold())
                    muc.append({"loai": d.loai, "gia_tri": x})
        kq = duyet.hoi(p.name, chu, muc, luu_y, b["khong_che"], str(p) if ban.quet else None, ban.nghi_ngo, ban.chu_ai)
        with kho.mo() as b:
            bat = {_khoa_gia_tri(m["gia_tri"]) for m in kq["che"]}
            b["khong_che"] = [v for v in b["khong_che"] if _khoa_gia_tri(v) not in bat]
            b["khong_che"] += [v for v in kq["khong_che"] if v not in b["khong_che"]]
            for m in kq["che"]:
                ma_cua(b, m["loai"], m["gia_tri"])
            b["da_duyet"][van_tay] = {"ho_so": ma, "so_muc": len(kq["che"])}
    return ma, p, kho, ban


def _che_doan(kho: Kho, chu: str, quet: bool = False, ep=()) -> str:
    with kho.mo() as b:
        # Tên vừa nhận ra ở một chỗ thì che ở mọi chỗ khác, nên tìm hai lượt.
        for d in tim_het(chu, b, quet=quet, ep=ep):
            ma_cua(b, d.loai, chu[d.dau : d.cuoi])
        return che(chu, tim_het(chu, b, quet=quet, ep=ep), b)


_NHO_CHE: dict[tuple, list[tuple[int, str]]] = {}


def _che_sheet(kho: Kho, t) -> list[tuple[int, str]]:
    """Cả sheet đã che. Tìm kiếm phải chạy trên bản này: tìm trên chữ gốc thì có thể dò ra từng số đang bị che."""
    b = kho.xem()
    k = (id(t), str(kho.file), len(b["ma"]), tuple(b["khong_che"]))
    if k not in _NHO_CHE:
        dong = _che_doan(kho, "\n".join(d for _, d in t.hang)).split("\n")
        if len(dong) != len(t.hang):
            raise LoiChe("Che xong bị lệch số dòng nên công cụ dừng lại, không gửi nội dung.")
        if len(_NHO_CHE) >= 12:
            _NHO_CHE.clear()
        k = (id(t), str(kho.file), len(kho.xem()["ma"]), tuple(b["khong_che"]))
        _NHO_CHE[k] = [(r, d) for (r, _), d in zip(t.hang, dong)]
    return _NHO_CHE[k]


def _tong_quan(ma: str, kho: Kho, ban: BanDoc) -> dict:
    sheet = [
        {"sheet": t.so, "ten": _che_doan(kho, t.ten), "dong_cuoi": t.hang[-1][0] if t.hang else 0, "cot_hien_so": t.cot_hien,
         "dau_sheet": "\n".join(d for _, d in _che_sheet(kho, t)[:12])[:4000]}
        for t in ban.bang
    ]
    return {"ho_so": ma, "loai": "excel", "luu_y": ban.luu_y, "sheet": sheet,
            "cach_dung": "Đọc tiếp bằng doc_excel (theo sheet, dòng, hoặc từ khóa). Tính toán và điền số bằng sua_excel với công thức theo địa chỉ ô."}


def doc_excel(du_an: Path, ho_so: str, sheet: int = 1, tu_dong: int = 1, den_dong: int = 0, tim: str = "") -> dict:
    ma, _, kho, ban = _ban_da_duyet(du_an, ho_so)
    if ban.bang is None:
        raise LoiChe("Hồ sơ này không phải Excel. Hãy dùng doc_ho_so.")
    if not 1 <= sheet <= len(ban.bang):
        raise LoiChe(f"Hồ sơ có {len(ban.bang)} sheet, không có sheet {sheet}.")
    t = ban.bang[sheet - 1]
    da_che = _che_sheet(kho, t)
    hang = [h for h in da_che if h[0] >= tu_dong and (not den_dong or h[0] <= den_dong)]
    if tu := _khong_dau(tim).split():
        hang = [h for h in hang if all(x in _khong_dau(h[1]) for x in tu)]
    lay, dai, tiep = [], 0, None
    for r, d in hang:
        if lay and dai + len(d) > MOI_LAN:
            tiep = r
            break
        lay.append(d)
        dai += len(d) + 1
    ra = {"ho_so": ma, "sheet": sheet, "so_dong": len(lay), "noi_dung": "\n".join(lay)}
    return {**ra, "con_tiep_tu_dong": tiep} if tiep else ra


def doc_da_che(du_an: Path, ho_so: str, phan: int = 1) -> dict:
    ma, _, kho, ban = _ban_da_duyet(du_an, ho_so)
    luu_y = ban.luu_y
    if ban.bang is not None:
        return _tong_quan(ma, kho, ban)
    khuc = _chia(_che_doan(kho, ban.chu, ban.quet, ban.ep))
    if not 1 <= phan <= len(khuc):
        raise LoiChe(f"Hồ sơ có {len(khuc)} phần, không có phần {phan}.")
    return {"ho_so": ma, "phan": phan, "tong_so_phan": len(khuc), "luu_y": luu_y, "noi_dung": khuc[phan - 1]}


def ban_che(du_an: Path, duong: str, tm: str) -> Path:
    """Ghi bản đã che ra file để công cụ đọc file của AI mở thay cho bản gốc."""
    ma, _, kho, ban = _ban_da_duyet(du_an, os.path.abspath(duong))
    if ban.bang is not None:
        than = "\n\n".join(f"## Sheet {t.so}: {_che_doan(kho, t.ten)}\n" + "\n".join(d for _, d in _che_sheet(kho, t)) for t in ban.bang)
        cach = "# là số đã giấu. Sửa Excel bằng công cụ sua_excel với công thức theo địa chỉ ô."
    else:
        than, cach = _che_doan(kho, ban.chu, ban.quet, ban.ep), "Giữ nguyên các mã trong ngoặc vuông. Lưu kết quả bằng công cụ luu_word hoặc luu_excel để có số thật."
    p = kho.thu_muc / "ban-che" / f"{ma}.md"
    p.parent.mkdir(exist_ok=True)
    dau = [f"BẢN ĐÃ CHE. Hồ sơ {ma}, thu_muc {tm}.", cach, *(f"Lưu ý: {x}" for x in ban.luu_y)]
    p.write_text("\n".join(dau) + "\n\n" + than, encoding="utf-8")
    return p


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
    ten = re.sub(r"\.(?:docx|xlsx|xlsm|md)$", "", ten, flags=re.I) or "ket-qua"
    tm = du_an / KET_QUA
    tm.mkdir(exist_ok=True)
    p, i = tm / f"{ten}{duoi}", 2
    while p.exists():
        p, i = tm / f"{ten}_{i}{duoi}", i + 1
    return p


def luu_word(du_an: Path, ten: str, noi_dung: str) -> dict:
    from .xuat import word

    b = Kho(du_an).xem()
    that = re.sub(r"(?<=\d)_(?=\d{3})", ".", khoi_phuc(noi_dung, b))
    ten = MA.sub(lambda m: m.group(1), ten)
    p = _duong_ra(du_an, ten, ".docx")
    word(that, p)
    return {"da_luu": f"{KET_QUA}/{p.name}", "so_ma_da_khoi_phuc": len(MA.findall(noi_dung))}


def _gia_tri(v, b: dict):
    """Giá trị Claude gửi thành giá trị thật để ghi vào ô."""
    if not isinstance(v, str):
        return v
    t = v.strip()

    def so_cua(m: re.Match) -> int | float:
        if m.group(1) not in b["ma"]:
            khoi_phuc(m.group(0), b)  # báo mã lạ
        so = thanh_so(b["ma"][m.group(1)])
        if so is None:
            raise LoiChe(f"Mã [{m.group(1)}] không phải số, hoặc không rõ là hàng nghìn hay số lẻ. Hãy để trống và nhờ người dùng tự điền.")
        return so

    if m := re.fullmatch(rf"(-?)\s*{MA.pattern}(?:\s*(?:đ|đồng|VNĐ|VND))?", t):
        ma = MA.search(t)
        if ma.group(1).startswith("SO_TIEN"):
            if ma.group(1) in b["ma"] and not re.search(r"\d", b["ma"][ma.group(1)]):
                return khoi_phuc(t, b)  # số tiền viết bằng chữ
            return so_cua(ma) * (-1 if m.group(1) else 1)
    if t.startswith("="):
        def thay(m: re.Match) -> str:
            if m.group(1).startswith("SO_TIEN"):
                return str(so_cua(m))
            return khoi_phuc(m.group(0), b).replace('"', '""')
        return MA.sub(thay, t)
    if re.fullmatch(r"-?(?:0|[1-9]\d{0,2}(?:_?\d{3})*|[1-9]\d*)(?:\.\d+)?%?", t):  # "0.2" phải là số để công thức chạy
        so = t.rstrip("%").replace("_", "")
        if not re.search(r"\.\d*0$", so):  # "1.10" là số thứ tự, đổi thành số sẽ mất số 0
            kq = float(so) / (100 if t.endswith("%") else 1)
            return int(kq) if kq.is_integer() else kq
    return khoi_phuc(v, b)


def luu_excel(du_an: Path, ten: str, cac_sheet: str) -> dict:
    from .sua_bang import soat_cong_thuc, soat_ten_sheet
    from .xuat import excel

    b = Kho(du_an).xem()
    try:
        d = json.loads(cac_sheet)
        assert isinstance(d, dict) and d and all(isinstance(h, list) for v in d.values() for h in v)
    except (ValueError, AssertionError, TypeError, AttributeError):
        raise LoiChe('Dữ liệu phải là JSON dạng {"Tên sheet": [["A1","B1"],["A2","B2"]]}.') from None
    that = {khoi_phuc(k, b): [[_gia_tri(x, b) for x in h] for h in v] for k, v in d.items()}
    for k, v in that.items():
        soat_ten_sheet(k)
        for h in v:
            for i, x in enumerate(h):
                if isinstance(x, str) and x.startswith("="):
                    h[i] = "=" + soat_cong_thuc(x, set(that))
    p = _duong_ra(du_an, MA.sub(lambda m: m.group(1), ten), ".xlsx")
    excel(that, p)
    return {"da_luu": f"{KET_QUA}/{p.name}", "so_ma_da_khoi_phuc": len(MA.findall(cac_sheet))}


def sua_excel(du_an: Path, ho_so: str, ten: str, thay_doi: str) -> dict:
    from .sua_bang import BanSao

    ma, goc, kho, ban = _ban_da_duyet(du_an, ho_so)
    if ban.bang is None:
        raise LoiChe("Hồ sơ này không phải Excel.")
    try:
        ds = json.loads(thay_doi)
        assert isinstance(ds, list) and 0 < len(ds) <= 20_000 and all(isinstance(x["o"], str) and isinstance(x["sheet"], (int, str)) and "gia_tri" in x for x in ds)
        assert all(x["gia_tri"] is None or isinstance(x["gia_tri"], (str, int, float)) for x in ds)
    except (ValueError, AssertionError, TypeError, KeyError):
        raise LoiChe('thay_doi phải là JSON dạng [{"sheet": 1, "o": "F12", "gia_tri": "=D12*E12"}].') from None
    b, s = kho.xem(), BanSao(goc)
    hien = [tep for _, tep, h in s.sheet if h]
    moi: dict[str, tuple[str, int, int]] = {}
    for x in ds:  # tạo sheet mới trước để công thức ở sheet khác gọi tới được
        if isinstance(x["sheet"], str) and x["sheet"] not in moi:
            moi[x["sheet"]] = s.them_sheet(khoi_phuc(x["sheet"], b))
    for x in ds:
        v, o, kieu = _gia_tri(x["gia_tri"], b), x["o"].strip().upper().replace("$", ""), None
        if isinstance(x["sheet"], str):
            tep, dam, so = moi[x["sheet"]]
            kieu = so if isinstance(v, (int, float)) or (isinstance(v, str) and v.startswith("=")) else dam if re.fullmatch(r"[A-Z]+1", o) else None
        elif 1 <= x["sheet"] <= len(hien):
            tep = hien[x["sheet"] - 1]
        else:
            raise LoiChe(f"Hồ sơ có {len(hien)} sheet, không có sheet {x['sheet']}. Muốn thêm sheet thì ghi tên sheet mới.")
        s.ghi(tep, o, v, kieu)
    p = _duong_ra(du_an, MA.sub(lambda m: m.group(1), ten), goc.suffix.lower())
    s.luu(p)
    return {"da_luu": f"{KET_QUA}/{p.name}", "so_o_da_sua": len(ds), "sheet_moi": len(moi),
            "luu_y": "File gốc giữ nguyên. Số liệu được tính khi mở bằng Excel, nhắc người dùng mở file để kiểm tra kết quả."}
