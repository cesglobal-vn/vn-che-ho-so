"""Sửa Excel trên bản sao của file gốc. Chỉ thay đúng ô được yêu cầu trong XML, mọi phần khác giữ nguyên:
định dạng, ảnh, biểu đồ, pivot, macro, liên kết."""
from __future__ import annotations

import math
import posixpath
import re
import zipfile
from pathlib import Path

from .kho import LoiChe

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PNS = "http://schemas.openxmlformats.org/package/2006/relationships"
CNS = "http://schemas.openxmlformats.org/package/2006/content-types"
Q = f"{{{NS}}}"
O = re.compile(r"([A-Z]{1,3})([1-9]\d{0,6})")
# Hàm gửi dữ liệu ra ngoài hoặc chạy lệnh, và liên kết sang file khác.
CAM = re.compile(
    r"(?<![\w.])(?:WEBSERVICE|HYPERLINK|IMAGE|IMPORT\w+|FILTERXML|ENCODEURL|RTD|DDE\w*|CALL|REGISTER(?:\.ID)?|EXEC|STOCKHISTORY|CUBE\w+)\s*\("
    r"|\[[^\]]+\][^!\[\]]*!|\\\\|https?:|\|", re.I)
MANG_DONG = re.compile(r"(?<![\w.])(?:FILTER|UNIQUE|SORT|SORTBY|SEQUENCE|LET|LAMBDA|VSTACK|HSTACK|TAKE|DROP|CHOOSECOLS|CHOOSEROWS|GROUPBY)\s*\(", re.I)
HAM_MOI = re.compile(r"(?<![\w.])(XLOOKUP|XMATCH|TEXTJOIN|CONCAT|IFS|SWITCH|MAXIFS|MINIFS)(?=\s*\()", re.I)


def cot_so(c: str) -> int:
    n = 0
    for x in c:
        n = n * 26 + ord(x) - 64
    return n


def _vung(ref: str) -> tuple[int, int, int, int]:
    a, _, b = ref.replace("$", "").partition(":")
    m, n = O.fullmatch(a), O.fullmatch(b or a)
    return cot_so(m[1]), int(m[2]), cot_so(n[1]), int(n[2])


def _trong(ref: str, c: int, r: int) -> bool:
    a, b, x, y = _vung(ref)
    return a <= c <= x and b <= r <= y


VUNG = re.compile(r"\$?[A-Z]{1,3}\$?\d{1,7}(?::\$?[A-Z]{1,3}\$?\d{1,7})?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3}|\$?\d{1,7}:\$?\d{1,7}", re.I)
# Số đối số tối thiểu, tối đa của các hàm hay dùng. Sai số đối số thì Excel báo hỏng file.
DOI_SO = {
    "IF": (2, 3), "VLOOKUP": (3, 4), "HLOOKUP": (3, 4), "SUMIF": (2, 3), "AVERAGEIF": (2, 3), "COUNTIF": (2, 2), "ROUND": (2, 2), "ROUNDUP": (2, 2),
    "ROUNDDOWN": (2, 2), "INDEX": (2, 4), "MATCH": (2, 3), "IFERROR": (2, 2), "IFNA": (2, 2), "SUMIFS": (3, 255), "AVERAGEIFS": (3, 255), "COUNTIFS": (2, 255),
    "MAXIFS": (3, 255), "MINIFS": (3, 255), "ABS": (1, 1), "INT": (1, 1), "MOD": (2, 2), "LEFT": (1, 2), "RIGHT": (1, 2), "MID": (3, 3), "LEN": (1, 1),
    "TRIM": (1, 1), "TEXT": (2, 2), "VALUE": (1, 1), "DATE": (3, 3), "YEAR": (1, 1), "MONTH": (1, 1), "DAY": (1, 1), "EDATE": (2, 2), "TODAY": (0, 0),
    "ISBLANK": (1, 1), "ISNUMBER": (1, 1), "ISERROR": (1, 1), "NOT": (1, 1), "XLOOKUP": (3, 6), "SUBTOTAL": (2, 255), "RANK": (2, 3), "CEILING": (2, 2),
    "FLOOR": (2, 2), "LARGE": (2, 2), "SMALL": (2, 2), "SUBSTITUTE": (3, 4), "ROW": (0, 1), "COLUMN": (0, 1), "OFFSET": (3, 5), "TEXTJOIN": (3, 255),
}


