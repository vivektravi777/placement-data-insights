"""Pass 1 and pass 2 of the clean-up tool.

  python scripts/pipeline.py pass1 --institute INS0001 --placements FILE [FILE ...] --alumni FILE [FILE ...]
  python scripts/pipeline.py pass1 --run <run folder>       (run pass 1 again after decisions)
  python scripts/pipeline.py pass2 --run <run folder>
  python scripts/pipeline.py pass1 ... --suggest-from <earlier master folder>   (its answers shown as suggestions)
  python scripts/pipeline.py propose --run <run folder> --file proposals.csv   (the AI's suggestions; nothing decided)
  python scripts/pipeline.py pairs --run <run folder> --file pairs.csv   (the AI's same-company pairs; a person decides)

Folders, in an `output` folder next to the input files, never inside the skill:
  output/<Institute Name>/ops_log_<run_id>.xlsx      the two files the ops person uses
  output/<Institute Name>/upload_<run_id>.xlsx
  output/<Institute Name>/work/<run_id>/             the run folder: working files (state, decisions, pending)

Pass 1 writes the ops log workbook only. Pass 2 writes the upload workbook, and only when
nothing is pending. Both passes work everything out fresh from the raw files and master/.
"""
import argparse
import csv
import datetime
import io
import json
import os
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clean                                            # noqa: E402
import master                                           # noqa: E402
from layout import Run, process_file, current_layouts, ROWS_LISTED_UP_TO                    # noqa: E402
from master import Master, norm, tidy, short_hash       # noqa: E402
from xlsx_io import write_xlsx                          # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the skill folder: scripts/ and master/

# the upload has no institute_id column: one upload is one institute. company_name and sector sit beside
# company_id so a sheet reads on its own. offer_type_2 and the *_2 company columns are for a student with two offers
PLACEMENT_COLS = ["placement_id", "graduating_year", "degree", "branch", "offer_type", "company_id", "company_name",
                  "sector", "company_id_2", "company_name_2", "offer_type_2", "pay_lpa", "pay_lpa_2", "note"]
ALUMNI_COLS = ["uuid", "program_group", "degree", "degree_level", "branch", "graduating_year", "company_id",
               "company_name", "sector", "role", "role_family", "seniority_level"]
COMPANY_COLS = ["company_id", "company_name", "sector", "students_placed_total", "first_seen_year",
                "last_seen_year", "years_active", "alumni_count", "recruiter_status", "is_untapped", "has_alumni_today"]
HELD_COLS = ["held_id", "table", "source_file", "source_sheet", "source_row", "raw_values", "hold_reason",
             "to_release", "suggestion", "decision", "decided_by", "decided_on"]
QUEUE_COLS = ["queue_id", "table", "source_file", "source_sheet", "seen_in", "field", "raw_value", "rows_affected", "blocks_rows",
              "suggestion", "suggestion_reason", "suggested_by", "confidence", "samples", "answer_options",
              "decision", "final_value", "decided_by", "decided_on"]
CHANGE_COLS = ["run_id", "table", "record_id", "column", "before", "after", "rule", "action", "decided_by", "reason"]
AUDIT_COLS = ["run_id", "table", "record_id", "source_file", "source_sheet", "source_row", "raw_year", "raw_program",
              "raw_branch", "raw_company", "raw_pay", "raw_batch", "raw_designation", "offer_note", "other_columns"]
BALANCE_COLS = ["table", "source_file", "source_sheet", "state", "data_rows_in", "records", "rows_out", "waiting",
                "held", "out_of_scope", "kept_out_by_decision", "left_out_overlap", "merged_repeats", "check", "note"]
BEFORE_AFTER_COLS = ["table", "source_file", "source_sheet", "source_row", "raw_year_or_batch", "raw_program", "raw_branch",
                     "raw_company", "raw_pay", "raw_designation", "->", "record_id", "graduating_year", "degree", "branch",
                     "company", "pay_lpa", "role", "what_changed"]
SUGGESTION_COLS = ["suggestion_id", "logged_on", "what_went_wrong", "example_row", "proposed_change", "risk", "status",
                   "decided_on", "note"]
MAPPING_COLS = ["run_id", "source_file", "source_sheet", "table_no", "header_row", "raw_header", "standard_field",
                "decided_by", "note"]

TO_RELEASE = {
    "company_missing": "Give the company (changed: company=...), keep the row with company Unknown (unknown), or reject the row",
    "pay_unreadable": "Give the pay in LPA (changed: pay=6.5), keep the row with pay Unknown (unknown), or reject the row. 100000 or more is read as rupees per year: pay=800000 is 8 LPA",
    "year_unreadable": "Give the graduating year (changed: year=...), keep the row with year Unknown (unknown), or reject the row",
    "two_companies_in_cell": ("Keep the first company (changed: keep=a), the second (keep=b), or both on this one row "
                              "(keep=both), or remove the row (removed). One row is one student: it is never split. "
                              "With keep=both, add ;pay=6.5;pay2=8 when the pay cell has a pay for each company: pay for the first company, "
                              "pay2 for the second. With keep=a or keep=b, add ;pay=6.5 for the kept company's pay. Add ;place=yes to keep=a or keep=b "
                              "when the other name is a place (saved to master/place_words.csv)"),
    "out_of_scope": "Approve to keep it out, or change it into a placement (changed: company=...)",
    "not_data_unclear": "Approve if this is a real data row, reject if it is a footer or note",
    "duplicate_id_conflict": "Reject the wrong copy, or give a copy that is another person its own ID (changed: record_id=...); the copy that still has the ID is released once it is the only one",
    "record_id_missing": "Give an ID (changed: record_id=...), or reject the row",
    "batch_unreadable": "Give the graduating year (changed: batch=2021), keep the row with year Unknown (unknown), or remove the row (removed). Several rows: --id H-1,H-2",
    "removed_by_person": "A person removed every row with this value. To bring the rows back, undo that answer (decide.py undo)",
}

# a held row with a blank or broken required value can be kept as Unknown (fix F01, ruling P61): the field it fills
UNKNOWN_FIELD = {"company_missing": "company", "pay_unreadable": "pay", "year_unreadable": "year", "batch_unreadable": "batch"}

# a pass 2 upload never has a blank in these columns (ruling P46, fix plan step 7): Unknown is a value, blank is not
REQUIRED = {"placements": ["graduating_year", "degree", "branch", "offer_type", "company_name"],
            "alumni": ["uuid", "program_group", "degree", "degree_level", "branch", "graduating_year"]}


def s(v):
    """Raw value as text for logs."""
    if v is None:
        return ""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    if isinstance(v, float) and "e" in str(v):
        return ("%.12f" % v).rstrip("0")        # 0.00001, never "1e-05"
    return str(v)


class Result:
    pass


def sheet_rows(cols, records, lead=()):
    """A sheet's rows from named records: one heading row, then each record's cells in column order.
    `lead` fills columns that are the same on every row (run_id) and are not kept in the records."""
    return [list(cols)] + [list(lead) + [r[c] for c in cols[len(lead):]] for r in records]


# ====================================================================== compute

