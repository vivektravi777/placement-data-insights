"""Pass 1 and pass 2 of the clean-up tool.

  python scripts/pipeline.py pass1 --institute INS0001 --placements FILE [FILE ...] --alumni FILE [FILE ...]
  python scripts/pipeline.py pass1 --run <run folder>       (run pass 1 again after decisions)
  python scripts/pipeline.py pass2 --run <run folder>

The run folder is made in an `output` folder next to the input files, never inside the skill.

Pass 1 writes the ops log workbook only. Pass 2 writes the upload workbook, and only when
nothing is pending. Both passes work everything out fresh from the raw files and master/.
"""
import argparse
import csv
import datetime
import io
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clean                                            # noqa: E402
from layout import Run, process_file, current_layouts                    # noqa: E402
from master import Master, norm, tidy, short_hash       # noqa: E402
from xlsx_io import write_xlsx                          # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # the skill folder: scripts/ and master/

PLACEMENT_COLS = ["placement_id", "institute_id", "graduating_year", "degree", "branch", "company_id", "pay_lpa"]
ALUMNI_COLS = ["alumni_record_id", "institute_id", "program_group", "degree", "degree_level", "branch",
               "graduating_year", "company_id", "employer_type", "role", "role_family", "seniority_level", "is_founder"]
COMPANY_COLS = ["company_id", "institute_id", "company", "sector", "students_placed_total", "first_seen_year",
                "last_seen_year", "years_active", "alumni_count", "recruiter_status", "is_untapped", "has_alumni_today"]
HELD_COLS = ["held_id", "table", "source_file", "source_sheet", "source_row", "raw_values", "hold_reason",
             "to_release", "suggestion", "decision", "decided_by", "decided_on"]
