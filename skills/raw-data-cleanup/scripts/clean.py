"""Stage 5 value rules: pay, year, company cell, degree and branch, role, seniority, founder.

Each function either returns a settled value, or says why it cannot (the caller then
holds the row or raises a review item). Nothing is guessed.
"""
import difflib
import re

from layout import RANGE, pay_unit_from_text, two_year, one_year, is_number
from master import norm, tidy, AUTO_ADDED_NOTE

NUMBER = re.compile(r"\d+(?:\.\d+)?")
# a pay cell is read only when it is: [rupee word or CTC] number [to number] [unit words]. Anything else is held.
# "year" and "month" are unit words only after "per" or "a" ("6 per annum", "45000 a month"): alone they are
# a length of time ("1 year", "6 month"). "p", "a" and "m" count only as the pairs "p a" and "p m".
RUPEE_WORDS = ("rs", "inr", "rupees", "rupee")
LAKH_WORDS = ("lpa", "lakh", "lakhs", "lac", "lacs", "l")
_LAKH = r"(?:lpa|lakh|lakhs|lac|lacs|l)"
_RUPEE = r"(?:rs|inr|rupees|rupee)"
PAY_SHAPE = re.compile(r"^(?:(?:%s|ctc) )*numx(?: %s)?(?: (?:to )?(?:%s )?numx)?"
                       r"(?: (?:%s|%s|per annum|per year|per month|a year|a month|annum|annual|annually|yearly|"
                       r"monthly|pa|pm|p a|p m|ctc|only))*$" % (_RUPEE, _LAKH, _RUPEE, _LAKH, _RUPEE))
SMALL_RUPEES = 1000     # "Rs 6.5 per annum": a rupee amount this small is not a salary; the unit is likely lakh
SPLIT_TITLE = re.compile(r"\s*(?:,|/|\||&|\+|;|\band\b| - | – )\s*")


# ------------------------------------------------------------------ pay