def compute(master_dir, inst, placement_files, alumni_files, layouts_at_start=None):
    m = Master(master_dir)
    run = Run(m, inst, layouts_at_start)
    run.table_stats = []
    p_rows, a_rows = [], []
    for f in placement_files:
        p_rows.extend(process_file(run, "placements", f))
    for f in alumni_files:
        a_rows.extend(process_file(run, "alumni", f))

    res = Result()
    res.run, res.m = run, m
    res.held, res.change, res.audit = [], [], []
    res.placements, res.alumni = [], []
    KEYS = ("records", "clean", "fixed", "waiting", "held", "excluded", "out_of_scope", "left_out", "merged")
    counts = {t: dict.fromkeys(KEYS, 0) for t in ("placements", "alumni")}
    res.counts = counts
    res.by_source = {}      # (table, file, sheet) -> the same counts, so every sheet can be balanced on its own

    def tally(table, row, key, n=1):
        """Count a record once in the totals and once against the file and sheet it came from.
        "out_of_scope" is a part of "excluded" (rows kept out by a decision), shown on its own line."""
        counts[table][key] += n
        src = res.by_source.setdefault((table, row["file"], row.get("src", row["sheet"])), dict.fromkeys(KEYS, 0))
        src[key] += n
    blank_values = m.no_company
    resolver = clean.CompanyResolver(m)
    seen_raw = {}

    def held_id(table, raw, row):
        # the file and sheet are part of the ID: a decision for one held row ("company=Acme") is never
        # reused for a row that only looks the same in another sheet, year or file
        where = (row["file"], row.get("src", row["sheet"]))
        key = (table, where, tuple(raw))
        seen_raw[key] = seen_raw.get(key, 0) + 1
        return "H-" + short_hash(inst, table, *where, *raw, seen_raw[key], n=6)

    def log(table, rid, column, before, after, rule, reason, action="auto_fixed", by="tool"):
        res.change.append({"table": table, "record_id": rid, "column": column, "before": s(before), "after": s(after),
                           "rule": rule, "action": action, "decided_by": by, "reason": reason})

    def remove_row(table, row, raw, why, ans):
        """A row kept out because a person removed its value: listed in held_rows, counted as kept out by a decision."""
        tally(table, row, "excluded")
        res.held.append({"held_id": held_id(table, raw, row), "table": table, "source_file": row["file"],
                         "source_sheet": row["sheet"], "source_row": row["row"], "raw_values": " | ".join(raw),
                         "hold_reason": "removed_by_person", "to_release": TO_RELEASE["removed_by_person"],
                         "suggestion": why, "decision": "removed", "decided_by": ans["decided_by"],
                         "decided_on": ans["decided_on"]})

    def parse_overrides(text):
        rows = []
        for part in str(text).split("||"):
            d = {}
            for kv in part.split(";"):
                k, _, v = kv.partition("=")
                if k.strip() and _:
                    d[k.strip().lower()] = v.strip()
            if d:
                rows.append(d)
        return rows

    # ------------------------------------------------------------ placements, step A: read each row
    def removed_by(field, key):
        """The saved answer when a person removed every row with this value, else None."""
        return m.removal(inst, field, key)

    def two_pays(row):
        """Fix F05: a pay cell with exactly two readable pays ("6/8", "6 LPA, 8 LPA"), in the order written, else None.
        Only ever shown as a suggestion: a person says which pay belongs to which company."""
        pieces = [x for x in re.split(r"\s*(?:/|,|&|\band\b)\s*", s(row.get("pay")), flags=re.I) if x.strip()]
        if len(pieces) != 2:
            return None
        got = [clean.parse_pay(x, row.get("pay_unit"), "", master.PAY_RUPEES_FROM,
                               master.PAY_LPA_MAX, master.PAY_LPA_MIN)[0] for x in pieces]
        return None if None in got else got

    def two_pay_hint(row):
        got = two_pays(row)
        return ("" if not got else ". The pay cell has two pays: if each company pays one, in the order written that "
                "is keep=both;pay=%s;pay2=%s (check the order against the file)" % (s(got[0]), s(got[1])))

    def placement_step_a(row, released=False):
        """Return ("held", reason, detail), ("removed", detail, saved answer) or ("part", partial record)."""
        if row.get("removed"):
            return "removed", "A person removed the rows of this sheet (no graduating year)", row["removed"]
        if row.get("maybe_footer") and not released:
            return "held", "not_data_unclear", "The row starts with a footer word but is filled like a data row"
        cell, cell2 = clean.read_company_cell(m, row["company"]), None
        two = cell["status"] == "two_companies"
        if two:
            # a person said which company the student has (ruling P45): the first, the second, or both on one row
            keep = row.get("keep")
            if keep not in ("a", "b", "both"):
                return "held", "two_companies_in_cell", cell["reason"] + two_pay_hint(row)
            if len(cell["parts"]) != 2:
                return "held", "two_companies_in_cell", ("The cell holds %d names, so keep=a/b/both cannot say which: "
                                                         "type the company (changed: company=...)" % len(cell["parts"]))
            a, b = cell["parts"]
            cell, cell2 = {"a": (a, None), "b": (b, None), "both": (a, b)}[keep]
        if row.get("unknown") == "company" and cell["status"] == "missing":
            # a person kept the row with company Unknown: counted as placed, never a recruiter (fix F01)
            cell = {"status": "unknown", "name": clean.UNKNOWN, "tag": "", "offer_type": clean.offer_type_of(m, "")}
        for c in (cell, cell2):
            if c and c["status"] == "missing":
                return "held", "company_missing", c["reason"]
            if c and c["status"] == "out_of_scope":
                return "held", "out_of_scope", ("%s ('%s')" % (c["reason"], c["name"]) if two else c["reason"])
        year = row["year"] if row.get("year_fixed") else clean.parse_year(row["year"], row.get("year_rule"))
        if row.get("unknown") == "year":
            year = clean.UNKNOWN        # a person kept the row with year Unknown (fix F01)
        if not year:
            return "held", "year_unreadable", "Year cannot be read: '%s'" % s(row["year"])
        if row.get("no_pay") or row.get("unknown") == "pay":
            # a counts sheet a person chose to expand, or a pay a person said is not known (fix F01): no pay
            pay, pay_note = None, ""
        else:
            pay, pay_note, problem = clean.parse_pay(
                row["pay"], row.get("pay_unit"), row.get("pay_range_rule"), master.PAY_RUPEES_FROM,
                float("inf") if row.get("pay_confirmed") else master.PAY_LPA_MAX,
                0 if row.get("pay_confirmed") else master.PAY_LPA_MIN)
            if pay is None:
                if row.get("pay_by_person"):
                    # a typed pay must fit the LPA range like any other (ruling P40): the person is asked again
                    problem += (". The pay you typed must be in LPA. If %s LPA really is the pay, give it again "
                                "with pay_confirmed=yes" % s(row["pay"]))
                elif two:
                    # two pays for two companies: a person says which pay the row keeps (ruling P45)
                    problem += (". The company cell has two companies: if this is one pay for each, give the pay "
                                "the row keeps with the same answer (changed: keep=%s;pay=...)" % row["keep"]
                                + (", or keep=both;pay=...;pay2=... to keep both pays" if row["keep"] == "both" else "")
                                + two_pay_hint(row))
                return "held", "pay_unreadable", problem
        pay2 = None
        if row.get("pay2") not in (None, ""):
            # fix F05: the second company's pay, typed by a person with keep=both. Read like any typed pay (rulings P35, P40)
            pay2, _, problem = clean.parse_pay(
                row["pay2"], "lpa", "", master.PAY_RUPEES_FROM,
                float("inf") if row.get("pay_confirmed") else master.PAY_LPA_MAX,
                0 if row.get("pay_confirmed") else master.PAY_LPA_MIN)
            if pay2 is None:
                return "held", "pay_unreadable", ("Second pay (pay2): %s. It must be in LPA; give it again, with "
                                                  "pay_confirmed=yes if it really is the pay" % problem)
        part = {"row": row, "year": year if year == clean.UNKNOWN else int(year), "pay": pay, "pay2": pay2, "pay_note": pay_note, "cell": cell, "cell2": cell2,
                "keep": row.get("keep") if two else None, "wait": False}
        for c in (cell, cell2):
            gone = c and c["status"] == "review" and removed_by("offer_tag", c["name"].lower())
            if gone:
                return "removed", "A person removed every row with the company cell '%s'" % c["name"], gone
        prog = clean.read_program(m, inst, row["program"], row["branch"])
        gone = prog["ask"] and removed_by(*prog["ask"])
        if gone:
            return "removed", "A person removed every row with the %s '%s'" % prog["ask"], gone
        for c in (cell, cell2):
            if c and c["status"] == "review" and c.get("ask") == "one_company":
                run.item("one_company", [c["name"].lower()], table="placements", source_file=row["file"],
                         source_sheet=row["sheet"], source_row=row["row"], raw_value=c["name"], rows_affected=1, suggestion="one",
                         suggestion_reason=c["reason"],
                         options="one (the company is %s; the place is logged) / two (two companies: the row is held)" % c["company"],
                         store={"kind": "one_company", "text": c["name"].lower(), "company": c["company"]})
                part["wait"] = True
            elif c and c["status"] == "review":
                run.item("offer_tag", [c["name"].lower()], table="placements", source_file=row["file"],
                         source_sheet=row["sheet"], source_row=row["row"], raw_value=c["name"], rows_affected=1, suggestion="",
                         suggestion_reason=c["reason"],
                         options=("placement (bracket is an offer tag) / part_of_name / short_form (the bracket is the "
                                  "company's short form, saved as its alias) / placement_with_note[:Company name] (a "
                                  "placement; the extra text goes to the note) / out_of_scope"),
                         store={"kind": "tag_cell", "text": c["name"].lower()})
                part["wait"] = True
        part["prog"] = prog
        if prog["ask"]:
            ask_program(prog["ask"], "placements", row)
            part["wait"] = True
        return "part", part

    def ask_program(ask, table, row):
        kind, text = ask
        if kind == "degree":
            run.item("degree", [text], table=table, source_file=row["file"], source_sheet=row["sheet"], source_row=row["row"], raw_value=text,
                     rows_affected=1, suggestion="", suggestion_reason="No known degree at the start of this program text",
                     options="Degree|level|group[|the part that is the degree]  or  branch_only:Branch name",
                     store={"kind": "degree", "alias": text})
        else:
            run.item("branch", [text], table=table, source_file=row["file"], source_sheet=row["sheet"], source_row=row["row"], raw_value=text,
                     rows_affected=1, suggestion="", suggestion_reason="Branch text is not in the master for this institute. Short codes are never guessed",
                     options="Full branch name  or  left_blank",
                     store={"kind": "branch", "alias": text})

    p_parts = []
    for row in p_rows:
        tally("placements", row, "records")
        # the row as received: a year taken from the sheet or file name is not part of the row
        raw = [s(row.get(f)) for f in (("program", "branch", "company", "pay") if row.get("year_fixed")
                                       else ("year", "program", "branch", "company", "pay"))]
        kind, a, b = (placement_step_a(row) + (None,))[:3]
        if kind == "part":
            a["raw"] = raw
            p_parts.append(a)
            continue
        if kind == "removed":
            remove_row("placements", row, raw, a, b)
            continue
        hid = held_id("placements", raw, row)
        dec = m.held.get((inst, hid))
        entry = {"held_id": hid, "table": "placements", "source_file": row["file"], "source_sheet": row["sheet"],
                 "source_row": row["row"], "raw_values": " | ".join(raw), "hold_reason": a, "to_release": TO_RELEASE[a],
                 "suggestion": b, "decision": "", "decided_by": "", "decided_on": ""}
        if a == "two_companies_in_cell":
            entry["parts"] = clean.read_company_cell(m, row["company"]).get("pieces", [])
        res.held.append(entry)
        if not dec:
            tally("placements", row, "held")
            continue
        entry.update(decision=dec["decision"], decided_by=dec["decided_by"], decided_on=dec["decided_on"])
        if dec["decision"] == "rejected" or (dec["decision"] == "approved" and a == "out_of_scope"):
            tally("placements", row, "excluded")
            if dec["decision"] == "approved":
                tally("placements", row, "out_of_scope")
            continue
        overrides = parse_overrides(dec["value"]) if dec["decision"] == "changed" else [{}]
        if dec["decision"] == "approved" and a != "not_data_unclear":
            overrides = []
        if dec["decision"] == "unknown":
            # the person kept the row with this value Unknown (fix F01); another reason holds it again below
            overrides = [{"unknown": UNKNOWN_FIELD.get(a, "")}]
        if len(overrides) > 1:
            # an answer saved before 3.0.0 split the row into several ("company=A || company=B"). One row is one
            # student (ruling P45): the row stays held until a person answers again
            tally("placements", row, "held")
            entry.update(decision="", suggestion="An older answer split this row in two. One row is one student now: "
                         "undo that answer and give keep=a, keep=b or keep=both")
            continue
        released = []
        for ov in overrides:
            new = dict(row)
            if "keep" in ov:
                new["keep"] = ov["keep"].strip().lower()
            if "unknown" in ov:
                new["unknown"] = ov["unknown"]
            if "pay2" in ov:
                new["pay2"] = ov["pay2"]       # fix F05: the second company's pay, with keep=both
            for k in ("year", "program", "branch", "company", "pay"):
                if k in ov:
                    new[k] = ov[k]
                    if k == "year":
                        # the person gives the graduating year itself; the sheet's "start" rule does not apply
                        new["year_fixed"], new["year_rule"] = False, "graduating"
                    if k == "pay":
                        # a pay typed by a person is in LPA. The fixed rule still holds (ruling P35): 100000 or more
                        # is rupees per year, so 800000 is 8 LPA. The LPA limits hold too (ruling P40), unless the
                        # person confirms a rare pay with pay_confirmed=yes
                        new["pay_unit"], new["pay_by_person"], new["no_pay"] = "lpa", True, False
                        new["pay_confirmed"] = str(ov.get("pay_confirmed", "")).strip().lower() in ("yes", "y")
            kind2, a2, b2 = (placement_step_a(new, released=True) + (None,))[:3]
            if kind2 != "part":
                released = None
                entry.update(decision="", suggestion="The decision did not release the row: %s"
                             % (a2 if kind2 == "removed" else b2))
                break
            a2["released_by"] = dec["decided_by"]
            a2["held_id"] = hid
            # the row as received stays the raw value in audit and change_log; what the person typed is logged as theirs
            a2["orig"], a2["given"] = row, {k for k in ("year", "program", "branch", "company", "pay", "pay2") if k in ov}
            a2["unknown"] = ov.get("unknown")
            a2["raw"] = raw
            released.append(a2)
        if not released:
            tally("placements", row, "held")
            if released == []:
                entry.update(decision="", suggestion="This decision needs a value, for example changed: company=...")
            continue
        tally("placements", row, "records", len(released) - 1)
        p_parts.extend(released)

    # ------------------------------------------------------------ one graduating year in two files or sheets
    # Two sources for the same year may be two halves of the batch (keep both), a file sent twice in another
    # form (keep one), or a re-send with a few rows added (merge). The tool cannot tell: a person says which.
    # Until then no row of that year moves on, so nothing is double-counted in the upload.
    def left_out(part, why, by, on):
        row = part["row"]
        tally("placements", row, "left_out")
        res.held.append({"held_id": "L-" + short_hash(inst, part["year"], row["file"], row["sheet"], row["row"], n=6),
                         "table": "placements", "source_file": row["file"], "source_sheet": row["sheet"],
                         "source_row": row["row"], "raw_values": " | ".join(part["raw"]), "hold_reason": "overlap_left_out",
                         "to_release": "Change the answer to the year-overlap question (undo it, then decide again)",
                         "suggestion": why, "decision": "left_out", "decided_by": by, "decided_on": on})

    sources = {}        # year -> {source name: [parts]}
    for part in p_parts:
        if part["year"] == clean.UNKNOWN:
            continue                # rows a person kept with year Unknown are not a year that two sources share
        name = "%s > %s" % (part["row"]["file"], part["row"].get("src", part["row"]["sheet"]))
        sources.setdefault(part["year"], {}).setdefault(name, []).append(part)
    merge_years = {}    # year -> (decided_by, decided_on)
    print_of = {name: fp for _, name, fp in run.files}
    for year in sorted(sources):
        names = sorted(sources[year])
        if len(names) < 2:
            continue
        # the answer belongs to these exact files: the same names with other contents are asked again
        key = short_hash("overlap", year, *names, *[print_of.get(n.split(" > ")[0], "") for n in names])
        choices = ["keep_both", "merge"] + ["keep_one: " + n for n in names]
        saved = [r for r in m.t["layout_answers"] if r["institute_id"] == inst and r["question_key"] == key]
        ans = saved[0]["answer"] if saved else None
        sizes = ", ".join("%s (%d rows)" % (n, len(sources[year][n])) for n in names)
        if ans not in choices:
            run.item("year_overlap", [year] + names, table="placements", source_file=names[0].split(" > ")[0],
                     source_sheet=names[0].split(" > ")[1],
                     raw_value="Graduating year %d is in %d files or sheets: %s" % (year, len(names), sizes),
                     rows_affected=sum(len(v) for v in sources[year].values()), suggestion="",
                     suggestion_reason=("keep_both: they are different students, every row counts. keep_one: one source "
                                        "replaces the others, which are left out. merge: one source is a re-send of "
                                        "another; a record that is in two sources counts once, repeats inside one "
                                        "source are kept"),
                     samples=sizes, options=" | ".join(choices),
                     store={"kind": "answer", "key": key, "question": "year %d in several sources" % year, "choices": choices})
            for parts in sources[year].values():
                for part in parts:
                    part["wait"], part["overlap_wait"] = True, True
            continue
        by, on = saved[0]["decided_by"], saved[0]["decided_on"]
        run.note("Placements", "Year in several sources", year, "%s. Decision: %s (%s)" % (sizes, ans, by))
        if ans == "merge":
            merge_years[year] = (by, on)
        elif ans.startswith("keep_one: "):
            for n in names:
                if n != ans[len("keep_one: "):]:
                    for part in sources[year][n]:
                        part["dropped"] = True
                        left_out(part, "Year %d: a person kept only '%s'" % (year, ans[len("keep_one: "):]), by, on)
    p_parts = [p for p in p_parts if not p.get("dropped")]

    # ------------------------------------------------------------ identical placement rows inside one source
    # Rows with the same raw cells (spaces trimmed, case ignored) in one file and sheet may be different students
    # or one student typed twice. The tool cannot tell: one summary question per run, keep_all or keep_one.
    # The raw cells are compared, so the count is known in pass 1. Later answers can only shrink a group (a removal,
    # a year-overlap keep_one), never make a new one. Left out of the grouping: copies made from one cell of a counts
    # sheet the person chose to expand (a cell of 12 is 12 students on purpose), and held rows a person released
    # (each was decided on its own, and may now carry values the person typed).
    same = {}           # (file, sheet, year, cells) -> [parts]
    for part in p_parts:
        row = part["row"]
        if row.get("no_pay") or part.get("held_id"):
            continue
        cells = tuple(" ".join(x.split()).lower() for x in part["raw"])
        same.setdefault((row["file"], row.get("src", row["sheet"]), part["year"], cells), []).append(part)
    repeats = [(k, v) for k, v in same.items() if len(v) > 1]
    res.identical = []  # the identical_rows sheet of the ops log
    if repeats:
        # the answer belongs to all the placement files of the run as they are: a changed file is asked again, while a
        # later answer that leaves a file out does not bring the question back
        files = sorted(name for table, name, _ in run.files if table == "placements")
        key = short_hash("identical", *files, *[print_of.get(f, "") for f in files])
        choices = ["keep_all", "keep_one"]
        saved = [r for r in m.t["layout_answers"] if r["institute_id"] == inst and r["question_key"] == key]
        ans = saved[0]["answer"] if saved else None
        per_sheet = {}
        for (file, sheet, year, cells), parts in repeats:
            res.identical.append([file, sheet, year, " | ".join(parts[0]["raw"]), len(parts),
                                  ", ".join(str(p["row"]["row"]) for p in parts)])
            n = per_sheet.setdefault((file, sheet), [0, 0, []])
            n[0], n[1] = n[0] + len(parts), n[1] + 1
            n[2].extend(p["row"]["row"] for p in parts)
        res.identical.sort(key=lambda r: (r[0], r[1], -r[4]))
        rows_n, groups_n = sum(len(v) for _, v in repeats), len(repeats)
        sizes = "; ".join("%s > %s: %d rows in %d groups" % (f, sh, a, b) for (f, sh), (a, b, _) in sorted(per_sheet.items()))
        if ans not in choices:
            top = sorted(repeats, key=lambda kv: -len(kv[1]))[:5]
            run.item("identical_rows", ["identical"] + files, table="placements",
                     where=[(f, sh, a, sorted(set(rs))) for (f, sh), (a, b, rs) in sorted(per_sheet.items())],
                     raw_value="%d placement rows are identical to another row in the same sheet (%d groups). %s"
                               % (rows_n, groups_n, sizes),
                     rows_affected=rows_n, suggestion="keep_all",
                     suggestion_reason=("keep_all: each row is a student, every row counts (recommended: with no "
                                        "student ID, two students with the same branch, company and pay look the "
                                        "same). keep_one: one row per group is kept, the others are left out. "
                                        "Every group is listed in the identical_rows sheet"),
                     samples=" / ".join("%s x%d" % (" | ".join(v[0]["raw"]), len(v)) for _, v in top),
                     options=" | ".join(choices),
                     store={"kind": "answer", "key": key, "question": "identical placement rows", "choices": choices})
            for _, parts in repeats:
                for part in parts:
                    part["wait"] = True
        else:
            by, on = saved[0]["decided_by"], saved[0]["decided_on"]
            run.note("Placements", "Identical rows in one sheet", rows_n,
                     "%d groups. %s. Decision: %s (%s)" % (groups_n, sizes, ans, by))
            if ans == "keep_one":
                for _, parts in repeats:
                    for i, part in enumerate(parts[1:], 2):
                        part["dropped"] = True
                        row = part["row"]
                        tally("placements", row, "merged")
                        # one source row can give records in several year columns: the year and the place in the
                        # group keep each ID apart
                        hid = short_hash(inst, part["year"], row["file"], row.get("src", row["sheet"]), row["row"], i, n=6)
                        res.held.append({"held_id": "I-" + hid,
                                         "table": "placements", "source_file": row["file"], "source_sheet": row["sheet"],
                                         "source_row": row["row"], "raw_values": " | ".join(part["raw"]),
                                         "hold_reason": "identical_left_out",
                                         "to_release": "Change the answer to the identical-rows question (undo it, then decide again)",
                                         "suggestion": "Identical to row %s of the same sheet; a person kept one row per group"
                                                       % parts[0]["row"]["row"],
                                         "decision": "left_out", "decided_by": by, "decided_on": on})
        p_parts = [p for p in p_parts if not p.get("dropped")]

    # ------------------------------------------------------------ alumni, step A
    a_parts = []
    groups = {}
    for row in a_rows:
        tally("alumni", row, "records")
        raw = [s(row.get(f)) for f in ("record_id", "program", "batch", "company", "designation")]
        rid = tidy(row["record_id"]) if row.get("record_id") is not None else ""
        if row.get("make_id"):
            rid = "ROW-" + short_hash(*[norm(x) for x in raw[1:]])
        groups.setdefault(rid.lower(), []).append((row, raw, rid))
    occ = {}
    claimed = set()     # record IDs given by a person in a held-row decision
    for key, members in groups.items():
        if key == "" or (members[0][0].get("make_id")):
            todo = []
            for row, raw, rid in members:
                if key == "":
                    todo.append((row, raw, rid, "record_id_missing", "The row has no record ID"))
                else:
                    occ[rid] = occ.get(rid, 0) + 1
                    todo.append((row, raw, "%s-%02d" % (rid, occ[rid]), None, None))
        else:
            # "identical" ignores case and spaces only: "C++ Developer" and "C# Developer" are a conflict
            distinct = {tuple(tidy(x).lower() for x in raw[1:]) for _, raw, _ in members}
            if len(distinct) == 1:
                todo = [(members[0][0], members[0][1], members[0][2], None, None)]
                for row, raw, rid in members[1:]:
                    tally("alumni", row, "merged")
                    log("alumni", "%s-%s" % (inst, rid), "(row)", " | ".join(raw), "", "identical_repeat_removed",
                        "Same ID and same values as an earlier row (%s row %s). One ID = one alumnus" % (row["file"], row["row"]))
            else:
                todo = [(row, raw, rid, "duplicate_id_conflict", "The same ID appears %d times with different values" % len(members))
                        for row, raw, rid in members]
        # a graduating year is required (ruling P50): a batch that is blank or not a year ("#VALUE!") holds the row
        todo = [(row, raw, rid, "batch_unreadable", "Batch '%s' is not a year" % s(row.get("batch")))
                if not reason and not clean.parse_year(row.get("batch"), "graduating") else (row, raw, rid, reason, detail)
                for row, raw, rid, reason, detail in todo]
        live = []
        for row, raw, rid, reason, detail in todo:
            if not reason:
                live.append((row, raw, rid, None))
                continue
            hid = held_id("alumni", raw, row)
            dec = m.held.get((inst, hid))
            entry = {"held_id": hid, "table": "alumni", "source_file": row["file"], "source_sheet": row["sheet"],
                     "source_row": row["row"], "raw_values": " | ".join(raw), "hold_reason": reason,
                     "to_release": TO_RELEASE[reason], "suggestion": detail, "decision": "", "decided_by": "", "decided_on": ""}
            res.held.append(entry)
            if dec:
                entry.update(decision=dec["decision"], decided_by=dec["decided_by"], decided_on=dec["decided_on"])
                if dec["decision"] == "rejected":
                    tally("alumni", row, "excluded")
                    continue
                if dec["decision"] == "unknown" and reason == "batch_unreadable":
                    # the person kept the row with graduating year Unknown (fix F01, ruling P61)
                    new = dict(row, batch=clean.UNKNOWN, _orig=row, _given={"batch"}, _unknown="batch")
                    live.append((new, raw, rid, dec["decided_by"]))
                    continue
                if dec["decision"] == "changed":
                    ov = (parse_overrides(dec["value"]) or [{}])[0]
                    new = dict(row)
                    new.update({k: v for k, v in ov.items() if k in ("record_id", "program", "batch", "company", "designation")})
                    new["_orig"] = row
                    new["_given"] = {k for k in ("record_id", "program", "batch", "company", "designation") if k in ov}
                    new_id = tidy(new.get("record_id") or "")
                    low = new_id.lower()
                    if not new_id:
                        entry.update(decision="", suggestion="The decision did not give a record ID")
                    elif not clean.parse_year(new.get("batch"), "graduating"):
                        entry.update(decision="", suggestion="Batch '%s' is not a year: give it too (batch=2021)"
                                     % s(new.get("batch")))
                    elif low in claimed or (low in groups and (low != key or reason == "duplicate_id_conflict")):
                        # one ID = one alumnus: an ID that another row already has is never given out twice
                        entry.update(decision="", suggestion="Record ID '%s' is already used by another row. "
                                     "Reject the wrong copy, or give this row a different record_id" % new_id)
                    else:
                        claimed.add(low)
                        live.append((new, raw, new_id, dec["decided_by"]))
                        continue
            live.append((row, raw, rid, "PENDING:" + hid))
        pend = [x for x in live if isinstance(x[3], str) and x[3].startswith("PENDING:")]
        # a conflict is over once only one copy still has the ID: the others were rejected or given their own ID
        if todo[0][3] == "duplicate_id_conflict" and len(pend) == 1:
            row, raw, rid, tag = pend[0]
            for e in res.held:
                if e["held_id"] == tag[8:]:
                    e.update(decision="released", decided_by="tool",
                             suggestion="The other copies were rejected or given another ID; this one is kept")
            live = [x for x in live if x is not pend[0]] + [(row, raw, rid, "tool")]
            pend = []
        for row, raw, rid, tag in live:
            if isinstance(tag, str) and tag.startswith("PENDING:"):
                tally("alumni", row, "held")
                continue
            a_parts.append({"row": row, "raw": raw, "rid": rid, "released_by": tag})

    # ------------------------------------------------------------ step B: company identity, in a fixed order
    spellings = {}      # exact-spelling key -> {spelling: times seen}
    for part in p_parts:
        for c in (part["cell"], part["cell2"]):
            if c and c["status"] == "ok":
                d = spellings.setdefault(m.company_key(c["name"]), {})
                d[c["name"]] = d.get(c["name"], 0) + 1
    for part in a_parts:
        comp = tidy(part["row"].get("company") or "")
        part["company_name"] = "" if (not norm(comp) or norm(comp) in blank_values) else comp
        if part["company_name"]:
            d = spellings.setdefault(m.company_key(comp), {})
            d[comp] = d.get(comp, 0) + 1
    for key in sorted(spellings, key=lambda k: (-sum(spellings[k].values()), k)):
        # the commonest name is settled first, so it becomes the company and a rarer look-alike is the one asked.
        # the name a new company is saved under: its most common spelling, so row order never matters
        best = sorted(spellings[key].items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
        resolver.resolve(best)
    m.flush_companies()

    def confirm(field, key_parts, table, row, raw, saved, by, store, n=1, where=None):
        """An answer an AI saved and no person has confirmed: used in the upload, listed to confirm, never blocking
        (ruling P52). A person approves it (verified) or changes it with decide.py, like any item."""
        run.item(field, key_parts, table=table, source_file=row["file"] if row else "",
                 source_sheet=row["sheet"] if row else "", source_row=row["row"] if row else None, where=where,
                 raw_value=raw, rows_affected=n, blocks_rows="no",
                 suggestion=saved, suggestion_reason="Saved by %s (AI), not verified. Approve to verify it, or change it" % by,
                 suggested_by=by, confidence="", confirm="yes", ai_may_decide="no",
                 options="approved / changed (another value) / unknown", store=store)

    def company_of(name, table, row):
        r = resolver.resolve(name)
        if r[0] == "id":
            return r[1]
        sug = m.company[r[1]]
        run.item("company", [m.company_key(name)], table=table, source_file=row["file"], source_sheet=row["sheet"], source_row=row["row"],
                 raw_value=name, rows_affected=1, suggestion="Same as %s (%s)" % (sug["company"], r[1]),
                 suggestion_reason=r[2], confidence=r[3], options="%s (same company) / new (a different company)" % r[1],
                 store={"kind": "company", "name": name, "suggest": r[1]})
        return None

    # ------------------------------------------------------------ gaps: a required degree or branch the row does not give
    # The suggestion comes from the files themselves: a branch that has one degree everywhere else (CSE is B.Tech in
    # every other row) suggests that degree. A person confirms it once; the answer is saved for the institute and
    # filled by the master on later runs (ruling P50). Two different values elsewhere: no suggestion
    for part in a_parts:
        part["prog"] = clean.read_program(m, inst, part["row"].get("program"), None)
    seen_pair = {"degree": {}, "branch": {}}       # field -> known value -> {value: [rows, sheets]}
    for part in p_parts + a_parts:
        prog = part.get("prog") or {}
        if prog.get("degree") and prog.get("branch") and clean.UNKNOWN not in (prog["degree"], prog["branch"]):
            for field, known, val in (("degree", prog["branch"], prog["degree"]), ("branch", prog["degree"], prog["branch"])):
                d = seen_pair[field].setdefault(norm(known), {}).setdefault(val, [0, []])
                d[0] += 1
                if part["row"]["sheet"] not in d[1]:
                    d[1].append(part["row"]["sheet"])

    def gap_wait(table, row, raw, prog):
        """None when the row has its degree and branch. "removed" after remove_row, or "wait" after asking."""
        field, known = prog["gap"]
        gone = removed_by("missing_" + field, norm(known))
        if gone:
            remove_row(table, row, raw, "A person removed the rows with %s '%s' and no %s"
                       % ("branch" if field == "degree" else "degree", known or "(none)", field), gone)
            return "removed"
        other = "branch" if field == "degree" else "degree"
        found = seen_pair[field].get(norm(known), {}) if known else {}
        sug, why = "", "The file gives no %s for these rows. Give it, unknown, or removed" % field
        if len(found) == 1:
            sug, (n, sheets) = next(iter(found.items()))
            why = ("The same %s is %s in %d other row(s) of these files (%s). Approve to use it for these rows too"
                   % (other, sug, n, ", ".join(sheets[:4])))
        elif len(found) > 1:
            why += ". Elsewhere the same %s has more than one %s (%s), so there is no suggestion" % (other, field, ", ".join(sorted(found)))
        run.item("missing_" + field, [norm(known)], table=table, source_file=row["file"], source_sheet=row["sheet"], source_row=row["row"],
                 raw_value="%s '%s' with no %s" % (other.capitalize(), known or "(none)", field), rows_affected=1,
                 suggestion=sug, suggestion_reason=why,
                 options=("a degree from master/degrees.csv (for example B.Tech)" if field == "degree" else "a branch name")
                 + " / unknown / removed",
                 store={"kind": "answer", "key": clean.gap_key(field, known), "known": known,
                        "question": "%s for %s '%s'" % (field, other, known)})
        return "wait"

    def log_gap_fill(table, rid, prog):
        field, known, ans = prog["filled"]
        log(table, rid, field, "", prog[field], "%s_for_%s" % (field, "branch" if field == "degree" else "degree"),
            "The file gives no %s; a person said rows with %s '%s' are %s" % (field, "branch" if field == "degree" else "degree",
                                                                             known or "(none)", ans), by="master")

    def sector_of(cid):
        """A sector a person left blank (older answers) reads as Unknown; one never asked stays empty."""
        c = m.company[cid]
        return c["sector"] or (clean.UNKNOWN if c["sector_decided"] == "yes" else None)

    # ------------------------------------------------------------ step C: finish placements
    used = {}          # company_id -> rows that use it
    used_at = {}       # company_id -> [file, sheet, rows, [row numbers]] where it is used (fix F02: sector items)

    def use(cid, row, counts=used, at_map=used_at):
        counts[cid] = counts.get(cid, 0) + 1
        at = at_map.setdefault(cid, {}).setdefault((row["file"], row["sheet"]), [row["file"], row["sheet"], 0, []])
        at[2] += 1
        if len(at[3]) <= ROWS_LISTED_UP_TO:
            at[3].append(row["row"])

    not_company = {}   # company_id answered "not a company" -> alumni rows that named it (no employer in the upload)
    not_company_at = {}  # the same, where those rows are (fix F02)
    pid_seen = {}
    kept, seen_in = {}, {}      # merge: copies of a record kept so far, and copies met in each source
    for part in p_parts:
        row, cell, prog = part["row"], part["cell"], part["prog"]
        if prog.get("gap") and not part["wait"]:
            if gap_wait("placements", row, part["raw"], prog) == "removed":
                continue
            part["wait"] = True
        cell2 = part["cell2"]
        cid = company_of(cell["name"], "placements", row) if cell["status"] == "ok" else None
        cid2 = company_of(cell2["name"], "placements", row) if cell2 and cell2["status"] == "ok" else None
        no_company = cell["status"] == "unknown"        # kept with company Unknown (fix F01): no company ID
        if (cid is None and not no_company) or (cell2 and cid2 is None) or part["wait"]:
            tally("placements", row, "waiting")
            for c in (cid, cid2):
                if c:
                    use(c, row)
            continue
        fp = short_hash(prog["degree"], prog["branch"], cid, part["pay"], *([cid2] if cid2 else []))
        k = (part["year"], fp)
        if part["year"] in merge_years:
            # a record is kept as many times as the source that has it most: in both files it counts once,
            # three identical rows inside one file stay three
            src = (k, row["file"], row.get("src", row["sheet"]))
            seen_in[src] = seen_in.get(src, 0) + 1
            if seen_in[src] <= kept.get(k, 0):
                left_out(part, "Year %d was merged: the same record (degree, branch, company, pay) is already kept "
                               "from another source" % part["year"], *merge_years[part["year"]])
                continue
            kept[k] = kept.get(k, 0) + 1
        for c in (cid, cid2):
            if c:
                use(c, row)
        # the ID comes from the row's raw cells, so a later answer that changes how a cell is read keeps the ID.
        # The institute is hashed in but not shown. A second row with the same ID (identical cells, or a rare
        # clash of the 6 letters) gets -02, -03: the first row's ID never changes when a repeat is added
        pid = "P-%s-%s" % (part["year"], short_hash(inst, *part["raw"], n=6).lower())
        pid_seen[pid] = pid_seen.get(pid, 0) + 1
        if pid_seen[pid] > 1:
            pid = "%s-%02d" % (pid, pid_seen[pid])
        canon = m.company[cid]["company"] if cid else clean.UNKNOWN
        canon2 = m.company[cid2]["company"] if cid2 else None
        # one pay for two companies: the file does not say which company pays it (ruling P45).
        # Two pays (fix F05): a person gave each company's pay, pay_lpa for the first and pay_lpa_2 for the second
        note = cell.get("note") or None
        pay2 = part.get("pay2") if cid2 else None
        if cid2:
            note = "; ".join(x for x in (note, "Two pays for two companies: a person gave pay_lpa for the first and "
                                         "pay_lpa_2 for the second" if pay2 is not None else
                                         "Two pays in the file for two companies: a person chose this pay"
                                         if "pay" in part.get("given", ()) else
                                         "Pay company not clear: one pay for two companies") if x)
        res.placements.append({"placement_id": pid, "graduating_year": part["year"], "degree": prog["degree"],
                               "branch": prog["branch"], "offer_type": cell["offer_type"],
                               "company_id": cid, "company_name": canon, "sector": sector_of(cid) if cid else clean.UNKNOWN,
                               "company_id_2": cid2, "company_name_2": canon2,
                               "offer_type_2": cell2["offer_type"] if cid2 else None,
                               "pay_lpa": part["pay"], "pay_lpa_2": pay2, "note": note,
                               # fix F07: the row's sector rests on an AI answer no person has confirmed
                               "_ai_sector": bool(cid) and master.ai_unverified(m.company[cid])})
        n0 = len(res.change)
        # orig is the row as received. For a held row released with values typed by a person, those values
        # are logged as the person's, against the raw value; they are never shown as the raw value
        orig, given = part.get("orig", row), part.get("given", ())
        final = {"year": ("graduating_year", part["year"]), "program": ("degree", prog["degree"]),
                 "branch": ("branch", prog["branch"]), "company": ("company", canon), "pay": ("pay_lpa", part["pay"]),
                 "pay2": ("pay_lpa_2", pay2)}
        orig = dict(orig, pay2=orig.get("pay"))        # the raw value behind a typed second pay is the same pay cell
        for f in ("year", "program", "branch", "company", "pay", "pay2"):
            if f in given:
                log("placements", pid, final[f][0], orig.get(f), final[f][1], "value_given_in_sitting",
                    "A person typed '%s' in a held-row decision" % s(row[f]), action="decided", by=part["released_by"])
        unk = part.get("unknown")
        if unk:
            log("placements", pid, final[unk][0], orig.get(unk), final[unk][1] if final[unk][1] is not None else clean.UNKNOWN,
                "value_unknown_in_sitting", "The file's value is blank or cannot be read; a person kept the row with it "
                "Unknown", action="decided", by=part["released_by"])
            given = set(given) | {unk}
        if "year" not in given and not row.get("year_fixed") and s(row["year"]) != str(part["year"]):
            log("placements", pid, "graduating_year", row["year"], part["year"], "academic_year_to_graduating_year",
                "The later year is the graduating year")
        from_branch = ("program" not in given and prog["degree"] and not prog.get("filled")
                       and not norm(row["program"]) and norm(row["branch"]))
        if from_branch:
            # no program text: the degree was the start of the branch cell ("B.Tech Civil Engineering")
            log("placements", pid, "degree, branch", row["branch"], ("%s | %s" % (prog["degree"], prog["branch"])).strip(" |"),
                "degree_from_branch_text", "The branch cell starts with a degree known in the master", by="master")
        elif ("program" not in given and prog["degree"] and not (prog.get("filled") or ("",))[0] == "degree"
              and tidy(row["program"] or "") != prog["degree"]):
            log("placements", pid, "degree", row["program"], prog["degree"], "degree_from_master", "Spelling known in the master", by="master")
        if prog.get("filled"):
            log_gap_fill("placements", pid, prog)
        if from_branch:
            pass
        elif ("branch" not in given and prog["branch"]
                and tidy(row["branch"] if row["branch"] is not None else (row["program"] or "")) != prog["branch"]):
            log("placements", pid, "branch", row["branch"] if row["branch"] is not None else row["program"], prog["branch"],
                "branch_from_master", "Spelling known in the master", by="master")
        if "company" in given:
            pass
        elif part.get("keep"):
            log("placements", pid, "company" + (", company_2" if cid2 else ""), row["company"],
                canon + (" | " + canon2 if cid2 else ""), "two_companies_kept",
                "The cell held two companies; a person kept %s on one row. Offer tags moved to audit.offer_note"
                % {"a": "the first", "b": "the second", "both": "both"}[part["keep"]],
                action="decided", by=part["released_by"])
        elif cell.get("place"):
            log("placements", pid, "company", row["company"], canon, "place_after_bar",
                "'%s' is a place; a person said the cell is one company" % cell["place"], by="master")
        elif cell.get("alias"):
            m.add_company_alias(cell["alias"], cid)
            log("placements", pid, "company", row["company"], canon, "short_form_alias",
                "'%s' is the company's short form, saved as another spelling of it" % cell["alias"], by="master")
        elif cell.get("note"):
            log("placements", pid, "company, note", row["company"], "%s | %s" % (canon, cell["note"]), "text_to_note",
                "A person said the cell is a placement with a note", by="master")
        elif cell["tag"]:
            log("placements", pid, "company", row["company"], canon, "offer_tag_moved", "Offer tag '%s' moved to audit.offer_note" % cell["tag"])
        elif canon != s(row["company"]):
            rule = "trimmed" if tidy(row["company"]) == canon else "alias_from_master"
            log("placements", pid, "company", row["company"], canon, rule,
                "Extra spaces removed" if rule == "trimmed" else "Spelling known in the master", by="tool" if rule == "trimmed" else "master")
        if "pay" in given:
            pass
        elif part["pay_note"]:
            log("placements", pid, "pay_lpa", row["pay"], part["pay"], "pay_unit_converted", part["pay_note"])
        elif isinstance(row["pay"], str):
            log("placements", pid, "pay_lpa", row["pay"], part["pay"], "pay_text_to_number", "Text read as a number")
        if part.get("released_by"):
            log("placements", pid, "(row)", "held " + part["held_id"], "released", "held_row_released",
                "Released by a decision in the sitting", action="decided", by=part["released_by"])
        tally("placements", row, "fixed" if len(res.change) > n0 else "clean")
        res.audit.append({"table": "placements", "record_id": pid, "source_file": row["file"], "source_sheet": row["sheet"],
                          "source_row": row["row"], "raw_year": s(orig["year"]) if not orig.get("year_fixed") else "",
                          "raw_program": s(orig["program"]), "raw_branch": s(orig["branch"]), "raw_company": s(orig["company"]),
                          "raw_pay": s(orig["pay"]), "raw_batch": "", "raw_designation": "",
                          "offer_note": " | ".join(t for t in (cell["tag"], cell2["tag"] if cid2 else "") if t),
                          "other_columns": row["other"]})

    m.flush_companies()         # short forms saved as aliases while finishing placements

    # ------------------------------------------------------------ step C: finish alumni
    for part in a_parts:
        row, rid = part["row"], part["rid"]
        arid = rid          # the upload's uuid: the record ID as the institute sent it, no prefix
        wait = False
        prog = part["prog"]
        gone = prog["ask"] and removed_by(*prog["ask"])
        if gone:
            remove_row("alumni", row, part["raw"], "A person removed every row with the %s '%s'" % prog["ask"], gone)
            continue
        if prog["ask"]:
            ask_program(prog["ask"], "alumni", row)
            wait = True
        elif prog.get("gap"):
            if gap_wait("alumni", row, part["raw"], prog) == "removed":
                continue
            wait = True
        cid, etype = "", "Unknown"
        if part["company_name"]:
            cid = company_of(part["company_name"], "alumni", row)
            if cid is None:
                wait = True
            elif m.company[cid]["employer_type"] == "Unknown":
                use(cid, row, not_company, not_company_at)          # kept so an AI's "not a company" is confirmed
                cid = ""            # a person said this is not a company ("Self", "Freelance"): no employer
            else:
                use(cid, row)
                etype = m.company[cid]["employer_type"] or "Company"
        role, family, ask_role = clean.read_role(m, row.get("designation"))
        role_key = norm(row.get("designation")) if role else ""
        if clean.is_founder(m, row.get("designation")):
            # a founder title is self-employment, whatever else the title says: role family Founder, never asked
            family, ask_role = "Founder", None
        if ask_role:
            why = "Job title is not in the master yet"
            if clean.founder_like(m, row.get("designation")):
                why += (". It has a founder-like word: answer Role|Founder if the person runs their own business, "
                        "or another family if they are an employee")
            run.item("role", [ask_role], table="alumni", source_file=row["file"], source_sheet=row["sheet"], source_row=row["row"],
                     raw_value=tidy(row.get("designation")), rows_affected=1, blocks_rows="no", suggestion="",
                     suggestion_reason=why, suggested_by="ai", ai_may_decide="yes",
                     options="Role|Role family  or  unknown", store={"kind": "role", "alias": ask_role, "title": role})
        elif role_key and m.role_alias.get(role_key) and master.ai_unverified(m.role_alias[role_key]):
            r = m.role_alias[role_key]
            confirm("role", [role_key], "alumni", row, tidy(row.get("designation")), "%s|%s" % (r["role"], r["role_family"]),
                    r["decided_by"], {"kind": "role", "alias": role_key, "title": r["role"]})
        level = clean.seniority(m, row.get("designation"))
        if role_key and not level and family != "Founder":
            # a title no keyword rule places (fix plan step 10, ruling P52): asked once, saved as a title row.
            # A founder title is never asked (step 5); its level comes only from a level word ("Founder & CEO")
            run.item("seniority", [role_key], table="alumni", source_file=row["file"], source_sheet=row["sheet"], source_row=row["row"],
                     raw_value=tidy(row.get("designation")), rows_affected=1, blocks_rows="no", suggestion="",
                     suggestion_reason="No level word in this title. Give the level the job market uses for it",
                     ai_may_decide="yes", options="Entry / Mid / Senior / Leadership / unknown",
                     store={"kind": "seniority", "alias": role_key})
        elif role_key and master.ai_unverified(m.seniority_title.get(role_key)):
            r = m.seniority_title[role_key]
            confirm("seniority", [role_key], "alumni", row, tidy(row.get("designation")), r["level"], r["decided_by"],
                    {"kind": "seniority", "alias": role_key})
        if wait:
            tally("alumni", row, "waiting")
            continue
        year = clean.UNKNOWN if row.get("_unknown") == "batch" else clean.parse_year(row.get("batch"), "graduating")
        n0 = len(res.change)
        orig, given = row.get("_orig", row), row.get("_given", ())
        final = {"record_id": ("uuid", rid), "program": ("degree, branch", ("%s | %s" % (prog["degree"], prog["branch"])).strip(" |")),
                 "batch": ("graduating_year", year or ""), "company": ("company", m.company[cid]["company"] if cid else ""),
                 "designation": ("role", role)}
        for f in ("record_id", "program", "batch", "company", "designation"):
            if f in given and row.get("_unknown") == f:
                log("alumni", arid, final[f][0], orig.get(f), final[f][1], "value_unknown_in_sitting",
                    "The file's value is blank or cannot be read; a person kept the row with it Unknown",
                    action="decided", by=part["released_by"])
            elif f in given:
                log("alumni", arid, final[f][0], orig.get(f), final[f][1], "value_given_in_sitting",
                    "A person typed '%s' in a held-row decision" % s(row.get(f)), action="decided", by=part["released_by"])
        if prog.get("filled"):
            log_gap_fill("alumni", arid, prog)
        # a plain split ("B.Tech Civil Engineering" -> B.Tech | Civil Engineering) is not a fix; a changed spelling is
        # a value filled from a saved gap answer has its own change_log line: only what the file gave is compared here
        gap_field = (prog.get("filled") or ("",))[0]
        from_file = "%s %s" % ("" if gap_field == "degree" else prog["degree"], "" if gap_field == "branch" else prog["branch"])
        if ("program" not in given and (prog["degree"] or prog["branch"])
                and norm(row.get("program")) != norm(from_file)):
            log("alumni", arid, "degree, branch", row.get("program"), ("%s | %s" % (prog["degree"], prog["branch"])).strip(" |"),
                "program_from_master", "Program split into degree and branch from the master", by="master")
        if "company" not in given and cid and m.company[cid]["company"] != s(row.get("company")):
            rule = "trimmed" if tidy(row.get("company")) == m.company[cid]["company"] else "alias_from_master"
            log("alumni", arid, "company", row.get("company"), m.company[cid]["company"], rule,
                "Extra spaces removed" if rule == "trimmed" else "Spelling known in the master", by="tool" if rule == "trimmed" else "master")
        raw_comp = tidy(row.get("company") or "")
        if "company" not in given and not cid and norm(raw_comp) and norm(raw_comp) in blank_values:
            # "Others", "NA", "Freelancer": a placeholder, not an employer. The row has no company, and says so here
            log("alumni", arid, "company", raw_comp, "", "company_placeholder",
                "'%s' is a placeholder in master/placeholders.csv, not a company: no employer" % raw_comp, by="master")
        if "designation" not in given and role and role != s(row.get("designation")):
            log("alumni", arid, "role", row.get("designation"), role, "role_from_master", "Job title known in the master", by="master")
        if part.get("released_by"):
            log("alumni", arid, "(row)", "held", "released", "held_row_released", "Released in the sitting", action="decided", by=part["released_by"])
        tally("alumni", row, "fixed" if len(res.change) > n0 else "clean")
        res.alumni.append({"uuid": arid, "program_group": prog["group"],
                           "degree": prog["degree"], "degree_level": prog["level"], "branch": prog["branch"],
                           "graduating_year": year if year else None, "company_id": cid or None,
                           "company_name": m.company[cid]["company"] if cid else None,
                           "sector": sector_of(cid) if cid else None, "employer_type": etype,
                           "role": role, "role_family": family,
                           "seniority_level": level,
                           # fix F07: the sector or the role family rests on an AI answer no person has confirmed
                           "_ai_sector": bool(cid) and master.ai_unverified(m.company[cid]),
                           "_ai_role": bool(role_key) and family != "Founder"
                                       and master.ai_unverified(m.role_alias.get(role_key))})
        res.audit.append({"table": "alumni", "record_id": arid, "source_file": row["file"], "source_sheet": row["sheet"],
                          "source_row": row["row"], "raw_year": "", "raw_program": s(orig.get("program")), "raw_branch": "",
                          "raw_company": s(orig.get("company")), "raw_pay": "", "raw_batch": s(orig.get("batch")),
                          "raw_designation": s(orig.get("designation")), "offer_note": "", "other_columns": row["other"]})

    # ------------------------------------------------------------ sector of each company in this run
    for cid in sorted(used):
        c = m.company[cid]
        if c["sector_decided"] != "yes":
            run.item("sector", [cid], table="both", raw_value=c["company"], rows_affected=used[cid], blocks_rows="no",
                     where=list(used_at.get(cid, {}).values()),
                     suggestion="", suggestion_reason="Sector is not in either file; a person approves it once per company",
                     suggested_by="ai", ai_may_decide="yes",
                     options="a sector from master/sectors.csv / unknown / not_a_company",
                     store={"kind": "sector", "company_id": cid})
        elif master.ai_unverified(c):
            saved = "not a company" if c["employer_type"] == "Unknown" and not c["sector"] else c["sector"]
            confirm("sector", [cid], "both", None, c["company"], saved, c["decided_by"],
                    {"kind": "sector", "company_id": cid}, n=used[cid], where=list(used_at.get(cid, {}).values()))
    for cid in sorted(set(not_company) - set(used)):
        c = m.company[cid]
        if master.ai_unverified(c):
            confirm("sector", [cid], "both", None, c["company"], "not a company", c["decided_by"],
                    {"kind": "sector", "company_id": cid}, n=not_company[cid], where=list(not_company_at.get(cid, {}).values()))
    for cid, found in sorted(m.sector_conflicts.items()):
        run.note("Master", "Company with two sectors", m.company[cid]["company"],
                 "master/companies.csv has %s for %s. The last row is used; keep one row and delete the other"
                 % (" and ".join("'%s'" % (x or "not a company") for x in found), cid))
    res.used = used
    # fix F04: two companies already in master that may be one (initials, or one name starts or ends with the other)
    for a, b, why, conf in resolver.pair_scan(used):
        pair_item(res, a, b, why, conf, "rule")
    # companies pass 1 saved to master before any person saw them (ruling P58)
    res.auto_added = sum(1 for c in m.t["companies"] if master.auto_added(c))

    # ------------------------------------------------------------ expected fields
    if p_rows and all(r.get("program") is None and r.get("branch") is None for r in p_rows):
        run.note("Placements", "Expected field missing", "program, branch", "No program or branch column in any placement sheet. Branch insights will be empty")
    elif p_rows and all(r.get("branch") is None and not clean.read_program(m, inst, r.get("program"), None)["branch"] for r in p_rows[:50]):
        run.note("Placements", "Expected field missing", "branch", "No branch found in the first rows")

    # an AI's saved answer waiting for a person is listed, never blocking pass 2 (ruling P52)
    res.pending_items = [i for i in run.items if i["confirm"] != "yes"]
    res.to_confirm = [i for i in run.items if i["confirm"] == "yes"]
    res.pending_held = [h for h in res.held if not h["decision"]]
    build_summaries(res)
    return res


PAIR_OPTIONS = ("C-... (the same company; keep this one and its name) / C-...|Full name (the same company, saved "
                "under its full name) / different")


def pair_item(res, a, b, why, conf, by, keep=""):
    """Fix F04: ask whether two companies in master are one. The suggestion keeps the longer name, the full name
    (ruling P66: a merged company keeps its full name; initials and older names stay its spellings)."""
    m, used = res.m, getattr(res, "used", {})
    a, b = Master.pair_ids(a, b)
    if not keep:
        keep = a if len(m.company[a]["company"]) >= len(m.company[b]["company"]) else b
    return res.run.item("company_pair", [a, b], table="both",
                        raw_value="%s (%s) | %s (%s)" % (m.company[a]["company"], a, m.company[b]["company"], b),
                        rows_affected=used.get(a, 0) + used.get(b, 0), blocks_rows="no", suggestion=keep,
                        suggestion_reason=why, suggested_by=by, confidence=conf, options=PAIR_OPTIONS,
                        store={"kind": "company_pair", "a": a, "b": b, "reason": why})


def pair_proposals_path(run_dir):
    return os.path.join(run_dir, "pair_proposals.json")


def load_pair_proposals(run_dir):
    if os.path.exists(pair_proposals_path(run_dir)):
        with io.open(pair_proposals_path(run_dir), encoding="utf-8") as f:
            return json.load(f)
    return []


def add_pair_proposals(run_dir, res):
    """The AI's same-company pairs (pairs command) become company_pair questions. A pair a person answered, a
    company that is no longer in master, or a pair the rules already ask about is left as it is."""
    m = res.m
    have = {i["queue_id"] for i in res.run.items}
    for p in load_pair_proposals(run_dir):
        a, b = p["company_a"], p["company_b"]
        if a not in m.company or b not in m.company or m.pair_answer(a, b):
            continue
        before = len(res.run.items)
        qid = pair_item(res, a, b, p["reason"], p["confidence"], "ai", keep=p["keep"])
        if qid not in have and len(res.run.items) > before:
            res.pending_items.append(res.run.items[-1])


def save_pairs(run_dir, path):
    """Save the AI's proposed same-company pairs from a CSV: company_a, company_b, keep, confidence, reason.
    keep is the company_id to keep, or company_id|Full name. Returns (saved, refused). Nothing is decided."""
    state = load_state(run_dir)
    m = Master(state["master"])
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"company_a", "company_b", "keep", "confidence", "reason"} <= set(rows[0]):
        raise SystemExit("The pairs file needs the columns company_a, company_b, keep, confidence, reason")
    props = {(p["company_a"], p["company_b"]): p for p in load_pair_proposals(run_dir)}
    saved, refused = [], []
    for n, r in enumerate(rows, 2):
        a, b = (r.get("company_a") or "").strip().upper(), (r.get("company_b") or "").strip().upper()
        keep, conf, why = tidy(r.get("keep")), (r.get("confidence") or "").strip().lower(), tidy(r.get("reason"))
        kid = keep.partition("|")[0].strip().upper()
        problem = ("%s is not a company in master" % (a if a not in m.company else b)
                   if a not in m.company or b not in m.company else
                   "the two companies are the same company_id" if a == b else
                   "a person already answered this pair" if m.pair_answer(a, b) else
                   "keep must be %s or %s (optionally |Full name)" % (a, b) if kid not in (a, b) else
                   "confidence must be high, medium or low" if conf not in CONFIDENCE else
                   "no reason" if not why else "")
        if problem:
            refused.append("line %d: %s" % (n, problem))
            continue
        a, b = Master.pair_ids(a, b)
        name = keep.partition("|")[2].strip()
        props[(a, b)] = {"company_a": a, "company_b": b, "keep": kid + ("|" + name if name else ""),
                         "confidence": conf, "reason": why}
        saved.append("%s | %s" % (a, b))
    with io.open(pair_proposals_path(run_dir), "w", encoding="utf-8") as f:
        json.dump(list(props.values()), f, indent=1, ensure_ascii=False)
    return saved, refused


