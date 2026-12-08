"""Stages 1 to 4: read a file, find its tables and headers, map columns to the standard
fields, check required fields. Output: standard rows. Cleaning never sees a raw header.

Nothing here guesses. A known alias or a saved answer is applied; anything else becomes
a review item (design section 16).
"""
import hashlib
import os
import re

from master import norm, tidy, short_hash, HEADER_SCAN_ROWS, PAY_RUPEES_FROM
from read_file import read_file
from xlsx_io import index_to_col

STANDARD = {
    "placements": ["year", "program", "branch", "company", "pay"],
    "alumni": ["record_id", "program", "batch", "company", "designation"],
}
PAY_UNITS = ["lpa", "rupees_per_year", "rupees_per_month"]
TWO_YEAR = re.compile(r"((?:19|20)\d\d)\s*(?:-|–|—|/|_|to)\s*(\d{4}|\d{2})(?!\d)")
ONE_YEAR = re.compile(r"(?<!\d)((?:19|20)\d\d)(?!\d)")
# a pay range: "6-8", "6 to 8 LPA", and the ordinary spellings "Rs 6-8 LPA", "6 LPA - 8 LPA"
RANGE = re.compile(r"^\s*(?:(?:rs\.?|inr|ctc|₹)\s*:?\s*)*(\d+(?:\.\d+)?)\s*(?:(?:lpa|lakhs?|lacs?|l)\s*)?(?:-|–|—|to)\s*"
                   r"(?:(?:rs\.?|inr|₹)\s*)?(\d+(?:\.\d+)?)\s*([a-zA-Z .]*)$", re.I)
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


class Run:
    """Everything one pass collects."""

    def __init__(self, master, institute_id, layouts_at_start=None):
        self.master = master
        self.inst = institute_id
        self.items = []       # review_queue items
        self.summary = []     # run_summary lines: (section, measure, value, note)
        self.mapping = []     # column_mapping lines
        self.refused = []     # (file, sheet, reason)
        self.files = []       # (table, file name, fingerprint)
        # layouts known before this pass began: a sheet mapped earlier in the same pass is not a "change"
        if layouts_at_start is None:
            layouts_at_start = current_layouts(master, institute_id)
        self.layouts_at_start = {tuple(x) for x in layouts_at_start}

    def note(self, section, measure, value, note=""):
        self.summary.append((section, measure, value, note))

    def item(self, field, key_parts, source_row=None, where=None, **kw):
        """A review question. One question covers a value wherever it appears: every file > sheet it is seen in is
        kept in `seen` (fix F02), with source_row, a data row's number, or `where`, sightings counted elsewhere."""
        qid = "Q-" + short_hash(self.inst, field, *key_parts, n=6)
        for i in self.items:
            if i["queue_id"] == qid:
                i["rows_affected"] += kw.get("rows_affected", 0)
                sight(i, kw.get("source_file", ""), kw.get("source_sheet", ""), kw.get("rows_affected", 0), source_row)
                for w in where or ():
                    sight(i, *w)
                return qid
        it = {"queue_id": qid, "table": "", "source_file": "", "source_sheet": "", "field": field,
              "raw_value": "", "rows_affected": 0, "blocks_rows": "yes", "suggestion": "",
              "suggestion_reason": "", "suggested_by": "rule", "confidence": "low", "samples": "",
              "options": "", "ai_may_decide": "no", "confirm": "no", "store": {}}
        it.update(kw)
        it["seen"], it["seen_in"] = [], ""
        sight(it, it["source_file"], it["source_sheet"], kw.get("rows_affected", 0), source_row)
        for w in where or ():
            sight(it, *w)
        if not it["source_file"] and it["seen"]:
            it["source_file"], it["source_sheet"] = it["seen"][0][0], it["seen"][0][1]
        if not it["suggestion"]:
            it["suggested_by"] = ""        # nothing was suggested; the skill's AI may suggest in the sitting
        self.items.append(it)
        return qid


ROWS_LISTED_UP_TO = 10     # fix F02: a sheet with this many rows of a question or fewer lists their row numbers


def sight(it, file, sheet, n=0, rows=None):
    """Add a file > sheet where a question's value was seen: n rows, and their row numbers when known.
    `rows` is one row number or a list of them. Keeps it["seen_in"], the text the person reads, up to date."""
    if not file:
        return
    rows = [] if rows is None else (list(rows) if isinstance(rows, (list, tuple)) else [rows])
    for s in it["seen"]:
        if s[0] == file and s[1] == sheet:
            break
    else:
        s = [file, sheet, 0, []]
        it["seen"].append(s)
    s[2] += n
    s[3] = (s[3] + [r for r in rows if r not in s[3]])[:ROWS_LISTED_UP_TO + 1]
    parts = []
    for f, sh, k, rs in it["seen"]:
        where = "%s > %s" % (f, sh) if sh else f
        if rs and len(rs) == k and k <= ROWS_LISTED_UP_TO:
            parts.append("%s (row%s %s)" % (where, "s" if k > 1 else "", ", ".join(str(r) for r in sorted(rs))))
        elif k:
            parts.append("%s (%d rows)" % (where, k) if k > 1 else "%s (1 row)" % where)
        else:
            parts.append(where)
    it["seen_in"] = "; ".join(parts)


def current_layouts(master, institute_id):
    """The layouts an institute has saved, as [table, signature] pairs."""
    return [[r["table"], r["header_signature"]] for r in master.t["layouts"] if r["institute_id"] == institute_id]


# ------------------------------------------------------------------ small helpers

def two_year(text):
    """'2022-23' -> 2023. None unless the two years are consecutive."""
    m = TWO_YEAR.search(str(text))
    if not m:
        return None
    a, b = int(m.group(1)), m.group(2)
    later = a + 1
    if (len(b) == 2 and int(b) == later % 100) or (len(b) == 4 and int(b) == later):
        return later
    return None


def one_year(text):
    if TWO_YEAR.search(str(text)):
        return None         # "2019-21": two years that are not one session; never read as 2019
    found = ONE_YEAR.findall(str(text))
    return int(found[0]) if len(set(found)) == 1 else None


def sheet_pattern(name):
    return re.sub(r"\d", "#", str(name))


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def numeric_like(v):
    if is_number(v):
        return True
    return bool(re.match(r"^\s*-?\d[\d,]*(\.\d+)?\s*$", str(v)))     # must hold a digit: "," alone is text


def as_number(v):
    """A number, or text that is only a number ("12", "1,200"). None for anything else."""
    if is_number(v):
        return float(v)
    return float(str(v).replace(",", "")) if numeric_like(v) else None


def first_number(v):
    """The first number written in a cell ("Rs 45000" -> 45000.0), with digit-grouping commas dropped. None if none."""
    m = re.search(r"\d+(?:\.\d+)?", re.sub(r"(?<=\d),(?=\d)", "", str(v)))
    return float(m.group(0)) if m else None


def filled(row):
    return [v for v in row if v is not None]


def heading_like(v):
    """Text, or a bare year: a heading row may be "Company, Branch, 2021, 2022, 2023"."""
    return not numeric_like(v) or bool(re.match(r"^\s*(19|20)\d\d(\.0)?\s*$", str(v)))


def is_texty(row):
    f = filled(row)
    return len(f) >= 2 and sum(1 for v in f if heading_like(v)) / len(f) >= 0.7