def parse_pay(value, unit, range_rule, rupees_from=100000, lpa_max=200, lpa_min=0):
    """Return (lpa, note, problem). lpa is None when the pay cannot be read.

    Every pay ends in one form, LPA. Fixed rule (master/settings.csv): a number of `rupees_from`
    or more can only be rupees per year, whatever the heading says, so it is divided by 100000.
    Below that, size is never used: the unit must be stated or confirmed by a person.
    A result above `lpa_max` or below `lpa_min` is held for a person."""
    if value is None or tidy(value) == "":
        return None, "", "Pay is missing"
    cell_unit = None
    rupee = lakh = yearly = False
    low = None              # the lower end of a range: the size rule looks at this, never at a worked-out middle
    if is_number(value):
        n = float(value)
        if n != n or n in (float("inf"), float("-inf")):        # an empty numeric cell some readers give as NaN
            return None, "", "Pay is not a number: '%s'" % value
    else:
        text = tidy(value)
        # commas are removed only where they group digits and the last group has three (6,50,000 or 650,000);
        # "5,6" and "5,60" are not one number, and neither is "6.50,000" (a decimal point before the group)
        body = re.sub(r"(?<![\d,])(?<!\d\.)\d{1,3}(?:,\d{2,3})*,\d{3}(?![\d,])", lambda x: x.group(0).replace(",", ""), text)
        # "45000/m", "45000 / month", "6/annum": the slash means "per"
        body = re.sub(r"/\s*(month|m|annum|year)\b", lambda x: " pm " if x.group(1).lower() in ("m", "month") else " pa ",
                      body, flags=re.I)
        m = RANGE.match(body)
        # a sign or mark that changes the meaning (about, more than, percent, a bracket, a minus, another
        # currency) is never dropped: outside a range only letters, digits, spaces and . / : - Rs-sign may remain
        marks = re.sub(r"[\w\s./:\-₹]", "", body, flags=re.UNICODE)
        # the words around the number, in order: "L1", "40-50k", "2-3 years", "6 USD" do not fit and are held
        words = norm(NUMBER.sub(" numx ", body)).split()
        joined = " ".join(words)
        rupee = "₹" in text or "/-" in text or any(w in RUPEE_WORDS for w in words)
        lakh = any(w in LAKH_WORDS for w in words)
        monthly = any(w in ("month", "monthly", "pm", "m") for w in words) or " p m" in joined
        yearly = any(w in ("annum", "year", "annual", "annually", "yearly", "pa") for w in words) or " p a" in joined
        dot_first = re.search(r"(?<!\w)\.\d", body)             # ".5" must not become 5 ("Rs.5" is fine)
        # a dash outside a range ("6 -", "6 - LPA", "-5") may be half a range or a minus sign: never dropped
        if ("," in body or not PAY_SHAPE.match(joined) or dot_first or (lakh and monthly)
                or (not m and (marks or re.search(r"(?<!/)-", body)))):
            return None, "", "Pay cannot be read as one number: '%s'" % text
        if m and float(m.group(2)) == int(float(m.group(2))) and 1900 <= float(m.group(2)) <= 2100 and float(m.group(1)) < 100:
            return None, "", "Pay '%s' looks like a date or a year, not a pay range" % text
        cell_unit = "lpa" if lakh else "rupees_per_month" if monthly else "rupees_per_year" if rupee and yearly else None
        if m and float(m.group(1)) < float(m.group(2)):
            lo, hi = float(m.group(1)), float(m.group(2))
            low = lo
            if range_rule == "lower":
                n = lo
            elif range_rule == "upper":
                n = hi
            elif range_rule == "middle":
                n = (lo + hi) / 2
            else:
                return None, "", "Pay is a range (%s); ranges are held" % text
        else:
            nums = NUMBER.findall(body)
            if len(nums) != 1:
                return None, "", "Pay cannot be read as one number: '%s'" % text
            n = float(nums[0])
    if cell_unit in ("rupees_per_year", "rupees_per_month") and n < SMALL_RUPEES:
        return None, "", ("Pay '%s' is written in rupees, but %g rupees is too small to be a salary. The unit may be "
                          "lakh: a person gives the pay" % (value, n))
    u = cell_unit or unit
    if yearly and u == "rupees_per_month":
        u = "rupees_per_year"       # "600000 per annum" in a column of monthly rupees is still per year
    if rupee and not lakh and u == "lpa" and (n if low is None else low) < rupees_from:
        return None, "", ("Pay '%s' is written in rupees, but this column is in LPA: a person gives the pay" % value)
    if u not in ("rupees_per_year", "rupees_per_month") and (n if low is None else low) >= rupees_from:
        lpa, note = n / 100000.0, "%d or more is rupees per year (fixed rule) / 100000" % rupees_from
    elif u == "lpa":
        lpa, note = n, ""
    elif u == "rupees_per_year":
        lpa, note = n / 100000.0, "rupees per year / 100000"
    elif u == "rupees_per_month":
        lpa, note = n * 12 / 100000.0, "rupees per month x 12 / 100000"
    else:
        return None, "", "Pay unit is not stated for '%s'" % value
    exact, lpa = lpa, round(lpa, 4)         # checked after rounding, so a pay of 0 never leaves here
    if exact <= 0 or (lpa <= 0 and not lpa_min):
        return None, "", "Pay is zero or negative"
    if lpa > lpa_max:
        return None, "", ("Pay '%s' reads as %g LPA, above the limit of %g LPA. Too large for LPA, too small "
                          "for yearly rupees, or a rare package: a person gives the pay" % (value, lpa, lpa_max))
    if lpa < lpa_min or lpa <= 0:
        return None, "", ("Pay '%s' reads as %g LPA, below the limit of %g LPA. The unit may be wrong (for example "
                          "LPA typed under a rupee heading): a person gives the pay" % (value, exact, lpa_min))
    return (int(lpa) if lpa == int(lpa) else lpa), note, ""


def parse_year(value, rule):
    """'2022-23' -> 2023. A single year is the graduating year, or +1 when rule is 'start'."""
    if value is None:
        return None
    if is_number(value) and float(value) == int(value):
        value = str(int(value))
    y = two_year(value)
    if y:
        return y
    y = one_year(value)
    if y:
        return y + 1 if rule == "start" else y
    return None


# ------------------------------------------------------------------ company cell (placements)

BRACKET = re.compile(r"\(([^()]*)\)")


def tag_key(text):
    return re.sub(r"\s+", "", str(text)).upper()


TWO_SEP = re.compile(r"[;|\n]|\s/\s")


