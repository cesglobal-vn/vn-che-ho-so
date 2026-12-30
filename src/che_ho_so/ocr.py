"""Đọc chữ tiếng Việt từ ảnh scan bằng Tesseract, chạy trên máy. Không gửi ảnh đi đâu."""
from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

from .kho import LoiChe, goc_kho

NGUON = "https://github.com/tesseract-ocr/tessdata_best/raw/4.1.0/vie.traineddata"
VAN_TAY = "b6b49293d95d0b6dbd8780174627e82c75be957b6f4ed9862155540d6b00bb45"
DPI, TIN_THAP = 300, 70


def thu_muc() -> Path:
    return Path(os.environ.get("CHE_HO_SO_OCR") or goc_kho() / "model" / "tesseract")


def co_san() -> bool:
    import importlib.util as i

    return (thu_muc() / "vie.traineddata").is_file() and i.find_spec("tesserocr") is not None


def tai() -> None:
    p = thu_muc() / "vie.traineddata"
    if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == VAN_TAY:
        print("Đã có bộ đọc chữ tiếng Việt")
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    print("Đang tải bộ đọc chữ tiếng Việt (12 MB) ...", flush=True)
    with urllib.request.urlopen(NGUON, timeout=60) as r:
        d = r.read()
    if hashlib.sha256(d).hexdigest() != VAN_TAY:
        sys.exit("Bộ đọc chữ tải về không đúng mã kiểm tra nên đã bỏ. Hãy chạy lại.")
    tam = p.with_suffix(".tai")
    tam.write_bytes(d)
    os.replace(tam, p)


def _goc_nghieng(xam) -> float:
    """Góc làm các dòng chữ thẳng hàng nhất, tìm trong khoảng 3 độ."""
    import numpy as np
    from PIL import Image

    nho = xam.resize((800, max(1, xam.height * 800 // xam.width)))
    den = Image.fromarray(((np.asarray(nho) < 140) * 255).astype("uint8"))

    def diem(g: float) -> float:
        t = np.asarray(den.rotate(g, resample=Image.BILINEAR), dtype=float).sum(1)
        return float(((t[1:] - t[:-1]) ** 2).sum())

    tho = max((x / 2 for x in range(-6, 7)), key=diem)
    return max((tho + x / 10 for x in range(-5, 6)), key=diem)


def lam_sach(anh, dpi: float):
    """Lấy kênh đỏ để dấu mộc đỏ mờ đi, nền về trắng, phóng lên 300 DPI, chỉnh thẳng."""
    import numpy as np
    from PIL import Image, ImageFilter

    do = anh.convert("RGB").getchannel("R")
    if dpi < DPI - 20:
        k = min(3.0, DPI / dpi)
        do = do.resize((round(do.width * k), round(do.height * k)), Image.LANCZOS)
    a = np.asarray(do.filter(ImageFilter.MedianFilter(3)), dtype=float)
    toi, sang = np.percentile(a, 0.5), np.percentile(a, 60)
    do = Image.fromarray(((a - toi) / max(40.0, sang * 0.92 - toi) * 255).clip(0, 255).astype("uint8"))
    g = _goc_nghieng(do)
    return do.rotate(g, resample=Image.BICUBIC, fillcolor=255) if abs(g) >= 0.15 else do


def doc_anh(cac_anh) -> list[dict]:
    """cac_anh: các cặp (ảnh, dpi). Trả về mỗi trang {'chu', 'tin', 'nghi_ngo'}; nghi_ngo là từ máy đọc không chắc."""
    if not co_san():
        raise LoiChe("Hồ sơ là bản scan nhưng máy chưa có bộ đọc chữ. Chạy: che-ho-so tai-ocr")
    import tesserocr
    from concurrent.futures import ThreadPoolExecutor

    def mot(x) -> dict:
        anh, dpi = x
        with tesserocr.PyTessBaseAPI(path=str(thu_muc()), lang="vie", psm=tesserocr.PSM.AUTO) as may:
            may.SetImage(lam_sach(anh, dpi))
            may.SetSourceResolution(DPI)
            chu = may.GetUTF8Text()
            tu, tin = may.AllWords(), may.AllWordConfidences()
            return {"chu": chu, "tin": may.MeanTextConf(), "nghi_ngo": sorted({w for w, t in zip(tu, tin) if t < TIN_THAP and any(c.isalnum() for c in w)})}

    with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 2) // 2))) as nhom:
        return list(nhom.map(mot, cac_anh))