COMBINE_RULES = ("alias_from_master", "short_form_alias", "place_after_bar")
COMBINING_COLS = ["run_id", "raw_spelling", "final_company", "company_id", "rows", "why", "decided_by"]
IDENTICAL_COLS = ["source_file", "source_sheet", "graduating_year", "raw_values", "times", "source_rows"]


def company_combining(res, state, decisions):
    """Fix F04: every raw company spelling this run combined into another name: spellings a person approved as the
    same, roll-ups, merges of two companies. One line per (raw spelling, final company), with its rows, why and who
    decided. A wrong line is corrected through the same answer (decide.py undo, then answer again)."""
    m = res.m
    count = {}
    for c in res.change:
        # a spelling that differs only in case or spaces is the same spelling, not a combining
        if c["rule"] in COMBINE_RULES and c["column"].startswith("company")                 and m.company_key(c["before"]) != m.company_key(c["after"]):
            k = (tidy(c["before"]), c["after"])
            count[k] = count.get(k, 0) + 1
    asked = {}          # spelling key -> (why, who) from this run's company answers
    for qid, it in state.get("items_seen", {}).items():
        d = decisions.get(qid)
        if it["field"] == "company" and d and d["decision"] != "undone":
            asked[m.company_key(it["store"]["name"])] = ("A person said it is the same company: " + it["suggestion_reason"],
                                                         d["decided_by"])
    merged = {}         # spelling key -> (why, who) from saved merges and renames
    for r in m.t["company_pairs"]:
        if r["decision"] != "same":
            continue
        keys = r["moved_aliases"].split("|") if r["moved_aliases"] else []
        if r["kept_before"]:
            keys.append(m.company_key(json.loads(r["kept_before"])["company"]))
        if r["company_id_b"].startswith("spelling:"):
            keys.append(r["company_id_b"][len("spelling:"):])
        for k in keys:
            merged[k] = ("Merged: one company under two names (%s)" % r["reason"] if r["removed_row"]
                         else "Saved under its full name (%s)" % r["reason"], r["decided_by"])
    out = []
    for (raw, final), n in sorted(count.items(), key=lambda kv: (kv[0][1].lower(), -kv[1], kv[0][0].lower())):
        key = m.company_key(raw)
        why, who = merged.get(key) or asked.get(key) or (
            "A spelling saved in master by an earlier answer" if key in m.company_by_alias else
            "Short form or place in the cell, saved as a spelling", "master")
        out.append([state["run_id"], raw, final, m.company_by_alias.get(m.company_key(final), ""), n, why, who])
    return out


