"""Record one decision from the review sitting into master/.

The skill never edits the master CSV files by hand; it calls this.

  python scripts/decide.py institute --name "Name"            find an institute
  python scripts/decide.py institute --name "Name" --create   add it and get its ID
  python scripts/decide.py item --run RUN --id Q-XXXXXX --decision approved --by "Name"
  python scripts/decide.py item --run RUN --id Q-1,Q-2 --decision changed --value "IT Services" --by "Name"
  python scripts/decide.py held --run RUN --id H-XXXXXX --decision changed --value "company=Acme" --by "Name"

Decisions: approved (take the suggestion), changed (use --value), unknown (the person does not know either;
the value is saved as Unknown), removed (every row with this value is kept out of the upload and listed in
held_rows), rejected (a held row: keep it out). left_blank is read as unknown. A held row with a blank or
unreadable company, pay, year or batch also takes unknown: the row is kept with that value Unknown (fix F01).

Who signs: a person's name. An AI may sign sector, role and seniority items only, with --reason; its answer is
used, saved unverified (decided_by = the AI), and listed to confirm until a person approves it (verified = yes).
"""
import argparse
import csv
import difflib
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from layout import STANDARD, PAY_UNITS, one_year           # noqa: E402
from master import Master, norm, tidy, today, is_ai, is_master, AUTO_ADDED_NOTE, PROGRAM_GROUPS, DEGREE_LEVELS, SENIORITY_LEVELS  # noqa: E402
from clean import UNKNOWN, gap_key, degree_named                                  # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DecisionError(Exception):
    pass


def _branch_name(value):
    """A branch answer is the branch name alone. Its program group comes from the row's degree (fix F10)."""
    if "|" in value:
        raise DecisionError("Give the branch name only, without '|group': the program group comes from the degree")
    return tidy(value)


def _list_value(m, table, col, value, what, ai):
    """A sector or role family answer, checked against its list (fix F12). A value in the list is used as the list
    spells it. A value not in the list is refused with the closest ones, unless a person writes it as new:Name;
    only then is it added. An AI may not add a value: a new one shapes the insights of every institute."""
    known = {norm(r[col]): r[col] for r in m.t[table]}
    new = value.strip().lower().startswith("new:")
    name = tidy(value.split(":", 1)[1]) if new else tidy(value)
    if not name:
        raise DecisionError("Give the %s" % what)
    if norm(name) in known:
        return known[norm(name)]
    if not new:
        close = difflib.get_close_matches(name.lower(), [k for k in known], n=3, cutoff=0.6)
        raise DecisionError("'%s' is not in master/%s.csv. Closest: %s. To add it as a new %s, a person answers new:%s"
                            % (name, table, ", ".join(known[c] for c in close) or "none", what, name))
    if ai:
        raise DecisionError("Only a person may add a new %s. Answer with one from master/%s.csv or Unknown"
                            % (what, table))
    m.t[table].append({col: name})
    m.save(table)
    return name


def _pick(value, allowed, what):
    v = str(value).strip()
    for a in allowed:
        if norm(v) == norm(a):
            return a
    raise DecisionError("%s must be one of: %s (got '%s')" % (what, ", ".join(allowed), value))


# the value questions a person may answer Unknown, and the ones whose rows a person may remove (ruling P50:
# only questions that hold rows back; sector and role never remove a record)
UNKNOWN_OK = {"branch", "degree", "sector", "role", "seniority", "offer_tag", "missing_degree", "missing_branch"}
# the only questions an AI may answer on its own (ruling P46: AI suggests, person confirms; decided_by says who).
# Its answer is used but saved unverified, and comes back on a confirm list until a person approves it
AI_MAY_DECIDE = {"sector", "role", "seniority"}
REMOVE_OK = {"branch", "degree", "offer_tag", "year_missing", "missing_degree", "missing_branch"}


