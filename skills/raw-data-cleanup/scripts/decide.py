"""Record one decision from the review sitting into master/.

The skill never edits the master CSV files by hand; it calls this.

  python scripts/decide.py institute --name "Name"            find an institute
  python scripts/decide.py institute --name "Name" --create   add it and get its ID
  python scripts/decide.py item --run RUN --id Q-XXXXXX --decision approved --by "Name"
  python scripts/decide.py item --run RUN --id Q-1,Q-2 --decision changed --value "IT Services" --by "Name"
  python scripts/decide.py held --run RUN --id H-XXXXXX --decision changed --value "company=Acme" --by "Name"

Decisions: approved (take the suggestion), changed (use --value), rejected, left_blank.
"""
import argparse
import csv
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from layout import STANDARD, PAY_UNITS, one_year           # noqa: E402
from master import Master, norm, tidy, today, PROGRAM_GROUPS, DEGREE_LEVELS   # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DecisionError(Exception):
    pass


AI_CORE = re.compile(r"^(ai|bot|llm|assistant|agent|copilot|codex|openai|anthropic|opus|sonnet|haiku|"
                     r"(gpt|chatgpt|claude|gemini)\w*)$")
AI_FILLER = {"a", "an", "the", "github", "microsoft", "google", "model", "skill", "code", "tool", "system", "auto",
             "automatic", "by", "from"}


def is_ai(by):
    """True when the name is only AI words ("ai", "Claude", "GPT-4o", "the AI assistant"). "Claude Monet" is a person.

    A guard against an honest slip, not a lock: the skill is told to sign with the person's name.
    """
    words = [w for w in norm(by).split() if not re.match(r"^\d+\w?$", w)]
    core = [w for w in words if AI_CORE.match(w)]
    return bool(core) and all(AI_CORE.match(w) or w in AI_FILLER for w in words)


def _pick(value, allowed, what):
    v = str(value).strip()
    for a in allowed:
        if norm(v) == norm(a):
            return a
    raise DecisionError("%s must be one of: %s (got '%s')" % (what, ", ".join(allowed), value))


def apply_item(m, inst, item, decision, value, by, reason=""):
    """Write one review decision to the master. Returns the value that was saved."""
    st, field = item["store"], item["field"]
    kind = st.get("kind")
    if not str(by).strip():
        raise DecisionError("--by needs the name of the person deciding")
    if decision == "changed" and norm(value) == "left blank":
        decision = "left_blank"         # "left_blank" is a decision, never a value to save
    if is_ai(by) and item.get("ai_may_decide") != "yes":
        raise DecisionError("Only a person may decide this item (%s)" % field)
    if is_ai(by) and not str(reason).strip():
        raise DecisionError("A decision by an AI needs --reason")
    if decision == "approved":
        value = st.get("fixed") or item.get("suggestion")
        if not value:
            raise DecisionError("There is no suggestion to approve; use --decision changed --value ...")
    elif decision == "changed":
        if value in (None, ""):
            raise DecisionError("--decision changed needs --value")
    elif decision == "left_blank":
        if kind not in ("sector", "role", "branch"):
            raise DecisionError("left_blank is only for sector, role and branch")
        value = ""
    elif decision == "rejected":
        if kind == "company":
            value = "new"
        elif kind == "founder":
            value = "no"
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
        elif field == "year_overlap":
            value = _pick(value, st["choices"], "Answer")
        elif field == "csv_delimiter":
            value = _pick(value, ["comma", "semicolon", "tab"], "Delimiter")
        m.save_answer(inst, st["key"], st.get("question", field), value, by)
    elif kind == "header_row":
        if norm(value) in ("skip", "skip not data"):
            m.save_answer(inst, st["skip_key"], "sheet is not data", "skip", by)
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
                else:       # a row the tool did not offer: remembered for this sheet by its number
                    m.save_answer(inst, st["row_key"], "heading row number", one, by)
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
        value = _pick(value.split(" ")[0], ["placement", "part_of_name", "out_of_scope"], "Treatment")
        m.upsert("offer_tags", {"scope": "cell", "text": st["text"]}, {"scope": "cell", "text": st["text"], "treatment": value})
    elif kind == "company":
        if decision == "approved":
            value = st["suggest"]
        if value.lower() == "new":
            value = m.add_company(st["name"])
        else:
            cid = re.search(r"C-[0-9A-F]{8}", value.upper())
            if not cid or cid.group(0) not in m.company:
                raise DecisionError("Give an existing company_id, or 'new'")
            value = cid.group(0)
            m.add_company_alias(st["name"], value)
        m.flush_companies()
    elif kind == "sector":
        c = m.company[st["company_id"]]
        if norm(value) == "not a company":
            c.update(sector="", sector_decided="yes", employer_type="unknown")
            value = "not_a_company"
        else:
            known = {norm(r["sector"]): r["sector"] for r in m.t["sectors"]}
            if value and norm(value) not in known:
                m.t["sectors"].append({"sector": tidy(value)})
                m.save("sectors")
            value = known.get(norm(value), tidy(value))
            # a person calling the employer "Education" is what makes it a college, never a keyword
            c.update(sector=value, sector_decided="yes", employer_type="education" if norm(value) == "education" else "company")
        m.save("companies")
    elif kind == "degree":
        if value.lower().startswith("branch_only:"):
            name, _, group = value.split(":", 1)[1].partition("|")
            if not name.strip():
                raise DecisionError("Give the branch name after branch_only:")
            m.upsert("branches", {"institute_id": inst, "alias": st["alias"]},
                     {"institute_id": inst, "alias": st["alias"], "branch": tidy(name),
                      "program_group": _pick(group, PROGRAM_GROUPS, "Program group") if group.strip() else ""})
        else:
            parts = [p.strip() for p in value.split("|")]
            if len(parts) < 3:
                raise DecisionError("Give Degree|level|group, for example  B.Tech|bachelor|Engineering")
            alias = norm(parts[3]) if len(parts) > 3 and parts[3] else st["alias"]
            if not (st["alias"] == alias or st["alias"].startswith(alias + " ")):
                raise DecisionError("The degree part '%s' must be the start of '%s'" % (alias, st["alias"]))
            m.upsert("degrees", {"alias": alias},
                     {"alias": alias, "degree": parts[0], "degree_level": _pick(parts[1], DEGREE_LEVELS, "Level"),
                      "program_group": _pick(parts[2], PROGRAM_GROUPS, "Program group")})
    elif kind == "branch":
        name, _, group = value.partition("|")
        m.upsert("branches", {"institute_id": inst, "alias": st["alias"]},
                 {"institute_id": inst, "alias": st["alias"], "branch": tidy(name),
                  "program_group": _pick(group, PROGRAM_GROUPS, "Program group") if group.strip() else ""})
    elif kind == "role":
        role, _, family = value.partition("|")
        role = tidy(role) or st["title"]
        if family.strip():
            fams = [r["role_family"] for r in m.t["role_families"]]
            if norm(family) not in [norm(f) for f in fams]:
                m.t["role_families"].append({"role_family": tidy(family)})
                m.save("role_families")
                fams.append(tidy(family))
            family = _pick(family, fams, "Role family")
        m.upsert("roles", {"alias": st["alias"]}, {"alias": st["alias"], "role": role, "role_family": family.strip()})
        value = "%s|%s" % (role, family.strip())
    elif kind == "founder":
        value = _pick(value, ["yes", "no"], "Founder")
        m.upsert("founder_titles", {"kind": "decided", "text": st["title"]},
                 {"kind": "decided", "text": st["title"], "is_founder": value, "decided_by": by, "reason": reason})
    else:
        raise DecisionError("This item cannot be decided here (kind %s)" % kind)
    return value