def pay_unit_from_text(text):
    """Unit stated in a heading or a cell. None when not stated."""
    raw = str(text).lower()
    # "6LPA" and "45000pm" state a unit as clearly as "6 LPA": letters and digits are read apart
    n = " %s " % re.sub(r"(?<=\d)(?=[^\W\d])|(?<=[^\W\d])(?=\d)", " ", norm(text))
    # a lone L means lakh only straight after a number ("6 L", "6L"), never in "Size L" or "L&T 6"
    if re.search(r" (lpa|lakh|lakhs|lac|lacs|l p a) ", n) or re.search(r"\d\s*l(?![a-z])", raw):
        return "lpa"
    rupee = "₹" in raw or "/-" in raw or re.search(r" (rs|inr|rupees|rupee) ", n)
    if re.search(r" (per month|monthly|a month|p m|pm) ", n) or " month " in n:
        return "rupees_per_month"
    if rupee and re.search(r" (per annum|annual|annually|yearly|per year|p a|pa) ", n):
        return "rupees_per_year"
    return None


def file_fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


# ------------------------------------------------------------------ stage 1 and the sheet loop

def process_file(run, table, path):
    """Return the standard rows of one file. Adds notes, items and mapping lines to run."""
    name = os.path.basename(path)
    choice = run.master.answer(run.inst, short_hash("delimiter", name))
    fr = read_file(path, delimiter_choice=choice)
    if os.path.isfile(path):
        fp = file_fingerprint(path)
        if any(f[2] == fp for f in run.files):
            run.note("Files", "File skipped", name, "The same file was given twice (same fingerprint). It is read once")
            return []
        run.files.append((table, name, fp))
    if fr.refused:
        refuse(run, table, name, "", fr.refused)
        return []
    for n in fr.notes:
        run.note("Files", "File read", name, n)
    if fr.kind != "csv":
        run.note("Files", "File read", name, "%s workbook, %d sheet(s)" % (fr.kind, len(fr.sheets)))
    if fr.delimiter_tie and not choice:
        key = short_hash("delimiter", name)
        run.item("csv_delimiter", [name], table=table, source_file=name,
                 raw_value="Two delimiters fit this csv equally: " + ", ".join(fr.delimiter_tie),
                 suggestion=fr.delimiter_tie[0], suggestion_reason="Listed first; no evidence favours either",
                 options=" / ".join(fr.delimiter_tie), store={"kind": "answer", "key": key, "question": "csv delimiter"})
        return []
    rows = []
    for sheet in fr.sheets:
        rows.extend(process_sheet(run, table, name, sheet))
    return rows


def refuse(run, table, file, sheet, reason, confirmed=True):
    """Record a refusal. Pass 2 needs the person to acknowledge the gap (ruling P24)."""
    run.refused.append((file, sheet, reason))
    run.note("Refused", "Sheet refused" if sheet else "File refused", "%s%s" % (file, " / " + sheet if sheet else ""), reason)
    key = short_hash("ack", file, sheet, reason)
    if run.master.answer(run.inst, key) != "acknowledged":
        run.item("refused_acknowledge", [file, sheet, reason], table=table, source_file=file, source_sheet=sheet,
                 raw_value=reason, suggestion="acknowledge",
                 suggestion_reason="Pass 2 may run without this %s only after a person accepts the gap" % ("sheet" if sheet else "file"),
                 confidence="high", options="acknowledge",
                 store={"kind": "answer", "key": key, "question": "refused: " + reason, "fixed": "acknowledged"})
    else:
        run.note("Refused", "Gap acknowledged", "%s%s" % (file, " / " + sheet if sheet else ""), "A person accepted running without it")


def fill_merges(sheet):
    grid = [list(r) for r in sheet.grid]
    width = max((len(r) for r in grid), default=0)
    for r in grid:
        r.extend([None] * (width - len(r)))
    for r1, c1, r2, c2 in sheet.merges:
        if r1 >= len(grid) or c1 >= width:
            continue
        v = grid[r1][c1]
        for r in range(r1, min(r2, len(grid) - 1) + 1):
            for c in range(c1, min(c2, width - 1) + 1):
                grid[r][c] = v
    return grid


def process_sheet(run, table, file, sheet):
    where = "%s / %s" % (file, sheet.name)
    if sheet.kind == "chart":
        run.note("Sheets", "Sheet skipped", where, "Chart sheet, no data")
        return []
    grid = fill_merges(sheet)
    nonempty = [r for r in grid if filled(r)]
    if not nonempty:
        run.note("Sheets", "Sheet skipped", where, "Empty sheet")
        return []
    if max(len(filled(r)) for r in grid) < 2:
        run.note("Sheets", "Sheet skipped", where, "No table: text in one column only (notes or instructions)")
        return []
    if sheet.hidden:
        run.note("Sheets", "Hidden sheet read", where, "The sheet is hidden in the workbook; it was read like any other")
    tables = find_tables(run, table, file, sheet, grid)
    rows = []
    for t in tables:
        rows.extend(map_table(run, table, file, sheet, grid, t))
    return rows


# ------------------------------------------------------------------ stage 2: tables and headers

def header_sig(table, labels):
    return short_hash("sig", table, *sorted(l for l in (norm(x) for x in labels) if l))


def lookup_field(run, table, label):
    """label may be 'Upper > Lower'. Tries the lower cell, then the joined text, then the upper cell."""
    parts = [p.strip() for p in str(label).split(" > ")] if label is not None else []
    tries = [parts[-1], label, parts[0]] if len(parts) > 1 else [label]
    for t in tries:
        f = run.master.column_field(table, norm(t), run.inst)
        if f:
            return f
    return None


def word_fields(run, table, label):
    """Fields named by column words in a heading no alias knows (master/column_words.csv): the lower cell's
    words first, then the joined text, then the upper cell. Never used to find a heading row among data
    rows: a value like "Program Manager" holds a column word too."""
    parts = [p.strip() for p in str(label).split(" > ")] if label is not None else []
    for t in ([parts[-1], label, parts[0]] if len(parts) > 1 else [label]):
        fs = run.master.column_word_fields(table, norm(t))
        if fs:
            return fs
    return set()


def fits_field(field, vals):
    """Do most values (80%) look like what this field holds? Blank cells are not counted."""
    if not vals or field in ("record_id", "unused"):
        return True
    if field in ("year", "batch"):
        ok = [v for v in vals if two_year(v) or one_year(v)]
    elif field == "pay":
        ok = [v for v in vals if first_number(v) is not None]
    else:
        ok = [v for v in vals if not numeric_like(v)]
    return len(ok) >= 0.8 * len(vals)


def plain_heading(run, table, grid, c):
    """The first row with two or more cells is the heading row without a question when every cell is
    distinct text, a column of numbers sits under a text heading, and every column whose heading names a
    field (alias or column word) holds values that fit it. Rows above it may hold one title cell each."""
    r, nrows = c[0], c[1]
    if nrows != 1 or any(len(filled(grid[i])) > 1 for i in range(r)):
        return False
    cells = filled(grid[r])
    if len(cells) < 2 or any(numeric_like(v) for v in cells) or len({norm(v) for v in cells}) < len(cells):
        return False
    below = [row for row in grid[r + 1:] if filled(row)][:20]
    if not below:
        return False
    numbers_under_text = False
    for i, head in enumerate(grid[r]):
        if head is None:
            continue
        vals = [row[i] for row in below if i < len(row) and row[i] is not None]
        if any(norm(v) == norm(head) for v in vals):
            return False        # the "heading" text comes again under it: the row is data
        if vals and sum(1 for v in vals if numeric_like(v)) >= 0.8 * len(vals):
            numbers_under_text = True
        f = lookup_field(run, table, head)
        fs = {f} if f else word_fields(run, table, head)
        if len(fs) == 1 and not fits_field(next(iter(fs)), vals):
            return False
    return numbers_under_text


