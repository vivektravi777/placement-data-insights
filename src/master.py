"""Master lists: load, look up, save a decision, create IDs.

Everything the tool has learned lives in the CSV files of one master folder.
Only this module writes them.
"""
import csv
import datetime
import hashlib
import io
import os
import re

HEADERS = {
    "institutes": ["institute_id", "institute_name", "added_on"],
    "companies": ["company_id", "company", "sector", "sector_decided", "employer_type", "added_on"],
    "company_aliases": ["alias", "company_id"],
    "sectors": ["sector"],
    "degrees": ["alias", "degree", "degree_level", "program_group"],
    "branches": ["institute_id", "alias", "branch", "program_group"],
    "roles": ["alias", "role", "role_family"],
    "role_families": ["role_family"],
    "seniority_rules": ["kind", "text", "level"],
    "founder_titles": ["kind", "text", "is_founder", "decided_by", "reason"],
    "offer_tags": ["scope", "text", "treatment"],
    "placeholders": ["kind", "text"],
    "salary_bands": ["column", "label", "min_lpa", "max_lpa"],
    "column_aliases": ["table", "field", "alias", "institute_id", "added_by", "added_on"],
    "layouts": ["layout_id", "institute_id", "table", "header_signature", "sheet_pattern", "header_rows",
                "mapping", "year_source", "pay_unit", "pay_range_rule", "shape", "confirmed_by", "confirmed_on"],
    "layout_answers": ["institute_id", "question_key", "question", "answer", "decided_by", "decided_on"],
    "held_decisions": ["institute_id", "held_id", "decision", "value", "decided_by", "decided_on"],
    "settings": ["key", "value"],
}

PROGRAM_GROUPS = ["Engineering", "Management", "Design", "Arts and Science", "Other"]
DEGREE_LEVELS = ["bachelor", "master", "doctorate", "diploma", "unknown"]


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
        self.settings = {r["key"]: r["value"] for r in t["settings"]}
        self.company_by_alias = {r["alias"]: r["company_id"] for r in t["company_aliases"]}
        self.company = {r["company_id"]: r for r in t["companies"]}
        self.degree_alias = {r["alias"]: r for r in t["degrees"]}
        self.role_alias = {r["alias"]: r for r in t["roles"]}
        self.placeholders = {}
        for r in t["placeholders"]:
            self.placeholders.setdefault(r["kind"], set()).add(norm(r["text"]))
        self.tags = {r["text"]: r["treatment"] for r in t["offer_tags"] if r["scope"] == "tag"}
        self.tag_cells = {r["text"]: r["treatment"] for r in t["offer_tags"] if r["scope"] == "cell"}
        self.founder = {}
        for r in t["founder_titles"]:
            self.founder.setdefault(r["kind"], {})[r["text"]] = r
        self.held = {(r["institute_id"], r["held_id"]): r for r in t["held_decisions"]}
        self.answers = {(r["institute_id"], r["question_key"]): r["answer"] for r in t["layout_answers"]}

    def setting(self, key, default):
        try:
            return float(self.settings[key])
        except (KeyError, ValueError):
            return default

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

    def save_column_alias(self, table, field, header_norm, institute_id, by):
        rows = self.t["column_aliases"]
        rows[:] = [r for r in rows if not (r["table"] == table and r["alias"] == header_norm
                                           and r["institute_id"] == institute_id)]
        rows.append({"table": table, "field": field, "alias": header_norm, "institute_id": institute_id,
                     "added_by": by, "added_on": today()})
        self.save("column_aliases")

    def answer(self, institute_id, key):
        return self.answers.get((institute_id, key))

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

    def add_company(self, name, employer_type="company"):
        key = self.company_key(name)
        salt = 0
        while True:
            cid = "C-" + short_hash("company", key, salt)
            if cid not in self.company:
                break
            salt += 1
        self.t["companies"].append({"company_id": cid, "company": tidy(name), "sector": "", "sector_decided": "",
                                    "employer_type": employer_type, "added_on": today()})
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
