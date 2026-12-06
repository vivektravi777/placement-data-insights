"""Data audit for institute placement + alumni files.

Part 1 evidence for this assignment. Not part of the clean-up tool: the skill in
skills/raw-data-cleanup/ never uses this script.

Reads the two raw files, changes nothing, and writes one issue list in two versions:
  private/issues_full.md  real examples (private, never committed)
  case-study/issue_list.md masked examples (safe to share)

Run:
  python case-study/audit.py --placement <folder>/<file>.xlsx --alumni <folder>/<file>.csv

Standard library only. Settings live in case-study/audit_config.json.
"""
import argparse
import collections
import csv
import difflib
import hashlib
import json
import re
import statistics
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {"m": M}
Counter = collections.Counter

TOOL = "Tool"      # a script can fix it safely
HUMAN = "Human"    # a person must decide
LIMIT = "Limit"    # cannot be fixed; must be stated next to the insight


# ---------------------------------------------------------------- reading

def read_xlsx(path):
    """Return [{name, state, header, rows:[(row_number, [cell,...])], hyperlinks}]."""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
            shared.append("".join(t.text or "" for t in si.iter("{%s}t" % M)))
    rels = {r.get("Id"): r.get("Target")
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    sheets = []
    for sh in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", NS):
        target = rels[sh.get("{%s}id" % R)]
        part = target[1:] if target.startswith("/") else "xl/" + target
        root = ET.fromstring(z.read(part))
        raw_rows = []
        for row in root.iter("{%s}row" % M):
            cells = {}
            for c in row.findall("m:c", NS):
                v = c.find("m:v", NS)
                kind = c.get("t")
                if kind == "s" and v is not None:
                    value = shared[int(v.text)]
                elif kind == "inlineStr":
                    value = "".join(t.text or "" for t in c.iter("{%s}t" % M))
                else:
                    value = v.text if v is not None else None
                letters = re.match(r"[A-Z]+", c.get("r")).group()
                index = 0
                for ch in letters:
                    index = index * 26 + ord(ch) - 64
                cells[index - 1] = (value, "text" if kind in ("s", "inlineStr", "str") else "number")
            raw_rows.append((int(row.get("r")), cells))
        if not raw_rows:
            sheets.append({"name": sh.get("name"), "state": sh.get("state") or "visible",
                           "header": [], "rows": [], "hyperlinks": 0})
            continue
        first = raw_rows[0][1]
        width = max(first) + 1
        header = [(first.get(i, (None,))[0] or "") for i in range(width)]
        rows = [(n, [cells.get(i, (None, None)) for i in range(max(width, max(cells, default=-1) + 1))])
                for n, cells in raw_rows[1:]]
        sheets.append({"name": sh.get("name"), "state": sh.get("state") or "visible",
                       "header": header, "rows": rows,
                       "hyperlinks": len(list(root.iter("{%s}hyperlink" % M)))})
    return sheets


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


# ---------------------------------------------------------------- text helpers

def head_key(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip().lower()


def safe_key(s):
    """Differences a tool may remove without asking: case, spacing, hidden characters."""
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", " ", s).strip().casefold()


def strip_notes(s):
    """Drop bracketed notes: 'Acme(P)' -> 'Acme'."""
    return re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", s or "")


def make_loose_key(legal_suffixes):
    pattern = re.compile(r"\b(%s)\b" % "|".join(map(re.escape, legal_suffixes)))

    def loose_key(s):
        """Differences a human must approve: legal suffixes, punctuation, bracketed notes."""
        s = safe_key(strip_notes(s)).replace("&", " and ")
        s = re.sub(r"[^a-z0-9 ]", " ", s)
        s = pattern.sub(" ", s)
        return re.sub(r"\s+", "", s)
    return loose_key


def mask(s):
    """Hide the value, keep its shape: 'Acme ' -> 'Xxxx.' so case and space problems stay visible."""
    out = []
    text = s or ""
    stripped_len = len(text.rstrip())
    lead = len(text) - len(text.lstrip())
    for i, ch in enumerate(text):
        if ch == "\xa0":
            out.append("[NBSP]")
        elif ch == "\ufffd":
            out.append("[?]")
        elif ch.isspace():
            out.append("[space]" if (i < lead or i >= stripped_len) else " ")
        elif ch.isupper():
            out.append("X")
        elif ch.isalpha():
            out.append("x")
        elif ch.isdigit():
            out.append("9")
        else:
            out.append(ch)
    return "".join(out)


def show(s):
    """Real value, with hidden characters made visible."""
    text = s or ""
    core = text.strip().replace("\xa0", "[NBSP]").replace("\ufffd", "[?]")
    lead = "[space]" * (len(text) - len(text.lstrip()))
    trail = "[space]" * (len(text) - len(text.rstrip()))
    return lead + core + trail


def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


# ---------------------------------------------------------------- issue model

class Issue:
    def __init__(self, id, file, title, count, severity, owner, why, action,
                 examples=(), public_examples=None, note=""):
        self.id, self.file, self.title, self.count = id, file, title, count
        self.severity, self.owner, self.why, self.action = severity, owner, why, action
        self.examples = list(examples)
        self.public_examples = self.examples if public_examples is None else list(public_examples)
        self.note = note


def pairs(counter, limit=8, fmt=show):
    return ["`%s` x%d" % (fmt(k), n) for k, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]


# ---------------------------------------------------------------- placement checks

def audit_placement(sheets, cfg, loose_key):
    issues, summary = [], []
    roles_cfg = {role: set(names) for role, names in cfg["placement_columns"].items()}
    degree_words = [w.lower() for w in cfg["expected_degree_words"]]
    lo, hi = cfg["pay_expected_range_lpa"]
    known_tags = {t.lower() for t in cfg["known_offer_tags"]}

    records = []            # one per real row
    header_sets = {}
    unknown_heads, padded_heads, bad_sheet_names = [], [], []
    blank_notes, blank_total = [], 0
    split_sheets, pay_no_unit = [], []
    hyperlinks = 0
    hidden_sheets = []

    for sh in sheets:
        name = sh["name"]
        if sh["state"] != "visible":
            hidden_sheets.append(name)
        m = re.fullmatch(r"\s*(\d{4})\s*[-/]\s*(\d{2}|\d{4})\s*", name)
        grad_year = int(m.group(1)) + 1 if m else None
        if not m:
            bad_sheet_names.append(name)
        header_sets[name] = sh["header"]
        hyperlinks += sh["hyperlinks"]

        cols = {}
        for i, h in enumerate(sh["header"]):
            if h != h.strip() or "\xa0" in h:
                padded_heads.append("%s: `%s`" % (name, show(h)))
            role = next((r for r, names in roles_cfg.items() if head_key(h) in names), None)
            if role is None:
                unknown_heads.append("%s: `%s`" % (name, show(h)))
            elif role not in cols:
                cols[role] = i
        has_dept = "department" in cols
        if has_dept:
            split_sheets.append(name)
        if "pay" in cols and not re.search(r"lpa|lakh|ctc", head_key(sh["header"][cols["pay"]])):
            pay_no_unit.append("%s: `%s`" % (name, sh["header"][cols["pay"]].strip()))

        width = len(sh["header"])
        blanks = [n for n, cells in sh["rows"] if all(not (c[0] or "").strip() for c in cells[:width])]
        if blanks:
            blank_total += len(blanks)
            blank_notes.append("%s: %d blank rows (sheet rows %d to %d)" % (name, len(blanks), blanks[0], blanks[-1]))
        blank_set = set(blanks)

        real = 0
        for n, cells in sh["rows"]:
            if n in blank_set:
                continue
            real += 1
            get = lambda role: (cells[cols[role]] if role in cols and cols[role] < len(cells) else (None, None))
            records.append({
                "sheet": name, "row": n, "grad_year": grad_year,
                "program": (get("branch_or_program")[0] or ""),
                "department": (get("department")[0] or "") if has_dept else None,
                "company": (get("company")[0] or ""),
                "pay": get("pay")[0], "pay_kind": get("pay")[1],
                "raw": tuple(c[0] for c in cells[:width]),
            })
        summary.append((name, grad_year, len(sh["rows"]), len(blanks), real))

    # P01 headings
    distinct_headers = {tuple(head_key(h) for h in hs) for hs in header_sets.values()}
    if len(distinct_headers) > 1 or padded_heads:
        ex = ["%s: %s" % (n, ", ".join("`%s`" % show(h) for h in hs)) for n, hs in header_sets.items()]
        issues.append(Issue("P01", "Placement", "Column headings differ between sheets",
                            len(distinct_headers), "High", TOOL,
                            "Sheets cannot be stacked into one table until every heading maps to one standard name.",
                            "Tool maps headings using case-study/audit_config.json. Stray spaces in headings are ignored.",
                            ex + (["Headings with stray spaces: " + "; ".join(padded_heads)] if padded_heads else [])))
    if unknown_heads:
        issues.append(Issue("P02", "Placement", "Heading the tool does not recognise", len(unknown_heads),
                            "High", HUMAN, "An unmapped column is silently left out of every insight.",
                            "Add the heading to case-study/audit_config.json under the right column, then run again.",
                            unknown_heads))
    if bad_sheet_names or hidden_sheets:
        issues.append(Issue("P03", "Placement", "Sheet name is not a year like 2022-23, or sheet is hidden",
                            len(bad_sheet_names) + len(hidden_sheets), "High", HUMAN,
                            "The graduating year comes from the sheet name. A wrong name puts offers in the wrong year.",
                            "Rename the sheet to the academic year, or tell the tool which year it is.",
                            ["Not a year: `%s`" % s for s in bad_sheet_names] + ["Hidden: `%s`" % s for s in hidden_sheets]))
    if blank_total:
        issues.append(Issue("P04", "Placement", "Blank rows inside the data", blank_total, "Medium", TOOL,
                            "Row counts overstate the number of offers if blank rows are counted.",
                            "Tool drops rows where every cell is empty and reports how many.", blank_notes))

    # Branch labels
    def branch_label(r):
        return r["program"] if r["department"] is None else "%s | %s" % (r["program"], r["department"])
    by_sheet_labels = collections.defaultdict(Counter)
    for r in records:
        by_sheet_labels[r["sheet"]][branch_label(r)] += 1
    def branch_key(label):
        """Branch label without the degree word, case, spacing or punctuation."""
        text = re.sub(r"b\.?\s?tech\.?", " ", safe_key(label).replace("&", "and"))
        return re.sub(r"[^a-z0-9]", "", text)
    all_labels = Counter()
    for c in by_sheet_labels.values():
        all_labels.update(c)
    format_groups = collections.defaultdict(Counter)
    for label, n in all_labels.items():
        format_groups[branch_key(label)][label] += n
    variant_groups = {k: v for k, v in format_groups.items() if len(v) > 1}
    ex = ["%s: %d different labels" % (s, len(c)) for s, c in by_sheet_labels.items()]
    ex += ["Same branch, different typing: " + " / ".join("`%s` x%d" % (show(k), n) for k, n in sorted(v.items()))
           for _, v in sorted(variant_groups.items())]
    issues.append(Issue("P05", "Placement", "Branch is written differently across and within sheets",
                        len(all_labels), "High", HUMAN,
                        "Branch-wise counts and salary bands split across labels. Short and long forms "
                        "(for example a short code in one year, the full name in another) need a human-approved map.",
                        "Tool fixes case, spacing and dash typing. A person approves one branch map per institute; "
                        "the tool then applies it and stops on any label not in the map.", ex))
    if split_sheets:
        issues.append(Issue("P06", "Placement", "Branch is split over two columns in some sheets",
                            len(split_sheets), "Medium", TOOL,
                            "The same field has a different shape in different years.",
                            "Tool joins the two columns into one branch field.",
                            ["%s: degree in one column, department in another" % s for s in split_sheets]))

    only_one = []
    label_sheets = collections.defaultdict(set)
    for s, c in by_sheet_labels.items():
        for label in c:
            label_sheets[branch_key(label)].add(s)
    for key, ss in sorted(label_sheets.items()):
        if len(ss) == 1:
            spellings = format_groups[key]
            only_one.append("%s only in %s (x%d)" % (" / ".join("`%s`" % show(l) for l in sorted(spellings)),
                                                     next(iter(ss)), sum(spellings.values())))
    if only_one:
        issues.append(Issue("P07", "Placement", "Branch name appears in one sheet only", len(only_one), "Medium", HUMAN,
                            "It may be a new branch, a closed branch, or the same branch under another name. "
                            "Year-on-year branch trends depend on which.",
                            "A person confirms each one in the branch map.", only_one))

    odd_degree = Counter()
    for r in records:
        text = (r["program"] + " " + (r["department"] or "")).lower()
        degree_field = r["program"].lower()
        if not any(w in degree_field for w in degree_words) or re.search(r"\b(mca|mba|m\.?tech|msc|bca|diploma)\b", text):
            odd_degree["%s: %s" % (r["sheet"], branch_label(r))] += 1
    if odd_degree:
        issues.append(Issue("P08", "Placement", "Row does not look like the expected degree (B.Tech)",
                            sum(odd_degree.values()), "Medium", HUMAN,
                            "Offers from another degree would be mixed into B.Tech numbers.",
                            "A person decides keep or drop. Tool never drops them by itself.",
                            pairs(odd_degree, 12)))
    misplaced = Counter()
    for r in records:
        if r["department"] is not None and re.search(r"engineering|technology", r["program"], re.I):
            misplaced["%s row %d: `%s` | `%s`" % (r["sheet"], r["row"], r["program"], r["department"])] += 1
    if misplaced:
        issues.append(Issue("P09", "Placement", "Branch typed into the degree column", sum(misplaced.values()),
                            "Low", TOOL, "The row breaks the two-column pattern of its sheet.",
                            "Tool reads the branch from whichever column holds it and reports the row.",
                            sorted(misplaced)[:8]))

    # Pay
    text_pay, bad_pay, nums = [], [], []
    for r in records:
        value = r["pay"]
        if value is None or not str(value).strip():
            bad_pay.append("%s row %d: empty" % (r["sheet"], r["row"]))
            continue
        try:
            number = float(value)
            if r["pay_kind"] == "text":
                text_pay.append("%s row %d: `%s` (number stored as text)" % (r["sheet"], r["row"], value))
            nums.append((number, r))
        except ValueError:
            m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(lpa|lakhs?|l)\.?\s*", str(value), re.I)
            if m:
                text_pay.append("%s row %d: `%s`" % (r["sheet"], r["row"], value))
                nums.append((float(m.group(1)), r))
            else:
                bad_pay.append("%s row %d: `%s`" % (r["sheet"], r["row"], value))
    if text_pay:
        issues.append(Issue("P10", "Placement", "Pay typed as text with a unit", len(text_pay), "Medium", TOOL,
                            "Text cells are skipped by averages and bands, so those offers vanish from salary insights.",
                            "Tool strips a trailing LPA / lakh unit and keeps the number.", text_pay[:10]))
    if bad_pay:
        issues.append(Issue("P11", "Placement", "Pay is empty or cannot be read as a number", len(bad_pay), "High", HUMAN,
                            "The offer cannot be placed in any salary band.",
                            "A person supplies the value or marks it unknown.", bad_pay[:10]))
    out_of_range = ["%s row %d: %s" % (r["sheet"], r["row"], ("%g" % x)) for x, r in nums if x < lo or x > hi]
    if out_of_range:
        issues.append(Issue("P12", "Placement", "Pay outside the usual range (%g to %g LPA)" % (lo, hi),
                            len(out_of_range), "Low", HUMAN,
                            "One wrong figure (for example monthly pay, or rupees instead of lakhs) distorts the average "
                            "and the top band. It may also be a genuine top offer.",
                            "Tool flags only. A person confirms. Use the median, not the mean, in insights.",
                            sorted(out_of_range)))
    if pay_no_unit:
        issues.append(Issue("P13", "Placement", "Pay heading does not state the unit", len(pay_no_unit), "Medium", HUMAN,
                            "Salary bands assume lakhs per year. A sheet in another unit would be wrong by a large factor.",
                            "A person confirms the unit once per institute. See Assumptions.", pay_no_unit))

    # Company
    companies = Counter(r["company"] for r in records)
    hidden = Counter()
    for c, n in companies.items():
        if c != c.strip() or "\xa0" in c or "  " in c:
            hidden[c] += n
    if hidden:
        issues.append(Issue("P14", "Placement", "Company has stray spaces or hidden characters", sum(hidden.values()),
                            "High", TOOL,
                            "The eye sees one name; the computer counts two. Top-recruiter counts split.",
                            "Tool trims spaces and replaces hidden non-breaking spaces.",
                            pairs(hidden, 8), pairs(hidden, 8, mask),
                            note="%d different spellings affected" % len(hidden)))
    special = Counter({c: n for c, n in companies.items() if "\ufffd" not in c and re.search(r"[^\x00-\x7f\xa0]", c)})
    if special:
        issues.append(Issue("P15", "Placement", "Company has curly quotes or accented letters", sum(special.values()),
                            "Low", TOOL, "A curly apostrophe and a straight one look alike but do not match.",
                            "Tool converts curly quotes to straight ones. Accented letters are kept.",
                            pairs(special, 8), pairs(special, 8, mask)))
    damaged = Counter({c: n for c, n in companies.items() if "\ufffd" in c})
    if damaged:
        issues.append(Issue("P26", "Placement", "Company has damaged characters (shown as [?])", sum(damaged.values()),
                            "Low", HUMAN, "The original letter was lost; the name will not match its clean spelling.",
                            "A person retypes the name once; the tool remembers it in the alias list.",
                            pairs(damaged, 8), pairs(damaged, 8, mask)))

    def variant_issue(id, file, values, title_safe, title_loose, sev):
        safe_groups = collections.defaultdict(Counter)
        for c, n in values.items():
            safe_groups[safe_key(c)][c] += n
        safe_multi = {k: v for k, v in safe_groups.items() if len(v) > 1}
        loose_groups = collections.defaultdict(Counter)
        for k, v in safe_groups.items():
            canonical = max(v.items(), key=lambda kv: (kv[1], kv[0]))[0].strip()
            loose_groups[loose_key(k)][canonical] += sum(v.values())
        loose_multi = {k: v for k, v in loose_groups.items() if k and len(v) > 1}
        out = []
        if safe_multi:
            ordered = sorted(safe_multi.values(), key=lambda v: (-sum(v.values()), sorted(v)))
            out.append(Issue(id[0], file, title_safe, len(safe_multi), sev, TOOL,
                             "Same company, different case or spacing. Counts split, so rankings are wrong.",
                             "Tool merges names that differ only by case, spacing or hidden characters.",
                             [" / ".join(pairs(v, 5)) for v in ordered[:8]],
                             [" / ".join(pairs(v, 5, mask)) for v in ordered[:8]],
                             note="%d rows sit in these groups" % sum(sum(v.values()) for v in safe_multi.values())))
        if loose_multi:
            ordered = sorted(loose_multi.values(), key=lambda v: (-sum(v.values()), sorted(v)))
            out.append(Issue(id[1], file, title_loose, len(loose_multi), sev, HUMAN,
                             "Probably one company written with or without 'Ltd', 'India', a bracketed note or a "
                             "division name. Could also be two separate legal entities. A wrong merge is as harmful "
                             "as a missed one.",
                             "Tool proposes each group. A person approves it once; the approved alias list is reused "
                             "for every later file.",
                             [" / ".join(pairs(v, 5)) for v in ordered[:10]],
                             [" / ".join(pairs(v, 5, mask)) for v in ordered[:10]],
                             note="%d rows sit in these groups" % sum(sum(v.values()) for v in loose_multi.values())))
        keys = sorted(k for k in loose_groups if len(k) >= 5)
        near = []
        for i, a in enumerate(keys):
            for b in difflib.get_close_matches(a, keys[i + 1:], n=3, cutoff=0.9):
                near.append((max(loose_groups[a]), max(loose_groups[b])))
        if near:
            out.append(Issue(id[2], file, "Company names that are nearly the same (possible typos)", len(near), "Medium",
                             HUMAN, "A one-letter typo creates a second company. Two truly different companies can "
                             "also look alike, so a tool must not merge these.",
                             "Tool lists the pairs. A person marks each as same or different.",
                             ["`%s` ~ `%s`" % (show(a), show(b)) for a, b in near[:12]],
                             ["`%s` ~ `%s`" % (mask(a), mask(b)) for a, b in near[:12]]))
        return out, safe_groups, loose_groups

    v_issues, p_safe, p_loose = variant_issue(
        ("P16", "P17", "P18"), "Placement", companies,
        "Same company in different case or spacing", "Same company with different suffix, note or division", "High")
    issues.extend(v_issues)

    tags, tagged_rows, unknown_tag_rows = Counter(), 0, 0
    pay_in_name, multi_company = [], []
    for r in records:
        c = r["company"]
        found = re.findall(r"\(([^)]*)\)", c)
        if found:
            tagged_rows += 1
            for t in found:
                tags[t.strip()] += 1
            if any(t.strip().lower() not in known_tags for t in found):
                unknown_tag_rows += 1
        if any(re.fullmatch(r"\s*\d+(\.\d+)?\s*", t) for t in found):
            pay_in_name.append("%s row %d: `%s`" % (r["sheet"], r["row"], show(c)))
        if "," in strip_notes(c) or "," in c and c.count("(") > 1:
            multi_company.append("%s row %d: `%s`" % (r["sheet"], r["row"], show(c)))
    if tags:
        known = Counter({t: n for t, n in tags.items() if t.lower() in known_tags})
        other = Counter({t: n for t, n in tags.items() if t.lower() not in known_tags})
        issues.append(Issue("P19", "Placement", "Notes typed inside the company cell", tagged_rows, "High", HUMAN,
                            "A note such as an offer type makes 'Acme(P)' and 'Acme' two recruiters, and hides useful "
                            "information (offer type) inside a name.",
                            "A person approves the list of known tags once. Tool moves known tags to a separate "
                            "'note' column. Unknown bracket text is left alone and listed.",
                            ["Known tags: " + ", ".join(pairs(known, 12)), "Other bracket text: " + ", ".join(pairs(other, 15))],
                            ["Known tags: " + ", ".join(pairs(known, 12)),
                             "Other bracket text: %d different values on %d rows (hidden here; see private report)"
                             % (len(other), unknown_tag_rows)]))
    if pay_in_name:
        issues.append(Issue("P20", "Placement", "A number is typed inside the company name", len(pay_in_name), "Medium",
                            HUMAN, "It may be the real pay or a stipend, and it disagrees with the pay column.",
                            "A person decides which figure is right.", pay_in_name[:8],
                            ["%d rows (values hidden; see private report)" % len(pay_in_name)]))
    if multi_company:
        issues.append(Issue("P21", "Placement", "Company cell holds a comma (two companies, or a city)",
                            len(multi_company), "Medium", HUMAN,
                            "Two offers in one row are counted as one offer at a company that does not exist.",
                            "A person splits the row or removes the city.", multi_company[:8],
                            ["%d rows (values hidden; see private report)" % len(multi_company)]))

    # Repeats and spread
    dup = Counter(r["raw"] + (r["sheet"],) for r in records)
    dup_rows = sum(n for n in dup.values() if n > 1)
    if dup_rows:
        biggest = max(dup.values())
        issues.append(Issue("P22", "Placement", "Rows identical to another row in the same sheet", dup_rows, "High", LIMIT,
                            "With no student ID, a pasted-twice row looks exactly like two students hired by the same "
                            "company at the same pay. Removing 'duplicates' would delete real offers.",
                            "Tool never removes repeats. It reports the count so the institute can confirm. "
                            "State next to offer counts: 'one row = one offer, repeats kept'.",
                            ["%d of %d rows have at least one identical twin" % (dup_rows, len(records)),
                             "%d distinct repeated combinations; the largest repeats %d times" %
                             (sum(1 for n in dup.values() if n > 1), biggest)]))
    spread = collections.defaultdict(set)
    for x, r in nums:
        spread[(r["sheet"], safe_key(r["company"]))].add(x)
    wide = {k: v for k, v in spread.items() if len(v) > 1}
    if wide:
        worst = max(wide.items(), key=lambda kv: (len(kv[1]), kv[0]))
        issues.append(Issue("P23", "Placement", "One company pays several different packages in one year", len(wide),
                            "Medium", TOOL,
                            "'Company X pays N' is not one number. A single figure per company would mislead.",
                            "Tool reports minimum, median and maximum per company, never a single value.",
                            ["%d company-year pairs have more than one pay value" % len(wide),
                             "Widest: %d different values, from %g to %g LPA" % (len(worst[1]), min(worst[1]), max(worst[1]))]))
    if hyperlinks:
        issues.append(Issue("P24", "Placement", "Cells carry web links", hyperlinks, "Low", TOOL,
                            "Harmless, but shows the file was hand-edited.", "Tool ignores links and keeps the text.",
                            ["%d linked cells" % hyperlinks]))
    issues.append(Issue("P25", "Placement", "No role and no sector column", 2, "High", LIMIT,
                        "'Top roles' cannot come from the placement file at all. 'Top sectors' needs a "
                        "company-to-sector list built outside these files.",
                        "A person builds and owns a company-to-sector list. Roles come from alumni designations only, "
                        "and must be labelled 'current role', not 'role offered'.",
                        ["Columns present: branch, company, pay. Missing: role / designation, sector, student ID, offer date"]))

    pay_summary = []
    for name, *_ in summary:
        xs = sorted(x for x, r in nums if r["sheet"] == name)
        if xs:
            pay_summary.append((name, len(xs), xs[0], statistics.median(xs), xs[-1]))
    return issues, summary, pay_summary, records, p_loose


# ---------------------------------------------------------------- alumni checks

def audit_alumni(path, cfg, loose_key):
    issues = []
    raw = Path(path).read_bytes()
    try:
        text = raw.decode("utf-8-sig")
        encoding_note = None
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
        encoding_note = "File is not UTF-8; read as Windows-1252"
    reader = csv.reader(text.splitlines())
    header = next(reader)
    cols, unknown = {}, []
    for i, h in enumerate(header):
        role = next((r for r, names in cfg["alumni_columns"].items() if head_key(h) in names), None)
        if role is None:
            unknown.append("`%s`" % show(h))
        else:
            cols.setdefault(role, i)
    missing = [r for r in cfg["alumni_columns"] if r not in cols]
    if unknown or missing:
        issues.append(Issue("A01", "Alumni", "Heading not recognised, or expected column missing",
                            len(unknown) + len(missing), "High", HUMAN,
                            "A missing column removes a whole insight.",
                            "Add the heading to case-study/audit_config.json, or ask the institute for the column.",
                            ["Unknown: " + ", ".join(unknown) if unknown else "Unknown: none",
                             "Missing: " + (", ".join(missing) or "none")]))
    if encoding_note:
        issues.append(Issue("A02", "Alumni", "File encoding is not standard", 1, "Medium", TOOL,
                            "Accented letters turn into junk characters.", "Tool converts to UTF-8.", [encoding_note]))
    rows = []
    ragged = 0
    for line in reader:
        if len(line) != len(header):
            ragged += 1
        if not any(v.strip() for v in line):
            continue
        rows.append({role: (line[i] if i < len(line) else "") for role, i in cols.items()})
    if ragged:
        issues.append(Issue("A03", "Alumni", "Row has the wrong number of columns", ragged, "High", HUMAN,
                            "Values shift into the wrong column.", "A person fixes the row in the source.",
                            ["%d rows" % ragged]))
    get = lambda r, k: r.get(k, "")

    blanks = Counter()
    for r in rows:
        for k in cols:
            if not get(r, k).strip():
                blanks[k] += 1
    if blanks:
        issues.append(Issue("A04", "Alumni", "Empty cells", sum(blanks.values()), "Medium", HUMAN,
                            "The record drops out of whichever insight needs that field.",
                            "Tool keeps the row and marks the field unknown.", pairs(blanks)))

    ids = Counter(get(r, "uuid") for r in rows)
    repeated = {k: n for k, n in ids.items() if n > 1}
    if repeated:
        by = collections.defaultdict(list)
        for r in rows:
            if get(r, "uuid") in repeated:
                by[get(r, "uuid")].append(r)
        same = sum(1 for rs in by.values() if len({tuple(sorted(x.items())) for x in rs}) == 1)
        differs = Counter()
        for rs in by.values():
            for k in cols:
                if len({get(x, k) for x in rs}) > 1:
                    differs[k] += 1
        issues.append(Issue("A05", "Alumni", "Same UUID on more than one row", len(repeated), "Medium", HUMAN,
                            "One person is counted twice. If the rows disagree, one of them is wrong.",
                            "Tool removes a repeat only when the rows are fully identical. If they differ, a person "
                            "picks the right row.",
                            ["%d UUIDs repeat, covering %d rows" % (len(repeated), sum(repeated.values())),
                             "Fully identical repeats: %d. Repeats that disagree: %d (fields that differ: %s)"
                             % (same, len(repeated) - same, ", ".join(sorted(differs)) or "none")]))
    bad_shape = [k for k in ids if not re.fullmatch(r"[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", k)]
    if bad_shape:
        issues.append(Issue("A06", "Alumni", "UUID is not in the standard shape", len(bad_shape), "Medium", HUMAN,
                            "A broken ID may hide a repeat or a damaged row.", "A person checks the source.",
                            ["%d values" % len(bad_shape)]))
    twins = Counter(tuple(get(r, k) for k in cols if k != "uuid") for r in rows)
    twin_groups = sum(1 for n in twins.values() if n > 1)
    if twin_groups:
        issues.append(Issue("A07", "Alumni", "Different UUIDs with identical program, batch, company and designation",
                            twin_groups, "Low", LIMIT,
                            "Could be classmates in the same job, or one person entered twice under two IDs. "
                            "The file cannot tell which.",
                            "Tool keeps all. Reported for awareness only.",
                            ["%d groups, %d rows" % (twin_groups, sum(n for n in twins.values() if n > 1))]))

    lo, hi = cfg["batch_year_range"]
    batch = Counter(get(r, "batch").strip() for r in rows)
    not_year = Counter({b: n for b, n in batch.items() if not re.fullmatch(r"\d{4}", b)})
    if not_year:
        issues.append(Issue("A08", "Alumni", "Batch is not a year", sum(not_year.values()), "Medium", HUMAN,
                            "These alumni drop out of every year-based view. Values such as #VALUE! are Excel formula "
                            "errors exported as text.",
                            "Tool marks the year unknown and keeps the row. The institute supplies the year if it can.",
                            pairs(not_year)))
    years = sorted(int(b) for b in batch if re.fullmatch(r"\d{4}", b))
    off = Counter({b: n for b, n in batch.items() if re.fullmatch(r"\d{4}", b) and not lo <= int(b) <= hi})
    if off:
        issues.append(Issue("A09", "Alumni", "Batch year outside the believable range (%d to %d)" % (lo, hi),
                            sum(off.values()), "Medium", HUMAN, "Likely a typing error.", "A person corrects it.", pairs(off)))

    programs = Counter(get(r, "program") for r in rows)
    prefixes = tuple(cfg["other_program_prefixes"])
    group = lambda p: "Other" if p.strip().lower().startswith(prefixes) else "Engineering"
    grouped = Counter()
    for p, n in programs.items():
        grouped[group(p)] += n
    issues.append(Issue("A10", "Alumni", "Program list mixes engineering and other degrees", len(programs), "High", HUMAN,
                        "Branch comparisons with placement data are valid for engineering graduates only. "
                        "The grouping below is the tool's proposal from the program name, not a fact.",
                        "A person approves the Engineering / Other grouping once per institute. "
                        "Tool applies it and stops on any new program name.",
                        ["Proposed grouping: Engineering %d rows, Other %d rows" % (grouped["Engineering"], grouped["Other"])]
                        + ["%s: `%s` x%d" % (group(p), p, n) for p, n in sorted(programs.items(), key=lambda kv: (-kv[1], kv[0]))]))
    names = sorted(programs)
    near = []
    for i, a in enumerate(names):
        for b in difflib.get_close_matches(a, names[i + 1:], n=2, cutoff=0.92):
            near.append("`%s` x%d ~ `%s` x%d" % (a, programs[a], b, programs[b]))
    misspelt = [p for p in names if re.search(r"intellignece|engineeing|enginering|technolgy|sceince", p, re.I)]
    if near or misspelt:
        issues.append(Issue("A11", "Alumni", "Program names with spelling mistakes or near-twins", len(near) + len(misspelt),
                            "Medium", HUMAN, "One branch is counted as two.",
                            "A person confirms each pair; the fix goes in the program map.",
                            near + ["Misspelt: `%s` x%d" % (p, programs[p]) for p in misspelt]))
    issues.append(Issue("A12", "Alumni", "Program does not state the degree level", 1, "Medium", LIMIT,
                        "A program named only by branch could be a bachelor's or a master's degree. Placement data is "
                        "bachelor's only, so the comparison may mix levels.",
                        "State the limit next to branch comparisons. Ask the institute for the degree level if needed.",
                        ["Most common program: `%s`. Nothing says bachelor's or master's."
                         % max(programs.items(), key=lambda kv: (kv[1], kv[0]))[0]]))

    placeholders = set(cfg["placeholder_values"])
    companies = Counter(get(r, "company") for r in rows)
    designations = Counter(get(r, "designation") for r in rows)
    ph_c = Counter({c: n for c, n in companies.items() if safe_key(c) in placeholders})
    ph_d = Counter({d: n for d, n in designations.items() if safe_key(d) in placeholders})
    if ph_c or ph_d:
        issues.append(Issue("A13", "Alumni", "Placeholder instead of a real company or designation",
                            sum(ph_c.values()) + sum(ph_d.values()), "High", TOOL,
                            "A placeholder such as 'Others' would appear in the untapped-companies list as if it were "
                            "an employer.",
                            "Tool treats the approved placeholder list as 'unknown' and excludes it from company insights.",
                            ["Company: " + ", ".join(pairs(ph_c, 12)), "Designation: " + ", ".join(pairs(ph_d, 12))]))
    edu = Counter({c: n for c, n in companies.items() if any(w in safe_key(c) + " " for w in cfg["education_words"])})
    if edu:
        issues.append(Issue("A14", "Alumni", "'Company' looks like a university or college", sum(edu.values()), "Medium",
                            HUMAN, "Likely higher studies or teaching, not a recruiter. It would pollute the "
                            "untapped-companies list. Some are real employers (a research institute, a company with "
                            "'Institute' in its name), so a tool must not drop them blindly.",
                            "Tool flags. A person marks each as employer or education.",
                            pairs(edu, 10), ["%d different names on %d rows (hidden; see private report)" % (len(edu), sum(edu.values()))]))
    founders = sum(n for d, n in designations.items() if any(w in safe_key(d) for w in cfg["founder_words"]))
    if founders:
        issues.append(Issue("A15", "Alumni", "Founder or owner titles", founders, "Medium", LIMIT,
                            "Their 'company' is their own venture, not a recruiter the institute could approach.",
                            "Tool tags these rows 'self-run' so untapped-company lists can exclude them.",
                            ["%d rows (%.0f%% of alumni)" % (founders, 100 * founders / max(len(rows), 1))]))
    damaged = Counter({c: n for c, n in companies.items() if "\ufffd" in c})
    damaged.update({d: n for d, n in designations.items() if "\ufffd" in d})
    non_ascii = sum(n for c, n in companies.items() if re.search(r"[^\x00-\x7f]", c) and "\ufffd" not in c)
    if damaged:
        issues.append(Issue("A16", "Alumni", "Damaged characters (shown as [?])", sum(damaged.values()), "Low", HUMAN,
                            "The original letter was lost before the file reached us; the name will not match its "
                            "clean spelling.", "A person retypes the name; the alias list remembers it.",
                            pairs(damaged, 8), pairs(damaged, 8, mask),
                            note="%d more rows hold valid accented letters, which are fine" % non_ascii))

    def variants(values):
        safe_groups = collections.defaultdict(Counter)
        for c, n in values.items():
            safe_groups[safe_key(c)][c] += n
        loose_groups = collections.defaultdict(Counter)
        for k, v in safe_groups.items():
            loose_groups[loose_key(k)][max(v.items(), key=lambda kv: (kv[1], kv[0]))[0].strip()] += sum(v.values())
        return safe_groups, loose_groups
    a_safe, a_loose = variants(Counter({c: n for c, n in companies.items() if safe_key(c) not in placeholders}))
    safe_multi = [v for v in a_safe.values() if len(v) > 1]
    loose_multi = [v for k, v in a_loose.items() if k and len(v) > 1]
    if safe_multi:
        ordered = sorted(safe_multi, key=lambda v: (-sum(v.values()), sorted(v)))
        issues.append(Issue("A17", "Alumni", "Same company in different case or spacing", len(safe_multi), "High", TOOL,
                            "Alumni counts per company split.", "Tool merges names that differ only by case or spacing.",
                            [" / ".join(pairs(v, 5)) for v in ordered[:8]], [" / ".join(pairs(v, 5, mask)) for v in ordered[:8]]))
    if loose_multi:
        ordered = sorted(loose_multi, key=lambda v: (-sum(v.values()), sorted(v)))
        issues.append(Issue("A18", "Alumni", "Same company with different suffix or division", len(loose_multi), "High", HUMAN,
                            "The untapped-companies list double-counts, and a company can look 'untapped' only because "
                            "it is spelt differently from the placement file.",
                            "Tool proposes each group; a person approves. Same alias list as the placement file.",
                            [" / ".join(pairs(v, 5)) for v in ordered[:10]], [" / ".join(pairs(v, 5, mask)) for v in ordered[:10]],
                            note="%d rows sit in these groups" % sum(sum(v.values()) for v in loose_multi)))
    issues.append(Issue("A19", "Alumni", "No pay, no date of the snapshot, no placed-company column", 3, "High", LIMIT,
                        "'Current company' is where the person works now, after job changes, higher studies or starting "
                        "up. It is not where they were placed, and we do not know when 'now' was.",
                        "Label alumni insights 'where alumni work today'. Never present them as placement outcomes.",
                        ["Columns present: UUID, program, batch, current company, current designation"]))
    info = {"rows": len(rows), "ids": len(ids), "years": (years[0], years[-1]) if years else None,
            "batch": batch, "group": group, "programs": programs, "companies": len(companies),
            "designations": len(designations)}
    return issues, info, rows, a_loose


# ---------------------------------------------------------------- cross-file checks

def audit_cross(records, alumni_rows, info, p_loose, a_loose):
    issues = []
    issues.append(Issue("X01", "Both", "No shared student ID", 1, "High", LIMIT,
                        "A placed student cannot be followed into the alumni file. No 'where did our placed students "
                        "go' insight is possible.",
                        "Compare only at company / branch / year level. Never try to match people.",
                        ["Placement has no ID column at all; alumni has a UUID that appears nowhere else"]))
    place_years = Counter(r["grad_year"] for r in records if r["grad_year"])
    table = []
    for y in sorted(place_years):
        all_n = sum(1 for r in alumni_rows if r.get("batch", "").strip() == str(y))
        eng_n = sum(1 for r in alumni_rows if r.get("batch", "").strip() == str(y) and info["group"](r.get("program", "")) == "Engineering")
        table.append((y, place_years[y], all_n, eng_n))
    thin = [t for t in table if t[2] < 0.1 * t[1]]
    overlap_rows = sum(t[2] for t in table)
    issues.append(Issue("X02", "Both", "Few alumni records in the years the placement file covers",
                        len(thin), "High", LIMIT,
                        "Same-year comparison (offers made vs where that batch works now) rests on a small sample, and "
                        "on no sample at all for some years.",
                        "Show the sample size beside every year comparison. Use all alumni years for 'where alumni "
                        "work', and say so.",
                        ["Graduating year %d: %d offers, %d alumni records (%d engineering)" % t for t in table]
                        + ["Alumni records inside placement years: %d of %d" % (overlap_rows, info["rows"])]))
    pk = {k for k in p_loose if k}
    ak = {k for k in a_loose if k}
    issues.append(Issue("X03", "Both", "Company names do not line up between the two files", len(ak - pk), "High", HUMAN,
                        "The untapped-companies list is 'alumni companies minus placement companies'. Every spelling "
                        "mismatch creates a false 'untapped' company, so this number is an upper limit, not the answer.",
                        "One shared, human-approved alias list for both files. Re-run this check after cleaning.",
                        ["Companies after basic clean-up: placement %d, alumni %d" % (len(pk), len(ak)),
                         "In both: %d. Alumni only: %d. Placement only: %d" % (len(pk & ak), len(ak - pk), len(pk - ak))]))
    issues.append(Issue("X04", "Both", "Pay is in one file, designation in the other", 1, "Medium", LIMIT,
                        "No insight can combine role and pay, for example 'salary band by role'.",
                        "Keep the two as separate insights with separate labels.", []))
    return issues


# ---------------------------------------------------------------- report

def render(public, issues, summary, pay_summary, info, cfg, inputs):
    out = []
    w = out.append
    w("# Data issue list" + ("" if public else " - PRIVATE (real values, do not share)"))
    w("")
    w("Made by `case-study/audit.py`. The raw files were only read, never changed.")
    if public:
        w("Company and designation values are masked: `X` = capital letter, `x` = small letter, `9` = digit.")
        w("`[space]` = a stray space, `[NBSP]` = a hidden non-breaking space, `[?]` = a damaged character.")
    w("")
    w("## Files checked")
    w("")
    w("| File | Fingerprint (SHA-256, first 12) |")
    w("|---|---|")
    for label, fp in inputs:
        w("| %s | `%s` |" % (label, fp))
    w("")
    w("## Size of the data")
    w("")
    w("| Sheet | Graduating year | Rows in sheet | Blank rows | Real offers | Pay min / median / max (LPA) |")
    w("|---|---|---|---|---|---|")
    pay = {p[0]: p for p in pay_summary}
    for name, year, total, blank, real in summary:
        p = pay.get(name)
        w("| %s | %s | %d | %d | %d | %s |" % (cell(name), year or "unknown", total, blank, real,
                                              "%g / %g / %g" % (p[2], p[3], p[4]) if p else "-"))
    w("| **All sheets** | | %d | %d | **%d** | |" % (sum(s[2] for s in summary), sum(s[3] for s in summary), sum(s[4] for s in summary)))
    w("")
    w("Alumni: **%d** records, %d distinct UUIDs, batch years %s, %d program names, %d company spellings, %d designation spellings."
      % (info["rows"], info["ids"], "%d to %d" % info["years"] if info["years"] else "unknown",
         len(info["programs"]), info["companies"], info["designations"]))
    w("")
    w("## How to read the 'Fix by' column")
    w("")
    w("| Value | Meaning |")
    w("|---|---|")
    w("| Tool | A script can fix it safely, the same way every time. No judgement needed. |")
    w("| Human | A person must decide, once. The decision is saved and the tool reuses it. |")
    w("| Limit | Cannot be fixed with these files. Must be written next to the insight it affects. |")
    w("")
    counts = Counter(i.owner for i in issues)
    w("Issues found: **%d** (Tool %d, Human %d, Limit %d)." % (len(issues), counts[TOOL], counts[HUMAN], counts[LIMIT]))
    w("")
    w("## Issue list")
    w("")
    w("| ID | File | Issue | Count | Severity | Fix by | Why it matters | What ops does |")
    w("|---|---|---|---|---|---|---|---|")
    for i in issues:
        w("| %s | %s | %s | %d | %s | %s | %s | %s |" % (i.id, i.file, cell(i.title), i.count, i.severity, i.owner, cell(i.why), cell(i.action)))
    w("")
    w("## Proof for each issue")
    for i in issues:
        examples = i.public_examples if public else i.examples
        if not examples and not i.note:
            continue
        w("")
        w("### %s - %s" % (i.id, i.title))
        w("")
        if i.note:
            w("- %s" % i.note)
        for e in examples:
            w("- %s" % e)
    w("")
    w("## Assumptions in force")
    w("")
    for a in cfg["assumptions"]:
        w("- %s" % a)
    w("")
    w("## Open questions for the institute")
    w("")
    for q in cfg["open_questions"]:
        w("- %s" % q)
    w("")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="Audit placement + alumni files. Reads only.")
    ap.add_argument("--placement", required=True)
    ap.add_argument("--alumni", required=True)
    ap.add_argument("--config", default=str(ROOT / "case-study" / "audit_config.json"))
    ap.add_argument("--private-out", default=str(ROOT / "private" / "issues_full.md"))
    ap.add_argument("--public-out", default=str(ROOT / "case-study" / "issue_list.md"))
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    loose_key = make_loose_key(cfg["legal_suffixes"])
    p_issues, summary, pay_summary, records, p_loose = audit_placement(read_xlsx(args.placement), cfg, loose_key)
    a_issues, info, alumni_rows, a_loose = audit_alumni(args.alumni, cfg, loose_key)
    x_issues = audit_cross(records, alumni_rows, info, p_loose, a_loose)
    issues = p_issues + a_issues + x_issues
    inputs = [("Placement workbook", sha(args.placement)), ("Alumni file", sha(args.alumni))]

    for path, public in ((args.private_out, False), (args.public_out, True)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(render(public, issues, summary, pay_summary, info, cfg, inputs), encoding="utf-8", newline="\n")
    counts = Counter(i.owner for i in issues)
    print("%d issues (Tool %d, Human %d, Limit %d)" % (len(issues), counts[TOOL], counts[HUMAN], counts[LIMIT]))
    print("private:", args.private_out)
    print("public: ", args.public_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
