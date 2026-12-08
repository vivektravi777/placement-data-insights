"""Master lists: load, look up, save a decision, create IDs.

Everything the tool has learned lives in the CSV files of one master folder.
Only this module writes them.
"""
import csv
import datetime
import hashlib
import io
import json
import os
import re

HEADERS = {
    "institutes": ["institute_id", "institute_name", "added_on"],
    "companies": ["company_id", "company", "sector", "sector_decided", "employer_type", "added_on",
                  "verified", "decided_by", "note"],
    "company_aliases": ["alias", "company_id"],
    # fix F04: a person's answer about two names of one company. decision same (merged, or a known company given its
    # full name) or different (never asked again). kept_before / removed_row / moved_aliases / added_alias let undo
    # put both companies back as they were
    "company_pairs": ["company_id_a", "company_id_b", "decision", "kept_id", "reason", "kept_before", "removed_row",
                      "moved_aliases", "added_alias", "decided_by", "decided_on"],
    "sectors": ["sector"],
    "degrees": ["alias", "degree", "degree_level", "program_group"],
    # fix F10: no program_group here. The group of a row comes from its degree (master/degrees.csv) alone
    "branches": ["institute_id", "alias", "branch"],
    "roles": ["alias", "role", "role_family", "decided_by", "verified"],
    "role_families": ["role_family"],
    "seniority_rules": ["kind", "text", "level", "decided_by", "verified"],
    "founder_titles": ["kind", "text", "is_founder", "decided_by", "reason"],
    "offer_tags": ["scope", "text", "treatment", "offer_type", "rule", "company"],
    "placeholders": ["kind", "text"],
    "place_words": ["text", "added_by", "added_on"],
    "salary_bands": ["column", "label", "min_lpa", "max_lpa"],
    "column_aliases": ["table", "field", "alias", "institute_id", "added_by", "added_on"],
    "column_words": ["table", "field", "word", "added_by", "added_on"],
    "layouts": ["layout_id", "institute_id", "table", "header_signature", "sheet_pattern", "header_rows",
                "mapping", "year_source", "pay_unit", "pay_range_rule", "shape", "confirmed_by", "confirmed_on"],
    "layout_answers": ["institute_id", "question_key", "question", "answer", "decided_by", "decided_on"],
    "held_decisions": ["institute_id", "held_id", "decision", "value", "decided_by", "decided_on"],
}

AI_CORE = re.compile(r"^(ai|bot|llm|assistant|agent|copilot|codex|openai|anthropic|opus|sonnet|haiku|fable|xai|"
                     r"(gpt|chatgpt|claude|gemini|grok)\w*)$")
AI_FILLER = {"a", "an", "the", "github", "microsoft", "google", "model", "skill", "code", "tool", "system", "auto",
             "automatic", "by", "from", "cli"}


def is_ai(by):
    """True when the name is only AI words ("ai", "Claude", "GPT-4o", "the AI assistant"). "Claude Monet" is a person.

    A guard against an honest slip, not a lock: the skill is told to sign with the person's name.
    """
    words = [w for w in norm(by).split() if not re.match(r"^\d+\w?$", w)]
    core = [w for w in words if AI_CORE.match(w)]
    return bool(core) and all(AI_CORE.match(w) or w in AI_FILLER for w in words)


def ai_unverified(row):
    """A master row an AI saved and no person has confirmed yet (fix plan step 10). Rows from before step 10
    have no signer or a person's name: they count as confirmed."""
    return bool(row) and is_ai(row.get("decided_by", "")) and row.get("verified", "") != "yes"


# The note on a company pass 1 saved before any person saw it (ruling P58). A person's sector answer confirms
# the company and clears the note, so the rows still carrying it are the ones nobody has confirmed.
AUTO_ADDED_NOTE = "Added by pass 1; confirmed when a person answers its sector"


def auto_added(row):
    """A company pass 1 saved that no person has confirmed yet."""
    return bool(row) and row.get("note", "") == AUTO_ADDED_NOTE and row.get("verified", "") != "yes"