def _soat_cu_phap(tu: list) -> None:
    from openpyxl.utils import FORMULAE

    chong: list[list] = []  # mỗi ngoặc đang mở: [tên hàm hoặc None, số đối số, đã có nội dung]
    can_gia_tri = True  # đang chờ một giá trị
    for t in tu:
        if t.subtype == "OPEN":
            if not can_gia_tri:
                raise LoiChe("Công thức viết sai cú pháp.")
            ham = t.value[:-1].upper() if t.type == "FUNC" else None
            if ham is not None and ham not in FORMULAE and not HAM_MOI.fullmatch(ham + "(") and ham not in {"XLOOKUP", "XMATCH", "TEXTJOIN", "CONCAT", "IFS", "SWITCH", "MAXIFS", "MINIFS", "IFNA"}:
                raise LoiChe("Công thức có hàm mà Excel không nhận ra. Hãy dùng tên hàm tiếng Anh.")
            if t.type == "ARRAY":
                raise LoiChe("Chưa hỗ trợ mảng hằng { } trong công thức.")
            chong.append([ham, 1, False])
            if len(chong) > 60:
                raise LoiChe("Công thức lồng quá nhiều lớp.")
            can_gia_tri = True
        elif t.subtype == "CLOSE":
            if not chong:
                raise LoiChe("Công thức thiếu hoặc thừa dấu ngoặc.")
            ham, n, co = chong.pop()
            if can_gia_tri and (co or n > 1) and ham is None or (can_gia_tri and co):
                raise LoiChe("Công thức viết sai cú pháp.")
            if ham is None and n > 1:
                raise LoiChe("Dấu phẩy đặt sai chỗ. Số lẻ trong công thức viết bằng dấu chấm, ví dụ 1.08.")
            so = 0 if n == 1 and not co and can_gia_tri else n
            thap, cao = DOI_SO.get(ham or "", (0, 255))
            if ham and not thap <= so <= cao or (ham in ("SUMIFS", "AVERAGEIFS", "MAXIFS", "MINIFS") and so % 2 == 0) or (ham == "COUNTIFS" and so % 2):
                raise LoiChe(f"Hàm {ham} thiếu hoặc thừa đối số.")
            can_gia_tri = False
        elif t.type == "SEP" or (t.type == "OPERATOR-INFIX" and t.value in (",", ";")):
            if t.value != ",":
                raise LoiChe("Các đối số ngăn cách bằng dấu phẩy, không dùng dấu chấm phẩy.")
            if not chong or chong[-1][0] is None:
                raise LoiChe("Dấu phẩy đặt sai chỗ. Số lẻ trong công thức viết bằng dấu chấm, ví dụ 1.08.")
            if can_gia_tri and chong[-1][2]:
                raise LoiChe("Công thức viết sai cú pháp.")
            chong[-1][1] += 1
            chong[-1][2] = False
            can_gia_tri = True
            continue
        elif t.type == "OPERATOR-INFIX":
            if can_gia_tri:
                raise LoiChe("Công thức viết sai cú pháp.")
            can_gia_tri = True
        elif t.type == "OPERATOR-POSTFIX":
            if can_gia_tri:
                raise LoiChe("Công thức viết sai cú pháp.")
            continue
        elif t.type == "OPERATOR-PREFIX":
            if not can_gia_tri:
                raise LoiChe("Công thức viết sai cú pháp.")
        elif t.type == "OPERAND":
            if not can_gia_tri:
                raise LoiChe("Công thức viết sai cú pháp.")
            can_gia_tri = False
        if chong and t.subtype != "OPEN":
            chong[-1][2] = True
    if chong:
        raise LoiChe("Công thức thiếu hoặc thừa dấu ngoặc.")
    if can_gia_tri:
        raise LoiChe("Công thức viết sai cú pháp.")