def removal_target(item):
    """(field, value key) under which a removal of this item's rows is saved for the institute."""
    st, field = item["store"], item["field"]
    if field in ("branch", "degree"):
        return field, st["alias"]
    if field == "offer_tag":
        return field, st["text"]
    if field == "year_missing":
        return field, st["key"]
    return field, norm(st["known"])          # missing_degree, missing_branch


def apply_item(m, inst, item, decision, value, by, reason=""):
    """Write one review decision to the master. Returns the value that was saved."""
    st, field = item["store"], item["field"]
    kind = st.get("kind")
    if not str(by).strip():
        raise DecisionError("--by needs the name of the person deciding")
    if decision == "changed" and norm(value) in ("left blank", "unknown"):
        decision = "unknown"            # "Unknown" typed as a value is the unknown decision
    if decision == "changed" and norm(value) in ("remove", "removed"):
        decision = "removed"
    if decision == "left_blank":
        decision = "unknown"            # left_blank (older wording) now saves Unknown, never a blank
    ai = is_ai(by)
    if ai and (item.get("ai_may_decide") != "yes" or field not in AI_MAY_DECIDE):
        raise DecisionError("Only a person may decide this item (%s). An AI may answer only: %s"
                            % (field, ", ".join(sorted(AI_MAY_DECIDE))))
    if ai and item.get("confirm") == "yes":
        raise DecisionError("This answer was saved by an AI and waits for a person to confirm it")
    if ai and not str(reason).strip():
        raise DecisionError("A decision by an AI needs --reason")
    verified = "" if ai else "yes"      # a person's answer is confirmed; an AI's is used but not verified
    if decision == "approved":
        value = st.get("fixed") or item.get("suggestion")
        if not value:
            raise DecisionError("There is no suggestion to approve; use --decision changed --value ...")
    elif decision == "changed":
        if value in (None, ""):
            raise DecisionError("--decision changed needs --value")
    elif decision == "unknown":
        if field not in UNKNOWN_OK:
            raise DecisionError("'unknown' is not an answer here (%s). It is for: %s" % (field, ", ".join(sorted(UNKNOWN_OK))))
        value = UNKNOWN
    elif decision == "removed":
        if field not in REMOVE_OK:
            raise DecisionError("'removed' is not an answer here (%s). Rows can be removed only for: %s"
                                % (field, ", ".join(sorted(REMOVE_OK))))
        f, key = removal_target(item)
        m.save_answer(inst, Master.removal_key(f, key), "remove every row with this %s" % f, "remove", by)
        return "remove"
    elif decision == "rejected":
        if kind == "company":
            value = "new"
        elif kind == "company_pair":
            value = "different"
        else:
            raise DecisionError("'rejected' has no meaning here; use changed with --value")
    else:
        raise DecisionError("Unknown decision '%s'" % decision)
    value = str(value).strip()

    if kind == "answer":
        if st.get("fixed"):
            value = st["fixed"]
        elif field == "pay_unit":
            value = _pick(value, PAY_UNITS, "Pay unit")
        elif field == "pay_range":
            value = _pick(value, ["lower", "upper", "middle", "hold"], "Range rule")
        elif field == "year_meaning":
            value = _pick(value, ["graduating", "start"], "Year meaning")
        elif field == "year_missing":
            if not re.match(r"^(19|20)\d\d$", value):
                raise DecisionError("Give the graduating year as four digits, for example 2023")
        elif field == "table_shape":
            # only the shapes this sheet was offered: another shape could never apply, and the question would come back
            value = _pick(value, [o.strip() for o in item["options"].split(" / ")], "Shape")
        elif field == "table_split":
            value = _pick(value, ["one", "separate"], "Answer")
        elif field == "make_alumni_ids":
            value = _pick(value, ["yes", "no"], "Answer")
        elif field == "header_row":
            value = "first" if value == item["suggestion"] else _pick(value, ["first", "second"], "Answer")
        elif field in ("year_overlap", "identical_rows"):
            value = _pick(value, st["choices"], "Answer")
        elif field == "csv_delimiter":
            value = _pick(value, ["comma", "semicolon", "tab"], "Delimiter")
        elif field == "missing_degree" and value != UNKNOWN:
            d = degree_named(m, value)
            if not d:
                raise DecisionError("'%s' is not a degree in master/degrees.csv. Give a known degree (for example B.Tech), "
                                    "unknown, or removed" % value)
            value = d["degree"]
        elif field == "missing_branch" and value != UNKNOWN:
            value = tidy(value)
        m.save_answer(inst, st["key"], st.get("question", field), value, by)
    elif kind == "header_row":
        if norm(value) in ("skip", "skip not data"):
            for key in st.get("skip_keys") or [st["skip_key"]]:     # every sheet that shares this layout
                m.save_answer(inst, key, "sheet is not data", "skip", by)
            value = "skip"
        else:
            # "row 1" is that row alone; "rows 1-2" is a two-row heading, and only where the tool offered it.
            # The whole answer must be one of these forms: a longer sentence is refused, never half-read
            num = re.match(r"^\s*(?:rows?\s*)?(\d+)(?:\s*(?:-|–|—|,|;|/|&|\+|to|and|\s)\s*(?:rows?\s*)?(\d+))?\s*$",
                           value, re.I)
            if not num or not 1 <= int(num.group(1)) <= int(st.get("max_row", 0) or 0):
                raise DecisionError("Write 'row 4', 'rows 1-2' or 'skip'. Row numbers of this sheet run from 1 to %s"
                                    % st.get("max_row", "?"))
            one = str(int(num.group(1)))
            if num.group(2):
                pair = "%s-%d" % (one, int(num.group(2)))
                if pair not in st["rows"]:
                    raise DecisionError("Rows %s were not offered as a two-row heading. Choose from: %s" % (pair, item["options"]))
                m.save_answer(inst, st["rows"][pair], "heading rows", "header", by)
                value = "rows " + pair
            else:
                if one in st["rows"]:
                    m.save_answer(inst, st["rows"][one], "heading row", "header", by)
                else:       # a row the tool did not offer: remembered for each sheet of this layout by its number
                    for key in st.get("row_keys") or [st["row_key"]]:
                        m.save_answer(inst, key, "heading row number", one, by)
                value = "row " + one
    elif kind == "column_alias":
        value = _pick(value, STANDARD[st["table"]] + ["unused"], "Field")
        m.save_column_alias(st["table"], value, st["alias"], inst, by)
    elif kind == "column_conflict":
        keep = [a for a in st["aliases"] if a == norm(value) or a.endswith(norm(value))]
        if len(keep) != 1:
            raise DecisionError("Name the one column to keep: %s" % item["options"])
        for a in st["aliases"]:
            if a != keep[0]:
                m.save_column_alias(st["table"], "unused", a, inst, by)
        value = keep[0]
    elif kind == "tag_cell":
        if value == UNKNOWN:
            # kept as a placement; the bracket goes to the audit's offer_note and the offer type is Unknown
            m.upsert("offer_tags", {"scope": "cell", "text": st["text"]},
                     {"scope": "cell", "text": st["text"], "treatment": "placement", "offer_type": UNKNOWN})
        else:
            # placement_with_note:Acme Ltd gives the company name; the whole cell then goes to the note
            head, _, name = value.partition(":")
            value = _pick(head.split(" ")[0], ["placement", "part_of_name", "short_form", "placement_with_note",
                                               "out_of_scope"], "Treatment")
            if name.strip() and value != "placement_with_note":
                raise DecisionError("A company name after ':' is only for placement_with_note:Name")
            m.upsert("offer_tags", {"scope": "cell", "text": st["text"]},
                     {"scope": "cell", "text": st["text"], "treatment": value, "company": tidy(name)})
            if name.strip():
                value += ":" + tidy(name)
    elif kind == "one_company":
        value = _pick(value, ["one", "two"], "Answer")
        m.upsert("offer_tags", {"scope": "cell", "text": st["text"]},
                 {"scope": "cell", "text": st["text"], "treatment": "one_company" if value == "one" else "two_companies",
                  "company": st["company"] if value == "one" else ""})
    elif kind == "company":
        if decision == "approved":
            value = st["suggest"]
        if value.lower() == "new":
            value = m.add_company(st["name"])
            m.flush_companies()
            # a different company from the one suggested: the known-pair scan never asks this pair again (fix F04)
            m.save_pair_different(value, st["suggest"], by, item.get("suggestion_reason", ""))
        else:
            cid, final_name = _company_answer(m, value, "Give an existing company_id, C-...|Full name, or 'new'")
            m.add_company_alias(st["name"], cid)
            m.flush_companies()
            if final_name:
                try:
                    m.rename_company(cid, final_name, m.company_key(st["name"]), by, item.get("suggestion_reason", ""))
                except ValueError as e:
                    raise DecisionError(str(e))
            value = cid + ("|" + tidy(final_name) if final_name else "")
    elif kind == "company_pair":
        if norm(value) in ("different", "new", "not same"):
            m.save_pair_different(st["a"], st["b"], by, st.get("reason", ""))
            value = "different"
        else:
            keep, final_name = _company_answer(m, value, "Give the company_id to keep (%s or %s), C-...|Full name, or "
                                                         "'different'" % (st["a"], st["b"]))
            if keep not in (st["a"], st["b"]):
                raise DecisionError("Keep one of the two companies: %s or %s" % (st["a"], st["b"]))
            try:
                m.merge_companies(keep, st["b"] if keep == st["a"] else st["a"], by, final_name, st.get("reason", ""))
            except ValueError as e:
                raise DecisionError(str(e))
            value = keep + ("|" + tidy(final_name) if final_name else "")
    elif kind == "sector":
        c = m.company[st["company_id"]]
        if norm(value) == "not a company":
            c.update(sector="", sector_decided="yes", employer_type="Unknown")
            value = "not_a_company"
        elif value == UNKNOWN:
            c.update(sector=UNKNOWN, sector_decided="yes", employer_type="Company")
        else:
            value = _list_value(m, "sectors", "sector", value, "sector", ai)
            # a person calling the employer "Education" is what makes it a college, never a keyword
            c.update(sector=value, sector_decided="yes", employer_type="Education" if norm(value) == "education" else "Company")
        # a person's answer makes the company verified: never asked again (ruling P46)
        # a person's answer also clears pass 1's "not confirmed" note (ruling P58)
        kept = "" if c.get("note", "") == AUTO_ADDED_NOTE else c.get("note", "")
        c.update(decided_by=by, verified=verified, note=tidy(reason) if ai else kept)
        m.save("companies")
    elif kind == "seniority":
        if value != UNKNOWN:
            value = _pick(value, SENIORITY_LEVELS, "Seniority level")
        m.upsert("seniority_rules", {"kind": "title", "text": st["alias"]},
                 {"kind": "title", "text": st["alias"], "level": value, "decided_by": by, "verified": verified})
    elif kind == "degree" and value == UNKNOWN:
        m.upsert("degrees", {"alias": st["alias"]},
                 {"alias": st["alias"], "degree": UNKNOWN, "degree_level": UNKNOWN, "program_group": "Other"})
    elif kind == "degree":
        if value.lower().startswith("branch_only:"):
            name = _branch_name(value.split(":", 1)[1])
            if not name:
                raise DecisionError("Give the branch name after branch_only:")
            m.upsert("branches", {"institute_id": inst, "alias": st["alias"]},
                     {"institute_id": inst, "alias": st["alias"], "branch": name})
        else:
            parts = [p.strip() for p in value.split("|")]
            if len(parts) < 3:
                raise DecisionError("Give Degree|level|group, for example  B.Tech|Bachelor|Engineering")
            alias = norm(parts[3]) if len(parts) > 3 and parts[3] else st["alias"]
            if not (st["alias"] == alias or st["alias"].startswith(alias + " ")):
                raise DecisionError("The degree part '%s' must be the start of '%s'" % (alias, st["alias"]))
            m.upsert("degrees", {"alias": alias},
                     {"alias": alias, "degree": parts[0], "degree_level": _pick(parts[1], DEGREE_LEVELS, "Level"),
                      "program_group": _pick(parts[2], PROGRAM_GROUPS, "Program group")})
    elif kind == "branch":
        m.upsert("branches", {"institute_id": inst, "alias": st["alias"]},
                 {"institute_id": inst, "alias": st["alias"], "branch": _branch_name(value)})
    elif kind == "role" and value == UNKNOWN:
        m.upsert("roles", {"alias": st["alias"]}, {"alias": st["alias"], "role": st["title"], "role_family": UNKNOWN,
                                                   "decided_by": by, "verified": verified})
        value = "%s|%s" % (st["title"], UNKNOWN)
    elif kind == "role":
        role, _, family = value.partition("|")
        role = tidy(role) or st["title"]
        if norm(family) == "unknown":
            family = UNKNOWN            # "Title|Unknown" (an approved earlier answer): never a new role family
        elif family.strip():
            family = _list_value(m, "role_families", "role_family", family, "role family", ai)
        m.upsert("roles", {"alias": st["alias"]}, {"alias": st["alias"], "role": role, "role_family": family.strip(),
                                                   "decided_by": by, "verified": verified})
        value = "%s|%s" % (role, family.strip())
    else:
        raise DecisionError("This item cannot be decided here (kind %s)" % kind)
    return value


