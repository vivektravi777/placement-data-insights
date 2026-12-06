"""Pass 1 and pass 2 of the clean-up tool.

  python src/pipeline.py pass1 --institute INS0001 --placements FILE [FILE ...] --alumni FILE [FILE ...]
  python src/pipeline.py pass1 --run output/<run_id>        (run pass 1 again after decisions)
  python src/pipeline.py pass2 --run output/<run_id>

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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
    counts = {t: {"records": 0, "clean": 0, "fixed": 0, "waiting": 0, "held": 0, "excluded": 0, "merged": 0}
              for t in ("placements", "alumni")}
    res.counts = counts
    blank_values = m.placeholders.get("blank_value", set())
    resolver = clean.CompanyResolver(m)
    seen_raw = {}

    def held_id(table, raw):
        key = (table, tuple(raw))
        seen_raw[key] = seen_raw.get(key, 0) + 1
        return "H-" + short_hash(inst, table, *raw, seen_raw[key], n=6)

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
                float("inf") if row.get("pay_by_person") else m.setting("pay_lpa_max", 200),
                0 if row.get("pay_by_person") else m.setting("pay_lpa_min", 0.5))
            if pay is None:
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
        counts["placements"]["records"] += 1
        # the row as received: a year taken from the sheet or file name is not part of the row
        raw = [s(row.get(f)) for f in (("program", "branch", "company", "pay") if row.get("year_fixed")
                                       else ("year", "program", "branch", "company", "pay"))]
        kind, a, b = (placement_step_a(row) + (None,))[:3]
        if kind == "part":
            p_parts.append(a)
            continue
        hid = held_id("placements", raw)
        dec = m.held.get((inst, hid))
        entry = {"held_id": hid, "table": "placements", "source_file": row["file"], "source_sheet": row["sheet"],
                 "source_row": row["row"], "raw_values": " | ".join(raw), "hold_reason": a, "to_release": TO_RELEASE[a],
                 "suggestion": b, "decision": "", "decided_by": "", "decided_on": ""}
        res.held.append(entry)
        if not dec:
            counts["placements"]["held"] += 1
            continue
        entry.update(decision=dec["decision"], decided_by=dec["decided_by"], decided_on=dec["decided_on"])
        if dec["decision"] == "rejected" or (dec["decision"] == "approved" and a == "out_of_scope"):
            counts["placements"]["excluded"] += 1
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
                        # a pay typed by a person is in LPA and is not checked against the limits again. The
                        # fixed rule still holds (ruling P35): 100000 or more is rupees per year, so 800000 is 8 LPA
                        new["pay_unit"], new["pay_by_person"], new["no_pay"] = "lpa", True, False
            kind2, a2, b2 = (placement_step_a(new, released=True) + (None,))[:3]
            if kind2 != "part":
                released = None
                entry.update(decision="", suggestion="The decision did not release the row: %s" % b2)
                break
            a2["released_by"] = dec["decided_by"]
            a2["held_id"] = hid
            # the row as received stays the raw value in audit and change_log; what the person typed is logged as theirs
            a2["orig"], a2["given"] = row, {k for k in ("year", "program", "branch", "company", "pay") if k in ov}
            released.append(a2)
        if not released:
            counts["placements"]["held"] += 1
            if released == []:
                entry.update(decision="", suggestion="This decision needs a value, for example changed: company=...")
            continue
        counts["placements"]["records"] += len(released) - 1
        p_parts.extend(released)

    # ------------------------------------------------------------ alumni, step A
    a_parts = []
    groups = {}
    for row in a_rows:
        counts["alumni"]["records"] += 1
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
                    counts["alumni"]["merged"] += 1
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
            hid = held_id("alumni", raw)
            dec = m.held.get((inst, hid))
            entry = {"held_id": hid, "table": "alumni", "source_file": row["file"], "source_sheet": row["sheet"],
                     "source_row": row["row"], "raw_values": " | ".join(raw), "hold_reason": reason,
                     "to_release": TO_RELEASE[reason], "suggestion": detail, "decision": "", "decided_by": "", "decided_on": ""}
            res.held.append(entry)
            if dec:
                entry.update(decision=dec["decision"], decided_by=dec["decided_by"], decided_on=dec["decided_on"])
                if dec["decision"] == "rejected":
                    counts["alumni"]["excluded"] += 1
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
                counts["alumni"]["held"] += 1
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
    for part in p_parts:
        row, cell, prog = part["row"], part["cell"], part["prog"]
        cid = company_of(cell["name"], "placements", row) if cell["status"] == "ok" else None
        if cid is None or part["wait"]:
            counts["placements"]["waiting"] += 1
            if cid:
                used[cid] = used.get(cid, 0) + 1
            continue
        used[cid] = used.get(cid, 0) + 1
        fp = short_hash(prog["degree"], prog["branch"], cid, part["pay"])
        k = (part["year"], fp)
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
        counts["placements"]["fixed" if len(res.change) > n0 else "clean"] += 1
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
            counts["alumni"]["waiting"] += 1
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
        counts["alumni"]["fixed" if len(res.change) > n0 else "clean"] += 1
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
    ("run_summary", "Counts for every file and sheet. Rows read = non-data rows + blank rows + data rows. Records = clean + auto-fixed + waiting + held + excluded + merged."),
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
    ("Never done by the tool", "Removing identical rows, filling a missing pay, reading (I) as internship, splitting a two-company cell, matching people across files."),
]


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
        total = k["clean"] + k["fixed"] + k["waiting"] + k["held"] + k["excluded"] + k["merged"]
        add(label, "Balance check", "OK" if total == k["records"] else "MISMATCH",
            "clean + auto-fixed + waiting + held + excluded + merged = %d; records = %d" % (total, k["records"]))
    mapping = [MAPPING_COLS] + [[run_id] + [r[k] for k in MAPPING_COLS[1:]] for r in res.run.mapping]
    held = [HELD_COLS] + [[h[k] for k in HELD_COLS] for h in res.held]
    change = [CHANGE_COLS] + [[run_id] + r for r in res.change]
    audit = [AUDIT_COLS] + [[run_id] + r for r in res.audit]
    path = os.path.join(run_dir, "ops_log_%s.xlsx" % run_id)
    write_xlsx(path, [("README", [["topic", "text"]] + [list(x) for x in README]), ("run_summary", summary),
                      ("column_mapping", mapping), ("held_rows", held), ("review_queue", queue),
                      ("change_log", change), ("audit", audit)])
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
                 "offer_tag", "company", "degree", "branch", "founder", "sector", "role"]


def show(run_dir):
    """Print the pending items of a run: layout questions first, then held rows, then values."""
    with io.open(os.path.join(run_dir, "pending.json"), encoding="utf-8") as f:
        pending = json.load(f)
    items = sorted(pending["pending_items"], key=lambda i: SITTING_ORDER.index(i["field"]) if i["field"] in SITTING_ORDER else 99)
    print("Run %s: %d review item(s), %d held row(s) pending" % (pending["run_id"], len(items), len(pending["pending_held"])))
    layout_n = len([i for i in items if SITTING_ORDER.index(i["field"]) <= SITTING_ORDER.index("make_alumni_ids")])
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


def pass1(master_dir, inst, placements, alumni, out_dir=None, run_dir=None, now=None):
    if run_dir:
        state = load_state(run_dir)
    else:
        m = Master(master_dir)
        row, _ = m.find_institute(inst)
        if not row:
            raise SystemExit("Institute '%s' is not in master/institutes.csv. Use: python src/decide.py institute --name ..." % inst)
        stamp = (now or datetime.datetime.now()).strftime("%Y%m%dT%H%M")
        run_id = "%s-%s" % (row["institute_id"], stamp)
        base, n = run_id, 1
        os.makedirs(out_dir or os.path.join(ROOT, "output"), exist_ok=True)
        while True:                     # a second run started in the same minute gets its own folder
            run_dir = os.path.join(out_dir or os.path.join(ROOT, "output"), run_id)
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
    path = write_ops_log(run_dir, state, res, 1)
    return run_dir, path, res


def pass2(run_dir):
    state = load_state(run_dir)
    res = compute(state["master"], state["institute_id"], state["placements"], state["alumni"], state.get("layouts_at_start"))
    def drop_old_upload():
        # an upload workbook from an earlier pass 2 must not outlive a run that no longer passes
        for name in os.listdir(run_dir):
            if name.startswith("upload_") and name.endswith(".xlsx"):
                os.remove(os.path.join(run_dir, name))

    if res.pending_items or res.pending_held:
        drop_old_upload()
        write_ops_log(run_dir, state, res, 1)
        return None, res
    if not res.placements and not res.alumni:
        drop_old_upload()
        write_ops_log(run_dir, state, res, 1)
        raise SystemExit("Pass 2 stopped: no clean records at all. Every file or sheet was refused or skipped.")
    upload = write_upload(run_dir, state, res)
    write_ops_log(run_dir, state, res, 2)
    return upload, res


def main(argv=None):
    ap = argparse.ArgumentParser(description="Placement clean-up: pass 1 and pass 2")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("pass1")
    p1.add_argument("--institute")
    p1.add_argument("--placements", nargs="*", default=[])
    p1.add_argument("--alumni", nargs="*", default=[])
    p1.add_argument("--master", default=os.path.join(ROOT, "master"))
    p1.add_argument("--out", default=os.path.join(ROOT, "output"))
    p1.add_argument("--run", help="an existing run folder: run pass 1 again after decisions")
    p2 = sub.add_parser("pass2")
    p2.add_argument("--run", required=True)
    p3 = sub.add_parser("show", help="list what is pending in a run, in sitting order")
    p3.add_argument("--run", required=True)
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if getattr(a, "run", None) and not os.path.isfile(os.path.join(a.run, "state.json")):
        print("Not a run folder: %s (it has no state.json). Use the folder that pass 1 printed." % a.run)
        return 2
    if a.cmd == "show":
        return show(a.run)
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
        if n:
            print(describe_pending(res))
            print("Next: the review sitting (pending.json lists every item).")
        else:
            print("Nothing is pending. Pass 2 can run:  python src/pipeline.py pass2 --run \"%s\"" % run_dir)
    else:
        upload, res = pass2(a.run)
        if not upload:
            print("Pass 2 stopped: %d item(s) are pending. No upload workbook was written."
                  % (len(res.pending_items) + len(res.pending_held)))
            print(describe_pending(res))
            return 1
        print("Upload workbook: %s" % upload)
        print("Placements %d, alumni %d, companies %d, batches %d"
              % (len(res.placements), len(res.alumni), len(res.companies), len(res.batches)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