# fix F13: fixed numbers of the tool, kept here in one place (master/settings.csv is gone). Changing one is a code
# change through skill-creator, with a CHANGELOG line.
RECRUITER_WINDOW_YEARS = 2      # recruiter_status looks at the last this-many graduating years (New, Repeat, Stopped)
MIN_BATCH_RECORDS = 30          # batch_summary marks a graduating year with fewer records than this as thin
HEADER_SCAN_ROWS = 50           # rows at the top of a sheet searched for the heading row
CLOSE_MATCH_RATIO = 0.88        # two company names this similar (0 to 1) are offered as a possible pair
PAY_RUPEES_FROM = 100000        # a pay of this or more is rupees per year, whatever the heading says (fixed rule)
PAY_LPA_MAX = 200               # a pay above this many LPA is held for a person
PAY_LPA_MIN = 0.5               # a pay below this many LPA is held for a person


def is_master(folder):
    """A folder is a master folder when it holds the company list."""
    return os.path.isfile(os.path.join(folder, "companies.csv"))


PROGRAM_GROUPS = ["Engineering", "Management", "Design", "Arts and Science", "Other"]
SENIORITY_LEVELS = ["Entry", "Mid", "Senior", "Leadership"]
DEGREE_LEVELS = ["Bachelor", "Master", "Doctorate", "Diploma", "Unknown"]
EMPLOYER_TYPES = ["Company", "Education", "Unknown"]
# coded columns are kept in Title Case; an older master written in lower case is read the same way
CODED = {"companies": {"employer_type": EMPLOYER_TYPES}, "degrees": {"degree_level": DEGREE_LEVELS}}


def coded(value, allowed):
    """The allowed spelling of a coded value ("bachelor" -> "Bachelor"); an unknown value is returned as it is."""
    for a in allowed:
        if norm(value) == norm(a):
            return a
    return value


def today():
    return datetime.date.today().isoformat()