def _company_answer(m, value, error):
    """'C-1234ABCD' or 'C-1234ABCD|Full name' -> (company_id, full name or ""). The company must be in master."""
    head, _, name = str(value).partition("|")
    cid = re.search(r"C-[0-9A-F]{8}", head.upper())
    if not cid or cid.group(0) not in m.company:
        raise DecisionError(error)
    return cid.group(0), name.strip()


# held rows that a person may keep with the value Unknown (fix F01, ruling P61): a blank or broken company, pay,
# placement year or alumni batch
UNKNOWN_REASONS = ("company_missing", "pay_unreadable", "year_unreadable", "batch_unreadable")


def apply_held(m, inst, held, decision, value, by):
    if decision == "removed":
        decision = "rejected"           # a held row kept out of the upload: the same as rejected
    if decision == "left_blank":
        decision = "unknown"
    if decision not in ("approved", "changed", "rejected", "unknown"):
        raise DecisionError("Held rows take approved, changed, unknown or rejected")
    if is_ai(by) or not str(by).strip():
        raise DecisionError("Only a person may decide a held row")
    reason = held["hold_reason"]
    if decision == "unknown" and reason not in UNKNOWN_REASONS:
        # only a blank or broken required value can be kept as Unknown (fix F01); an ID, a conflict or a
        # second company is never filled with Unknown
        raise DecisionError("'unknown' is not an answer for %s. It is only for: %s" % (reason, ", ".join(UNKNOWN_REASONS)))
    if decision == "approved" and reason not in ("not_data_unclear", "out_of_scope"):
        raise DecisionError("'approved' has no meaning for %s; use changed with --value, or rejected" % reason)
    if decision == "changed":
        if not value or "=" not in value:
            raise DecisionError("Give the corrected fields, for example  --value \"company=Acme;pay=6.5\"")
        if "||" in value:
            # one row is one student (ruling P45): a held row is never split into several records
            raise DecisionError("A row is never split into several rows. For two companies in one cell give "
                                "keep=a, keep=b or keep=both")
        for kv in value.split(";"):
            k, _, v = (x.strip() for x in kv.partition("="))
            k = k.lower()
            if not k and kv.strip():
                raise DecisionError("'%s' names no field; write for example company=Acme" % kv.strip())
            if k and not v:
                raise DecisionError("'%s=' has no value" % k)
            # pay_confirmed=yes: the person confirms a typed pay that is outside the usual LPA range
            if k and k not in ("year", "program", "branch", "company", "pay", "pay2", "pay_confirmed", "record_id", "batch",
                               "designation", "keep", "place"):
                raise DecisionError("Unknown field '%s'" % k)
            if k == "keep" and reason != "two_companies_in_cell":
                raise DecisionError("keep= is only for a row with two companies in one cell")
            if k == "keep" and v.lower() not in ("a", "b", "both"):
                raise DecisionError("keep must be a (the first company), b (the second) or both (got '%s')" % v)
        fields = {k.strip().lower(): v.strip() for k, _, v in (kv.partition("=") for kv in value.split(";"))}
        if "pay2" in fields and (fields.get("keep", "").lower() != "both" or "pay" not in fields):
            # fix F05: pay2 is the second company's pay, so it goes with keep=both and the first company's pay
            raise DecisionError("pay2= goes with keep=both and pay=: pay for the first company, pay2 for the second")
        if "place" in fields:
            # keep=a;place=yes: the other name is a place, not a company. It is saved to master/place_words.csv,
            # so a later cell like it is asked as one company instead of being held
            parts = held.get("parts") or []
            keep = fields.get("keep", "").lower()
            if norm(fields["place"]) not in ("yes", "y") or keep not in ("a", "b") or len(parts) != 2:
                raise DecisionError("place=yes goes with keep=a or keep=b on a cell with two names: the name not kept is the place")
            place = parts[1] if keep == "a" else parts[0]
            if norm(place) not in m.places:
                m.t["place_words"].append({"text": norm(place), "added_by": by, "added_on": today()})
                m.save("place_words")
    m.upsert("held_decisions", {"institute_id": inst, "held_id": held["held_id"]},
             {"institute_id": inst, "held_id": held["held_id"], "decision": decision, "value": value or "",
              "decided_by": by, "decided_on": today()})
    return value or ""