def build_summaries(res):
    m = res.m
    window = master.RECRUITER_WINDOW_YEARS
    min_batch = master.MIN_BATCH_RECORDS
    bands = m.t["salary_bands"]
    by_company, by_year, recruiters_in, two_offers = {}, {}, {}, {}
    for p in res.placements:
        # a student with two offers counts once in the batch, and once at each of the two companies
        y = p["graduating_year"]
        # two pays (fix F05): the student counts once, at the higher pay
        two = [x for x in (p["pay_lpa"], p.get("pay_lpa_2")) if x is not None]
        by_year.setdefault(y, []).append(max(two) if two else None)
        for cid in (p["company_id"], p["company_id_2"]):
            if cid:
                by_company.setdefault(cid, []).append(y)
                recruiters_in.setdefault(y, set()).add(cid)
        if p["company_id_2"]:
            two_offers[y] = two_offers.get(y, 0) + 1
    # rows kept with year Unknown (fix F01) are out of year trends, the recruiter window and stayed vs moved.
    # They count as placed and get their own batch_summary line
    years = sorted(y for y in by_year if y != clean.UNKNOWN)
    latest = years[-1] if years else None
    start = years[0] if years else None
    in_window = set(range(latest - window + 1, latest + 1)) if latest else set()
    alumni_at = {}
    for a in res.alumni:
        cid = a["company_id"]
        # a founder at their own company is self-employed, not an alumnus working at an employer
        if cid and a["employer_type"] == "Company" and a["role_family"] != "Founder":
            alumni_at[cid] = alumni_at.get(cid, 0) + 1
    res.companies = []
    for cid in sorted(set(by_company) | {a["company_id"] for a in res.alumni if a["company_id"]},
                      key=lambda c: m.company[c]["company"].lower()):
        ys = sorted(set(by_company.get(cid, [])) - {clean.UNKNOWN})
        placed = len(by_company.get(cid, []))
        if not ys:
            status = "Never"
        elif ys[0] in in_window and ys[0] != start:
            status = "New"
        elif len(ys) >= 2 and not (set(ys) & in_window):
            status = "Stopped"
        elif len(ys) == 1:
            status = "One Time"
        else:
            status = "Repeat"
        ac = alumni_at.get(cid, 0)
        res.companies.append({"company_id": cid, "company_name": m.company[cid]["company"],
                              "sector": m.company[cid]["sector"] or None, "students_placed_total": placed,
                              "first_seen_year": ys[0] if ys else None, "last_seen_year": ys[-1] if ys else None,
                              "years_active": len(ys), "alumni_count": ac, "recruiter_status": status,
                              "is_untapped": "Yes" if ac > 0 and placed == 0 else "No",
                              "has_alumni_today": "Yes" if ac > 0 and placed > 0 else "No"})
    res.batch_cols = (["graduating_year", "students_placed", "students_with_two_offers", "recruiters", "pay_median"]
                      + [b["column"] for b in bands]
                      + ["alumni_records", "alumni_at_same_year_recruiters", "stayed_share", "stayed_note"])
    res.batches = []
    unknown_line = clean.UNKNOWN in by_year or any(a["graduating_year"] == clean.UNKNOWN for a in res.alumni)
    for y in years + ([clean.UNKNOWN] if unknown_line else []):
        rows = by_year.get(y, [])
        pays = [p for p in rows if p is not None]      # records from an expanded counts sheet have no pay
        counts = []
        for b in bands:
            lo = float(b["min_lpa"]) if b["min_lpa"] else float("-inf")
            hi = float(b["max_lpa"]) if b["max_lpa"] else float("inf")
            counts.append(sum(1 for p in pays if lo <= p < hi))
        recruiters = recruiters_in.get(y, set())
        alumni = [a for a in res.alumni if a["graduating_year"] == y and a["program_group"] == "Engineering"]
        same = sum(1 for a in alumni if a["company_id"] in recruiters)
        if y == clean.UNKNOWN:
            share, note = None, "Year Unknown"
        elif not alumni:
            share, note = None, "No Alumni Yet"
        elif len(alumni) < min_batch:
            share, note = None, "Too Few To Read"
        else:
            share, note = round(same / len(alumni), 4), "Estimate"
        med = round(statistics.median(pays), 2) if pays else None
        res.batches.append(dict(zip(res.batch_cols, [y, len(rows), two_offers.get(y, 0), len(recruiters), med] + counts
                                    + [len(alumni), same, share, note])))
    res.year_range = (start, latest)