def soat_cong_thuc(f: str, ten_sheet: set[str], ten_vung: frozenset | set = frozenset()) -> str:
    """Trả về công thức để ghi vào XML, không có dấu = ở đầu."""
    from openpyxl.formula import Tokenizer

    if CAM.search(f):
        raise LoiChe("Công thức có hàm gửi dữ liệu ra ngoài hoặc liên kết file khác nên không được ghi.")
    if MANG_DONG.search(f):
        raise LoiChe("Chưa hỗ trợ hàm mảng động như FILTER, UNIQUE, LET. Hãy dùng SUMIFS, INDEX, MATCH, SUMPRODUCT.")
    if len(f) > 8000:
        raise LoiChe("Công thức quá dài.")
    co = {t.casefold() for t in ten_sheet}
    try:
        tu = Tokenizer(f).items
    except Exception:
        raise LoiChe("Công thức viết sai cú pháp.") from None
    _soat_cu_phap([t for t in tu if t.type != "WHITE-SPACE"])
    for t in tu:
        if t.type != "OPERAND":
            continue
        if t.subtype == "ERROR":
            raise LoiChe("Công thức có sẵn lỗi như #REF!.")
        if t.subtype == "RANGE" and not VUNG.fullmatch(t.value.rsplit("!", 1)[-1]) and t.value.casefold() not in {x.casefold() for x in ten_vung}:
            raise LoiChe("Công thức có tên hoặc địa chỉ không nhận ra được. Hãy dùng địa chỉ ô như D12 hoặc D5:D20.")
        if t.subtype == "RANGE" and "!" in t.value:
            s = t.value.rsplit("!", 1)[0]
            s = s[1:-1].replace("''", "'") if s.startswith("'") else s
            if s.casefold() not in co:
                raise LoiChe("Công thức gọi tới sheet không có trong file.")
    return HAM_MOI.sub(lambda m: "_xlfn." + m[1].upper(), f[1:])


def _tu_goi(f: str, ten_sheet: str, c: int, r: int) -> bool:
    from openpyxl.formula import Tokenizer

    for t in Tokenizer(f).items:
        if t.type == "OPERAND" and t.subtype == "RANGE":
            s, _, ref = t.value.rpartition("!")
            if (not s or s.strip("'").replace("''", "'").casefold() == ten_sheet.casefold()) and re.fullmatch(r"\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?", ref, re.I):
                if _trong(ref.upper(), c, r):
                    return True
    return False