LAYOUT_KINDS = ("answer", "header_row", "column_alias", "column_conflict")


def undo(run_dir, ids, by):
    """Take back saved decisions, so the items come up again on the next pass 1."""
    import pipeline
    if is_ai(by) or not str(by).strip():
        raise DecisionError("Only a person may take a decision back")
    state = pipeline.load_state(run_dir)
    m = Master(state["master"])
    inst = state["institute_id"]
    log = pipeline.load_decisions(run_dir)
    seen = state.get("items_seen", {})
    done = []
    for i in ids:
        d = log.get(i)
        if i.startswith("H-"):
            if not m.remove("held_decisions", {"institute_id": inst, "held_id": i}):
                raise DecisionError("%s has no saved decision" % i)
        else:
            item = seen.get(i)
            if not item or not d or d["decision"] == "undone":
                raise DecisionError("%s has no saved decision in this run" % i)
            st, kind, saved = item["store"], item["store"].get("kind"), d["final_value"]
            if saved == "remove" and d["decision"] == "removed":
                m.remove("layout_answers", {"institute_id": inst, "question_key": Master.removal_key(*removal_target(item))})
            elif kind == "answer":
                m.remove("layout_answers", {"institute_id": inst, "question_key": st["key"]})
            elif kind == "header_row":
                for key in (list(st["rows"].values()) + [st["skip_key"], st.get("row_key", "")]
                            + st.get("skip_keys", []) + st.get("row_keys", [])):
                    m.remove("layout_answers", {"institute_id": inst, "question_key": key})
            elif kind == "column_alias":
                m.remove("column_aliases", {"table": st["table"], "alias": st["alias"], "institute_id": inst})
            elif kind == "column_conflict":
                for a in st["aliases"]:
                    m.remove("column_aliases", {"table": st["table"], "alias": a, "institute_id": inst, "field": "unused"})
            elif kind in ("tag_cell", "one_company"):
                m.remove("offer_tags", {"scope": "cell", "text": st["text"]})
            elif kind == "company":
                cid = saved.partition("|")[0]
                m.undo_pair(cid, "spelling:" + m.company_key(st["name"]))     # a full name given: the old name is back
                m.undo_pair(cid, st["suggest"])                               # 'new': the pair may be asked again
                m.remove("company_aliases", {"alias": m.company_key(st["name"]), "company_id": cid})
                if not any(r["company_id"] == cid for r in m.t["company_aliases"]):
                    m.remove("companies", {"company_id": cid})      # it existed only through this decision
            elif kind == "company_pair":
                m.undo_pair(st["a"], st["b"])                      # a merge is split again; 'different' is forgotten
            elif kind == "sector":
                m.company[st["company_id"]].update(sector="", sector_decided="", employer_type="Company",
                                                   decided_by="", verified="", note="")
                m.save("companies")
            elif kind == "seniority":
                m.remove("seniority_rules", {"kind": "title", "text": st["alias"]})
            elif kind == "degree":
                if saved.lower().startswith("branch_only:"):
                    m.remove("branches", {"institute_id": inst, "alias": st["alias"]})
                else:
                    parts = [p.strip() for p in saved.split("|")]
                    m.remove("degrees", {"alias": norm(parts[3]) if len(parts) > 3 and parts[3] else st["alias"]})
            elif kind == "branch":
                m.remove("branches", {"institute_id": inst, "alias": st["alias"]})
            elif kind == "role":
                m.remove("roles", {"alias": st["alias"]})
            else:
                raise DecisionError("%s cannot be undone (kind %s)" % (i, kind))
            if kind in LAYOUT_KINDS and item.get("table"):
                # the saved layout profile holds the old answer; it is rebuilt when the layout is confirmed again
                m.remove("layouts", {"institute_id": inst, "table": item["table"]})
        path = os.path.join(run_dir, "decisions.csv")
        with io.open(path, "a", encoding="utf-8", newline="") as f:
            csv.writer(f, lineterminator="\n").writerow([i, "held" if i.startswith("H-") else "item", "undone", "", by, today(), ""])
        done.append((i, "undone"))
    return done