def offer_type_of(m, tag):
    """The offer type of a cell's tags ("P" -> Placement, "I+PPO" -> PPO); no known tag -> the master default."""
    keys = [tag_key(t) for t in str(tag).split(",") if t.strip()]
    return next((m.offer_types[k] for k in keys if k in m.offer_types), m.offer_default)


def read_company_cell(m, raw):
    """Return dict: status (ok / missing / review / out_of_scope / two_companies), name, tag, offer_type, reason.

    An ok cell carries its offer_type: from a person's answer for this cell, else from its tag, else the
    master default (Placement). A two_companies cell also carries `parts`: each name read on its own."""
    text = tidy(raw)
    if not text or norm(text) in m.placeholders.get("blank_value", set()) or not norm(text):
        return {"status": "missing", "name": "", "tag": "", "reason": "Company is missing or a placeholder ('%s')" % text}
    known = [g for g in BRACKET.finditer(text) if tag_key(g.group(1)) in m.tags]
    if TWO_SEP.search(str(raw)) or len(known) >= 2:
        if TWO_SEP.search(str(raw)):
            pieces = TWO_SEP.split(str(raw))
        else:                       # "Acme (P) Globex (PPO)": each known tag ends a name
            pieces, last = [], 0
            for g in known:
                pieces.append(text[last:g.end()])
                last = g.end()
            pieces.append(text[last:])
        pieces = [tidy(p) for p in pieces if norm(tidy(p))]
        decided = m.tag_cells.get(text.lower())
        if decided == "one_company":
            # a person said the cell is one company and a place ("Acme | India"): the company part is read on
            # its own, the place is logged, never a second company
            name = m.tag_cell_company.get(text.lower()) or pieces[0]
            cell = read_company_cell(m, name)
            cell["place"] = ", ".join(p for p in pieces if p != name)
            return cell
        places = [p for p in pieces if norm(p) in m.places]
        if decided != "two_companies" and len(pieces) == 2 and len(places) == 1:
            company = [p for p in pieces if p not in places][0]
            return {"status": "review", "ask": "one_company", "name": text, "tag": "", "company": company,
                    "reason": "'%s' is a place in master/place_words.csv, so the cell may be one company: %s"
                              % (places[0], company)}
        parts = [read_company_cell(m, p) for p in pieces]
        return {"status": "two_companies", "name": text, "tag": "", "parts": parts, "pieces": pieces,
                "reason": "The cell looks like it holds %d companies: %s" % (
                    len(parts), ", ".join("%s = %s" % ("abcdefghij"[i % 10], p) for i, p in enumerate(pieces)))}
    cell = _read_one_company(m, text)
    if cell["status"] == "ok":
        cell["offer_type"] = cell.get("offer_type") or offer_type_of(m, cell["tag"])
    return cell


def _read_one_company(m, text):
    groups = list(BRACKET.finditer(text))
    decided = m.tag_cells.get(text.lower())
    if decided == "part_of_name":
        return {"status": "ok", "name": text, "tag": "", "reason": ""}
    if decided == "out_of_scope":
        return {"status": "out_of_scope", "name": text, "tag": "", "reason": "A person marked this cell as not a placement"}
    if decided == "short_form":
        # "Ridgeway & Lowe (RL)": the bracket is the company's short form, saved as another spelling of it
        return {"status": "ok", "name": tidy(BRACKET.sub(" ", text)), "tag": "", "reason": "",
                "alias": ", ".join(tidy(g.group(1)) for g in groups)}
    if decided == "placement_with_note":
        # a placement whose extra text ("Interning at ...", "(15000)") goes to the upload's note column.
        # The name is the one the person gave, else the cell without its brackets
        given = m.tag_cell_company.get(text.lower())
        note = text if given else ", ".join(tidy(g.group(1)) for g in groups)
        return {"status": "ok", "name": given or tidy(BRACKET.sub(" ", text)), "tag": "", "reason": "", "note": note,
                "offer_type": m.tag_cell_types.get(text.lower(), "")}
    if decided == "placement":
        name = tidy(BRACKET.sub(" ", text))
        return {"status": "ok", "name": name, "tag": ", ".join(tidy(g.group(1)) for g in groups), "reason": "",
                "offer_type": m.tag_cell_types.get(text.lower(), "")}
    if not groups:
        if re.search(r"\bintern(ship)?\b", text, re.I) and not re.search(r"\bppo\b", text, re.I):
            return {"status": "review", "name": text, "tag": "",
                    "reason": "The cell mentions an internship; is this a placement?"}
        return {"status": "ok", "name": text, "tag": "", "reason": ""}
    last = groups[-1]
    at_end = text.endswith(last.group(0))
    if len(groups) == 1 and at_end and tag_key(last.group(1)) in m.tags:
        treat = m.tags[tag_key(last.group(1))]
        name = tidy(text[:last.start()])
        if treat == "out_of_scope":
            return {"status": "out_of_scope", "name": name, "tag": tidy(last.group(1)),
                    "reason": "Internship-only tag (%s)" % last.group(1)}
        return {"status": "ok", "name": name, "tag": tidy(last.group(1)), "reason": ""}
    inner = tidy(groups[0].group(1))
    if tag_key(inner) == "I":
        why = "'(I)' can mean India or internship. It is never read as internship without a person"
    elif len(groups) == 1 and not at_end:
        why = "'(%s)' sits inside the name, so it may be part of the name, not an offer tag" % inner
    else:
        why = "Bracket text '(%s)' is not a known offer tag" % ") (".join(tidy(g.group(1)) for g in groups)
    return {"status": "review", "name": text, "tag": "", "reason": why}