# ====================================================================== run folder and workbooks

WORK = "work"       # the folder of run folders, inside the institute folder


def folder_name(name, fallback):
    """An institute name made safe as a folder name on Windows, macOS and Linux: characters a folder name
    cannot hold become spaces; an empty result uses the fallback (the institute ID)."""
    text = "".join(" " if ch in '<>:"/\\|?*' or ord(ch) < 32 else ch for ch in str(name or ""))
    text = " ".join(text.split()).rstrip(". ")
    if text.split(".")[0].upper() in ("CON", "PRN", "AUX", "NUL") or re.match(r"(?i)(COM|LPT)\d$", text.split(".")[0]):
        text = ""
    return text or fallback


def deliver_dir(run_dir):
    """The institute folder that holds a run's ops log and upload: two levels above the run folder
    (<institute>/work/<run_id>), so moving the whole output folder keeps a run working."""
    work = os.path.dirname(os.path.abspath(run_dir))
    if os.path.basename(work) != WORK:
        raise SystemExit("This run folder was made by an older version of the tool (its workbooks were inside the "
                         "run folder): %s. Start a new run with pass 1; answers saved in master/ are reused, so "
                         "nothing decided is asked again." % run_dir)
    return os.path.dirname(work)


def ops_log_path(run_dir, run_id):
    return os.path.join(deliver_dir(run_dir), "ops_log_%s.xlsx" % run_id)