def apply_held(m, inst, held, decision, value, by):
    if decision not in ("approved", "changed", "rejected"):
        raise DecisionError("Held rows take approved, changed or rejected")
    if is_ai(by) or not str(by).strip():
        raise DecisionError("Only a person may decide a held row")
    reason = held["hold_reason"]
    if decision == "approved" and reason not in ("not_data_unclear", "out_of_scope"):
        raise DecisionError("'approved' has no meaning for %s; use changed with --value, or rejected" % reason)
    if decision == "changed":
        if not value or "=" not in value:
            raise DecisionError("Give the corrected fields, for example  --value \"company=Acme;pay=6.5\"")
        for part in value.split("||"):
            for kv in part.split(";"):
                k = kv.partition("=")[0].strip().lower()
                if not k and kv.strip():
                    raise DecisionError("'%s' names no field; write for example company=Acme" % kv.strip())
                if k and not kv.partition("=")[2].strip():
                    raise DecisionError("'%s=' has no value" % k)
                # pay_confirmed=yes: the person confirms a typed pay that is outside the usual LPA range
                if k and k not in ("year", "program", "branch", "company", "pay", "pay_confirmed", "record_id", "batch",
                                   "designation"):
                    raise DecisionError("Unknown field '%s'" % k)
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
            if kind == "answer":
                m.remove("layout_answers", {"institute_id": inst, "question_key": st["key"]})
            elif kind == "header_row":
                for key in list(st["rows"].values()) + [st["skip_key"], st.get("row_key", "")]:
                    m.remove("layout_answers", {"institute_id": inst, "question_key": key})
            elif kind == "column_alias":
                m.remove("column_aliases", {"table": st["table"], "alias": st["alias"], "institute_id": inst})
            elif kind == "column_conflict":
                for a in st["aliases"]:
                    m.remove("column_aliases", {"table": st["table"], "alias": a, "institute_id": inst, "field": "unused"})
            elif kind == "tag_cell":
                m.remove("offer_tags", {"scope": "cell", "text": st["text"]})
            elif kind == "company":
                m.remove("company_aliases", {"alias": m.company_key(st["name"]), "company_id": saved})
                if not any(r["company_id"] == saved for r in m.t["company_aliases"]):
                    m.remove("companies", {"company_id": saved})      # it existed only through this decision
            elif kind == "sector":
                m.company[st["company_id"]].update(sector="", sector_decided="", employer_type="company")
                m.save("companies")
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
            elif kind == "founder":
                m.remove("founder_titles", {"kind": "decided", "text": st["title"]})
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
    items = {i["queue_id"]: i for i in pending["pending_items"]}
    held = {h["held_id"]: h for h in pending["pending_held"]}
    m = Master(state["master"])
    done = []
    if kind == "item" and decision == "changed" and norm(value) == "left blank":
        decision = "left_blank"         # logged as what it is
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
        p.add_argument("--decision", required=True, choices=["approved", "changed", "rejected", "left_blank"])
        p.add_argument("--value")
        p.add_argument("--by", required=True, help="the person's name; 'ai' only for founder items that allow it")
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
        ids = [x.strip() for x in a.id.split(",") if x.strip()]
        if not ids:
            print("NOT SAVED: --id is empty")
            return 2
    try:
        if a.cmd == "undo":
            for i, _ in undo(a.run, ids, a.by):
                print("UNDONE %s - run pass 1 again; it will be asked again" % i)
            return 0
        if a.cmd == "institute":
            if not os.path.isfile(os.path.join(a.master, "settings.csv")):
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