# ------------------------------------------------------------------ company identity

class CompanyResolver:
    """Exact known spelling -> its ID. Close to a known company -> review. Otherwise a new ID."""

    def __init__(self, master):
        self.m = master
        self.ratio = master.setting("close_match_ratio", 0.88)
        self.cores, self.words = {}, {}
        for r in master.t["companies"]:
            self._add_core(r["company"], r["company_id"])
        self.results = {}

    def _add_core(self, name, cid):
        core = self.m.company_core(name)
        if core:
            self.cores.setdefault(core, cid)
            self.words.setdefault(self._words(name), cid)

    def _words(self, name):
        """The name's words without legal suffixes and "and" / "&": the unit of the "contains" check."""
        return tuple(w for w in norm(name).split() if w != "and" and w not in self.m.placeholders.get("legal_suffix", set()))

    def _contains(self, name):
        """A known company whose words sit inside this name as a run of whole words, or the other way round
        ("Vantorix" and "Vantorix Technology Solutions"). The longest such name wins. Never merged: asked."""
        mine = self._words(name)
        best, best_len = None, 0
        for other, ocid in self.words.items():
            short, long_ = (other, mine) if len(other) < len(mine) else (mine, other)
            if not short or short == long_ or len("".join(short)) < 3 or len(short) <= best_len:
                continue
            if any(long_[i:i + len(short)] == short for i in range(len(long_) - len(short) + 1)):
                best, best_len = ocid, len(short)
        return best

    def old_rule(self, a, b):
        """True when the first three checks (core, spelling, whole words inside) would ask about these two names.
        Such a pair was asked when the second name first came in, so the known-pair scan leaves it alone."""
        ca, cb = self.m.company_core(a), self.m.company_core(b)
        if not ca or not cb:
            return False
        if ca == cb:
            return True
        if (len(ca) >= 5 or len(cb) >= 5) and ca[:2] == cb[:2] and abs(len(ca) - len(cb)) <= 4 \
                and difflib.SequenceMatcher(None, ca, cb).ratio() >= self.ratio:
            return True
        wa, wb = self._words(a), self._words(b)
        short, long_ = (wa, wb) if len(wa) < len(wb) else (wb, wa)
        return bool(short) and short != long_ and len("".join(short)) >= 3 and any(
            long_[i:i + len(short)] == short for i in range(len(long_) - len(short) + 1))

    def pair_rule(self, a, b):
        """Fix F04: (reason, confidence) when one name is the other's initials, or one core starts or ends with the
        other (3 letters or more); else None. Only ever asks: one company under its initials ("QRS"), spaced
        initials ("J P Bank"), or an older name inside the merged one. Never merges."""
        wa, wb = self._words(a), self._words(b)
        ca, cb = "".join(wa), "".join(wb)
        if not ca or not cb or ca == cb:
            return None
        for words, core in ((wa, cb), (wb, ca)):
            if len(words) >= 2 and len(core) >= 2 and "".join(w[0] for w in words) == core:
                return ("One name is the initials of the other ('%s' and '%s'): the same company, or a different "
                        "company with the same initials" % (tidy(a), tidy(b)), "medium")
        short, long_ = (ca, cb) if len(ca) < len(cb) else (cb, ca)
        if len(short) >= 3 and (long_.startswith(short) or long_.endswith(short)):
            return ("One name starts or ends with the other ('%s' and '%s'): the same company under a shorter, older "
                    "or merged name, or a different company" % (tidy(a), tidy(b)), "low")
        return None

    def pair_scan(self, cids):
        """Fix F04: pairs of companies already in master, at least one of them used in this run, that the initials or
        starts/ends-with check finds and no earlier check asked. A pair a person answered is left out.
        Returns [(company_id_a, company_id_b, reason, confidence)], each pair once, a < b."""
        out, seen = [], set()
        companies = [(r["company_id"], r["company"]) for r in self.m.t["companies"]]
        for cid in sorted(cids):
            if cid not in self.m.company:
                continue
            name = self.m.company[cid]["company"]
            for oid, other in companies:
                pair = tuple(sorted((cid, oid)))
                if oid == cid or pair in seen or self.m.pair_answer(*pair):
                    continue
                seen.add(pair)
                why = self.pair_rule(name, other)
                if why and not self.old_rule(name, other):
                    out.append(pair + why)
        return out

    def resolve(self, name):
        """Return ("id", company_id) or ("review", suggestion_id, reason, confidence)."""
        key = self.m.company_key(name)
        if key in self.results:
            return self.results[key]
        cid = self.m.company_by_alias.get(key)
        if cid:
            res = ("id", cid)
        else:
            core = self.m.company_core(name)
            res = None
            if core in self.cores:
                res = ("review", self.cores[core], "Differs from a known company only by legal suffix, spacing, punctuation or 'and' / '&'", "high")
            elif len(core) >= 5:
                best, best_r = None, 0
                for other, ocid in self.cores.items():
                    if other[:2] != core[:2] or abs(len(other) - len(core)) > 4:
                        continue
                    r = difflib.SequenceMatcher(None, core, other).ratio()
                    if r > best_r:
                        best, best_r = ocid, r
                if best and best_r >= self.ratio:
                    res = ("review", best, "Spelling is %d%% similar to a known company" % round(best_r * 100), "medium")
            if res is None:
                inside = self._contains(name)
                if inside:
                    res = ("review", inside, "One name contains the other ('%s' and '%s'): the same company, a "
                           "unit or hiring track of it, or a different company" % (tidy(name), self.m.company[inside]["company"]),
                           "low")
            if res is None:
                for r in self.m.t["companies"]:
                    why = self.pair_rule(name, r["company"])
                    if why:
                        res = ("review", r["company_id"]) + why
                        break
            if res is None:
                cid = self.m.add_company(name, "Company", note=AUTO_ADDED_NOTE)
                self._add_core(name, cid)
                res = ("id", cid)
        self.results[key] = res
        return res


