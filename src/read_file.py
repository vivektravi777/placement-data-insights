"""Stage 1: read any file into sheets, or refuse it with a reason. Never raises.

The file type is decided from the file's first bytes, not from its name.
"""
import csv
import io
import os
import zipfile
import xml.etree.ElementTree as ET

from xlsx_io import Sheet, read_xlsx, _number

DELIMITERS = [(",", "comma"), (";", "semicolon"), ("\t", "tab")]
TEXT_EXTENSIONS = {".csv", ".tsv", ".txt"}


class FileResult:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self.sheets = []        # list of Sheet
        self.refused = None     # reason text when the whole file is refused
        self.notes = []         # e.g. "csv: semicolon, Windows-1252"
        self.kind = None        # xlsx / xls / csv
        self.delimiter_tie = None  # list of delimiter names when two fit equally


def _decode(raw):
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace"), "UTF-8 with BOM"
    try:
        return raw.decode("utf-8"), "UTF-8"
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace"), "Windows-1252"


def _parse_csv(text, delim):
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=delim))
    return rows


def _delimiter_scores(text):
    """For each delimiter: (fits, columns). Fits = same column count (>1) on the first 20 non-empty lines."""
    out = []
    for delim, label in DELIMITERS:
        rows = [r for r in _parse_csv(text, delim) if any(c.strip() for c in r)][:20]
        counts = [len(r) for r in rows]
        if not counts:
            out.append((label, delim, 0, 0))
            continue
        common = max(set(counts), key=counts.count)
        share = counts.count(common) / len(counts)
        out.append((label, delim, share if common > 1 else 0, common))
    return out


def _csv_grid(text, delim):
    grid = []
    for row in _parse_csv(text, delim):
        cells = []
        for c in row:
            c = c.strip()
            if c == "":
                cells.append(None)
            else:
                plain = c.replace(".", "", 1).isdigit() or (c[:1] == "-" and c[1:].replace(".", "", 1).isdigit())
                leading_zero = len(c) > 1 and c[0] == "0" and c[1] != "."   # keep IDs like 0042 as text
                n = _number(c) if plain and not leading_zero else c
                cells.append(n)
        grid.append(cells)
    return grid


def read_file(path, delimiter_choice=None):
    """delimiter_choice: a delimiter name ("comma" ...) from an earlier answer, if any."""
    res = FileResult(path)
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        res.refused = "File cannot be opened: %s" % e.__class__.__name__
        return res
    ext = os.path.splitext(path)[1].lower()
    if not raw.strip():
        res.refused = "File is empty"
        return res
    if raw.startswith(b"%PDF"):
        res.refused = "PDF files are not supported. Ask for the Excel or csv file"
        return res
    if raw.startswith(b"PK"):
        try:
            res.sheets = read_xlsx(path)
            res.kind = "xlsx"
        except KeyError:
            res.refused = "Not an Excel workbook (a zip or another Office file)"
        except (zipfile.BadZipFile, ET.ParseError, ValueError, IndexError, AttributeError, TypeError):
            res.refused = "Workbook is corrupt and cannot be read"
        return res
    if raw.startswith(b"\xd0\xcf\x11\xe0"):
        if "EncryptedPackage".encode("utf-16-le") in raw:
            res.refused = "Workbook is password-protected. Ask for an unprotected copy"
            return res
        try:
            import xlrd
        except ImportError:
            res.refused = "Old Excel (.xls) needs the xlrd package: run 'pip install xlrd', or save the file as .xlsx"
            return res
        try:
            book = xlrd.open_workbook(file_contents=raw, formatting_info=True)
            for sh in book.sheets():
                grid = []
                for r in range(sh.nrows):
                    row = []
                    for c in range(sh.ncols):
                        cell = sh.cell(r, c)
                        v = cell.value
                        if cell.ctype == xlrd.XL_CELL_EMPTY or v == "":
                            v = None
                        elif cell.ctype == xlrd.XL_CELL_NUMBER and v == int(v):
                            v = int(v)
                        elif cell.ctype == xlrd.XL_CELL_DATE:
                            v = xlrd.xldate_as_datetime(v, book.datemode).strftime("%Y-%m-%d")
                        elif cell.ctype == xlrd.XL_CELL_ERROR:
                            v = xlrd.error_text_from_code.get(v, "#ERROR")
                        elif isinstance(v, str) and not v.strip():
                            v = None
                        row.append(v)
                    grid.append(row)
                merges = [(r1, c1, r2 - 1, c2 - 1) for r1, r2, c1, c2 in sh.merged_cells]
                res.sheets.append(Sheet(sh.name, grid, merges, hidden=bool(sh.visibility)))
            res.kind = "xls"
        except Exception as e:  # xlrd raises many types on bad or protected files
            res.refused = "Old Excel file cannot be read (%s). It may be protected or corrupt" % e.__class__.__name__
        return res
    # anything else must be text
    if b"\x00" in raw[:4096]:
        res.refused = "Unknown file type. Supported: .xlsx, .xls, .csv"
        return res
    if ext not in TEXT_EXTENSIONS:
        if ext in (".xlsx", ".xls", ".xlsm"):
            res.refused = "The name says Excel but the content is not a workbook. The file is corrupt or renamed"
        else:
            res.refused = "Unsupported file type '%s'. Supported: .xlsx, .xls, .csv" % (ext or "none")
        return res
    text, encoding = _decode(raw)
    scores = _delimiter_scores(text)
    best = max(s[2] for s in scores)
    fits = [s for s in scores if s[2] == best and best >= 0.8]
    if delimiter_choice:
        chosen = [s for s in scores if s[0] == delimiter_choice][0]
    elif len(fits) == 1:
        chosen = fits[0]
    elif len(fits) > 1:
        widest = max(s[3] for s in fits)
        top = [s for s in fits if s[3] == widest]
        if len(top) > 1:
            res.delimiter_tie = [s[0] for s in top]
        chosen = top[0]
    else:
        chosen = scores[0]   # no delimiter fits: read as comma; the table finder decides what to do
    res.kind = "csv"
    res.notes.append("csv read with delimiter: %s; encoding: %s" % (chosen[0], encoding))
    res.sheets = [Sheet(os.path.splitext(res.name)[0], _csv_grid(text, chosen[1]))]
    res.sheets[0].from_csv = True
    return res
