"""Read and write .xlsx workbooks with standard Python only.

Reading gives, per sheet: a grid of typed cells (text, whole number, decimal, None),
the merged ranges, and whether the sheet is hidden or a chart.
Writing makes a plain workbook: bold frozen header row, typed cells, optional merges.
"""
import datetime
import re
import zipfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
DATE_FORMAT_IDS = set(range(14, 23)) | {45, 46, 47}


class Sheet:
    def __init__(self, name, grid=None, merges=None, hidden=False, kind="data"):
        self.name = name
        self.grid = grid or []          # list of rows; row = list of values
        self.merges = merges or []      # (row1, col1, row2, col2), 0-based, inclusive
        self.hidden = hidden
        self.kind = kind                # "data" or "chart"


def col_to_index(letters):
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def index_to_col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _split_ref(ref):
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    return int(m.group(2)) - 1, col_to_index(m.group(1))


def _number(text):
    try:
        f = float(text)
    except ValueError:
        return text
    if f == int(f) and "e" not in text.lower() and abs(f) < 1e15:
        return int(f)
    return f


def _serial_to_date(serial):
    try:
        d = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(serial))
    except (OverflowError, ValueError):
        return serial
    if d.hour == 0 and d.minute == 0 and d.second == 0:
        return d.strftime("%Y-%m-%d")
    return d.strftime("%Y-%m-%d %H:%M")


def read_xlsx(path):
    """Return a list of Sheet. Raises zipfile.BadZipFile / KeyError / ET.ParseError on a bad file."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if "xl/workbook.xml" not in names:
            raise KeyError("xl/workbook.xml")
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        date_styles = set()
        if "xl/styles.xml" in names:
            root = ET.fromstring(z.read("xl/styles.xml"))
            custom = {}
            for nf in root.findall("m:numFmts/m:numFmt", NS):
                code = re.sub(r'"[^"]*"|\[[^\]]*\]', "", nf.get("formatCode", "")).lower()
                custom[int(nf.get("numFmtId"))] = bool(re.search(r"[dy]", code))
            for i, xf in enumerate(root.findall("m:cellXfs/m:xf", NS)):
                fid = int(xf.get("numFmtId", "0"))
                if fid in DATE_FORMAT_IDS or custom.get(fid):
                    date_styles.add(i)
        rels = {}
        root = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        for r in root.findall(PKG_REL + "Relationship"):
            rels[r.get("Id")] = (r.get("Target"), r.get("Type", ""))
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        sheets = []
        for s in wb.findall("m:sheets/m:sheet", NS):
            target, rtype = rels[s.get(REL_NS + "id")]
            hidden = s.get("state", "visible") != "visible"
            if not rtype.endswith("/worksheet"):
                sheets.append(Sheet(s.get("name"), hidden=hidden, kind="chart"))
                continue
            member = target.lstrip("/") if target.startswith("/") else "xl/" + target
            root = ET.fromstring(z.read(member))
            cells = {}
            max_r = max_c = -1
            for c in root.iter("{%s}c" % NS["m"]):
                ref = c.get("r")
                if not ref:
                    continue
                r, col = _split_ref(ref)
                t = c.get("t", "n")
                v = c.find("m:v", NS)
                val = None
                if t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is not None and v.text is not None:
                    if t == "s":
                        val = shared[int(v.text)]
                    elif t in ("str", "e"):
                        val = v.text
                    elif t == "b":
                        val = "TRUE" if v.text == "1" else "FALSE"
                    else:
                        val = _number(v.text)
                        if int(c.get("s", "0")) in date_styles and not isinstance(val, str):
                            val = _serial_to_date(val)
                if isinstance(val, str) and val.strip() == "":
                    val = None
                if val is not None:
                    cells[(r, col)] = val
                    max_r, max_c = max(max_r, r), max(max_c, col)
            grid = [[None] * (max_c + 1) for _ in range(max_r + 1)]
            for (r, col), val in cells.items():
                grid[r][col] = val
            merges = []
            for mc in root.findall("m:mergeCells/m:mergeCell", NS):
                a, _, b = mc.get("ref").partition(":")
                r1, c1 = _split_ref(a)
                r2, c2 = _split_ref(b or a)
                merges.append((r1, c1, r2, c2))
            sheets.append(Sheet(s.get("name"), grid, merges, hidden))
        return sheets


# ---------------------------------------------------------------- writing

_BAD_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _cell_xml(ref, val, style):
    s = ' s="%d"' % style if style else ""
    if val is None or val == "":
        return ""
    if isinstance(val, bool):
        val = "yes" if val else "no"
    if isinstance(val, (int, float)):
        return '<c r="%s"%s><v>%s</v></c>' % (ref, s, repr(val))
    text = escape(_BAD_XML.sub("", str(val)))
    return '<c r="%s"%s t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, s, text)


def write_xlsx(path, sheets):
    """sheets: list of (name, rows) or (name, rows, options).

    rows: list of lists; the first row is the header unless options["header"] is False.
    options: {"header": bool, "merges": [(r1, c1, r2, c2)], "bold_rows": [row index]}
    """
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        norm = []
        for item in sheets:
            name, rows = item[0], item[1]
            opts = item[2] if len(item) > 2 else {}
            norm.append((name, rows, opts))
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % (i + 1)
                             for i in range(len(norm)))
                   + "</Types>")
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                   "</Relationships>")
        z.writestr("xl/workbook.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(n[:31], {'"': "&quot;"}), i + 1, i + 1)
                             for i, (n, _, _) in enumerate(norm))
                   + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i + 1, i + 1)
                             for i in range(len(norm)))
                   + '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>' % (len(norm) + 1)
                   + "</Relationships>")
        z.writestr("xl/styles.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                   '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
                   '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                   '<fills count="2"><fill><patternFill patternType="none"/></fill>'
                   '<fill><patternFill patternType="gray125"/></fill></fills>'
                   '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                   '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                   '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                   '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
                   '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
                   "</styleSheet>")
        for i, (name, rows, opts) in enumerate(norm):
            header = opts.get("header", True)
            bold = set(opts.get("bold_rows", []))
            if header and rows:
                bold.add(0)
            ncols = max((len(r) for r in rows), default=0)
            widths = [8] * ncols
            for r in rows[:200]:
                for c, v in enumerate(r):
                    if v is not None:
                        widths[c] = max(widths[c], min(60, len(str(v)) + 2))
            parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
            if header and rows:
                parts.append('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
                             'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>')
            if ncols:
                parts.append("<cols>" + "".join('<col min="%d" max="%d" width="%d" customWidth="1"/>' % (c + 1, c + 1, w)
                                                for c, w in enumerate(widths)) + "</cols>")
            parts.append("<sheetData>")
            for r, row in enumerate(rows):
                cells = "".join(_cell_xml("%s%d" % (index_to_col(c), r + 1), v, 1 if r in bold else 0)
                                for c, v in enumerate(row))
                parts.append('<row r="%d">%s</row>' % (r + 1, cells))
            parts.append("</sheetData>")
            merges = opts.get("merges") or []
            if merges:
                parts.append('<mergeCells count="%d">' % len(merges)
                             + "".join('<mergeCell ref="%s%d:%s%d"/>' % (index_to_col(c1), r1 + 1, index_to_col(c2), r2 + 1)
                                       for r1, c1, r2, c2 in merges) + "</mergeCells>")
            parts.append("</worksheet>")
            z.writestr("xl/worksheets/sheet%d.xml" % (i + 1), "".join(parts))