# ------------------------------------------------------------------ degree and branch

def read_program(m, institute_id, program_raw, branch_raw):
    """Return dict: degree, level, group, branch, ask (None or ("degree"|"branch", text)),
    gap (None or ("degree"|"branch", the known other value)) and filled (a saved gap answer used)."""
    p, b = norm(program_raw), norm(branch_raw)
    out = {"degree": "", "level": "Unknown", "group": "", "branch": "", "ask": None}
    if not p and b and m.branch_lookup(b, institute_id) is None and any(
            b == a or b.startswith(a + " ") for a in m.degree_alias):
        # no program text, and the branch cell starts with a known degree ("B.Tech CSE", "B.Tech"):
        # read it as program text. A known branch name is never split this way
        p, b = b, ""
    branch_text = b
    if p:
        hit = None
        for alias in sorted(m.degree_alias, key=len, reverse=True):
            if p == alias or p.startswith(alias + " "):
                hit = alias
                break
        if hit:
            d = m.degree_alias[hit]
            out.update(degree=d["degree"], level=d["degree_level"] or "Unknown", group=d["program_group"])
            rest = re.sub(r"^(in|of)\s+", "", p[len(hit):].strip())
            if not b:
                branch_text = rest
        elif not b and m.branch_lookup(p, institute_id) is not None:
            branch_text = p
        else:
            out["ask"] = ("degree", p)
            return out
    if branch_text:
        row = m.branch_lookup(branch_text, institute_id)
        if row is None:
            out["ask"] = ("branch", branch_text)
            return out
        out["branch"] = row["branch"] or UNKNOWN       # a branch saved blank (left_blank) reads as Unknown
        if not out["group"]:
            out["group"] = row["program_group"]
    if out["degree"] == UNKNOWN and not out["branch"]:
        out["branch"] = UNKNOWN                         # the whole text was unknown: so is the branch in it
    fill_gap(m, institute_id, out)
    if not out["group"]:
        out["group"] = "Other"
    return out