def norm(text):
    """Lower case, NBSP to space, punctuation to space, spaces collapsed, ends trimmed."""
    if text is None:
        return ""
    s = str(text).replace(" ", " ").lower()
    s = re.sub(r"[^\w\s]|_", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()


def tidy(text):
    """Trim and collapse spaces, keep case and punctuation."""
    if text is None:
        return ""
    return re.sub(r"\s+", " ", str(text).replace(" ", " ")).strip()


def short_hash(*parts, n=8):
    h = hashlib.sha1("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()
    return h[:n].upper()


class Master:
    def __init__(self, folder):
        self.folder = folder
        self.t = {}
        for name, header in HEADERS.items():
            path = os.path.join(folder, name + ".csv")
            rows, seen = [], set()
            if os.path.exists(path):
                with io.open(path, encoding="utf-8-sig", newline="") as f:
                    for r in csv.DictReader(f):
                        row = {h: (r.get(h) or "") for h in header}
                        for col, allowed in CODED.get(name, {}).items():
                            row[col] = coded(row[col], allowed)
                        # master/ is shared through git: when two people learn the same thing, the
                        # merge keeps both rows. An exact repeat is read once.
                        key = tuple(row.values())
                        if key not in seen:
                            seen.add(key)
                            rows.append(row)
            self.t[name] = rows
        names = {}
        for r in self.t["institutes"]:
            other = names.setdefault(r["institute_id"], r["institute_name"])
            if other != r["institute_name"]:
                raise SystemExit("master/institutes.csv: the ID %s is used by two institutes ('%s' and '%s'). "
                                 "Two people added an institute at the same time. Give one of them a new ID "
                                 "before running." % (r["institute_id"], other, r["institute_name"]))
        self._index()

    # ------------------------------------------------------------ storage
    def save(self, name):
        path = os.path.join(self.folder, name + ".csv")
        with io.open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=HEADERS[name], lineterminator="\n")
            w.writeheader()
            w.writerows(self.t[name])
        self._index()

    def _index(self):
        t = self.t
        self.company_by_alias = {r["alias"]: r["company_id"] for r in t["company_aliases"]}
        self.company = {r["company_id"]: r for r in t["companies"]}
        self.pairs = {(r["company_id_a"], r["company_id_b"]): r for r in t["company_pairs"]}
        # a git merge of two people's answers can leave one company with two sectors; the later row wins.
        # Listed so the run can warn (design s18 row 38)
        sectors = {}
        for r in t["companies"]:
            if r["sector_decided"] == "yes":
                sectors.setdefault(r["company_id"], [])
                if r["sector"] not in sectors[r["company_id"]]:
                    sectors[r["company_id"]].append(r["sector"])
        self.sector_conflicts = {cid: v for cid, v in sectors.items() if len(v) > 1}
        self.seniority_title = {norm(r["text"]): r for r in t["seniority_rules"] if r["kind"] == "title"}
        self.degree_alias = {r["alias"]: r for r in t["degrees"]}
        self.role_alias = {r["alias"]: r for r in t["roles"]}
        self.placeholders = {}
        for r in t["placeholders"]:
            self.placeholders.setdefault(r["kind"], set()).add(norm(r["text"]))
        # a company cell that names no employer: blank values (Others, NA) and work with no employer
        # (Freelancer, Self employed). "no_employer" words apply to the company only, so a job title
        # "Freelancer" stays a title
        self.no_company = self.placeholders.get("blank_value", set()) | self.placeholders.get("no_employer", set())
        # countries and cities: "Acme | India" may be one company and its place (fix plan step 9)
        self.places = {norm(r["text"]) for r in t["place_words"] if norm(r["text"])}
        self.tags = {r["text"]: r["treatment"] for r in t["offer_tags"] if r["scope"] == "tag"}
        self.tag_cells = {r["text"]: r["treatment"] for r in t["offer_tags"] if r["scope"] == "cell"}
        # the company name a person gave with a cell answer (one_company, placement_with_note:Name)
        self.tag_cell_company = {r["text"]: r["company"] for r in t["offer_tags"] if r["scope"] == "cell" and r["company"]}
        self.offer_types = {r["text"]: r["offer_type"] for r in t["offer_tags"] if r["scope"] == "tag" and r["offer_type"]}
        # a cell a person kept as a placement without knowing the offer type: offer_type Unknown for that cell
        self.tag_cell_types = {r["text"]: r["offer_type"] for r in t["offer_tags"] if r["scope"] == "cell" and r["offer_type"]}
        self.offer_default = next((r["offer_type"] for r in t["offer_tags"] if r["scope"] == "default" and r["offer_type"]),
                                  "Placement")
        self.founder = {}
        for r in t["founder_titles"]:
            self.founder.setdefault(r["kind"], {})[r["text"]] = r
        self.held = {(r["institute_id"], r["held_id"]): r for r in t["held_decisions"]}
        self.answers = {(r["institute_id"], r["question_key"]): r["answer"] for r in t["layout_answers"]}
        self.answer_rows = {(r["institute_id"], r["question_key"]): r for r in t["layout_answers"]}

    # ------------------------------------------------------------ institutes
    def find_institute(self, name_or_id):
        """Return (exact row or None, list of close rows)."""
        key = norm(name_or_id)
        rows = self.t["institutes"]
        for r in rows:
            if r["institute_id"].lower() == str(name_or_id).strip().lower() or norm(r["institute_name"]) == key:
                return r, []
        import difflib
        close = [r for r in rows if key and (key in norm(r["institute_name"]) or norm(r["institute_name"]) in key
                                             or difflib.SequenceMatcher(None, key, norm(r["institute_name"])).ratio() >= 0.8)]
        return None, close

    def add_institute(self, name, institute_id=None):
        if not institute_id:
            nums = [int(m.group(1)) for r in self.t["institutes"]
                    for m in [re.match(r"INS(\d+)$", r["institute_id"])] if m]
            institute_id = "INS%04d" % (max(nums, default=0) + 1)
        self.t["institutes"].append({"institute_id": institute_id, "institute_name": tidy(name), "added_on": today()})
        self.save("institutes")
        return institute_id

    # ------------------------------------------------------------ columns and layouts
    def column_field(self, table, header_norm, institute_id):
        """Field for a heading: the institute's own alias first, then the general one. None if unknown."""
        general = None
        for r in self.t["column_aliases"]:
            if r["table"] == table and r["alias"] == header_norm:
                if r["institute_id"] == institute_id:
                    return r["field"]
                if r["institute_id"] == "":
                    general = r["field"]
        return general

    def column_word_fields(self, table, header_norm):
        """Fields whose column words stand as whole words in a heading ("Name of Recruiting Organisation" ->
        {company}). Used only where no alias names the heading; more than one field means the heading is unclear."""
        words = set(header_norm.split())
        return {r["field"] for r in self.t["column_words"] if r["table"] == table and r["word"] in words}

    def save_column_alias(self, table, field, header_norm, institute_id, by):
        rows = self.t["column_aliases"]
        rows[:] = [r for r in rows if not (r["table"] == table and r["alias"] == header_norm
                                           and r["institute_id"] == institute_id)]
        rows.append({"table": table, "field": field, "alias": header_norm, "institute_id": institute_id,
                     "added_by": by, "added_on": today()})
        self.save("column_aliases")

    def answer(self, institute_id, key):
        return self.answers.get((institute_id, key))

    @staticmethod
    def removal_key(field, value_key):
        return "remove:%s:%s" % (field, value_key)

    def removal(self, institute_id, field, value_key):
        """The saved answer row when a person chose to remove every row with this value, else None."""
        r = self.answer_rows.get((institute_id, self.removal_key(field, value_key)))
        return r if r and r["answer"] == "remove" else None

    def save_answer(self, institute_id, key, question, answer, by):
        rows = self.t["layout_answers"]
        rows[:] = [r for r in rows if not (r["institute_id"] == institute_id and r["question_key"] == key)]
        rows.append({"institute_id": institute_id, "question_key": key, "question": question,
                     "answer": str(answer), "decided_by": by, "decided_on": today()})
        self.save("layout_answers")

    def layouts_for(self, institute_id, table):
        return [r for r in self.t["layouts"] if r["institute_id"] == institute_id and r["table"] == table]

    def save_layout(self, row):
        rows = self.t["layouts"]
        for r in rows:
            if all(r[k] == row[k] for k in ("institute_id", "table", "header_signature", "sheet_pattern")):
                if any(r[k] != row[k] for k in ("mapping", "year_source", "pay_unit", "pay_range_rule", "shape", "header_rows")):
                    row["layout_id"] = r["layout_id"]
                    r.update(row)
                    self.save("layouts")
                return r["layout_id"]
        row["layout_id"] = "L-" + short_hash(row["institute_id"], row["table"], row["header_signature"],
                                             row["sheet_pattern"], n=6)
        rows.append(row)
        self.save("layouts")
        return row["layout_id"]

    # ------------------------------------------------------------ companies
    def company_key(self, name):
        """Exact-spelling key: ignores case and spaces only (design section 6). Punctuation counts,
        so "AT&T" and "ATT" are different spellings; the close-match check then asks a person."""
        return re.sub(r"\s+", "", tidy(name).lower())

    def remove(self, name, match):
        """Delete the rows of one master file that match. Used when a decision is undone."""
        rows = self.t[name]
        before = len(rows)
        rows[:] = [r for r in rows if not all(r[k] == v for k, v in match.items())]
        self.save(name)
        return before - len(rows)

    def company_core(self, name):
        """Name without legal suffixes and without "and" / "&", for 'close match' checks only.
        "Hale & Co" and "Hale and Co" get the same core, so the second one is asked, never merged."""
        words = [w for w in norm(name).split() if w != "and" and w not in self.placeholders.get("legal_suffix", set())]
        return "".join(words)

    def add_company(self, name, employer_type="Company", note=""):
        key = self.company_key(name)
        salt = 0
        while True:
            cid = "C-" + short_hash("company", key, salt)
            if cid not in self.company:
                break
            salt += 1
        self.t["companies"].append({"company_id": cid, "company": tidy(name), "sector": "", "sector_decided": "",
                                    "employer_type": employer_type, "added_on": today(),
                                    "verified": "", "decided_by": "", "note": note})
        self.t["company_aliases"].append({"alias": key, "company_id": cid})
        self.company_by_alias[key] = cid
        self.company[cid] = self.t["companies"][-1]
        self._dirty_companies = True
        return cid

    def add_company_alias(self, name, company_id):
        key = self.company_key(name)
        if key not in self.company_by_alias:
            self.t["company_aliases"].append({"alias": key, "company_id": company_id})
            self.company_by_alias[key] = company_id
            self._dirty_companies = True

    # ------------------------------------------------------------ fix F04: one company under two names
    @staticmethod
    def pair_ids(a, b):
        return tuple(sorted((a, b)))

    def pair_answer(self, a, b):
        """The saved answer about two companies (or a company and a spelling), or None."""
        return self.pairs.get(self.pair_ids(a, b))

    def _pair_row(self, a, b, decision, by, **kw):
        a, b = self.pair_ids(a, b)
        row = {"company_id_a": a, "company_id_b": b, "decision": decision, "decided_by": by, "decided_on": today()}
        row.update(kw)
        self.upsert("company_pairs", {"company_id_a": a, "company_id_b": b}, row)

    def save_pair_different(self, a, b, by, reason=""):
        """Two companies a person said are different: the pair is never asked again."""
        self._pair_row(a, b, "different", by, reason=reason)

    def merge_companies(self, keep, drop, by, final_name="", reason=""):
        """Two companies in master are one (a person's answer). Every spelling of `drop` now points to `keep`, the
        `drop` row is removed, and `keep` takes final_name (its full name) when given; its old name stays a spelling.
        A sector a person gave only to `drop` moves to `keep`. Logged in company_pairs so undo can split them again."""
        if keep == drop or keep not in self.company or drop not in self.company:
            raise ValueError("merge needs two different companies in master")
        k, d = self.company[keep], self.company[drop]
        before, removed = json.dumps(k, ensure_ascii=False), json.dumps(d, ensure_ascii=False)
        moved = [r["alias"] for r in self.t["company_aliases"] if r["company_id"] == drop]
        for r in self.t["company_aliases"]:
            if r["company_id"] == drop:
                r["company_id"] = keep
                self.company_by_alias[r["alias"]] = keep    # the lookup follows: a rename to drop's name is allowed (3.5.1)
        if k["sector_decided"] != "yes" and d["sector_decided"] == "yes":
            for col in ("sector", "sector_decided", "employer_type", "decided_by", "verified", "note"):
                k[col] = d[col]
        added = self._rename(keep, final_name)
        self.t["companies"][:] = [r for r in self.t["companies"] if r["company_id"] != drop]
        self.save("companies")
        self.save("company_aliases")
        self._pair_row(keep, drop, "same", by, kept_id=keep, reason=reason, kept_before=before, removed_row=removed,
                       moved_aliases="|".join(moved), added_alias=added)

    def rename_company(self, cid, final_name, spelling_key, by, reason=""):
        """A new spelling a person said is a known company, under the spelling's full name: the company takes the
        name, its old name stays a spelling. Logged in company_pairs against the spelling, so undo restores the name."""
        before = json.dumps(self.company[cid], ensure_ascii=False)
        added = self._rename(cid, final_name)
        self.save("companies")
        self.save("company_aliases")
        self._pair_row(cid, "spelling:" + spelling_key, "same", by, kept_id=cid, reason=reason, kept_before=before,
                       added_alias=added)

    def _rename(self, cid, final_name):
        """Give a company a new name; the new name becomes one of its spellings. Returns the spelling key added."""
        final_name = tidy(final_name)
        if not final_name or final_name == self.company[cid]["company"]:
            return ""
        other = self.company_by_alias.get(self.company_key(final_name))
        if other and other != cid:
            raise ValueError("'%s' is already the spelling of another company (%s)" % (final_name, other))
        self.company[cid]["company"] = final_name
        key = self.company_key(final_name)
        if other:
            return ""
        self.t["company_aliases"].append({"alias": key, "company_id": cid})
        self.company_by_alias[key] = cid
        return key

    def undo_pair(self, a, b):
        """Take back a saved pair answer: a merge is split again, a renamed company gets its old name back."""
        row = self.pair_answer(a, b)
        if not row:
            return False
        if row["decision"] == "same":
            keep = row["kept_id"]
            if row["added_alias"]:
                self.t["company_aliases"][:] = [r for r in self.t["company_aliases"]
                                                if not (r["alias"] == row["added_alias"] and r["company_id"] == keep)]
            if row["removed_row"]:
                drop = json.loads(row["removed_row"])
                self.t["companies"].append({h: drop.get(h, "") for h in HEADERS["companies"]})
                moved = set(row["moved_aliases"].split("|")) if row["moved_aliases"] else set()
                for r in self.t["company_aliases"]:
                    if r["alias"] in moved and r["company_id"] == keep:
                        r["company_id"] = drop["company_id"]
            if row["kept_before"] and keep in self.company:
                self.company[keep].update(json.loads(row["kept_before"]))
            self.save("companies")
            self.save("company_aliases")
        self.remove("company_pairs", {"company_id_a": row["company_id_a"], "company_id_b": row["company_id_b"]})
        return True

    def flush_companies(self):
        if getattr(self, "_dirty_companies", False):
            self.save("companies")
            self.save("company_aliases")
            self._dirty_companies = False

    # ------------------------------------------------------------ generic appends used by decide.py
    def upsert(self, name, match, row):
        rows = self.t[name]
        rows[:] = [r for r in rows if not all(r[k] == v for k, v in match.items())]
        rows.append({h: row.get(h, "") for h in HEADERS[name]})
        self.save(name)

    def branch_lookup(self, alias, institute_id):
        general = None
        for r in self.t["branches"]:
            if r["alias"] == alias:
                if r["institute_id"] == institute_id:
                    return r
                if r["institute_id"] == "":
                    general = r
        return general