def known_fields(run, table, labels):
    out = set()
    for l in labels:
        if l is None:
            continue
        f = lookup_field(run, table, l)
        if f and f != "unused":
            out.add(f)
    return out


def pair_labels(upper, lower):
    out = []
    for u, l in zip(upper, lower):
        if u is None and l is None:
            out.append(None)
        elif l is None or (u is not None and norm(u) == norm(l)):
            out.append(tidy(u))
        elif u is None:
            out.append(tidy(l))
        else:
            out.append("%s > %s" % (tidy(u), tidy(l)))
    return out


def pair_qualifies(sheet, grid, r):
    """Rows r and r+1 form a two-row header: merged cells in row r, or a heading with nothing under it."""
    if r + 1 >= len(grid):
        return False
    upper, lower = grid[r], grid[r + 1]
    if len(filled(lower)) < 2 or not is_texty(lower) or not filled(upper):
        return False
    if any(not heading_like(v) or (re.match(r"^\W*\d", str(v)) and not (two_year(v) or one_year(v)))
           for v in filled(lower)):
        return False        # a number, or text that starts with one ("6 LPA"), is data, not a second heading row
    if any(numeric_like(v) for v in filled(upper)):
        return False
    if len(set(norm(v) for v in filled(upper))) < 2:
        return False        # one value across the top is a title, not a header row
    return _pair_shape(sheet, grid, r, upper, lower)


def _pair_shape(sheet, grid, r, upper, lower):
    merged = any(r1 == r and (c2 > c1 or r2 > r1) for r1, c1, r2, c2 in sheet.merges)
    raw_u = sheet.grid[r] if r < len(sheet.grid) else []
    raw_l = sheet.grid[r + 1] if r + 1 < len(sheet.grid) else []
    gap = any(c < len(raw_u) and raw_u[c] is not None and (c >= len(raw_l) or raw_l[c] is None)
              for c in range(len(raw_u)))
    return merged or (gap and len(filled(raw_u)) >= 2)


def find_tables(run, table, file, sheet, grid):
    """Return resolved tables: dicts with header rows, labels and the data row range."""
    m = run.master
    scan = HEADER_SCAN_ROWS
    known_sigs = {l["header_signature"] for l in m.layouts_for(run.inst, table)}

    def strong(labels):
        sig = header_sig(table, labels)
        return (len(known_fields(run, table, labels)) >= 2 or sig in known_sigs
                or m.answer(run.inst, short_hash("hdr", table, sig)) == "header")

    def data_below(c):
        return any(filled(grid[i]) for i in range(c[0] + c[1], len(grid)))

    # a person may have named the heading row by its number (for a row the tool did not offer)
    row_key = short_hash("hdr_at", table, file, sheet.name)
    forced = m.answer(run.inst, row_key)
    forced = int(forced) - 1 if forced and forced.isdigit() and int(forced) <= len(grid) else None

    cands = []      # (row, nrows, labels, K)
    unsure = []     # two-row pairs that fit, but where nothing shows the lower row is a heading row: asked, never joined
    r = 0
    while r < len(grid):
        row = grid[r]
        # a real second heading row names fields itself; a data row under a heading does not.
        # One known word in the lower row is not enough on its own: a data row can hold the value
        # "Recruiter" or "Employer". It needs two known names, or merged cells above it, unless
        # the upper row is not a heading row by itself
        merged_here = any(r1 == r and (c2 > c1 or r2 > r1) for r1, c1, r2, c2 in sheet.merges)
        upper_fields = known_fields(run, table, row)
        lower_fields = known_fields(run, table, grid[r + 1]) if r + 1 < len(grid) else set()
        # when the upper row is a heading row by itself, a real second row names a field the upper row
        # lacks ("Placement" over "Company | Package"). "Employer" under "Company" names nothing new: data
        # counted only where the upper cell is not a field name itself: "Degree" under "Branch" is a value
        under_group = [l for u, l in zip(row, grid[r + 1] if r + 1 < len(grid) else [])
                       if l is not None and not (u is not None and lookup_field(run, table, u))]
        adds = bool(known_fields(run, table, under_group) - upper_fields) and (len(lower_fields) >= 2 or merged_here)
        if pair_qualifies(sheet, grid, r) and (adds or len(upper_fields) < 2):
            labels = pair_labels(grid[r], grid[r + 1])
            # a pair is joined without a question only when the lower row is a heading row by itself (it names
            # two fields), or this institute's saved layout or a person's answer says so. "Company | Offer" over
            # "Stream | Pune | NA" fits the shape too, and the lower row may just as well be the first data row
            pair_sig = header_sig(table, labels)
            sure = (len(lower_fields) >= 2 or pair_sig in known_sigs
                    or m.answer(run.inst, short_hash("hdr", table, pair_sig)) == "header")
            upper_chosen = m.answer(run.inst, short_hash("hdr", table, header_sig(table, row))) == "header"
            if upper_chosen and not sure:
                pass            # a person said the upper row alone is the heading row
            elif strong(labels) or (merged_here and not strong(grid[r + 1]) and not strong(row) and is_texty(grid[r + 1])
                                  and len(known_fields(run, table, labels)) >= len(known_fields(run, table, grid[r + 1]))
                                  and len(known_fields(run, table, labels)) > 0):
                cands.append((r, 2, labels, len(known_fields(run, table, labels))))
                if not sure:
                    unsure.append(cands[-1])
                r += 2
                continue
        if is_texty(row):
            cands.append((r, 1, [tidy(v) if v is not None else None for v in row],
                          len(known_fields(run, table, row))))
        r += 1

    headers = []
    if forced is not None and filled(grid[forced]):
        headers.append((forced, 1, [tidy(v) if v is not None else None for v in grid[forced]], 0))
        cands = [c for c in cands if c[0] > forced]
    asked = forced is None and any(data_below(c) for c in unsure)
    where = "%s / %s" % (file, sheet.name)
    for c in cands:
        if asked:
            break               # the heading row is a person's call: no table is read from this sheet yet
        by_shape = not headers and not strong(c[2]) and plain_heading(run, table, grid, c)
        if (strong(c[2]) or by_shape) and data_below(c):
            if headers and [norm(x) for x in headers[-1][2]] == [norm(x) for x in c[2]]:
                continue                      # the same header again: a repeat inside the data
            headers.append(c)
            if by_shape:
                run.note("Sheets", "Heading row by shape", where,
                         "Row %d: every cell is text, numbers sit under it and known fields fit their values" % (c[0] + 1))

    if not headers:
        # candidates in the first rows; if there are none there, look further down rather than skip the sheet
        top = sorted([c for c in cands if c[0] < scan] or cands, key=lambda c: (-c[3], c[0]))[:3]
        if asked:               # the unsure pair is always among the rows offered, and comes first
            top = unsure[:1] + [c for c in top if c is not unsure[0]][:2]
        skip_key = short_hash("skip_sheet", table, sheet_pattern(sheet.name), header_sig(table, top[0][2]) if top else "")
        if m.answer(run.inst, skip_key) == "skip":
            run.note("Sheets", "Sheet skipped", where, "A person said this sheet is not data")
            return []
        if not top:
            run.note("Sheets", "Sheet skipped", where, "No table found: no row looks like a heading row")
            return []
        best = top[0]
        conf = "medium" if best[3] >= 1 else "low"

        def row_name(c):
            return "rows %d-%d" % (c[0] + 1, c[0] + 2) if c[1] == 2 else "row %d" % (c[0] + 1)

        # a joined pair is one choice; its first row alone is another, so a person can pick either
        offer = []
        for c in top:
            offer.append(c)
            if c[1] == 2:
                offer.append((c[0], 1, [tidy(v) if v is not None else None for v in grid[c[0]]],
                              len(known_fields(run, table, grid[c[0]]))))
        # keyed by layout, not by sheet: sheets that offer the same rows with the same headings share one
        # question, and the answer is saved for each of them
        layout = ["%s=%s" % (row_name(c), header_sig(table, c[2])) for c in offer]
        qid = run.item("header_row", [table] + layout, table=table, source_file=file, source_sheet=sheet.name,
                 raw_value="Which row is the heading row?",
                 rows_affected=len([x for x in grid if filled(x)]),
                 suggestion=row_name(best),
                 suggestion_reason=("Rows %d and %d fit a two-row heading, but row %d may be the first data row. "
                                    "Joined, they match %d known field name(s)" % (best[0] + 1, best[0] + 2, best[0] + 2, best[3]))
                 if asked else ("It matches %d known field name(s)" % best[3]) if best[3]
                 else "No known field name on any row; this is the first row shaped like headings",
                 confidence=conf,
                 samples=" || ".join("%s: %s" % (row_name(c), " | ".join(str(v) for v in c[2] if v is not None)) for c in offer),
                 options=" / ".join(row_name(c) for c in offer) + " / any other row number / skip (not data)",
                 store={"kind": "header_row", "table": table, "skip_key": skip_key, "row_key": row_key, "max_row": len(grid),
                        "rows": {row_name(c).split(" ")[1]: short_hash("hdr", table, header_sig(table, c[2])) for c in offer},
                        "skip_keys": [skip_key], "row_keys": [row_key], "sheets": [[file, sheet.name]]})
        st = next(i for i in run.items if i["queue_id"] == qid)["store"]
        if [file, sheet.name] not in st["sheets"]:          # a further sheet with the same layout
            st["sheets"].append([file, sheet.name])
            st["row_keys"].append(row_key)
            if skip_key not in st["skip_keys"]:
                st["skip_keys"].append(skip_key)
            st["max_row"] = max(st["max_row"], len(grid))
            it = next(i for i in run.items if i["queue_id"] == qid)
            it["raw_value"] = "Which row is the heading row? Same layout on %d sheets: %s" % (
                len(st["sheets"]), ", ".join(s for _, s in st["sheets"]))
        run.mapping.append({"source_file": file, "source_sheet": sheet.name, "table_no": 1, "header_row": "",
                            "raw_header": "(heading row not decided)", "standard_field": "", "decided_by": "pending", "note": ""})
        return []

    # two different heading-like rows touching each other: which one is it?
    for a, b in zip(headers, headers[1:]):
        if a[0] + a[1] == b[0]:
            key = short_hash("hdr_tie", table, header_sig(table, a[2]), header_sig(table, b[2]))
            ans = m.answer(run.inst, key)
            if ans in ("first", "second"):
                headers.remove(b if ans == "first" else a)
                break
            run.item("header_row", [table, "tie", header_sig(table, a[2]), header_sig(table, b[2])], table=table, source_file=file, source_sheet=sheet.name,
                     raw_value="Two rows both look like the heading row", suggestion="row %d" % (a[0] + 1),
                     suggestion_reason="Both match known field names; the first is listed first", confidence="medium",
                     samples=" || ".join("row %d: %s" % (c[0] + 1, " | ".join(str(v) for v in c[2] if v is not None)) for c in (a, b)),
                     options="first / second", store={"kind": "answer", "key": key, "question": "header tie"})
            return []

    out = []
    first = headers[0][0]
    titles = [i + 1 for i in range(first) if filled(grid[i])]
    blanks_above = first - len(titles)
    for i, h in enumerate(headers):
        end = headers[i + 1][0] if i + 1 < len(headers) else len(grid)
        out.append({"no": i + 1, "header_row": h[0], "header_rows": h[1], "labels": h[2],
                    "start": h[0] + h[1], "end": end,
                    "titles": titles if i == 0 else [], "blanks_above": blanks_above if i == 0 else 0})
    if len(out) > 1:
        run.note("Sheets", "Tables on one sheet", where, "%d tables found, each with its own heading row" % len(out))
    return out