def upload_path(run_dir, run_id):
    return os.path.join(deliver_dir(run_dir), "upload_%s.xlsx" % run_id)


def load_state(run_dir):
    deliver_dir(run_dir)            # an old run folder is refused before anything is worked out
    with io.open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
        return json.load(f)


def save_state(run_dir, state):
    with io.open(os.path.join(run_dir, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1, ensure_ascii=False)


def load_decisions(run_dir):
    path = os.path.join(run_dir, "decisions.csv")
    out = {}
    if os.path.exists(path):
        with io.open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                out[r["id"]] = r
    return out


README = [
    ("What this workbook is", "The ops log of one run. It is the full record: what was read, what was changed and why, what is held, and what waits for a person."),
    ("Two passes", "Pass 1 makes only this workbook. Pass 2 makes the upload workbook, and only when nothing is pending."),
    ("run_summary", "Counts for every file and sheet. Rows read = non-data rows + blank rows + trailing empty rows + data rows. Trailing empty rows sit after the last filled row and hold nothing. Records = clean + auto-fixed + waiting + held + excluded + left out + merged."),
    ("row_balance", "One line per file and sheet: data rows in, records, rows out, waiting, held, out of scope, kept out by a decision, left out by a year-overlap decision, merged repeats. The check is OK when every record is accounted for. A refused file or sheet is a line with NOT READ."),
    ("before_after", "A few rows of each sheet as received (left of the arrow) next to the same rows as cleaned (right), then rows the tool changed. In pass 1 it holds only rows that are already settled."),
    ("suggestions", "Problems with the tool itself that a run found: what went wrong, an example row, the exact change proposed, and its risk. Nothing here is applied until the tool's owner says yes to that line."),
    ("One year in two files or sheets", "The tool stops and asks: keep both, keep one, or merge. Rows left out by that answer are in held_rows with the reason overlap_left_out. Merge: a record in two sources counts once; repeats inside one source are kept."),
    ("identical_rows", "Placement rows whose cells are the same as another row in the same file and sheet (spaces trimmed, case ignored): one line per group, with the values, how many times, and the row numbers. The tool asks once per run, as one summary: keep_all (each row is a student) or keep_one (one row per group; the others are in held_rows with the reason identical_left_out and counted as merged)."),
    ("column_mapping", "Every column of every table read: its heading, the standard field it maps to, and how that was decided (alias, AI plus person, layout profile)."),
    ("review_queue", "Values and layout questions that need a person. seen_in: every file > sheet the value was seen in, with the row numbers when a sheet has 10 rows of it or fewer (source_file and source_sheet are the first). Answers: approve the suggestion, give the right value, unknown (saved as Unknown), or removed (every row with this value is kept out; only for branch, degree, offer tag, year and a missing degree or branch). A decision is saved to master/ and is never asked again. suggested_by: rule (from the files), ai (the AI's research), earlier master (--suggest-from). An AI may answer sector, role and seniority only: its answer is used but not verified, and the row shows 'Saved by ... (AI), not verified' with no decision until a person approves or changes it. Those rows do not stop pass 2."),
    ("company_pair", "Two companies already in master that may be one: one is the initials of the other (QRS and Quantum Ridge Systems), or one name starts or ends with the other (an older name inside the merged one). The AI may also propose pairs. Answers: the company_id to keep (its name stays), company_id|Full name, or different (never asked again). A merge points every spelling of the other company to the kept one; decide.py undo splits them again."),
    ("company_combining", "Every raw company spelling this run combined into another name, with rows, why and who decided: spellings approved as the same, roll-ups, merges. Check it; a wrong line is corrected with decide.py undo and a new answer."),
    ("held_rows", "Rows that cannot be trusted: company missing, pay or year unreadable, an alumni batch that is not a year, two companies in one cell, out of scope, a row that may be a footer, an ID repeated with different values. Rows a person removed are here too (removed_by_person), with who removed them. A blank or unreadable company, pay, year or batch can be kept as Unknown by a person (change_log value_unknown_in_sitting); a year kept Unknown has its own batch_summary line."),
    ("Required fields", "The upload never has a blank in these columns. Placements: graduating_year, degree, branch, offer_type, company_name. Alumni: uuid, program_group, degree, degree_level, branch, graduating_year. Unknown is a value a person chose; a blank is never written. A degree or branch the file does not give is asked once per branch (or degree), with a suggestion when the same branch has one degree everywhere else in the files."),
    ("change_log", "One line per value the tool changed. A record with no line here was clean as received. A value a person typed for a held row has the rule value_given_in_sitting: before is the raw value, after is the final value."),
    ("audit", "One line per record in the upload workbook, with its raw values as received (never a value typed in the sitting), where it came from, and every unused column."),
    ("How to decide", "Run the raw-data-cleanup skill. It shows each pending item and records the decision. Never edit master/ by hand."),
    ("Assumption: one row = one student", "Each placement row counts as one placed student. Identical rows in one sheet are shown to a person as one summary question; with keep_all they are kept. A student listed on two rows (no student ID to tell) then counts twice."),
    ("Two companies in one cell", "The row is held. A person keeps the first, the second, or both. Both: one row, with the second company in company_id_2, company_name_2 and offer_type_2; the student counts once in the batch and once at each company (batch_summary students_with_two_offers). One pay for both: note 'Pay company not clear'. Two pays: a person gives each (pay_lpa for the first company, pay_lpa_2 for the second); the median and salary bands read the student once, at the higher pay."),
    ("Assumption: graduating year", "A two-year name such as 2022-23 means graduating year 2023. A single year is asked once."),
    ("Assumption: pay", "Pay is stored in LPA. Rupees per year are divided by 100000; rupees per month are multiplied by 12 and divided by 100000. Below 100000 a unit is never taken from the size of the numbers: it is stated in the file or confirmed by a person."),
    ("Salary bands", "A band includes its lower edge and excludes its upper edge: 4.0 falls in 4-6. A record "
                     "with no pay (from a counts sheet a person chose to expand) is in students_placed but in no band."),
    ("Pay", "Every pay is in LPA. A number of 100000 or more is rupees per year and is divided by 100000 "
            "(change_log rule pay_unit_converted). A result above 200 LPA or below 0.5 LPA is held for a person. The limits are fixed in the tool's code."),
    ("Never done by the tool", "Removing identical rows on its own (only a person's keep_one answer, or merge for one year in two sources, does), filling a missing pay, reading (I) as internship, choosing between two companies in one cell, splitting a row into two, matching people across files."),
]


def row_balance(res):
    """One line per file and sheet: what came in and where every record went. Nothing may be unaccounted for."""
    stats = {}          # (table, file, sheet) -> [data rows, states]
    for st in getattr(res.run, "table_stats", []):
        file, _, sheet = st["where"].partition(" / ")
        d = stats.setdefault((st["table"], file, sheet), [0, []])
        d[0] += st["data_rows"]
        if st["state"] not in d[1]:
            d[1].append(st["state"])
    table_of = {name: table for table, name, _ in res.run.files}
    for file, sheet, reason in res.run.refused:          # a file or sheet refused before any table was mapped
        key = (table_of.get(file, ""), file, sheet)
        if not any(k[1:] == key[1:] for k in stats):
            stats[key] = ["", ["refused"]]
    reasons = {}
    for file, sheet, reason in res.run.refused:
        reasons.setdefault((file, sheet), reason)
    # a sheet or file the tool left out on its own (empty, notes only, no heading row, a person said skip,
    # the same file twice) and a sheet still waiting for a layout answer each get a line too: nothing is silent
    for section, measure, value, note in res.run.summary:
        if measure in ("Sheet skipped", "File skipped"):
            file, _, sheet = str(value).partition(" / ")
            if not any(k[1:] == (file, sheet) for k in stats):
                stats[(table_of.get(file, ""), file, sheet)] = ["", ["skipped"]]
                reasons[(file, sheet)] = note
    for it in res.run.items:
        if it["source_file"] and it["field"] in ("csv_delimiter", "header_row", "table_split", "table_shape"):
            # one heading question may cover several sheets of the same layout: each is waiting
            for file, sheet in it["store"].get("sheets") or [(it["source_file"], it["source_sheet"])]:
                key = (it["table"], file, sheet)
                if not any(k[1:] == key[1:] for k in stats):
                    stats[key] = ["", ["waiting for layout answers"]]
                    reasons[key[1:]] = "Open question: %s" % it["field"]
    # a mapped sheet waiting on a column question names it too
    for it in res.run.items:
        key = (it["table"], it["source_file"], it["source_sheet"])
        if it["source_file"] and "waiting for layout answers" in stats.get(key, ["", []])[1]:
            reasons.setdefault(key[1:], "Open question: %s" % it["field"])
    rows, total, not_ok = [], {}, {}
    for key in sorted(stats, key=lambda k: (k[0] != "placements", k[1], k[2])):
        table, file, sheet = key
        data_rows, states = stats[key]
        c = res.by_source.get(key, {})
        g = lambda name: c.get(name, 0)                                   # noqa: E731
        out = g("clean") + g("fixed")
        kept_out = g("excluded") - g("out_of_scope")
        state = "refused" if "refused" in states else "; ".join(states)
        note = reasons.get((file, sheet), "") if state != "mapped" else ""
        if state in ("refused", "skipped"):
            check = "NOT READ"
        elif state != "mapped":
            check = "WAITING"
        else:
            ok = g("records") == out + g("waiting") + g("held") + g("excluded") + g("left_out") + g("merged")
            check = "OK" if ok else "MISMATCH"
            if data_rows != g("records"):
                note = ("%d data rows became %d records: a wide sheet was turned into rows, or a held row was "
                        "split or expanded by a decision" % (data_rows, g("records")))
        rows.append([table, file, sheet, state, data_rows, g("records"), out, g("waiting"), g("held"), g("out_of_scope"),
                     kept_out, g("left_out"), g("merged"), check, note])
        tot = total.setdefault(table, [0] * 9)
        for i, v in enumerate(rows[-1][4:13]):
            tot[i] += v or 0
        if check != "OK":
            not_ok[table] = not_ok.get(table, 0) + 1
    for table in ("placements", "alumni"):
        if table in total:
            k = res.counts[table]
            ok = k["records"] == k["clean"] + k["fixed"] + k["waiting"] + k["held"] + k["excluded"] + k["left_out"] + k["merged"]
            n = not_ok.get(table, 0)
            # the total is OK only when every line above it is: a sheet that waits or was not read is not "fine"
            check = "MISMATCH" if not ok else "OK" if not n else "SEE LINES"
            rows.append([table, "ALL FILES", "", "total"] + total[table] + [check,
                        "records = rows out + waiting + held + out of scope + kept out + left out + merged"
                        + ("" if not n else ". %d line(s) above are not OK (waiting, not read or mismatch)" % n)])
    return rows


def before_after(res, per_sheet=5):
    """A few rows as received next to the same rows as cleaned: the first rows of each sheet, then rows the tool changed."""
    m = res.m
    clean_p = {r["placement_id"]: r for r in res.placements}
    clean_a = {r["uuid"]: r for r in res.alumni}
    changes = {}
    for c in res.change:
        if c["column"] != "(row)":
            changes.setdefault((c["table"], c["record_id"]), []).append("%s: %s" % (c["column"], c["rule"]))
    by_sheet = {}
    for a in res.audit:
        by_sheet.setdefault((a["table"], a["source_file"], a["source_sheet"]), []).append(a)

    def company(cid):
        return m.company[cid]["company"] if cid and cid in m.company else ""

    rows = []
    for key in sorted(by_sheet, key=lambda k: (k[0] != "placements", k[1], k[2])):
        recs = sorted(by_sheet[key], key=lambda a: (a["source_row"] if isinstance(a["source_row"], int) else 0, a["record_id"]))
        first = recs[:per_sheet]
        changed = [a for a in recs[per_sheet:] if (a["table"], a["record_id"]) in changes][:per_sheet]
        for a in first + changed:
            table, rid = a["table"], a["record_id"]
            if table == "placements":
                r = clean_p[rid]
                after = [rid, r["graduating_year"], r["degree"], r["branch"], company(r["company_id"]) or r["company_name"], r["pay_lpa"], ""]
            else:
                r = clean_a[rid]
                after = [rid, r["graduating_year"], r["degree"], r["branch"], company(r["company_id"]), "", r["role"]]
            rows.append([table, a["source_file"], a["source_sheet"], a["source_row"], a["raw_year"] or a["raw_batch"],
                         a["raw_program"], a["raw_branch"], a["raw_company"], a["raw_pay"], a["raw_designation"], "->"]
                        + after + ["; ".join(changes.get((table, rid), [])) or "as received"])
    return rows


def suggestions_path(run_dir):
    return os.path.join(run_dir, "suggestions.json")


def load_suggestions(run_dir):
    if os.path.exists(suggestions_path(run_dir)):
        with io.open(suggestions_path(run_dir), encoding="utf-8") as f:
            return json.load(f)
    return []


def print_balance(res):
    """The per-sheet balance, on the screen: the person checks that nothing was lost."""
    print("Rows per file and sheet (in = data rows; out = clean records):")
    print("  %-10s %-44s %6s %7s %6s %7s %5s %8s %8s %8s %6s  %s" % (
        "table", "file / sheet", "in", "records", "out", "waiting", "held", "out of", "kept out", "left out", "merged", "check"))
    print("  %-10s %-44s %6s %7s %6s %7s %5s %8s %8s %8s %6s" % ("", "", "", "", "", "", "", "scope", "(reject)", "(overlap)", ""))
    for r in row_balance(res):
        where = r[1] if not r[2] else "%s / %s" % (r[1], r[2])
        print("  %-10s %-44s %6s %7s %6s %7s %5s %8s %8s %8s %6s  %s" % (
            r[0], where if len(where) <= 44 else where[:20] + ".." + where[-22:],
            r[4], r[5], r[6], r[7], r[8], r[9], r[10], r[11], r[12], r[13]))
    skipped = [x for x in res.run.summary if x[1] in ("Sheet skipped", "File skipped")]
    print("Skipped files or sheets: %d%s" % (len(skipped), "" if not skipped else " (" + "; ".join(
        "%s: %s" % (x[2], x[3]) for x in skipped) + ")"))
    refused = res.run.refused
    print("Refused files or sheets: %d%s" % (len(refused), "" if not refused else " (" + "; ".join(
        "%s%s: %s" % (f, " / " + sh if sh else "", why) for f, sh, why in refused) + ")"))


# ====================================================================== suggestions for pending items (step 10)
# Order (ruling P52): a suggestion the files give (a rule) stays; else the AI's proposal (propose command);
# else the answer an earlier master holds (--suggest-from). A suggestion is never a decision: a person approves it,
# or an AI signs it with decide.py where it may (sector, role, seniority), saved unverified.
PROPOSE_OK = {"sector", "role", "seniority", "degree", "branch", "missing_degree", "missing_branch"}
SUGGEST_FROM_OK = {"sector", "role", "seniority", "degree", "branch"}
CONFIDENCE = ("high", "medium", "low")


def proposals_path(run_dir):
    return os.path.join(run_dir, "proposals.json")


def load_proposals(run_dir):
    if os.path.exists(proposals_path(run_dir)):
        with io.open(proposals_path(run_dir), encoding="utf-8") as f:
            return json.load(f)
    return {}


def earlier_answer(other, m, state, it):
    """The answer the earlier master holds for this item, written as an answer decide.py takes; else ""."""
    st, field = it["store"], it["field"]
    if field == "sector":
        oc = other.company.get(other.company_by_alias.get(other.company_key(m.company[st["company_id"]]["company"])))
        if oc and oc["sector_decided"] == "yes":
            return "not a company" if oc["employer_type"] == "Unknown" and not oc["sector"] else (oc["sector"] or clean.UNKNOWN)
    elif field == "role":
        r = other.role_alias.get(st["alias"])
        if r:
            return "%s|%s" % (r["role"], r["role_family"] or clean.UNKNOWN)
    elif field == "seniority":
        r = other.seniority_title.get(st["alias"])
        if r and r["level"]:
            return r["level"]
    elif field == "degree":
        r = other.degree_alias.get(st["alias"])
        if r:
            return "%s|%s|%s" % (r["degree"], r["degree_level"], r["program_group"])
    elif field == "branch":
        orow, _ = other.find_institute(state.get("institute_name", ""))
        r = other.branch_lookup(st["alias"], orow["institute_id"] if orow else "")
        if r:
            return r["branch"]
    return ""


def add_suggestions(run_dir, state, res):
    """Fill the suggestion of each pending value item that the files left without one."""
    props = load_proposals(run_dir)
    other = Master(state["suggest_from"]) if state.get("suggest_from") else None
    for it in res.pending_items:
        if it["field"] not in PROPOSE_OK or it["suggestion"]:
            continue
        p = props.get(it["queue_id"])
        if p:
            it.update(suggestion=p["suggestion"], suggested_by="ai", confidence=p["confidence"], suggestion_reason=p["reason"])
        elif other and it["field"] in SUGGEST_FROM_OK:
            v = earlier_answer(other, res.m, state, it)
            if v:
                it.update(suggestion=v, suggested_by="earlier master", confidence="medium",
                          suggestion_reason="The answer saved in the earlier master (%s). Not verified for this run: "
                                            "approve it or give the right value" % state["suggest_from"])


def propose(run_dir, path):
    """Save the AI's suggestions for pending items from a CSV: queue_id, suggestion, confidence, reason.
    Returns (saved ids, refused lines). Nothing is decided: the items stay pending."""
    with io.open(os.path.join(run_dir, "pending.json"), encoding="utf-8") as f:
        pending = {i["queue_id"]: i for i in json.load(f)["pending_items"]}
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if rows and not {"queue_id", "suggestion", "confidence", "reason"} <= set(rows[0]):
        raise SystemExit("The proposals file needs the columns queue_id, suggestion, confidence, reason")
    props, saved, refused = load_proposals(run_dir), [], []
    for n, r in enumerate(rows, 2):
        qid, sug = (r.get("queue_id") or "").strip(), tidy(r.get("suggestion"))
        conf, why = (r.get("confidence") or "").strip().lower(), tidy(r.get("reason"))
        it = pending.get(qid)
        problem = ("%s is not a pending item of this run" % qid if not it else
                   "an AI may suggest only for %s (this is %s)" % (", ".join(sorted(PROPOSE_OK)), it["field"])
                   if it["field"] not in PROPOSE_OK else
                   "no suggestion" if not sug else
                   "confidence must be high, medium or low" if conf not in CONFIDENCE else
                   "no reason" if not why else
                   "a seniority level is Entry, Mid, Senior, Leadership or Unknown"
                   if it["field"] == "seniority" and norm(sug) not in [norm(x) for x in master.SENIORITY_LEVELS + ["Unknown"]]
                   else "")
        if not problem and it["suggestion"] and it["suggested_by"] not in ("ai", "earlier master"):
            problem = "the files already suggest '%s'; that suggestion is kept" % it["suggestion"]
        if problem:
            refused.append("line %d: %s" % (n, problem))
            continue
        props[qid] = {"suggestion": sug, "confidence": conf, "reason": why}
        saved.append(qid)
    with io.open(proposals_path(run_dir), "w", encoding="utf-8") as f:
        json.dump(props, f, indent=1, ensure_ascii=False)
    return saved, refused


def write_ops_log(run_dir, state, res, pass_reached):
    run_id = state["run_id"]
    add_suggestions(run_dir, state, res)
    decisions = load_decisions(run_dir)
    seen = state.setdefault("items_seen", {})
    to_confirm = getattr(res, "to_confirm", [])
    for it in res.pending_items + to_confirm:
        seen[it["queue_id"]] = it
    # an AI answer waiting for a person shows with its suggestion (the saved value) and no decision yet
    pending_ids = {it["queue_id"] for it in res.pending_items + to_confirm}
    queue = [QUEUE_COLS]
    for qid, it in seen.items():
        d = decisions.get(qid, {}) if qid not in pending_ids else {}
        if qid not in pending_ids and not d:
            continue    # an item that disappeared without a decision (for example the file changed)
        queue.append([qid, it["table"], it["source_file"], it["source_sheet"], it.get("seen_in", ""), it["field"], it["raw_value"],
                      it["rows_affected"], it["blocks_rows"], it["suggestion"], it["suggestion_reason"],
                      it["suggested_by"], it["confidence"], it["samples"], it["options"],
                      d.get("decision", ""), d.get("final_value", ""), d.get("decided_by", ""), d.get("decided_on", "")])
    c = res.counts
    summary = [["run_id", "section", "measure", "value", "note"]]

    def add(section, measure, value, note=""):
        summary.append([run_id, section, measure, value, note])

    add("Run", "Institute", state["institute_id"], state.get("institute_name", ""))
    add("Run", "Pass reached", pass_reached, "Pass 2 writes the upload workbook" if pass_reached == 2 else "Pass 1 writes this workbook only")
    add("Run", "Pending review items", len(res.pending_items), "Each must be decided before pass 2")
    add("Run", "Pending held rows", len(res.pending_held), "Each must be decided before pass 2")
    add("Run", "AI answers to confirm", len(to_confirm),
        "Saved by an AI, used in the upload, not verified. They do not stop pass 2; a person approves or changes each")
    # fix F07: how much of the upload's sector and role data is an AI estimate no person has confirmed
    def share(n, total):
        return "%d of %d rows (%s%%)" % (n, total, s(round(100.0 * n / total, 1))) if total else "0 rows"
    pl, al = getattr(res, "placements", []), getattr(res, "alumni", [])
    add("Run", "Sector: AI estimate, unverified (placements_clean)", share(sum(1 for r in pl if r.get("_ai_sector")), len(pl)),
        "Rows whose sector comes from an AI answer no person has confirmed yet")
    add("Run", "Sector: AI estimate, unverified (alumni_clean)", share(sum(1 for r in al if r.get("_ai_sector")), len(al)),
        "Rows whose sector comes from an AI answer no person has confirmed yet")
    add("Run", "Role family: AI estimate, unverified (alumni_clean)", share(sum(1 for r in al if r.get("_ai_role")), len(al)),
        "Rows whose role and role family come from an AI answer no person has confirmed yet")
    add("Run", "New companies added to master, not confirmed", getattr(res, "auto_added", 0),
        "Rows in master/companies.csv with the note '%s'. Pass 1 saved them before a person saw them; check them "
        "before committing master/" % master.AUTO_ADDED_NOTE)
    if state.get("suggest_from"):
        add("Run", "Suggestions from an earlier master", state["suggest_from"], "Its answers are shown as suggestions only")
    add("Run", "Master folder", state["master"], "")
    if res.year_range[0]:
        add("Run", "Data year range", "%s to %s" % res.year_range, "Graduating years in the clean placements")
    for table, name, fp in res.run.files:
        add("Files", "File fingerprint", name, "%s: %s" % (table, fp))
    for section, measure, value, note in res.run.summary:
        add(section, measure, value, note)
    for t, label in (("placements", "Placements"), ("alumni", "Alumni")):
        k = c[t]
        add(label, "Records", k["records"], "Records built from the data rows of all sheets that were mapped")
        add(label, "Clean as received", k["clean"])
        add(label, "Auto-fixed", k["fixed"], "At least one line in change_log")
        add(label, "Waiting on review", k["waiting"], "Rows that wait for a review_queue decision")
        add(label, "Held, pending", k["held"])
        add(label, "Held, kept out by a decision", k["excluded"])
        if t == "alumni":
            add(label, "Identical repeats of one ID merged", k["merged"])
        if t == "placements":
            add(label, "  of which out of scope", k["out_of_scope"], "Rows a person confirmed are not placements (for example internship only)")
            add(label, "Left out by a year-overlap decision", k["left_out"], "Listed in held_rows with the reason overlap_left_out")
            add(label, "Identical rows left out by keep_one", k["merged"],
                "Listed in held_rows with the reason identical_left_out; every group is in the identical_rows sheet")
        total = k["clean"] + k["fixed"] + k["waiting"] + k["held"] + k["excluded"] + k["left_out"] + k["merged"]
        add(label, "Balance check", "OK" if total == k["records"] else "MISMATCH",
            "clean + auto-fixed + waiting + held + excluded + left out + merged = %d; records = %d" % (total, k["records"]))
    balance = row_balance(res)
    for r in balance:
        if r[3] != "total":
            add("Per sheet", "%s / %s" % (r[1], r[2]) if r[2] else r[1],
                "in %s, records %s, out %s, waiting %s, held %s, out of scope %s, kept out %s, left out %s, merged %s"
                % tuple(r[4:13]), "%s. %s: %s" % (r[13], r[0], r[3]))
    add("Per sheet", "Refused files or sheets", len(res.run.refused), "Each is a line above with the check NOT READ")
    suggestions = load_suggestions(run_dir)
    add("Run", "Suggestions for the tool", len([x for x in suggestions if x.get("status") == "open"]),
        "Open lines in the suggestions sheet. The tool is changed only after its owner approves each one")
    mapping = [MAPPING_COLS] + [[run_id] + [r[k] for k in MAPPING_COLS[1:]] for r in res.run.mapping]
    held = [HELD_COLS] + [[h[k] for k in HELD_COLS] for h in res.held]
    change = sheet_rows(CHANGE_COLS, res.change, lead=[run_id])
    audit = sheet_rows(AUDIT_COLS, res.audit, lead=[run_id])
    combining = company_combining(res, state, decisions)
    add("Run", "Company spellings combined", len(combining),
        "Lines in company_combining: raw spellings that became another company name. Check each one")
    path = ops_log_path(run_dir, run_id)
    write_xlsx(path, [("README", [["topic", "text"]] + [list(x) for x in README]), ("run_summary", summary),
                      ("row_balance", [BALANCE_COLS] + balance),
                      ("before_after", [BEFORE_AFTER_COLS] + before_after(res)),
                      ("column_mapping", mapping), ("held_rows", held), ("review_queue", queue),
                      ("company_combining", [COMBINING_COLS] + combining),
                      ("identical_rows", [IDENTICAL_COLS] + getattr(res, "identical", [])),
                      ("change_log", change), ("audit", audit),
                      ("suggestions", [SUGGESTION_COLS] + [[x.get(k, "") for k in SUGGESTION_COLS] for x in suggestions])])
    pending = {"run_id": run_id, "pending_items": res.pending_items, "pending_held": res.pending_held,
               "to_confirm": to_confirm}
    with io.open(os.path.join(run_dir, "pending.json"), "w", encoding="utf-8") as f:
        json.dump(pending, f, indent=1, ensure_ascii=False)
    save_state(run_dir, state)
    return path


def write_upload(run_dir, state, res):
    path = upload_path(run_dir, state["run_id"])
    write_xlsx(path, [("placements_clean", sheet_rows(PLACEMENT_COLS, res.placements)),
                      ("alumni_clean", sheet_rows(ALUMNI_COLS, res.alumni)),
                      ("company_summary", sheet_rows(COMPANY_COLS, res.companies)),
                      ("batch_summary", sheet_rows(res.batch_cols, res.batches))])
    return path


def describe_pending(res, limit=40):
    lines = []
    by_field = {}
    for it in res.pending_items:
        by_field.setdefault(it["field"], []).append(it)
    for field, items in by_field.items():
        lines.append("  %-20s %d" % (field, len(items)))
    if res.pending_held:
        by_reason = {}
        for h in res.pending_held:
            by_reason[h["hold_reason"]] = by_reason.get(h["hold_reason"], 0) + 1
        for reason, n in by_reason.items():
            lines.append("  held: %-14s %d" % (reason, n))
    return "\n".join(lines[:limit])


SITTING_ORDER = ["refused_acknowledge", "csv_delimiter", "header_row", "table_split", "table_shape", "column_mapping",
                 "column_conflict", "year_meaning", "year_missing", "pay_unit", "pay_range", "make_alumni_ids",
                 "year_overlap", "identical_rows", "offer_tag", "one_company", "company", "company_pair", "degree", "branch", "missing_degree", "missing_branch",
                 "sector", "role", "seniority"]


def show(run_dir):
    """Print the pending items of a run: layout questions first, then held rows, then values."""
    with io.open(os.path.join(run_dir, "pending.json"), encoding="utf-8") as f:
        pending = json.load(f)
    items = sorted(pending["pending_items"], key=lambda i: SITTING_ORDER.index(i["field"]) if i["field"] in SITTING_ORDER else 99)
    print("Run %s: %d review item(s), %d held row(s) pending" % (pending["run_id"], len(items), len(pending["pending_held"])))
    layout_n = len([i for i in items if SITTING_ORDER.index(i["field"]) <= SITTING_ORDER.index("identical_rows")])
    show_items(items[:layout_n], "ROUND 1 - LAYOUT")
    if pending["pending_held"]:
        print()
        print("=== ROUND 2 - HELD ROWS ===")
    for h in pending["pending_held"]:
        print()
        print("%s  [held: %s]  %s > %s row %s" % (h["held_id"], h["hold_reason"], h["source_file"], h["source_sheet"], h["source_row"]))
        print("   raw values: %s" % h["raw_values"])
        print("   why       : %s" % h["suggestion"])
        print("   to release: %s" % h["to_release"])
    show_items(items[layout_n:], "ROUNDS 3 TO 5 - VALUES")
    confirm = pending.get("to_confirm", [])
    if confirm:
        print()
        print("%d AI answer(s) to confirm. They are used in the upload and do not stop pass 2." % len(confirm))
    show_items(confirm, "ROUND 6 - AI ANSWERS TO CONFIRM (approve or change; a person only)")
    return 0


def show_items(items, title):
    if items:
        print()
        print("=== %s ===" % title)
    for it in items:
        print()
        print("%s  [%s]  %s" % (it["queue_id"], it["field"], it["raw_value"]))
        if it.get("seen_in") or it["source_file"]:
            print("   seen in   : %s" % (it.get("seen_in") or "%s > %s" % (it["source_file"], it["source_sheet"])))
        print("   rows affected: %s   blocks rows: %s   AI may decide: %s" % (it["rows_affected"], it["blocks_rows"], it["ai_may_decide"]))
        if it["samples"]:
            print("   samples   : %s" % it["samples"])
        print("   suggestion: %s  (%s, %s) - %s" % (it["suggestion"] or "(none)", it["suggested_by"], it["confidence"], it["suggestion_reason"]))
        print("   answers   : %s" % it["options"])


def default_out(out_dir, inputs):
    """Run folders go in an `output` folder next to the input files. Never inside the skill folder."""
    if not out_dir:
        if not inputs:
            raise SystemExit("No input file, so there is no place for the output folder. Give --out.")
        out_dir = os.path.join(os.path.dirname(os.path.abspath(inputs[0])), "output")
    out_dir = os.path.abspath(out_dir)
    same = lambda p: os.path.normcase(os.path.realpath(p))                 # noqa: E731  "c:\x" and "C:\X" are one folder
    try:
        inside = os.path.commonpath([same(out_dir), same(SKILL_DIR)]) == same(SKILL_DIR)
    except ValueError:              # another drive
        inside = False
    if inside:
        raise SystemExit("The output folder cannot be inside the skill folder (%s). Give --out a folder "
                         "next to the input files." % SKILL_DIR)
    return out_dir


def pass1(master_dir, inst, placements, alumni, out_dir=None, run_dir=None, now=None, suggest_from=None):
    if suggest_from and not master.is_master(suggest_from):
        raise SystemExit("--suggest-from is not a master folder: %s (it has no companies.csv)" % suggest_from)
    if run_dir:
        state = load_state(run_dir)
    else:
        m = Master(master_dir)
        row, _ = m.find_institute(inst)
        if not row:
            raise SystemExit("Institute '%s' is not in master/institutes.csv. Use: python scripts/decide.py institute --name ..." % inst)
        stamp = (now or datetime.datetime.now()).strftime("%Y%m%dT%H%M")
        run_id = "%s-%s" % (row["institute_id"], stamp)
        base, n = run_id, 1
        names = [os.path.basename(p).lower() for p in placements + alumni]
        twice = sorted({n for n in names if names.count(n) > 1})
        if twice and len({os.path.abspath(p) for p in placements + alumni}) == len(names):
            raise SystemExit("Two input files have the same name (%s). Every count and question names a file by its "
                             "name, so they could not be told apart. Rename one copy and run again." % ", ".join(twice))
        out_dir = default_out(out_dir, placements + alumni)
        work = os.path.join(out_dir, folder_name(row["institute_name"], row["institute_id"]), WORK)
        os.makedirs(work, exist_ok=True)
        while True:                     # a second run started in the same minute gets its own folder
            run_dir = os.path.join(work, run_id)
            try:
                os.mkdir(run_dir)       # fails if another run just took the name, even at the same instant
                break
            except FileExistsError:
                n += 1
                run_id = "%s-%d" % (base, n)
        state = {"run_id": run_id, "institute_id": row["institute_id"], "institute_name": row["institute_name"],
                 "master": os.path.abspath(master_dir), "placements": [os.path.abspath(p) for p in placements],
                 "alumni": [os.path.abspath(p) for p in alumni], "items_seen": {},
                 "layouts_at_start": current_layouts(m, row["institute_id"])}
    if suggest_from:            # kept for every later pass of this run
        state["suggest_from"] = os.path.abspath(suggest_from)
    res = compute(state["master"], state["institute_id"], state["placements"], state["alumni"], state.get("layouts_at_start"))
    add_pair_proposals(run_dir, res)
    # pass 1 again after an undo or a new answer: the upload of an earlier pass 2 no longer matches the decisions
    drop_old_upload(run_dir, state)
    path = write_ops_log(run_dir, state, res, 1)
    return run_dir, path, res


def drop_old_upload(run_dir, state):
    """An upload workbook from an earlier pass 2 must not outlive a run that no longer passes.
    Only this run's upload: another run of the same institute keeps its own."""
    path = upload_path(run_dir, state["run_id"])
    if os.path.exists(path):
        os.remove(path)


def pass2(run_dir):
    state = load_state(run_dir)
    res = compute(state["master"], state["institute_id"], state["placements"], state["alumni"], state.get("layouts_at_start"))
    add_pair_proposals(run_dir, res)

    if res.pending_items or res.pending_held:
        drop_old_upload(run_dir, state)
        write_ops_log(run_dir, state, res, 1)
        return None, res
    if not res.placements and not res.alumni:
        drop_old_upload(run_dir, state)
        write_ops_log(run_dir, state, res, 1)
        raise SystemExit("Pass 2 stopped: no clean records at all. Every file or sheet was refused or skipped.")
    blank = blank_required(res)
    if blank:
        drop_old_upload(run_dir, state)
        write_ops_log(run_dir, state, res, 1)
        raise SystemExit("Pass 2 stopped: %d record(s) have a blank required field, so no upload was made. "
                         "This is a gap in the tool, not in the answers; log it with the suggest command. First ones: %s"
                         % (len(blank), "; ".join(blank[:10])))
    upload = write_upload(run_dir, state, res)
    write_ops_log(run_dir, state, res, 2)
    return upload, res


def blank_required(res):
    """Every record with a blank required field, as "table id: fields". Unknown is a value; blank is not."""
    out = []
    for table, records, id_col in (("placements", res.placements, "placement_id"), ("alumni", res.alumni, "uuid")):
        for r in records:
            gaps = [c for c in REQUIRED[table] if r.get(c) in (None, "")]
            if gaps:
                out.append("%s %s: %s" % (table, r.get(id_col) or "(no id)", ", ".join(gaps)))
    return out


def suggest(run_dir, what=None, example="", change="", risk="", sid=None, status=None, note="", today=None):
    """Log a problem with the tool itself (a script bug, a wrong rule, a missing case), or close one.

    The skill never changes itself during a run. It writes the problem here; the owner approves each line."""
    today = today or datetime.date.today().isoformat()
    items = load_suggestions(run_dir)
    if sid:
        hit = [x for x in items if x["suggestion_id"] == sid]
        if not hit:
            raise SystemExit("No suggestion %s in this run" % sid)
        if status not in ("applied", "declined", "open"):
            raise SystemExit("--status must be applied, declined or open")
        hit[0].update(status=status, decided_on=today if status != "open" else "", note=note or hit[0].get("note", ""))
    else:
        if not (what and change):
            raise SystemExit("A suggestion needs --what (what went wrong) and --change (the exact change proposed)")
        sid = "S-%d" % (len(items) + 1)
        items.append({"suggestion_id": sid, "logged_on": today, "what_went_wrong": what, "example_row": example,
                      "proposed_change": change, "risk": risk, "status": "open", "decided_on": "", "note": note})
    with io.open(suggestions_path(run_dir), "w", encoding="utf-8") as f:
        json.dump(items, f, indent=1, ensure_ascii=False)
    try:                                # put the line in the ops workbook now; the script it reports may be the one that fails
        state = load_state(run_dir)
        res = compute(state["master"], state["institute_id"], state["placements"], state["alumni"], state.get("layouts_at_start"))
        done = os.path.exists(upload_path(run_dir, state["run_id"])) and not (res.pending_items or res.pending_held)
        write_ops_log(run_dir, state, res, 2 if done else 1)
        written = True
    except Exception as e:              # noqa: BLE001
        written = "no (%s: %s)" % (type(e).__name__, e)
    return sid, written


def main(argv=None):
    ap = argparse.ArgumentParser(description="Placement clean-up: pass 1 and pass 2")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("pass1")
    p1.add_argument("--institute")
    p1.add_argument("--placements", nargs="*", default=[])
    p1.add_argument("--alumni", nargs="*", default=[])
    p1.add_argument("--master", default=os.path.join(SKILL_DIR, "master"))
    p1.add_argument("--out", help="where run folders are made; default: an output folder next to the input files")
    p1.add_argument("--run", help="an existing run folder: run pass 1 again after decisions")
    p1.add_argument("--suggest-from", help="an earlier master folder: its answers are shown as suggestions only "
                                           "(sector, role, seniority, degree, branch)")
    p6 = sub.add_parser("propose", help="save the AI's suggestions for pending items; nothing is decided")
    p6.add_argument("--run", required=True)
    p6.add_argument("--file", required=True, help="CSV with queue_id, suggestion, confidence (high/medium/low), reason")
    p7 = sub.add_parser("pairs", help="save the AI's proposed same-company pairs (fix F04); a person decides each")
    p7.add_argument("--run", required=True)
    p7.add_argument("--file", required=True, help="CSV with company_a, company_b, keep (company_id or company_id|Full "
                                                  "name), confidence (high/medium/low), reason")
    p2 = sub.add_parser("pass2")
    p2.add_argument("--run", required=True)
    p3 = sub.add_parser("show", help="list what is pending in a run, in sitting order")
    p3.add_argument("--run", required=True)
    p4 = sub.add_parser("suggest", help="log a problem with the tool itself; nothing is changed without the owner's yes")
    p4.add_argument("--run", required=True)
    p4.add_argument("--what", help="what went wrong")
    p4.add_argument("--example", default="", help="one example row or value")
    p4.add_argument("--change", help="the exact change proposed (file, rule, before and after)")
    p4.add_argument("--risk", default="", help="what the change could break")
    p4.add_argument("--id", help="an existing suggestion, to set its status")
    p4.add_argument("--status", choices=["applied", "declined", "open"])
    p4.add_argument("--note", default="")
    p5 = sub.add_parser("suggestions", help="list the suggestions of a run")
    p5.add_argument("--run", required=True)
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if getattr(a, "run", None) and not os.path.isfile(os.path.join(a.run, "state.json")):
        print("Not a run folder: %s (it has no state.json). Use the folder that pass 1 printed." % a.run)
        return 2
    if getattr(a, "run", None):
        try:
            deliver_dir(a.run)
        except SystemExit as e:
            print(e)
            return 2
    if a.cmd == "show":
        return show(a.run)
    if a.cmd == "propose":
        if not os.path.isfile(a.file):
            print("Not a file: %s" % a.file)
            return 2
        saved, refused = propose(a.run, a.file)
        pass1(None, None, None, None, run_dir=a.run)        # the ops log and pending.json show the suggestions now
        print("Suggestions saved: %d. Refused: %d" % (len(saved), len(refused)))
        for line in refused:
            print("  " + line)
        return 0 if not refused else 1
    if a.cmd == "pairs":
        if not os.path.isfile(a.file):
            print("Not a file: %s" % a.file)
            return 2
        try:
            saved, refused = save_pairs(a.run, a.file)
        except SystemExit as e:
            print(e)
            return 2
        pass1(None, None, None, None, run_dir=a.run)        # each pair is now a company_pair question
        print("Pairs saved: %d. Refused: %d" % (len(saved), len(refused)))
        for line in refused:
            print("  " + line)
        return 0 if not refused else 1
    if a.cmd == "suggest":
        sid, written = suggest(a.run, a.what, a.example, a.change, a.risk, a.id, a.status, a.note)
        print("Suggestion %s saved in %s" % (sid, suggestions_path(a.run)))
        print("Ops workbook updated: %s" % ("yes" if written is True else written))
        return 0
    if a.cmd == "suggestions":
        items = load_suggestions(a.run)
        print("%d suggestion(s), %d open" % (len(items), len([x for x in items if x["status"] == "open"])))
        for x in items:
            print()
            print("%s  [%s]  %s" % (x["suggestion_id"], x["status"], x["what_went_wrong"]))
            print("   example : %s" % x["example_row"])
            print("   change  : %s" % x["proposed_change"])
            print("   risk    : %s" % x["risk"])
        return 0
    if a.cmd == "pass1":
        if not a.run and not (a.institute and (a.placements or a.alumni)):
            ap.error("pass1 needs --run, or --institute with --placements and/or --alumni")
        for p in a.placements + a.alumni:
            if not os.path.isfile(p):
                ap.error("not a file: %s" % p)
        if not a.run and not master.is_master(a.master):
            ap.error("not a master folder: %s" % a.master)
        try:
            run_dir, path, res = pass1(a.master, a.institute, a.placements, a.alumni, a.out, a.run,
                                       suggest_from=a.suggest_from)
        except SystemExit as e:
            print(e)
            return 2
        n = len(res.pending_items) + len(res.pending_held)
        print("Run folder : %s" % run_dir)
        print("Ops log    : %s" % path)
        print("Pending    : %d" % n)
        print_balance(res)
        if n:
            print(describe_pending(res))
            print("Next: the review sitting (pending.json lists every item).")
        else:
            print("Nothing is pending. Pass 2 can run:  python \"%s\" pass2 --run \"%s\"" % (os.path.abspath(__file__), run_dir))
    else:
        upload, res = pass2(a.run)
        if not upload:
            print("Pass 2 stopped: %d item(s) are pending. No upload workbook was written."
                  % (len(res.pending_items) + len(res.pending_held)))
            print(describe_pending(res))
            print_balance(res)
            return 1
        print("Upload workbook: %s" % upload)
        print("Ops log        : %s" % ops_log_path(a.run, load_state(a.run)["run_id"]))
        print_balance(res)
        print("Placements %d, alumni %d, companies %d, batches %d"
              % (len(res.placements), len(res.alumni), len(res.companies), len(res.batches)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