class BanSao:
    def __init__(self, goc: Path):
        from lxml import etree

        self.et = etree
        self.z = zipfile.ZipFile(goc)
        self.moi: dict[str, object] = {}
        self.bo: set[str] = set()
        self.ten = set(self.z.namelist())
        if "xl/workbook.xml" not in self.ten:
            raise LoiChe("File Excel không đúng cấu trúc thường gặp nên không sửa được.")
        rel = {r.get("Id"): r for r in self.xml("xl/_rels/workbook.xml.rels")}
        self.sheet: list[tuple[str, str, bool]] = []
        for s in self.xml("xl/workbook.xml").iter(Q + "sheet"):
            r = rel[s.get(f"{{{RNS}}}id")]
            if r.get("Type").endswith("/worksheet"):
                t = r.get("Target")
                self.sheet.append((s.get("name"), t.lstrip("/") if t.startswith("/") else "xl/" + t, s.get("state", "visible") == "visible"))
        self.o: dict[str, dict] = {}

    def xml(self, ten: str):
        if ten not in self.moi:
            self.moi[ten] = self.et.fromstring(self.z.read(ten), self.et.XMLParser(resolve_entities=False, huge_tree=True))
        return self.moi[ten]

    def _chi_muc(self, tep: str) -> dict:
        if tep not in self.o:
            g = self.xml(tep)
            d = g.find(Q + "sheetData")
            if any(not h.get("r") or any(not c.get("r") for c in h) for h in d):
                raise LoiChe("File Excel thiếu địa chỉ ô. Hãy mở bằng Excel, lưu lại rồi thử tiếp.")
            self.o[tep] = {
                "data": d, "hang": {int(h.get("r")): h for h in d}, "o": {c.get("r"): c for h in d for c in h},
                "gop": [m.get("ref") for m in g.iter(Q + "mergeCell")],
                "mang": [f.get("ref") for f in g.iter(Q + "f") if f.get("t") in ("array", "dataTable") and f.get("ref")],
                "bang": self._dau_bang(tep),
            }
        return self.o[tep]

    def _dau_bang(self, tep: str) -> list[tuple[int, int, int]]:
        """Hàng tiêu đề của bảng dạng Table: sửa ở đây mà không sửa định nghĩa bảng thì Excel báo hỏng file."""
        r = posixpath.join(posixpath.dirname(tep), "_rels", posixpath.basename(tep) + ".rels")
        ra = []
        if r in self.ten:
            for x in self.et.fromstring(self.z.read(r)):
                if x.get("Type").endswith("/table"):
                    b = self.et.fromstring(self.z.read(posixpath.normpath(posixpath.join("/" + posixpath.dirname(tep), x.get("Target"))).lstrip("/")))
                    if b.get("headerRowCount", "1") != "0":
                        a, h, c, _ = _vung(b.get("ref"))
                        ra.append((a, h, c))
        return ra

    def _tach_cong_thuc_chung(self, tep: str, si: str) -> None:
        """Nhiều ô dùng chung một công thức gốc. Tách ra từng ô trước khi sửa, nếu không các ô còn lại sẽ hỏng."""
        from openpyxl.formula.translate import Translator

        cac = [(c, c.find(Q + "f")) for c in self._chi_muc(tep)["o"].values()]
        cac = [(c, f) for c, f in cac if f is not None and f.get("t") == "shared" and f.get("si") == si]
        chu = next(((c.get("r"), "=" + f.text) for c, f in cac if f.text), None)
        if chu is None:
            raise LoiChe("Ô này dùng công thức chung bị thiếu gốc nên không sửa được.")
        for c, f in cac:
            f.text = Translator(chu[1], origin=chu[0]).translate_formula(c.get("r"))[1:]
            for a in ("t", "si", "ref"):
                f.attrib.pop(a, None)

    def ghi(self, tep: str, dia_chi: str, v, kieu: int | None = None) -> None:
        m = O.fullmatch(dia_chi)
        if not m or cot_so(m[1]) > 16384 or int(m[2]) > 1048576:
            raise LoiChe(f"Địa chỉ ô không hợp lệ: {dia_chi[:12]}")
        x, c, r = self._chi_muc(tep), cot_so(m[1]), int(m[2])
        for ref in x["gop"]:
            if _trong(ref, c, r) and ref.split(":")[0] != dia_chi:
                raise LoiChe(f"Ô {dia_chi} nằm trong vùng gộp {ref}. Hãy ghi vào ô đầu vùng: {ref.split(':')[0]}.")
        if any(_trong(ref, c, r) for ref in x["mang"]):
            raise LoiChe(f"Ô {dia_chi} thuộc công thức mảng nên không sửa được.")
        if any(a <= c <= b and h == r for a, h, b in x["bang"]):
            raise LoiChe(f"Ô {dia_chi} là tiêu đề của bảng dạng Table nên không sửa được.")
        h = x["hang"].get(r)
        if h is None:
            h = self.et.Element(Q + "row", r=str(r))
            sau = min((k for k in x["hang"] if k > r), default=None)
            if sau is None:
                x["data"].append(h)
            else:
                x["hang"][sau].addprevious(h)
            x["hang"][r] = h
        h.attrib.pop("spans", None)
        o = x["o"].get(dia_chi)
        if o is None:
            o = self.et.Element(Q + "c", r=dia_chi)
            tren = x["o"].get(f"{m[1]}{r - 1}")
            if tren is not None and tren.get("s"):
                o.set("s", tren.get("s"))  # ô mới theo định dạng của ô ngay trên
            sau = next((k for k in h if cot_so(O.fullmatch(k.get("r"))[1]) > c), None)
            if sau is None:
                h.append(o)
            else:
                sau.addprevious(o)
            x["o"][dia_chi] = o
        f = o.find(Q + "f")
        if f is not None and f.get("t") == "shared":
            self._tach_cong_thuc_chung(tep, f.get("si"))
        for k in list(o):
            o.remove(k)
        for a in ("t", "cm", "vm"):
            o.attrib.pop(a, None)
        if kieu is not None:
            o.set("s", str(kieu))
        if v is None or v == "":
            return
        if isinstance(v, bool):
            o.set("t", "b")
            self.et.SubElement(o, Q + "v").text = str(int(v))
        elif isinstance(v, (int, float)):
            if not math.isfinite(v):
                raise LoiChe("Giá trị số không hợp lệ.")
            self.et.SubElement(o, Q + "v").text = repr(v)
        elif v.startswith("="):
            ten_vung = {x.get("name") for x in self.xml("xl/workbook.xml").iter(Q + "definedName")}
            f = soat_cong_thuc(v, {t for t, _, _ in self.sheet}, ten_vung)
            ten = next(t for t, x, _ in self.sheet if x == tep)
            if _tu_goi(v, ten, c, r):
                raise LoiChe(f"Công thức ở ô {dia_chi} gọi lại chính ô đó.")
            self.et.SubElement(o, Q + "f").text = f
        else:
            if len(v) > 32_000:
                raise LoiChe("Chữ trong một ô tối đa 32.000 ký tự.")
            o.set("t", "inlineStr")
            t = self.et.SubElement(self.et.SubElement(o, Q + "is"), Q + "t")
            t.text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", v)
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    def _them_kieu(self) -> tuple[int, int]:
        """Hai kiểu cho sheet mới: chữ đậm, và số có dấu phân cách nghìn."""
        g = self.xml("xl/styles.xml")
        phong, xf = g.find(Q + "fonts"), g.find(Q + "cellXfs")
        dam = self.et.fromstring(self.et.tostring(phong[0]))
        if dam.find(Q + "b") is None:
            dam.insert(0, self.et.Element(Q + "b"))
        phong.append(dam)
        phong.set("count", str(len(phong)))
        for a in ({"numFmtId": "0", "fontId": str(len(phong) - 1), "applyFont": "1"}, {"numFmtId": "3", "fontId": "0", "applyNumberFormat": "1"}):
            self.et.SubElement(xf, Q + "xf", fillId="0", borderId="0", xfId="0", **a)
        xf.set("count", str(len(xf)))
        return len(xf) - 2, len(xf) - 1

    def them_sheet(self, ten: str) -> tuple[str, int, int]:
        soat_ten_sheet(ten)
        if ten.casefold() in {t.casefold() for t, _, _ in self.sheet}:
            raise LoiChe("Tên sheet mới trùng với sheet đã có.")
        n = 1
        while f"xl/worksheets/sheet{n}.xml" in self.ten:
            n += 1
        tep = f"xl/worksheets/sheet{n}.xml"
        self.ten.add(tep)
        self.moi[tep] = self.et.fromstring(
            f'<worksheet xmlns="{NS}"><cols><col min="1" max="1" width="40" customWidth="1"/><col min="2" max="12" width="18" customWidth="1"/></cols><sheetData/></worksheet>')
        rid = f"rIdMoi{n}"
        self.et.SubElement(self.xml("xl/_rels/workbook.xml.rels"), f"{{{PNS}}}Relationship", Id=rid, Type=RNS + "/worksheet", Target=f"worksheets/sheet{n}.xml")
        s = self.xml("xl/workbook.xml").find(Q + "sheets")
        self.et.SubElement(s, Q + "sheet", name=ten, sheetId=str(1 + max(int(x.get("sheetId")) for x in s))).set(f"{{{RNS}}}id", rid)
        self.et.SubElement(self.xml("[Content_Types].xml"), f"{{{CNS}}}Override", PartName="/" + tep, ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml")
        self.sheet.append((ten, tep, True))
        return tep, *self._them_kieu()

    def luu(self, p: Path) -> None:
        # Bỏ thứ tự tính cũ và bắt Excel tính lại toàn bộ khi mở.
        if "xl/calcChain.xml" in self.ten:
            self.bo.add("xl/calcChain.xml")
            for ten, thuoc in (("xl/_rels/workbook.xml.rels", "Target"), ("[Content_Types].xml", "PartName")):
                g = self.xml(ten)
                for x in list(g):
                    if (x.get(thuoc) or "").endswith("calcChain.xml"):
                        g.remove(x)
        wb = self.xml("xl/workbook.xml")
        calc = wb.find(Q + "calcPr")
        if calc is None:
            calc = self.et.Element(Q + "calcPr")
            [k for k in wb if k.tag in {Q + t for t in ("sheets", "functionGroups", "externalReferences", "definedNames")}][-1].addnext(calc)
        calc.set("fullCalcOnLoad", "1")
        for tep in self.o:
            d = self.xml(tep).find(Q + "dimension")
            if d is not None:
                d.getparent().remove(d)

        def ra_chu(g) -> bytes:
            return self.et.tostring(g, xml_declaration=True, encoding="UTF-8", standalone=True)

        with zipfile.ZipFile(p, "x", zipfile.ZIP_DEFLATED) as ra:
            for i in self.z.infolist():
                if i.filename not in self.bo:
                    g = self.moi.pop(i.filename, None)
                    ra.writestr(i, self.z.read(i) if g is None else ra_chu(g))
            for ten, g in self.moi.items():
                ra.writestr(ten, ra_chu(g))
        self.z.close()


def soat_ten_sheet(ten: str) -> None:
    if not ten or len(ten) > 31 or re.search(r"[\[\]:*?/\\]", ten) or ten[0] == "'" or ten[-1] == "'":
        raise LoiChe("Tên sheet tối đa 31 ký tự, không có [ ] : * ? / \\ và không có dấu nháy ở hai đầu.")