# ------------------------------------------------------------------ stages 3 and 4: mapping

def suggest_field(table, label, values):
    """A rule hint for an unknown heading. The skill's AI improves on it in the sitting."""
    vals = [v for v in values if v is not None]
    if not vals:
        return "unused", "The column is empty", "medium"
    nums = [float(str(v).replace(",", "")) for v in vals if numeric_like(v)]
    year_field = "year" if table == "placements" else "batch"
    if len(nums) >= 0.8 * len(vals):
        if all(1950 <= n <= 2100 and n == int(n) for n in nums):
            return year_field, "Whole numbers that look like years (%d to %d)" % (min(nums), max(nums)), "medium"
        if nums == [float(i) for i in range(int(nums[0]), int(nums[0]) + len(nums))] and len(nums) > 2:
            return "unused", "Runs 1, 2, 3...: looks like a serial number", "medium"
        if table == "placements" and min(nums) >= 0.5 and max(nums) <= 100:
            return "pay", "Numbers between %g and %g look like pay in LPA" % (min(nums), max(nums)), "medium"
        if table == "placements" and min(nums) >= 5000:
            return "pay", "Large numbers (%g to %g) look like pay in rupees" % (min(nums), max(nums)), "low"
        return "", "Numbers, but not clearly years or pay", "low"
    texts = [str(v) for v in vals]
    if all(UUID.match(t.strip()) for t in texts):
        return ("record_id" if table == "alumni" else "unused"), "Values are long unique IDs", "medium"
    if all(two_year(t) for t in texts):
        return year_field, "Values like '%s' look like academic years" % texts[0], "medium"
    if sum(1 for t in texts if pay_unit_from_text(t)) >= 0.8 * len(texts):
        return "pay", "Values carry a pay unit, for example '%s'" % texts[0], "medium"
    return "", "Text values; the heading is not a known name", "low"


def samples_of(values, n=8):
    seen = []
    for v in values:
        if v is not None and str(v) not in seen:
            seen.append(str(v))
        if len(seen) >= n:
            break
    return ", ".join(seen)