def record(run_dir, ids, decision, value, by, reason="", kind="item"):
    """Apply decisions for one or more ids of a run and log them. Returns list of (id, saved value)."""
    with io.open(os.path.join(run_dir, "state.json"), encoding="utf-8") as f:
        state = json.load(f)
    with io.open(os.path.join(run_dir, "pending.json"), encoding="utf-8") as f:
        pending = json.load(f)
    # an AI's saved answer waiting for a person (to_confirm) is answered like a pending item: approve or change it
    items = {i["queue_id"]: i for i in pending["pending_items"] + pending.get("to_confirm", [])}
    held = {h["held_id"]: h for h in pending["pending_held"]}
    m = Master(state["master"])
    done = []
    if kind == "item" and (decision == "left_blank" or (decision == "changed" and norm(value) in ("left blank", "unknown"))):
        decision = "unknown"            # logged as what it is
    if decision == "changed" and norm(value) in ("remove", "removed"):
        decision = "removed"
    if kind == "held":
        # one answer covers every identical held cell in the same file and sheet (ruling P51): the same raw values,
        # the same reason. Each row still gets its own saved decision and log line. Another sheet is asked again
        same = lambda h: (h["table"], h["source_file"], h["source_sheet"], h["raw_values"], h["hold_reason"])  # noqa: E731
        want = {same(held[i]) for i in ids if i in held}
        ids = list(ids) + [h for h in held if same(held[h]) in want and h not in ids]
    for i in ids:
        if kind == "item":
            if i not in items:
                raise DecisionError("%s is not a pending review item of this run. Run pass 1 again to refresh" % i)
            saved = apply_item(m, state["institute_id"], items[i], decision, value, by, reason)
        else:
            if i not in held:
                raise DecisionError("%s is not a pending held row of this run. Run pass 1 again to refresh" % i)
            saved = apply_held(m, state["institute_id"], held[i], decision, value, by)
        done.append((i, saved))
        # logged one by one, so a later failure never leaves a saved decision unlogged
        path = os.path.join(run_dir, "decisions.csv")
        new = not os.path.exists(path)
        with io.open(path, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            if new:
                w.writerow(["id", "kind", "decision", "final_value", "decided_by", "decided_on", "reason"])
            w.writerow([i, kind, decision, saved, by, today(), reason])
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description="Record a decision from the review sitting")
    sub = ap.add_subparsers(dest="cmd", required=True)
    pi = sub.add_parser("institute")
    pi.add_argument("--name", required=True)
    pi.add_argument("--id", help="Univariety's own institute ID, if there is one")
    pi.add_argument("--create", action="store_true")
    pi.add_argument("--master", default=os.path.join(SKILL_DIR, "master"))
    for name in ("item", "held"):
        p = sub.add_parser(name)
        p.add_argument("--run", required=True)
        p.add_argument("--id", required=True, help="one id, or several separated by commas")
        p.add_argument("--decision", required=True, choices=["approved", "changed", "unknown", "removed", "rejected", "left_blank"])
        p.add_argument("--value")
        p.add_argument("--by", required=True, help="the person's name. An AI may sign only sector, role and seniority "
                                                   "items (with --reason): used, saved unverified, confirmed later by a person")
        p.add_argument("--reason", default="")
    pu = sub.add_parser("undo", help="take back a saved decision; the item comes up again on the next pass 1")
    pu.add_argument("--run", required=True)
    pu.add_argument("--id", required=True)
    pu.add_argument("--by", required=True)
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if a.cmd != "institute":
        if not os.path.isfile(os.path.join(a.run, "state.json")):
            print("NOT SAVED: not a run folder: %s (it has no state.json)" % a.run)
            return 2
        import pipeline
        try:
            pipeline.deliver_dir(a.run)         # a run folder from an older version cannot reach pass 2
        except SystemExit as e:
            print("NOT SAVED: %s" % e)
            return 2
        ids =[x.strip() for x in a.id.split(",") if x.strip()]
        if not ids:
            print("NOT SAVED: --id is empty")
            return 2
    try:
        if a.cmd == "undo":
            for i, _ in undo(a.run, ids, a.by):
                print("UNDONE %s - run pass 1 again; it will be asked again" % i)
            return 0
        if a.cmd == "institute":
            if not is_master(a.master):
                print("NOT SAVED: not a master folder: %s" % a.master)
                return 2
            if not norm(a.name or ""):
                print("NOT SAVED: --name is empty")
                return 2
            m = Master(a.master)
            row, close = m.find_institute(a.id or a.name)
            if not row and a.id:
                row, close = m.find_institute(a.name)
            if row:
                print("FOUND %s | %s" % (row["institute_id"], row["institute_name"]))
            elif a.create:
                print("CREATED %s | %s" % (m.add_institute(a.name, a.id), tidy(a.name)))
            elif close:
                print("UNCLEAR - close matches, ask which one (or create a new one):")
                for r in close:
                    print("  %s | %s" % (r["institute_id"], r["institute_name"]))
            else:
                print("NOT FOUND - confirm with the person, then run again with --create")
            return 0
        done = record(a.run, ids, a.decision, a.value, a.by, a.reason, a.cmd)
        for i, saved in done:
            print("SAVED %s -> %s" % (i, saved if saved != "" else "(blank)"))
        return 0
    except DecisionError as e:
        print("NOT SAVED: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
