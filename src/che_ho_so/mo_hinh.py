"""Lớp tìm thêm bằng model GLiNER PII chạy trên CPU. Không bắt buộc: thiếu model thì công cụ vẫn dùng quy tắc.

Chạy ở tiến trình riêng, xong thì thoát để trả RAM. Chỉ gợi ý trong cửa sổ duyệt, người dùng quyết định.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

KHO_MODEL = "blinzl/gliner_multi_pii-v1-q8w"
BAN = "5698ced67406d94ab35c047bac2b81676b1a01c3"
FILE = {
    "tokenizer.json": "914bd3c8fb7b525af9e23b60d0ec7b1248ddb2b99014efd9c02ebeb022f8cab7",
    "onnx/model_q8w.onnx": "44f585d75056da592e5d1f56219653aea3afa05da1d54805d79f53551e062072",
    "onnx/model_q8w.onnx_data": "4efe2f617e9694e83ada50ebb027b59f55394323de8315987a924176fb3fe1aa",
}
# Nhãn tiếng Anh cho kết quả tốt hơn nhãn tiếng Việt khi thử trên văn bản tiếng Việt.
NHAN = {
    "contract number": "SO_HOP_DONG", "company": "TEN_DON_VI", "organization": "TEN_DON_VI", "person": "TEN_NGUOI",
    "project name": "CONG_TRINH", "address": "DIA_CHI", "amount of money": "SO_TIEN", "bank account number": "TAI_KHOAN",
    "tax number": "MST", "phone number": "DIEN_THOAI", "email": "EMAIL",
}
NGUONG, RONG, MOI_KHUC = 0.3, 12, 110
TU = re.compile(r"\w+(?:[-_]\w+)*|\S")


def thu_muc() -> Path:
    from .kho import goc_kho

    return Path(os.environ.get("CHE_HO_SO_MODEL") or goc_kho() / "model" / "gliner-pii-q8w")


def co_san() -> bool:
    if not all((thu_muc() / f).is_file() for f in FILE):
        return False
    import importlib.util as i

    return all(i.find_spec(x) for x in ("onnxruntime", "tokenizers", "numpy"))


def _dau_van_tay(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        while k := f.read(1 << 20):
            h.update(k)
    return h.hexdigest()


def tai() -> None:
    for f, vt in FILE.items():
        p = thu_muc() / f
        if p.is_file() and _dau_van_tay(p) == vt:
            print(f"Đã có {f}")
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        tam = p.with_name(p.name + ".tai")
        print(f"Đang tải {f} ...", flush=True)
        with urllib.request.urlopen(f"https://huggingface.co/{KHO_MODEL}/resolve/{BAN}/{f}", timeout=60) as r, tam.open("wb") as o:
            while k := r.read(1 << 20):
                o.write(k)
        if _dau_van_tay(tam) != vt:
            tam.unlink()
            sys.exit(f"File {f} tải về không đúng mã kiểm tra nên đã bỏ. Hãy chạy lại.")
        os.replace(tam, p)
    print("Xong. Lần đọc hồ sơ mới tiếp theo sẽ dùng thêm model.")


def _khuc(chu: str) -> list[list[re.Match]]:
    """Chia theo dòng, dòng quá dài thì cắt chồng nhau để tên nằm ở mép không bị đứt."""
    ra: list[list[re.Match]] = [[]]
    vt = 0
    for dong in chu.splitlines(keepends=True):
        tu = list(TU.finditer(chu, vt, vt + len(dong)))
        vt += len(dong)
        if len(ra[-1]) + len(tu) <= MOI_KHUC:
            ra[-1] += tu
        else:
            for i in range(0, max(1, len(tu) - RONG), MOI_KHUC - RONG):
                ra.append(tu[i : i + MOI_KHUC])
    return [k for k in ra if k]


def tim(chu: str, bao=lambda xong, tong: None) -> list[tuple[int, int, str, float]]:
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tm = thu_muc()
    tk = Tokenizer.from_file(str(tm / "tokenizer.json"))
    tk.no_padding()
    tk.no_truncation()
    tuy = ort.SessionOptions()
    tuy.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 2) // 2))  # dùng hết luồng lại chậm hơn gấp đôi
    may = ort.InferenceSession(str(tm / "onnx" / "model_q8w.onnx"), tuy, providers=["CPUExecutionProvider"])
    vao_ten = {x.name for x in may.get_inputs()}
    nhan = list(NHAN)
    de = [x for n in nhan for x in ("<<ENT>>", n)] + ["<<SEP>>"]
    ra = []
    cac_khuc = _khuc(chu)
    for thu, khuc in enumerate(cac_khuc):
        bao(thu, len(cac_khuc))
        while khuc:
            m = tk.encode(de + [t.group() for t in khuc], is_pretokenized=True)
            if len(m.ids) <= 512:
                break
            khuc = khuc[: len(khuc) * 3 // 4]  # chữ quá nhiều mảnh, hiếm gặp
        mat_na, truoc = [], None
        for w in m.word_ids:
            mat_na.append(w - len(de) + 1 if w is not None and w >= len(de) and w != truoc else 0)
            truoc = w
        n = len(khuc)
        i, j = np.meshgrid(np.arange(n), np.arange(RONG), indexing="ij")
        doan = np.stack([i, i + j], -1).reshape(1, -1, 2).astype(np.int64)
        dl = {
            "input_ids": np.array([m.ids], np.int64), "attention_mask": np.ones((1, len(m.ids)), np.int64),
            "words_mask": np.array([mat_na], np.int64), "text_lengths": np.array([[n]], np.int64),
            "span_idx": doan, "span_mask": doan[..., 1] < n,
        }
        diem = 1 / (1 + np.exp(-may.run(None, {k: v for k, v in dl.items() if k in vao_ten})[0][0]))
        co = [(float(diem[a, b, c]), int(a), int(a + b), int(c)) for a, b, c in np.argwhere(diem > NGUONG) if a + b < n]
        lay: list[tuple[int, int]] = []
        for d, a, b, c in sorted(co, reverse=True):
            if all(b < x or a > y for x, y in lay):
                lay.append((a, b))
                ra.append((khuc[a].start(), khuc[b].end(), NHAN[nhan[c]], round(d, 3)))
    return sorted(set(ra))


DANH_XUNG = re.compile(r"^(?:ông|bà|anh|chị|chú|cô|KS|ThS|KTS|TS|TK|STK|MST|số)\b[.:]?\s*", re.I)


# Model hay gợi ý nhầm tiêu chuẩn và cách gọi chung trong hợp đồng.
THUONG = re.compile(r"(?:TCVN|TCXD\w*|QCVN|ISO|ASTM|JIS|BS|EN)\b[\w\s:.\-/]*|bên [a-d]|(?:giá trị )?hợp đồng|chủ đầu tư|nhà thầu|[A-Z]{1,3}\d{1,7}(?::[A-Z]{1,3}\d{1,7})?", re.I)


def loc(chu: str, da_co: list[dict], goi: list[dict], khong_che: list[str]) -> list[dict]:
    """Bỏ gợi ý mà quy tắc đã che trọn, gợi ý trùng và chỗ người dùng từng nói không cần che."""
    from .kho import _khoa_gia_tri
    from .nhan_dien import mau_gia_tri

    kin = bytearray(len(chu))
    for m in da_co:
        for x in mau_gia_tri(m["gia_tri"]).finditer(chu):
            kin[x.start() : x.end()] = b"\1" * (x.end() - x.start())
    thay, ra = {_khoa_gia_tri(v) for v in khong_che}, []
    for g in goi:
        v = " ".join(DANH_XUNG.sub("", g["gia_tri"]).split()).strip(" .,;:()")
        if len(v) < 2 or THUONG.fullmatch(v) or _khoa_gia_tri(v) in thay:
            continue
        if g["loai"] == "SO_TIEN" and not re.search(r"\d|mươi|mười|trăm|nghìn|triệu|tỷ", v, re.I):
            continue  # "Thành tiền", "đơn giá" chỉ là tiêu đề
        cho = list(mau_gia_tri(v).finditer(chu))
        chu_that = [i for x in cho for i in range(x.start(), x.end()) if chu[i].isalnum()]
        if chu_that and not all(kin[i] for i in chu_that):
            thay.add(_khoa_gia_tri(v))
            ra.append({"loai": g["loai"], "gia_tri": v, "ai": True})
    return ra


def mo() -> subprocess.Popen:
    """Chạy model ở tiến trình riêng: chữ vào stdin, tiến độ ra stderr dạng 3/12, kết quả JSON ra stdout."""
    return subprocess.Popen([sys.executable, "-m", "che_ho_so.mo_hinh"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


if __name__ == "__main__":
    chu_vao = sys.stdin.buffer.read().decode("utf-8")
    kq = tim(chu_vao, lambda x, t: print(f"{x}/{t}", file=sys.stderr, flush=True))
    sys.stdout.buffer.write(json.dumps([{"loai": l, "gia_tri": chu_vao[a:b]} for a, b, l, _ in kq]).encode())