def classify_rows(run, grid, t, cols, company_cols=()):
    """Split a table's rows into data and non-data.

    A footer is only ever a row at the END of the table (no data row after it) that starts
    with a footer word. It is dropped only when it clearly is not a record: the cell is
    exactly the footer word ("Total") outside the company column (or with no other text in the
    row), or the word is followed by a colon ("Prepared by: ..."), or the row has no company.
    Any other such row is kept and flagged, so cleaning holds it as not_data_unclear
    ("Total-Tech Solutions, Civil, 7"). A row inside the data is always data ("Total Energies").
    """
    footer_words = run.master.placeholders.get("footer_word", set())
    head_norm = [norm(t["labels"][c]) for c in cols]
    lower_norm = [norm(grid[t["start"] - 1][c]) for c in cols]
    counts = {"blank": 0, "trailing": 0, "repeated_header": [], "footer": []}
    live = []       # (row, starts with a footer word, clearly not a record)
    last = None     # the table's last row with anything in it
    for r in range(t["start"], t["end"]):
        vals = [grid[r][c] for c in cols]
        f = filled(vals)
        if not f:
            counts["blank"] += 1
            continue
        last = r
        vn = [norm(v) for v in vals]
        if vn == head_norm or vn == lower_norm:
            counts["repeated_header"].append(r + 1)
            continue
        # the footer word is looked for in the first cell that holds text: a serial number in front
        # of it ("3, Total, ...") does not hide it. A company cell that is exactly a footer word counts too
        texts = [i for i, v in enumerate(vals) if isinstance(v, str) and not numeric_like(v)]
        at_i, word = None, None
        if texts:
            first = norm(vals[texts[0]])
            word = next((w for w in sorted(footer_words, key=len, reverse=True)
                         if first == w or first.startswith(w + " ")), None)
            at_i = texts[0] if word else None
        if not word:
            at_i = next((i for i in texts if cols[i] in company_cols and norm(vals[i]) in footer_words), None)
            word = norm(vals[at_i]) if at_i is not None else None
        clear = exact_word = False
        if word:
            cell = vals[at_i]
            colon = re.match(r"^\W*" + r"\W+".join(re.escape(p) for p in word.split()) + r"\s*:", str(cell), re.I)
            no_company = bool(company_cols) and all(grid[r][c] is None for c in company_cols)
            other_text = any(i != at_i for i in texts)
            exact_word = norm(cell) == word
            exact = exact_word and (cols[at_i] not in company_cols or not other_text)
            clear = exact or bool(colon) or no_company
        live.append((r, bool(word), clear, exact_word))
    data, tail = [], True
    for r, starts, clear, exact_word in reversed(live):
        if not starts:
            tail = False
            data.append((r, False))
        elif tail and clear:
            counts["footer"].append(r + 1)
        else:
            # at the end but not clearly a footer, or clearly a footer but with data after it, or a cell
            # that is exactly the footer word anywhere ("Average, Civil Engineering, 6"): held as
            # not_data_unclear, never dropped and never a silent record. Only a longer name that merely
            # starts with the word, inside the data, is plain data ("Total Energies")
            data.append((r, tail or clear or exact_word))
    data.reverse()
    counts["footer"].sort()
    # empty rows after the last filled row (a csv's ",,,," lines, a sheet's formatted but empty tail) are
    # reported apart: they hold nothing, unlike a blank row between records
    counts["trailing"] = t["end"] - (last + 1 if last is not None else t["start"])
    counts["blank"] -= counts["trailing"]
    counts["last_row"] = last + 1 if last is not None else None
    return data, counts


def map_table(run, table, file, sheet, grid, t):
    m = run.master
    where = "%s / %s" % (file, sheet.name) + (" (table %d)" % t["no"] if t["no"] > 1 else "")
    width = len(grid[0]) if grid else 0
    labels = list(t["labels"]) + [None] * (width - len(t["labels"]))

    def has_data(c):
        return any(grid[r][c] is not None for r in range(t["start"], t["end"]))

    cols = [c for c in range(width) if labels[c] is not None or has_data(c)]
    if not cols:
        return []
    # side-by-side tables: an empty, unnamed column between named ones
    span = range(cols[0], cols[-1] + 1)
    gaps = [c for c in span if c not in cols]
    sig_all = header_sig(table, [labels[c] for c in cols])
    if gaps:
        key = short_hash("split", table, sig_all)
        ans = m.answer(run.inst, key)
        if ans == "separate":
            out, group = [], []
            for c in list(span) + [None]:
                if c is None or c in gaps:
                    if group:
                        sub = dict(t, labels=[labels[i] if i in group else None for i in range(width)],
                                   no=t["no"] * 10 + len(out) + 1)
                        out.extend(_map_columns(run, table, file, sheet, grid, sub, group, where + " cols %s-%s" % (index_to_col(group[0]), index_to_col(group[-1]))))
                        group = []
                else:
                    group.append(c)
            return out
        if ans != "one":
            run.item("table_split", [table, file, sheet.name, t["no"]], table=table, source_file=file, source_sheet=sheet.name,
                     raw_value="An empty column splits the headings into blocks: one table or separate tables?",
                     suggestion="separate", suggestion_reason="Tables placed side by side usually have an empty column between them",
                     samples=" | ".join(str(labels[c]) if c in cols else "(empty)" for c in span),
                     options="one / separate", store={"kind": "answer", "key": key, "question": "side-by-side tables"})
            return []
    for c in cols:
        if labels[c] is None:
            labels[c] = "(no heading, column %s)" % index_to_col(c)
    # the same heading on two columns: name each by its column, so a person can tell them apart
    seen = {}
    for c in cols:
        seen.setdefault(norm(labels[c]), []).append(c)
    for same in seen.values():
        if len(same) > 1:
            for c in same:
                labels[c] = "%s (column %s)" % (labels[c], index_to_col(c))
    t = dict(t, labels=labels)
    return _map_columns(run, table, file, sheet, grid, t, cols, where)


