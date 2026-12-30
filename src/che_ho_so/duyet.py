"""Cửa sổ hỏi người dùng: những chỗ này cần che, đúng chưa? Chạy ở tiến trình riêng, trao đổi qua stdin và stdout."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading

from . import mo_hinh
from .kho import LoiChe, _khoa_gia_tri
from .nhan_dien import mau_gia_tri

TEN_LOAI = {
    "TEN_DON_VI": "Tên đơn vị", "TEN_NGUOI": "Tên người", "CONG_TRINH": "Công trình", "DIA_CHI": "Địa chỉ",
    "SO_HOP_DONG": "Số hợp đồng", "SO_TIEN": "Số tiền", "TAI_KHOAN": "Tài khoản", "MST": "Mã số thuế",
    "CCCD": "CCCD", "DIEN_THOAI": "Điện thoại", "EMAIL": "Email", "KHAC": "Khác",
}


def hoi(ten_file: str, chu: str, muc: list[dict], luu_y: list[str], khong_che: list[str]) -> dict:
    """muc: [{'loai','gia_tri'}]. Trả về {'che': [...], 'khong_che': [...]}. Đóng cửa sổ là không cho đọc."""
    if os.environ.get("CHE_HO_SO_TU_DUYET") == "1":  # chỉ dùng khi chạy kiểm thử
        if mo_hinh.co_san():
            ra, _ = mo_hinh.mo().communicate(chu.encode())
            muc = muc + mo_hinh.loc(chu, muc, json.loads(ra), khong_che)
        return {"che": muc, "khong_che": []}
    r = subprocess.run(
        [sys.executable, "-m", "che_ho_so.duyet"],
        input=json.dumps({"ten": ten_file, "chu": chu, "muc": muc, "luu_y": luu_y, "khong_che": khong_che}).encode(),
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    if r.returncode == 3:
        raise LoiChe("Người dùng chưa đồng ý cho đọc hồ sơ này.")
    if r.returncode != 0:
        raise LoiChe("Không mở được cửa sổ duyệt nên hồ sơ chưa được đọc.")
    return json.loads(r.stdout)


def _cua_so(dl: dict) -> dict | None:
    import tkinter as tk
    from tkinter import ttk

    kq: dict = {}
    g = tk.Tk()
    g.title("Che hồ sơ: kiểm tra trước khi Claude đọc")
    k = g.winfo_fpixels("1i") / 96  # màn hình phóng to 125%, 150%, 200%
    rong, cao = min(int(1120 * k), g.winfo_screenwidth() - 80), min(int(700 * k), g.winfo_screenheight() - 140)
    g.geometry(f"{rong}x{cao}+{(g.winfo_screenwidth() - rong) // 2}+30")
    ttk.Style(g).configure("Treeview", rowheight=int(28 * k), font=("Segoe UI", 10))
    ttk.Style(g).configure("Treeview.Heading", font=("Segoe UI", 10))
    g.attributes("-topmost", True)
    g.after(1500, lambda: g.attributes("-topmost", False))
    chu_font, nho = ("Segoe UI", 11), ("Segoe UI", 10)
    tk.Label(g, text="Những chỗ tô vàng sẽ được thay bằng mã. Đúng chưa?", font=("Segoe UI", 15, "bold"), anchor="w", justify="left", wraplength=rong - 40).pack(fill="x", padx=16, pady=(14, 0))
    tk.Label(g, text=f"{dl['ten']}   Bấm vào một dòng bên phải để bật hoặc tắt. Bôi đen chữ bên trái rồi bấm Che thêm nếu còn sót.", font=nho, fg="#475467", anchor="w", justify="left", wraplength=rong - 40).pack(fill="x", padx=16)
    if dl["luu_y"]:
        tk.Label(g, text="Lưu ý: " + " ".join(dl["luu_y"]), font=nho, fg="#A84F2F", anchor="w", justify="left", wraplength=rong - 40).pack(fill="x", padx=16)

    chan = tk.Frame(g)
    chan.pack(side="bottom", fill="x", padx=16, pady=12)
    than = tk.PanedWindow(g, orient="horizontal", sashwidth=8)
    than.pack(fill="both", expand=True, padx=16, pady=(10, 0))
    trai, phai = tk.Frame(than), tk.Frame(than)
    than.add(trai, width=int(rong * 0.58), minsize=int(320 * k))
    than.add(phai, minsize=int(280 * k))
    vb = tk.Text(trai, wrap="word", font=chu_font, padx=12, pady=10, spacing1=2)
    cu = ttk.Scrollbar(trai, command=vb.yview)
    vb.configure(yscrollcommand=cu.set)
    cu.pack(side="right", fill="y")
    vb.pack(fill="both", expand=True)
    vb.insert("1.0", dl["chu"])
    vb.configure(state="disabled")
    vb.tag_configure("che", background="#FFE08A")
    ds = ttk.Treeview(phai, columns=("bat", "loai", "gt"), show="headings", selectmode="browse")
    for c, t, w in (("bat", "Che", 46), ("loai", "Loại", 128), ("gt", "Nội dung", 240)):
        ds.heading(c, text=t)
        ds.column(c, width=int(w * k), stretch=c == "gt", anchor="center" if c == "bat" else "w")
    cp = ttk.Scrollbar(phai, command=ds.yview)
    ds.configure(yscrollcommand=cp.set)
    cp.pack(side="right", fill="y")
    ds.pack(fill="both", expand=True)
    muc = [{**m, "bat": True} for m in dl["muc"]]
    dang = {"chay": mo_hinh.co_san()}

    def to() -> None:
        vb.tag_remove("che", "1.0", "end")
        for m in muc:
            if m["bat"]:
                for x in mau_gia_tri(m["gia_tri"]).finditer(dl["chu"]):
                    vb.tag_add("che", f"1.0+{x.start()}c", f"1.0+{x.end()}c")
        dem.config(text=f"Sẽ che {sum(m['bat'] for m in muc)} mục")
        nut_ok.config(state="disabled" if dang["chay"] else "normal")

    def ve() -> None:
        ds.delete(*ds.get_children())
        for i, m in enumerate(muc):
            ds.insert("", "end", iid=str(i), values=("✓" if m["bat"] else "", TEN_LOAI.get(m["loai"], m["loai"]) + (" (AI)" if m.get("ai") else ""), m["gia_tri"]))
        to()

    def doi(_=None) -> None:
        if ds.selection():
            m = muc[int(ds.selection()[0])]
            m["bat"] = not m["bat"]
            v = mau_gia_tri(m["gia_tri"]).search(dl["chu"])
            ve()
            if v:
                vb.see(f"1.0+{v.start()}c")

    def them(_=None) -> None:
        try:
            v = " ".join(vb.get("sel.first", "sel.last").split())
        except tk.TclError:
            return
        if len(v) < 2:
            return
        cu_ = next((m for m in muc if _khoa_gia_tri(m["gia_tri"]) == _khoa_gia_tri(v)), None)
        if cu_:
            cu_["bat"] = True
        else:
            muc.insert(0, {"loai": "KHAC", "gia_tri": v, "bat": True})
        ve()

    def xong() -> None:
        kq["che"] = [{"loai": m["loai"], "gia_tri": m["gia_tri"]} for m in muc if m["bat"]]
        kq["khong_che"] = [m["gia_tri"] for m in muc if not m["bat"]]
        g.destroy()

    ds.bind("<ButtonRelease-1>", lambda e: doi() if ds.identify_row(e.y) else None)
    ds.bind("<space>", doi)
    tk.Button(chan, text="Che thêm phần bôi đen", font=chu_font, command=them, padx=12, pady=6).pack(side="left")
    dem = tk.Label(chan, font=nho, fg="#475467")
    dem.pack(side="left", padx=14)
    nut_ok = tk.Button(chan, text="Đồng ý", font=("Segoe UI", 11, "bold"), bg="#0A7485", fg="white", command=xong, padx=16, pady=6, state="disabled")
    nut_ok.pack(side="right")
    # Model tìm thêm chạy ngầm; nút Đồng ý chờ nó xong, trừ khi người dùng bấm bỏ qua.
    if dang["chay"]:
        hop: queue.Queue = queue.Queue()
        tien = mo_hinh.mo()

        def nen() -> None:
            def doc_tien_do() -> None:
                for d in tien.stderr:
                    if b"/" in d and len(d) < 20:
                        hop.put(("tien_do", d.decode().strip()))

            t = threading.Thread(target=doc_tien_do, daemon=True)
            t.start()
            try:
                tien.stdin.write(dl["chu"].encode())
                tien.stdin.close()
                ra = tien.stdout.read()
                hop.put(("xong", json.loads(ra) if tien.wait() == 0 else None))
            except (OSError, ValueError):
                hop.put(("xong", None))

        bao = tk.Label(chan, text="AI trên máy đang tìm thêm...", font=nho, fg="#0A7485")
        bao.pack(side="left")
        nut_bo = tk.Button(chan, text="Bỏ qua AI", font=nho, padx=8, pady=4, command=lambda: het_model("Đã bỏ qua AI, danh sách chỉ do quy tắc tìm.", "#A84F2F"))
        nut_bo.pack(side="left", padx=8)

        def het_model(loi_nhan: str, mau: str = "#0A7485") -> None:
            dang["chay"] = False
            if tien.poll() is None:
                tien.kill()
            bao.config(text=loi_nhan, fg=mau)
            nut_bo.pack_forget()
            ve()

        def nghe() -> None:
            while dang["chay"] and not hop.empty():
                loai, gt = hop.get()
                if loai == "tien_do":
                    bao.config(text=f"AI trên máy đang tìm thêm, phần {gt}")
                elif gt is None:
                    het_model("AI trên máy không chạy được, danh sách chỉ do quy tắc tìm.", "#A84F2F")
                else:
                    moi = mo_hinh.loc(dl["chu"], muc, gt, dl["khong_che"])
                    muc[:0] = [{**m, "bat": True} for m in moi]
                    het_model(f"AI tìm thêm {len(moi)} mục, nằm đầu danh sách." if moi else "AI không tìm thấy thêm chỗ nào.")
            if dang["chay"]:
                g.after(150, nghe)

        threading.Thread(target=nen, daemon=True).start()
        g.after(150, nghe)
        g.bind("<Destroy>", lambda e: tien.kill() if tien.poll() is None else None)
    tk.Button(chan, text="Không cho đọc", font=chu_font, command=g.destroy, padx=12, pady=6).pack(side="right", padx=8)
    ve()
    anh = os.environ.get("CHE_HO_SO_CHUP")  # kiểm thử giao diện: chụp rồi tự đóng
    if anh:
        def chup() -> None:
            if dang["chay"]:
                g.after(300, chup)
                return
            g.update()
            from PIL import ImageGrab
            x, y = g.winfo_rootx(), g.winfo_rooty()
            ImageGrab.grab((x, y, x + g.winfo_width(), y + g.winfo_height())).save(anh)
            xong()
        g.after(1200, chup)
    g.mainloop()
    return kq or None


if __name__ == "__main__":
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    ket_qua = _cua_so(json.loads(sys.stdin.buffer.read()))
    if ket_qua is None:
        sys.exit(3)
    sys.stdout.buffer.write(json.dumps(ket_qua).encode())