UNKNOWN = "Unknown"


def gap_key(field, known):
    """Key of the saved answer for a required field the file does not give: the degree of a branch, the branch of a degree."""
    return "missing_%s:%s" % (field, norm(known))


def fill_gap(m, institute_id, out):
    """A row with a branch and no degree (or a degree and no branch) takes the answer a person saved for that branch
    (or degree). Sets out["gap"] to (field, known value) when there is no saved answer, and out["filled"] when there is."""
    out["gap"], out["filled"] = None, None
    if out["ask"] or (out["degree"] and out["branch"]):
        return
    field, known = ("degree", out["branch"]) if not out["degree"] else ("branch", out["degree"])
    ans = m.answer(institute_id, gap_key(field, known))
    if ans is None or ans == "remove":
        out["gap"] = (field, known)
        return
    if field == "branch":
        out["branch"] = ans
    else:
        d = degree_named(m, ans)
        out.update(degree=d["degree"] if d else ans, level=(d["degree_level"] if d else "") or UNKNOWN,
                   group=out["group"] or (d["program_group"] if d else ""))
    out["filled"] = (field, known, ans)


def degree_named(m, name):
    """The master row of a degree by its name or alias ("B.Tech", "btech"), or None."""
    key = norm(name)
    for r in m.t["degrees"]:
        if norm(r["degree"]) == key or r["alias"] == key:
            return r
    return None


# ------------------------------------------------------------------ role, seniority, founder

def read_role(m, designation):
    """Return (role, family, ask). ask is the normalised title when it is not in the master."""
    title = tidy(designation)
    key = norm(title)
    if not key or key in m.placeholders.get("blank_value", set()):
        return "", "", None
    row = m.role_alias.get(key)
    if row:
        return row["role"], row["role_family"], None
    return title, "", key


def seniority(m, designation):
    key = norm(designation)
    if not key:
        return ""
    padded = " %s " % key
    hits = []
    for r in m.t["seniority_rules"]:
        t = norm(r["text"])
        if r["kind"] == "title":
            if t == key:
                return r["level"]
        elif t and " %s " % t in padded:
            hits.append((t, r["level"]))
    if not hits:
        return ""
    multi = [h for h in hits if " " in h[0]]
    if multi:
        return max(multi, key=lambda h: len(h[0]))[1]
    for level in ("Leadership", "Senior", "Mid", "Entry"):
        if any(h[1] == level for h in hits):
            return level
    return hits[0][1]


def is_founder(m, designation):
    """True when the title is a founder title (role family Founder): one part of the title is a listed
    founder title ("Founder & CEO", "Owner / Director"). A yes/no answer saved by an older version is kept."""
    key = norm(designation)
    if not key:
        return False
    f = m.founder
    if key in f.get("decided", {}):
        return f["decided"][key]["is_founder"] == "yes"
    parts = [norm(p) for p in SPLIT_TITLE.split(tidy(designation).lower())]
    return any(p in f.get("title", {}) for p in parts)


def founder_like(m, designation):
    """True when a title that is not a founder title still has a founder-like word ("Business Head",
    "Founder's Office Associate") and is not a listed employee title ("Product Owner"). The role question
    for it says so; the person's answer (family Founder or another) is saved once in roles."""
    key = norm(designation)
    if not key or is_founder(m, designation):
        return False
    padded = " %s " % key
    if any(" %s " % ex in padded for ex in m.founder.get("exclusion", {})):
        return False
    return any(w in key.split() for w in m.founder.get("watch_word", {}))