def _map_columns(run, table, file, sheet, grid, t, cols, where):
    m = run.master
    labels = t["labels"]
    sig = header_sig(table, [labels[c] for c in cols])
    profiles = m.layouts_for(run.inst, table)
    profile = next((p for p in profiles if p["header_signature"] == sig), None)
    known_before = (table, sig) in run.layouts_at_start    # saved before this run began
    profile_map = {}
    if profile:
        for part in profile["mapping"].split("; "):
            a, _, f = part.partition("=")
            if f and not f.startswith("("):     # "(year column)" marks a wide column; it is worked out again below
                profile_map[a] = f
    pending = False
    col = {}        # column index -> {"label", "alias", "field", "how"}
    for c in cols:
        alias = norm(labels[c])
        field = profile_map.get(alias) or lookup_field(run, table, labels[c])
        if not field:
            how = "pending"
        elif known_before:
            how = "layout profile"
        elif any(r["table"] == table and r["alias"] == alias and r["institute_id"] == run.inst
                 and r["added_by"] != "seed" for r in m.t["column_aliases"]):
            how = "AI plus person"
        else:
            how = "alias"
        col[c] = {"label": labels[c], "alias": alias, "field": field, "how": how, "note": "", "words": set()}
    # ---- column words: a heading no alias knows ("Name of Recruiting Organisation") takes the one field its
    # words name, only when no other column claims that field. Anything less clear is asked, with the words as a hint
    for c in cols:
        if not col[c]["field"]:
            col[c]["words"] = word_fields(run, table, labels[c])
    for c in cols:
        ws = col[c]["words"]
        if len(ws) == 1:
            f = next(iter(ws))
            if not any(d != c and (col[d]["field"] == f or f in col[d]["words"]) for d in cols):
                col[c].update(field=f, how="column word", note="heading word names '%s'" % f)
    data, counts = classify_rows(run, grid, t, cols, [c for c in cols if col[c]["field"] == "company"])

    def values(c):
        return [grid[r][c] for r, _ in data]

    # ---- wide shapes
    shape = "long"
    wide_rule = ""
    year_cols = [c for c in cols if not col[c]["field"] and (two_year(labels[c]) or re.match(r"^(19|20)\d\d$", norm(labels[c])))]
    comp_cols, pay_cols = {}, {}
    for c in cols:
        mnum = re.match(r"^(.*?)[\s_#-]*(\d{1,2})$", str(labels[c]).strip())
        if mnum and not col[c]["field"]:
            base = lookup_field(run, table, mnum.group(1))
            if base == "company":
                comp_cols[int(mnum.group(2))] = c
            elif base == "pay":
                pay_cols[int(mnum.group(2))] = c
    shape_key = short_hash("shape", table, sig)
    shape_ans = m.answer(run.inst, shape_key) or (profile["shape"] if profile and profile["shape"] != "long" else None)
    if table == "placements" and len(year_cols) >= 2:
        cells = [v for c in year_cols for v in values(c) if v is not None]
        nums = [x for x in (as_number(v) for v in cells) if x is not None]      # "12" typed as text is still 12
        whole = bool(nums) and all(x == int(x) for x in nums)
        decimals = any(x != int(x) for x in nums) or any(isinstance(v, str) and pay_unit_from_text(v) for v in cells)
        if shape_ans in ("wide_by_year_pay", "wide_counts_leave_out", "wide_counts_expand"):
            shape = shape_ans
            for c in year_cols:
                col[c].update(field="(year column)", how="layout profile" if known_before else "AI plus person",
                              note="wide layout: heading is the year")
        elif shape_ans != "not_wide":
            # counts: the tool suggests nothing. A person picks what happens to the sheet, every time
            run.item("table_shape", [table, sig], table=table, source_file=file, source_sheet=sheet.name,
                     raw_value="One column per year: " + ", ".join(str(labels[c]) for c in year_cols),
                     rows_affected=len(data), suggestion="wide_by_year_pay" if decimals else "",
                     suggestion_reason=("The cells have decimals or a pay unit, which looks like pay per year" if decimals
                                        else "The cells are whole numbers, which looks like counts of students, not pay. "
                                        "If they are counts, a person picks: wide_counts_leave_out (no rows from this "
                                        "sheet) or wide_counts_expand (a cell of 12 becomes 12 placement rows with no pay)"
                                        if whole else "The cells are not plain numbers; a person says what they hold"),
                     samples=samples_of(cells),
                     options="wide_by_year_pay / wide_counts_leave_out / wide_counts_expand / not_wide",
                     store={"kind": "answer", "key": shape_key, "question": "table shape"})
            for c in year_cols:
                col[c].update(how="pending", note="waiting for the table shape")
            pending = True
    elif table == "placements" and len(comp_cols) >= 2:
        if shape_ans == "wide_by_company":
            shape = shape_ans
            for n, c in list(comp_cols.items()) + list(pay_cols.items()):
                col[c].update(field="(company %d)" % n if c in comp_cols.values() else "(pay %d)" % n,
                              how="layout profile" if known_before else "AI plus person", note="wide layout: one company per column")
        elif shape_ans != "not_wide":
            run.item("table_shape", [table, sig], table=table, source_file=file, source_sheet=sheet.name,
                     raw_value="Companies spread across columns: " + ", ".join(str(labels[c]) for c in comp_cols.values()),
                     rows_affected=len(data), suggestion="wide_by_company",
                     suggestion_reason="Numbered company columns; each filled one becomes its own placement row",
                     samples=samples_of([v for c in comp_cols.values() for v in values(c)]),
                     options="wide_by_company / not_wide",
                     store={"kind": "answer", "key": shape_key, "question": "table shape"})
            for c in list(comp_cols.values()) + list(pay_cols.values()):
                col[c].update(how="pending", note="waiting for the table shape")
            pending = True

    # ---- unknown headings
    waiting = set(c for c in cols if col[c]["note"].startswith("waiting"))
    for c in cols:
        if col[c]["field"] or c in waiting:
            continue
        sug, why, conf = suggest_field(table, labels[c], values(c))
        ws = sorted(col[c]["words"])
        if len(ws) > 1:
            why = "Heading words name more than one field (%s). %s" % (", ".join(ws), why)
        elif ws:
            claimed = [str(labels[d]) for d in cols if d != c and (col[d]["field"] == ws[0] or ws[0] in col[d]["words"])]
            why = "A heading word names '%s', but so does %s. %s" % (ws[0], ", ".join(claimed), why)
        run.item("column_mapping", [table, col[c]["alias"]], table=table, source_file=file, source_sheet=sheet.name,
                 raw_value=str(labels[c]), rows_affected=len(data), suggestion=sug, suggestion_reason=why,
                 confidence=conf, samples=samples_of(values(c)),
                 options=" / ".join(STANDARD[table] + ["unused"]), ai_may_decide="no",
                 store={"kind": "column_alias", "table": table, "alias": col[c]["alias"]})
        pending = True

    # ---- two columns for one field
    by_field = {}
    for c in cols:
        f = col[c]["field"]
        if f and f != "unused" and not f.startswith("("):
            by_field.setdefault(f, []).append(c)
    for f, cs in by_field.items():
        if len(cs) > 1:
            run.item("column_conflict", [table, sig, f], table=table, source_file=file, source_sheet=sheet.name,
                     raw_value="%s: %s" % (f, " | ".join(str(labels[c]) for c in cs)), rows_affected=len(data),
                     suggestion="", suggestion_reason="Two columns map to '%s'. One must be chosen; the others are kept in audit" % f,
                     samples=" || ".join("%s: %s" % (labels[c], samples_of(values(c), 4)) for c in cs),
                     options=" / ".join(str(labels[c]) for c in cs),
                     store={"kind": "column_conflict", "table": table, "aliases": [col[c]["alias"] for c in cs]})
            for c in cs:
                col[c].update(how="pending", note="two columns map to '%s'" % f)
            pending = True

    field_col = {f: cs[0] for f, cs in by_field.items()}
    settings = {"year_source": "", "pay_unit": "", "pay_range_rule": "", "shape": shape}
    refused = None
    year_fixed = None
    removed = None          # the saved answer when a person removed the rows of a sheet with no year
    year_rule = ""

    if not pending:
        if shape == "wide_counts_leave_out":
            refused = "Wide sheet holds counts of students, not one row per student. A person chose to leave it out"
        elif shape == "wide_counts_expand":
            bad = [v for c in year_cols for v in values(c)
                   if v is not None and not (as_number(v) is not None and as_number(v) == int(as_number(v)) and as_number(v) >= 0)]
            if bad:
                refused = ("Wide counts sheet cannot be expanded: these cells are not whole numbers: %s"
                           % samples_of(bad, 4))
        need = ["company", "batch"] if table == "alumni" else (["company"] if shape != "long" else ["company", "pay"])
        if shape == "wide_by_company":
            need = []
            if not pay_cols and "pay" not in field_col:
                refused = "No pay column found"
        missing = [f for f in need if f not in field_col]
        if missing and not refused:
            refused = "No %s column found" % " or ".join(missing)

    if not pending and not refused and table == "placements":
        # ---- year
        if shape in ("wide_by_year_pay", "wide_counts_expand"):
            settings["year_source"] = "column_headings"
            singles = [str(labels[c]) for c in year_cols if not two_year(labels[c])]
            if singles:
                key = short_hash("year_single", table, sig, "wide")
                wide_rule = m.answer(run.inst, key) or ""
                if wide_rule not in ("graduating", "start"):
                    run.item("year_meaning", [table, sig, "wide"], table=table, source_file=file, source_sheet=sheet.name,
                             raw_value="Column headings hold single years: " + ", ".join(singles), rows_affected=len(data),
                             suggestion="graduating", suggestion_reason="A single year in placement data is usually the passing-out year, but it can be the year the session started",
                             samples=", ".join(singles), options="graduating / start",
                             store={"kind": "answer", "key": key, "question": "single year meaning"})
                    pending = True
        elif "year" in field_col:
            settings["year_source"] = "column"
            singles = [v for v in values(field_col["year"]) if v is not None and not two_year(v) and one_year(v)]
            if singles:
                key = short_hash("year_single", table, sig, col[field_col["year"]]["alias"])
                year_rule = m.answer(run.inst, key) or ""
                if year_rule not in ("graduating", "start"):
                    run.item("year_meaning", [table, sig, "col"], table=table, source_file=file, source_sheet=sheet.name,
                             raw_value="Column '%s' holds single years" % labels[field_col["year"]], rows_affected=len(data),
                             suggestion="graduating", suggestion_reason="A single year in placement data is usually the passing-out year, but it can be the year the session started",
                             samples=samples_of(singles), options="graduating / start",
                             store={"kind": "answer", "key": key, "question": "single year meaning"})
                    pending = True
        else:
            sources = [("sheet_name", sheet.name), ("file_name", os.path.splitext(file)[0])]
            if getattr(sheet, "from_csv", False):
                sources = sources[1:]          # a csv has no sheet; its "sheet name" is the file name
            for source, text in sources:
                y = two_year(text)
                if y:
                    year_fixed, settings["year_source"] = y, source
                    break
                y = one_year(text)
                if y:
                    key = short_hash("year_single", table, sheet_pattern(text), source)
                    ans = m.answer(run.inst, key)
                    if ans in ("graduating", "start"):
                        year_fixed, settings["year_source"] = (y if ans == "graduating" else y + 1), source
                    else:
                        run.item("year_meaning", [table, sheet_pattern(text), source], table=table, source_file=file,
                                 source_sheet=sheet.name, raw_value="'%s' holds one year: %d" % (text, y), rows_affected=len(data),
                                 suggestion="graduating", suggestion_reason="No year column. One year in the %s; it may be the passing-out year or the start of the session" % source.replace("_", " "),
                                 options="graduating / start",
                                 store={"kind": "answer", "key": key, "question": "single year meaning"})
                        pending = True
                    break
            else:
                key = short_hash("year_value", file, sheet.name)
                ans = m.answer(run.inst, key)
                if ans and one_year(ans):
                    year_fixed, settings["year_source"] = one_year(ans), "asked"
                elif m.removal(run.inst, "year_missing", key):
                    # a person removed the rows of this sheet: each one is listed in held_rows as removed_by_person
                    removed = m.removal(run.inst, "year_missing", key)
                else:
                    run.item("year_missing", [file, sheet.name], table=table, source_file=file, source_sheet=sheet.name,
                             raw_value="No year column, and no year in the sheet name or file name", rows_affected=len(data),
                             suggestion="", suggestion_reason="The graduating year must come from a person",
                             options="a year, for example 2023",
                             store={"kind": "answer", "key": key, "question": "graduating year"})
                    pending = True
        # ---- pay unit and ranges
        rupees_from = PAY_RUPEES_FROM

        def big(v):         # fixed rule: this size can only be rupees per year, so no unit question is needed
            first = first_number(v)
            return first is not None and first >= rupees_from

        def no_unit(v):     # a plain number, a range, or "Rs 45000" (rupees, but per year or per month?)
            if numeric_like(v):
                return True
            spaced = " %s " % re.sub(r"(?<=\d)(?=[^\W\d])|(?<=[^\W\d])(?=\d)", " ", norm(v))      # "Rs45000"
            return first_number(v) is not None and not pay_unit_from_text(v) and (
                bool(RANGE.match(str(v))) or "₹" in str(v) or "/-" in str(v)
                or bool(re.search(r" (rs|inr|rupees|rupee) ", spaced)))

        if shape == "wide_counts_expand":
            pay_label, pay_vals, pay_alias = "", [], ""          # the sheet has no pay
        elif shape == "wide_by_year_pay":
            pay_label, pay_vals, pay_alias = "year columns", [v for c in year_cols for v in values(c)], "wide"
        elif shape == "wide_by_company":
            pcs = list(pay_cols.values()) or [field_col["pay"]]
            pay_label, pay_vals, pay_alias = str(labels[pcs[0]]), [v for c in pcs for v in values(c)], col[pcs[0]]["alias"]
        else:
            pc = field_col["pay"]
            pay_label, pay_vals, pay_alias = str(labels[pc]), values(pc), col[pc]["alias"]
        present = [v for v in pay_vals if v is not None]
        unit = pay_unit_from_text(pay_label) if shape != "wide_by_year_pay" else None
        unit_how = "stated in the heading"
        if not unit:
            bare = [v for v in present if no_unit(v) and not big(v)]
            if not bare:
                unit, unit_how = "per_cell", "stated in each cell"
            else:
                key = short_hash("pay_unit", table, sig, pay_alias)
                unit = m.answer(run.inst, key) or (profile["pay_unit"] if profile and profile["pay_unit"] in PAY_UNITS else None)
                unit_how = "confirmed by a person"
                if unit not in PAY_UNITS:
                    nums = [first_number(v) for v in bare if not RANGE.match(str(v))]
                    if nums and max(nums) <= 100:
                        sug, why = "lpa", "Values run from %g to %g, the usual size of LPA figures" % (min(nums), max(nums))
                    elif nums and min(nums) >= 100000:
                        sug, why = "rupees_per_year", "Values run from %g to %g, the usual size of yearly rupee figures" % (min(nums), max(nums))
                    elif nums and min(nums) >= 5000:
                        sug, why = "rupees_per_month", "Values run from %g to %g, which could be monthly rupees" % (min(nums), max(nums))
                    else:
                        sug, why = "", "The size of the values does not point to one unit"
                    bigs = [v for v in present if no_unit(v) and big(v)]
                    if bigs:
                        why += (". The column also holds values of %d or more (%s): they are rupees per year, "
                                "unless the answer is rupees_per_month, which then applies to them too"
                                % (rupees_from, samples_of(bigs, 3)))
                    run.item("pay_unit", [table, sig, pay_alias], table=table, source_file=file, source_sheet=sheet.name,
                             raw_value="Pay column '%s' states no unit" % pay_label, rows_affected=len(bare),
                             suggestion=sug, suggestion_reason=why + ". Below %d, size alone is never used to convert" % rupees_from, confidence="medium" if sug else "low",
                             samples=samples_of(bare), options=" / ".join(PAY_UNITS),
                             store={"kind": "answer", "key": key, "question": "pay unit"})
                    pending = True
        settings["pay_unit"] = unit or ""
        if any(isinstance(v, str) and RANGE.match(v) for v in present):
            key = short_hash("pay_range", table, sig, pay_alias)
            rule = m.answer(run.inst, key) or (profile["pay_range_rule"] if profile else "")
            if rule not in ("lower", "upper", "middle", "hold"):
                run.item("pay_range", [table, sig, pay_alias], table=table, source_file=file, source_sheet=sheet.name,
                         raw_value="Pay column '%s' has ranges" % pay_label,
                         rows_affected=sum(1 for v in present if isinstance(v, str) and RANGE.match(v)),
                         suggestion="", suggestion_reason="A range is not one number. A person chooses how to read it",
                         samples=samples_of([v for v in present if isinstance(v, str) and RANGE.match(v)]),
                         options="lower / upper / middle / hold",
                         store={"kind": "answer", "key": key, "question": "pay range rule"})
                pending = True
            settings["pay_range_rule"] = rule or ""
        if not pending:
            note = {"lpa": "pay is in LPA (%s)" % unit_how,
                    "rupees_per_year": "rupees per year, divided by 100000 (%s)" % unit_how,
                    "rupees_per_month": "rupees per month, x 12 / 100000 (%s)" % unit_how,
                    "per_cell": "unit stated in each cell; %d or more is rupees per year" % rupees_from}[unit]
            if shape == "long":
                col[field_col["pay"]]["note"] = note

    make_ids = False
    if not pending and not refused and table == "alumni" and "record_id" not in field_col:
        key = short_hash("make_ids", sig)
        ans = m.answer(run.inst, key)
        if ans == "yes":
            make_ids = True
            run.note("Alumni", "IDs built from row values", where, "No ID column. Repeated people cannot be detected in this file")
        elif ans == "no":
            refused = "No record ID column, and a person chose not to build IDs from row values"
        else:
            run.item("make_alumni_ids", [sig], table=table, source_file=file, source_sheet=sheet.name,
                     raw_value="No ID column in the alumni file", rows_affected=len(data), suggestion="yes",
                     suggestion_reason="IDs can be built from program, batch, company and designation. Repeated people could then not be detected",
                     options="yes / no", store={"kind": "answer", "key": key, "question": "build alumni IDs"})
            pending = True

    # ---- column_mapping lines and non-data counts
    for c in cols:
        how = col[c]["how"]
        run.mapping.append({"source_file": file, "source_sheet": sheet.name, "table_no": t["no"],
                            "header_row": t["header_row"] + 1, "raw_header": str(labels[c]),
                            "standard_field": col[c]["field"] or "", "decided_by": how, "note": col[c]["note"]})
    nd = []
    if t["titles"]:
        nd.append("title rows %s" % ", ".join(map(str, t["titles"])))
    nd.append("heading row%s %s" % ("s" if t["header_rows"] > 1 else "",
                                    "-".join(str(t["header_row"] + 1 + i) for i in range(t["header_rows"]))))
    if counts["repeated_header"]:
        nd.append("repeated heading rows %s" % ", ".join(map(str, counts["repeated_header"])))
    if counts["footer"]:
        nd.append("footer rows %s" % ", ".join(map(str, counts["footer"])))
    non_data = len(t["titles"]) + t["header_rows"] + len(counts["repeated_header"]) + len(counts["footer"])
    blank = counts["blank"] + t["blanks_above"]
    section = "Placements" if table == "placements" else "Alumni"
    run.note(section, "Rows read", non_data + blank + counts["trailing"] + len(data), where)
    run.note(section, "Non-data rows", non_data, where + ": " + "; ".join(nd))
    run.note(section, "Blank rows", blank, where)
    run.note(section, "Trailing empty rows", counts["trailing"],
             where + (": after the last filled row %d; they hold nothing" % counts["last_row"] if counts["trailing"] else ""))
    run.note(section, "Data rows", len(data), where)
    stat = {"table": table, "where": where, "data_rows": len(data), "records": 0, "state": "mapped"}
    run.table_stats = getattr(run, "table_stats", [])
    run.table_stats.append(stat)

    had_before = any(t0 == table for t0, _ in run.layouts_at_start)
    if had_before and (table, sig) not in run.layouts_at_start:
        known = set()
        for p in profiles:
            known.update(part.partition("=")[0] for part in p["mapping"].split("; "))
        new = [str(labels[c]) for c in cols if col[c]["alias"] not in known]
        run.note("Layout", "Layout changed", where, "Headings differ from this institute's saved layout. New: %s"
                 % (", ".join(new) if new else "none (columns removed or renamed)"))
    elif (table, sig) in run.layouts_at_start:
        run.note("Layout", "Layout profile used", where, profile["layout_id"])

    if refused:
        refuse(run, table, file, sheet.name, refused)
        stat["state"] = "refused"
        return []
    if pending:
        stat["state"] = "waiting for layout answers"
        run.note("Layout", "Sheet waiting", where, "Layout questions are open; this sheet is not cleaned yet")
        return []

    # ---- remember the layout
    mapping_text = "; ".join("%s=%s" % (col[c]["alias"], col[c]["field"]) for c in cols)
    m.save_layout({"institute_id": run.inst, "table": table, "header_signature": sig,
                   "sheet_pattern": sheet_pattern(sheet.name), "header_rows": str(t["header_rows"]),
                   "mapping": mapping_text, "year_source": settings["year_source"], "pay_unit": settings["pay_unit"],
                   "pay_range_rule": settings["pay_range_rule"], "shape": shape,
                   "confirmed_by": "sitting" if not profile else profile["confirmed_by"],
                   "confirmed_on": __import__("master").today() if not profile else profile["confirmed_on"]})

    if year_fixed:
        run.note(section, "Graduating year", year_fixed, "%s: no year column; taken from the %s" % (where, settings["year_source"].replace("_", " ")))
    # ---- build standard rows
    unused = [c for c in cols if col[c]["field"] == "unused"]
    rows = []

    def base(r, flag):
        other = " | ".join("%s=%s" % (labels[c], grid[r][c]) for c in unused if grid[r][c] is not None)
        # "src" names the table the row came from: the sheet, plus "(table 2)" for a second table on it
        return {"table": table, "file": file, "sheet": sheet.name, "src": where.partition(" / ")[2], "row": r + 1, "other": other,
                "maybe_footer": flag, "pay_unit": settings["pay_unit"], "pay_range_rule": settings["pay_range_rule"],
                "year_rule": year_rule, "make_id": make_ids, "removed": removed}

    def get(r, f):
        return grid[r][field_col[f]] if f in field_col else None

    for r, flag in data:
        if shape == "long":
            row = base(r, flag)
            for f in STANDARD[table]:
                row[f] = get(r, f)
            if table == "placements" and year_fixed:
                row["year"], row["year_fixed"] = year_fixed, True
            rows.append(row)
        elif shape in ("wide_by_year_pay", "wide_counts_expand"):
            for c in year_cols:
                if grid[r][c] is None:
                    continue
                year = two_year(labels[c]) or (one_year(labels[c]) or 0) + (1 if wide_rule == "start" else 0) or None
                # pay sheet: the cell is one student's pay. Counts sheet: the cell says how many students,
                # so it becomes that many records, each without pay (one row = one placed student)
                for _ in range(1 if shape == "wide_by_year_pay" else int(as_number(grid[r][c]))):
                    row = base(r, flag)
                    row.update(program=get(r, "program"), branch=get(r, "branch"), company=get(r, "company"),
                               pay=grid[r][c] if shape == "wide_by_year_pay" else None,
                               no_pay=shape == "wide_counts_expand", year_fixed=True, year=year)
                    rows.append(row)
        elif shape == "wide_by_company":
            for n, c in sorted(comp_cols.items()):
                if grid[r][c] is None:
                    continue
                row = base(r, flag)
                pay = grid[r][pay_cols[n]] if n in pay_cols else get(r, "pay")
                row.update(program=get(r, "program"), branch=get(r, "branch"), company=grid[r][c], pay=pay,
                           year=year_fixed if year_fixed else get(r, "year"), year_fixed=bool(year_fixed))
                rows.append(row)
    stat["records"] = len(rows)
    if shape != "long":
        run.note(section, "Rows reshaped", len(rows), "%s: %d wide rows became %d placement records (%s)%s"
                 % (where, len(data), len(rows), shape,
                    "; a person chose to expand the counts, so these records have no pay" if shape == "wide_counts_expand" else ""))
    return rows