QUEUE_COLS = ["queue_id", "table", "source_file", "source_sheet", "field", "raw_value", "rows_affected", "blocks_rows",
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
    "company_missing": "Give the company (changed: company=...), or reject the row",
    "pay_unreadable": "Give the pay in LPA (changed: pay=6.5), or reject the row. 100000 or more is read as rupees per year: pay=800000 is 8 LPA",
    "year_unreadable": "Give the graduating year (changed: year=...), or reject the row",
    "two_companies_in_cell": "Split into rows (changed: company=A || company=B), choose one (changed: company=A), or reject",
    "out_of_scope": "Approve to keep it out, or change it into a placement (changed: company=...)",
    "not_data_unclear": "Approve if this is a real data row, reject if it is a footer or note",
    "duplicate_id_conflict": "Reject the wrong copy, or give a copy that is another person its own ID (changed: record_id=...); the copy that still has the ID is released once it is the only one",
    "record_id_missing": "Give an ID (changed: record_id=...), or reject the row",
}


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
    blank_values = m.placeholders.get("blank_value", set())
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
        res.change.append([table, rid, column, s(before), s(after), rule, action, by, reason])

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
    def placement_step_a(row, released=False):
        """Return ("held", reason, detail) or ("part", partial record)."""
        if row.get("maybe_footer") and not released:
            return "held", "not_data_unclear", "The row starts with a footer word but is filled like a data row"
        cell = clean.read_company_cell(m, row["company"])
        if cell["status"] == "missing":
            return "held", "company_missing", cell["reason"]
        if cell["status"] == "two_companies":
            return "held", "two_companies_in_cell", cell["reason"]
        if cell["status"] == "out_of_scope":
            return "held", "out_of_scope", cell["reason"]
        year = row["year"] if row.get("year_fixed") else clean.parse_year(row["year"], row.get("year_rule"))
        if not year:
            return "held", "year_unreadable", "Year cannot be read: '%s'" % s(row["year"])
        if row.get("no_pay"):          # a counts sheet a person chose to expand: there is no pay to read
            pay, pay_note = None, ""
        else:
            pay, pay_note, problem = clean.parse_pay(
                row["pay"], row.get("pay_unit"), row.get("pay_range_rule"), m.setting("pay_rupees_from", 100000),
                float("inf") if row.get("pay_confirmed") else m.setting("pay_lpa_max", 200),
                0 if row.get("pay_confirmed") else m.setting("pay_lpa_min", 0.5))
            if pay is None:
                if row.get("pay_by_person"):
                    # a typed pay must fit the LPA range like any other (ruling P40): the person is asked again
                    problem += (". The pay you typed must be in LPA. If %s LPA really is the pay, give it again "
                                "with pay_confirmed=yes" % s(row["pay"]))
                return "held", "pay_unreadable", problem
        part = {"row": row, "year": int(year), "pay": pay, "pay_note": pay_note, "cell": cell, "wait": False}
        if cell["status"] == "review":
            run.item("offer_tag", [cell["name"].lower()], table="placements", source_file=row["file"], source_sheet=row["sheet"],
                     raw_value=cell["name"], rows_affected=1, suggestion="", suggestion_reason=cell["reason"],
                     options="placement (bracket is an offer tag) / part_of_name / out_of_scope",
                     store={"kind": "tag_cell", "text": cell["name"].lower()})
            part["wait"] = True
        prog = clean.read_program(m, inst, row["program"], row["branch"])
        part["prog"] = prog
        if prog["ask"]:
            ask_program(prog["ask"], "placements", row)
            part["wait"] = True
        return "part", part

    def ask_program(ask, table, row):
        kind, text = ask
        if kind == "degree":
            run.item("degree", [text], table=table, source_file=row["file"], source_sheet=row["sheet"], raw_value=text,
                     rows_affected=1, suggestion="", suggestion_reason="No known degree at the start of this program text",
                     options="Degree|level|group[|the part that is the degree]  or  branch_only:Branch name",
                     store={"kind": "degree", "alias": text})
        else:
            run.item("branch", [text], table=table, source_file=row["file"], source_sheet=row["sheet"], raw_value=text,
                     rows_affected=1, suggestion="", suggestion_reason="Branch text is not in the master for this institute. Short codes are never guessed",
                     options="Full branch name[|program group]  or  left_blank",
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
        hid = held_id("placements", raw, row)
        dec = m.held.get((inst, hid))
        entry = {"held_id": hid, "table": "placements", "source_file": row["file"], "source_sheet": row["sheet"],
                 "source_row": row["row"], "raw_values": " | ".join(raw), "hold_reason": a, "to_release": TO_RELEASE[a],
                 "suggestion": b, "decision": "", "decided_by": "", "decided_on": ""}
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
        released = []
        for ov in overrides:
            new = dict(row)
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
                entry.update(decision="", suggestion="The decision did not release the row: %s" % b2)
                break
            a2["released_by"] = dec["decided_by"]
            a2["held_id"] = hid
            # the row as received stays the raw value in audit and change_log; what the person typed is logged as theirs
            a2["orig"], a2["given"] = row, {k for k in ("year", "program", "branch", "company", "pay") if k in ov}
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
        if part["cell"]["status"] == "ok":
            d = spellings.setdefault(m.company_key(part["cell"]["name"]), {})
            d[part["cell"]["name"]] = d.get(part["cell"]["name"], 0) + 1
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

    def company_of(name, table, row):
        r = resolver.resolve(name)
        if r[0] == "id":
            return r[1]
        sug = m.company[r[1]]
        run.item("company", [m.company_key(name)], table=table, source_file=row["file"], source_sheet=row["sheet"],
                 raw_value=name, rows_affected=1, suggestion="Same as %s (%s)" % (sug["company"], r[1]),
                 suggestion_reason=r[2], confidence=r[3], options="%s (same company) / new (a different company)" % r[1],
                 store={"kind": "company", "name": name, "suggest": r[1]})
        return None

    # ------------------------------------------------------------ step C: finish placements
    used = {}          # company_id -> rows that use it
    fp_seen = {}
    kept, seen_in = {}, {}      # merge: copies of a record kept so far, and copies met in each source
    for part in p_parts:
        row, cell, prog = part["row"], part["cell"], part["prog"]
        cid = company_of(cell["name"], "placements", row) if cell["status"] == "ok" else None
        if cid is None or part["wait"]:
            tally("placements", row, "waiting")
            if cid:
                used[cid] = used.get(cid, 0) + 1
            continue
        fp = short_hash(prog["degree"], prog["branch"], cid, part["pay"])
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
        used[cid] = used.get(cid, 0) + 1
        fp_seen[k] = fp_seen.get(k, 0) + 1
        pid = "%s-%d-%s-%02d" % (inst, part["year"], fp, fp_seen[k])
        res.placements.append([pid, inst, part["year"], prog["degree"], prog["branch"], cid, part["pay"]])
        n0 = len(res.change)
        canon = m.company[cid]["company"]
        # orig is the row as received. For a held row released with values typed by a person, those values
        # are logged as the person's, against the raw value; they are never shown as the raw value
        orig, given = part.get("orig", row), part.get("given", ())
        final = {"year": ("graduating_year", part["year"]), "program": ("degree", prog["degree"]),
                 "branch": ("branch", prog["branch"]), "company": ("company", canon), "pay": ("pay_lpa", part["pay"])}
        for f in ("year", "program", "branch", "company", "pay"):
            if f in given:
                log("placements", pid, final[f][0], orig.get(f), final[f][1], "value_given_in_sitting",
                    "A person typed '%s' in a held-row decision" % s(row[f]), action="decided", by=part["released_by"])
        if "year" not in given and not row.get("year_fixed") and s(row["year"]) != str(part["year"]):
            log("placements", pid, "graduating_year", row["year"], part["year"], "academic_year_to_graduating_year",
                "The later year is the graduating year")
        if "program" not in given and prog["degree"] and tidy(row["program"] or "") != prog["degree"]:
            log("placements", pid, "degree", row["program"], prog["degree"], "degree_from_master", "Spelling known in the master", by="master")
        if ("branch" not in given and prog["branch"]
                and tidy(row["branch"] if row["branch"] is not None else (row["program"] or "")) != prog["branch"]):
            log("placements", pid, "branch", row["branch"] if row["branch"] is not None else row["program"], prog["branch"],
                "branch_from_master", "Spelling known in the master", by="master")
        if "company" in given:
            pass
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
        res.audit.append(["placements", pid, row["file"], row["sheet"], row["row"], s(orig["year"]) if not orig.get("year_fixed") else "",
                          s(orig["program"]), s(orig["branch"]), s(orig["company"]), s(orig["pay"]), "", "", cell["tag"], row["other"]])

    # ------------------------------------------------------------ step C: finish alumni
    for part in a_parts:
        row, rid = part["row"], part["rid"]
        arid = "%s-%s" % (inst, rid)
        wait = False
        prog = clean.read_program(m, inst, row.get("program"), None)
        if prog["ask"]:
            ask_program(prog["ask"], "alumni", row)
            wait = True
        cid, etype = "", "unknown"
        if part["company_name"]:
            cid = company_of(part["company_name"], "alumni", row)
            if cid is None:
                wait = True
            elif m.company[cid]["employer_type"] == "unknown":
                cid = ""            # a person said this is not a company ("Self", "Freelance"): no employer
            else:
                used[cid] = used.get(cid, 0) + 1
                etype = m.company[cid]["employer_type"] or "company"
        role, family, ask_role = clean.read_role(m, row.get("designation"))
        if ask_role:
            run.item("role", [ask_role], table="alumni", source_file=row["file"], source_sheet=row["sheet"],
                     raw_value=tidy(row.get("designation")), rows_affected=1, blocks_rows="no", suggestion="",
                     suggestion_reason="Job title is not in the master yet", suggested_by="ai",
                     options="Role|Role family  or  left_blank", store={"kind": "role", "alias": ask_role, "title": role})
        fnd, who = clean.founder(m, row.get("designation"))
        if fnd == "ask":
            run.item("founder", [norm(row.get("designation"))], table="alumni", source_file=row["file"], source_sheet=row["sheet"],
                     raw_value=tidy(row.get("designation")), rows_affected=1, blocks_rows="no", suggestion="",
                     suggestion_reason=("'Business' alone always goes to a person" if who == "person"
                                        else "The title has a founder-like word but is not a listed founder title"),
                     suggested_by="ai", ai_may_decide="yes" if who == "ai" else "no", options="yes / no",
                     store={"kind": "founder", "title": norm(row.get("designation"))})
            fnd = ""
        if wait:
            tally("alumni", row, "waiting")
            continue
        year = clean.parse_year(row.get("batch"), "graduating")
        n0 = len(res.change)
        orig, given = row.get("_orig", row), row.get("_given", ())
        final = {"record_id": ("alumni_record_id", rid), "program": ("degree, branch", ("%s | %s" % (prog["degree"], prog["branch"])).strip(" |")),
                 "batch": ("graduating_year", year or ""), "company": ("company", m.company[cid]["company"] if cid else ""),
                 "designation": ("role", role)}
        for f in ("record_id", "program", "batch", "company", "designation"):
            if f in given:
                log("alumni", arid, final[f][0], orig.get(f), final[f][1], "value_given_in_sitting",
                    "A person typed '%s' in a held-row decision" % s(row.get(f)), action="decided", by=part["released_by"])
        if "batch" not in given and year is None and s(row.get("batch")).strip():
            log("alumni", arid, "graduating_year", row.get("batch"), "", "batch_unreadable_left_blank", "Batch is not a year; left blank")
        # a plain split ("B.Tech Civil Engineering" -> B.Tech | Civil Engineering) is not a fix; a changed spelling is
        if ("program" not in given and (prog["degree"] or prog["branch"])
                and norm(row.get("program")) != norm("%s %s" % (prog["degree"], prog["branch"]))):
            log("alumni", arid, "degree, branch", row.get("program"), ("%s | %s" % (prog["degree"], prog["branch"])).strip(" |"),
                "program_from_master", "Program split into degree and branch from the master", by="master")
        if "company" not in given and cid and m.company[cid]["company"] != s(row.get("company")):
            rule = "trimmed" if tidy(row.get("company")) == m.company[cid]["company"] else "alias_from_master"
            log("alumni", arid, "company", row.get("company"), m.company[cid]["company"], rule,
                "Extra spaces removed" if rule == "trimmed" else "Spelling known in the master", by="tool" if rule == "trimmed" else "master")
        if "designation" not in given and role and role != s(row.get("designation")):
            log("alumni", arid, "role", row.get("designation"), role, "role_from_master", "Job title known in the master", by="master")
        if part.get("released_by"):
            log("alumni", arid, "(row)", "held", "released", "held_row_released", "Released in the sitting", action="decided", by=part["released_by"])
        tally("alumni", row, "fixed" if len(res.change) > n0 else "clean")
        res.alumni.append([arid, inst, prog["group"], prog["degree"], prog["level"], prog["branch"], year if year else None,
                           cid or None, etype, role, family, clean.seniority(m, row.get("designation")), fnd])
        res.audit.append(["alumni", arid, row["file"], row["sheet"], row["row"], "", s(orig.get("program")), "",
                          s(orig.get("company")), "", s(orig.get("batch")), s(orig.get("designation")), "", row["other"]])

    # ------------------------------------------------------------ sector of each company in this run
    for cid in sorted(used):
        c = m.company[cid]
        if c["sector_decided"] != "yes":
            run.item("sector", [cid], table="both", raw_value=c["company"], rows_affected=used[cid], blocks_rows="no",
                     suggestion="", suggestion_reason="Sector is not in either file; a person approves it once per company",
                     suggested_by="ai", options="a sector from master/sectors.csv / left_blank / not_a_company",
                     store={"kind": "sector", "company_id": cid})
    res.used = used

    # ------------------------------------------------------------ expected fields
    if p_rows and all(r.get("program") is None and r.get("branch") is None for r in p_rows):
        run.note("Placements", "Expected field missing", "program, branch", "No program or branch column in any placement sheet. Branch insights will be empty")
    elif p_rows and all(r.get("branch") is None and not clean.read_program(m, inst, r.get("program"), None)["branch"] for r in p_rows[:50]):
        run.note("Placements", "Expected field missing", "branch", "No branch found in the first rows")

    res.pending_items = list(run.items)
    res.pending_held = [h for h in res.held if not h["decision"]]
    build_summaries(res, inst)
    return res


def build_summaries(res, inst):
    m = res.m
    window = int(m.setting("recruiter_window_years", 2))
    min_batch = int(m.setting("min_batch_records", 30))
    bands = m.t["salary_bands"]
    by_company, by_year = {}, {}
    for pid, _, year, degree, branch, cid, pay in res.placements:
        by_company.setdefault(cid, []).append(year)
        by_year.setdefault(year, []).append((cid, pay))
    years = sorted(by_year)
    latest = years[-1] if years else None
    start = years[0] if years else None
    in_window = set(range(latest - window + 1, latest + 1)) if latest else set()
    alumni_at = {}
    for a in res.alumni:
        cid, etype, is_founder = a[7], a[8], a[12]
        if cid and etype == "company" and is_founder != "yes":
            alumni_at[cid] = alumni_at.get(cid, 0) + 1
    res.companies = []
    for cid in sorted(set(by_company) | {a[7] for a in res.alumni if a[7]}, key=lambda c: m.company[c]["company"].lower()):
        ys = sorted(set(by_company.get(cid, [])))
        placed = len(by_company.get(cid, []))
        if not ys:
            status = "never"
        elif ys[0] in in_window and ys[0] != start:
            status = "new"
        elif len(ys) >= 2 and not (set(ys) & in_window):
            status = "stopped"
        elif len(ys) == 1:
            status = "one_time"
        else:
            status = "repeat"
        ac = alumni_at.get(cid, 0)
        res.companies.append([cid, inst, m.company[cid]["company"], m.company[cid]["sector"] or None, placed,
                              ys[0] if ys else None, ys[-1] if ys else None, len(ys), ac, status,
                              "yes" if ac > 0 and placed == 0 else "no", "yes" if ac > 0 and placed > 0 else "no"])
    res.batches = []
    for y in years:
        rows = by_year[y]
        pays = [p for _, p in rows if p is not None]      # records from an expanded counts sheet have no pay
        counts = []
        for b in bands:
            lo = float(b["min_lpa"]) if b["min_lpa"] else float("-inf")
            hi = float(b["max_lpa"]) if b["max_lpa"] else float("inf")
            counts.append(sum(1 for p in pays if lo <= p < hi))
        recruiters = {c for c, _ in rows}
        alumni = [a for a in res.alumni if a[6] == y and a[2] == "Engineering"]
        same = sum(1 for a in alumni if a[7] in recruiters)
        if not alumni:
            share, note = None, "no alumni yet"
        elif len(alumni) < min_batch:
            share, note = None, "too few to read"
        else:
            share, note = round(same / len(alumni), 4), "estimate"
        med = round(statistics.median(pays), 2) if pays else None
        res.batches.append([inst, y, len(rows), len(recruiters), med] + counts + [len(alumni), same, share, note])
    res.batch_cols = (["institute_id", "graduating_year", "students_placed", "recruiters", "pay_median"]
                      + [b["column"] for b in bands]
                      + ["alumni_records", "alumni_at_same_year_recruiters", "stayed_share", "stayed_note"])
    res.year_range = (start, latest)


# ====================================================================== run folder and workbooks

def load_state(run_dir):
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
    ("run_summary", "Counts for every file and sheet. Rows read = non-data rows + blank rows + data rows. Records = clean + auto-fixed + waiting + held + excluded + left out + merged."),
    ("row_balance", "One line per file and sheet: data rows in, records, rows out, waiting, held, out of scope, kept out by a decision, left out by a year-overlap decision, merged repeats. The check is OK when every record is accounted for. A refused file or sheet is a line with NOT READ."),
    ("before_after", "A few rows of each sheet as received (left of the arrow) next to the same rows as cleaned (right), then rows the tool changed. In pass 1 it holds only rows that are already settled."),
    ("suggestions", "Problems with the tool itself that a run found: what went wrong, an example row, the exact change proposed, and its risk. Nothing here is applied until the tool's owner says yes to that line."),
    ("One year in two files or sheets", "The tool stops and asks: keep both, keep one, or merge. Rows left out by that answer are in held_rows with the reason overlap_left_out. Merge: a record in two sources counts once; repeats inside one source are kept."),
    ("column_mapping", "Every column of every table read: its heading, the standard field it maps to, and how that was decided (alias, AI plus person, layout profile)."),
    ("review_queue", "Values and layout questions that need a person. A decision is saved to master/ and is never asked again."),
    ("held_rows", "Rows that cannot be trusted: company missing, pay or year unreadable, two companies in one cell, out of scope, a row that may be a footer, an ID repeated with different values."),
    ("change_log", "One line per value the tool changed. A record with no line here was clean as received. A value a person typed for a held row has the rule value_given_in_sitting: before is the raw value, after is the final value."),
    ("audit", "One line per record in the upload workbook, with its raw values as received (never a value typed in the sitting), where it came from, and every unused column."),
    ("How to decide", "Run the raw-data-cleanup skill. It shows each pending item and records the decision. Never edit master/ by hand."),
    ("Assumption: one row = one student", "Each placement row counts as one placed student. A student with two offers counts twice. Identical rows are kept."),
    ("Assumption: graduating year", "A two-year name such as 2022-23 means graduating year 2023. A single year is asked once."),
    ("Assumption: pay", "Pay is stored in LPA. Rupees per year are divided by 100000; rupees per month are multiplied by 12 and divided by 100000. Below 100000 a unit is never taken from the size of the numbers: it is stated in the file or confirmed by a person."),
    ("Salary bands", "A band includes its lower edge and excludes its upper edge: 4.0 falls in 4-6. A record "
                     "with no pay (from a counts sheet a person chose to expand) is in students_placed but in no band."),
    ("Pay", "Every pay is in LPA. A number of 100000 or more is rupees per year and is divided by 100000 "
            "(change_log rule pay_unit_converted). A result above 200 LPA or below 0.5 LPA is held for a person. Limits are in master/settings.csv."),
    ("Never done by the tool", "Removing identical rows (unless a person chose merge for one year in two sources), filling a missing pay, reading (I) as internship, splitting a two-company cell, matching people across files."),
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
            key = (it["table"], it["source_file"], it["source_sheet"])
            if not any(k[1:] == key[1:] for k in stats):
                stats[key] = ["", ["waiting for layout answers"]]
                reasons[key[1:]] = "Open question: %s" % it["field"]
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
    clean_p = {r[0]: r for r in res.placements}
    clean_a = {r[0]: r for r in res.alumni}
    changes = {}
    for c in res.change:
        if c[2] != "(row)":
            changes.setdefault((c[0], c[1]), []).append("%s: %s" % (c[2], c[5]))
    by_sheet = {}
    for a in res.audit:
        by_sheet.setdefault((a[0], a[2], a[3]), []).append(a)

    def company(cid):
        return m.company[cid]["company"] if cid and cid in m.company else ""

    rows = []
    for key in sorted(by_sheet, key=lambda k: (k[0] != "placements", k[1], k[2])):
        recs = sorted(by_sheet[key], key=lambda a: (a[4] if isinstance(a[4], int) else 0, a[1]))
        first = recs[:per_sheet]
        changed = [a for a in recs[per_sheet:] if (a[0], a[1]) in changes][:per_sheet]
        for a in first + changed:
            table, rid = a[0], a[1]
            if table == "placements":
                r = clean_p[rid]
                after = [rid, r[2], r[3], r[4], company(r[5]), r[6], ""]
            else:
                r = clean_a[rid]
                after = [rid, r[6], r[3], r[5], company(r[7]), "", r[9]]
            rows.append([table, a[2], a[3], a[4], a[5] or a[10], a[6], a[7], a[8], a[9], a[11], "->"] + after
                        + ["; ".join(changes.get((table, rid), [])) or "as received"])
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


def write_ops_log(run_dir, state, res, pass_reached):
    run_id = state["run_id"]
    decisions = load_decisions(run_dir)
    seen = state.setdefault("items_seen", {})
    for it in res.pending_items:
        seen[it["queue_id"]] = it
    pending_ids = {it["queue_id"] for it in res.pending_items}
    queue = [QUEUE_COLS]
    for qid, it in seen.items():
        d = decisions.get(qid, {}) if qid not in pending_ids else {}
        if qid not in pending_ids and not d:
            continue    # an item that disappeared without a decision (for example the file changed)
        queue.append([qid, it["table"], it["source_file"], it["source_sheet"], it["field"], it["raw_value"],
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
    change = [CHANGE_COLS] + [[run_id] + r for r in res.change]
    audit = [AUDIT_COLS] + [[run_id] + r for r in res.audit]
    path = os.path.join(run_dir, "ops_log_%s.xlsx" % run_id)
    write_xlsx(path, [("README", [["topic", "text"]] + [list(x) for x in README]), ("run_summary", summary),
                      ("row_balance", [BALANCE_COLS] + balance),
                      ("before_after", [BEFORE_AFTER_COLS] + before_after(res)),
                      ("column_mapping", mapping), ("held_rows", held), ("review_queue", queue),
                      ("change_log", change), ("audit", audit),
                      ("suggestions", [SUGGESTION_COLS] + [[x.get(k, "") for k in SUGGESTION_COLS] for x in suggestions])])
    pending = {"run_id": run_id, "pending_items": res.pending_items, "pending_held": res.pending_held}
    with io.open(os.path.join(run_dir, "pending.json"), "w", encoding="utf-8") as f:
        json.dump(pending, f, indent=1, ensure_ascii=False)
    save_state(run_dir, state)
    return path


def write_upload(run_dir, state, res):
    path = os.path.join(run_dir, "upload_%s.xlsx" % state["run_id"])
    write_xlsx(path, [("placements_clean", [PLACEMENT_COLS] + res.placements),
                      ("alumni_clean", [ALUMNI_COLS] + res.alumni),
                      ("company_summary", [COMPANY_COLS] + res.companies),
                      ("batch_summary", [res.batch_cols] + res.batches)])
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
                 "year_overlap", "offer_tag", "company", "degree", "branch", "founder", "sector", "role"]


def show(run_dir):
    """Print the pending items of a run: layout questions first, then held rows, then values."""
    with io.open(os.path.join(run_dir, "pending.json"), encoding="utf-8") as f:
        pending = json.load(f)
    items = sorted(pending["pending_items"], key=lambda i: SITTING_ORDER.index(i["field"]) if i["field"] in SITTING_ORDER else 99)
    print("Run %s: %d review item(s), %d held row(s) pending" % (pending["run_id"], len(items), len(pending["pending_held"])))
    layout_n = len([i for i in items if SITTING_ORDER.index(i["field"]) <= SITTING_ORDER.index("year_overlap")])
    show_items(items[:layout_n], "ROUND 1 - LAYOUT")
    if pending["pending_held"]:
        print()
        print("=== ROUND 2 - HELD ROWS ===")
    for h in pending["pending_held"]:
        print()
        print("%s  [held: %s]  %s row %s" % (h["held_id"], h["hold_reason"], h["source_sheet"], h["source_row"]))
        print("   raw values: %s" % h["raw_values"])
        print("   why       : %s" % h["suggestion"])
        print("   to release: %s" % h["to_release"])
    show_items(items[layout_n:], "ROUNDS 3 TO 5 - VALUES")
    return 0


def show_items(items, title):
    if items:
        print()
        print("=== %s ===" % title)
    for it in items:
        print()
        print("%s  [%s]  %s%s" % (it["queue_id"], it["field"], it["raw_value"],
                                  "  (%s / %s)" % (it["source_file"], it["source_sheet"]) if it["source_file"] else ""))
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


def pass1(master_dir, inst, placements, alumni, out_dir=None, run_dir=None, now=None):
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
        os.makedirs(out_dir, exist_ok=True)
        while True:                     # a second run started in the same minute gets its own folder
            run_dir = os.path.join(out_dir, run_id)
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
    res = compute(state["master"], state["institute_id"], state["placements"], state["alumni"], state.get("layouts_at_start"))
    # pass 1 again after an undo or a new answer: the upload of an earlier pass 2 no longer matches the decisions
    drop_old_upload(run_dir)
    path = write_ops_log(run_dir, state, res, 1)
    return run_dir, path, res


def drop_old_upload(run_dir):
    """An upload workbook from an earlier pass 2 must not outlive a run that no longer passes."""
    for name in os.listdir(run_dir):
        if name.startswith("upload_") and name.endswith(".xlsx"):
            os.remove(os.path.join(run_dir, name))


def pass2(run_dir):
    state = load_state(run_dir)
    res = compute(state["master"], state["institute_id"], state["placements"], state["alumni"], state.get("layouts_at_start"))

    if res.pending_items or res.pending_held:
        drop_old_upload(run_dir)
        write_ops_log(run_dir, state, res, 1)
        return None, res
    if not res.placements and not res.alumni:
        drop_old_upload(run_dir)
        write_ops_log(run_dir, state, res, 1)
        raise SystemExit("Pass 2 stopped: no clean records at all. Every file or sheet was refused or skipped.")
    upload = write_upload(run_dir, state, res)
    write_ops_log(run_dir, state, res, 2)
    return upload, res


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
        done = any(n.startswith("upload_") for n in os.listdir(run_dir)) and not (res.pending_items or res.pending_held)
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
    if a.cmd == "show":
        return show(a.run)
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
        if not a.run and not os.path.isfile(os.path.join(a.master, "settings.csv")):
            ap.error("not a master folder: %s" % a.master)
        run_dir, path, res = pass1(a.master, a.institute, a.placements, a.alumni, a.out, a.run)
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
        print("Ops log        : %s" % os.path.join(a.run, "ops_log_%s.xlsx" % os.path.basename(os.path.normpath(a.run))))
        print_balance(res)
        print("Placements %d, alumni %d, companies %d, batches %d"
              % (len(res.placements), len(res.alumni), len(res.companies), len(res.batches)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
