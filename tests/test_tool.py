"""Tests on made-up sample files only. Run:  python -m unittest discover -s tests -v

The code under test is the skill: skills/raw-data-cleanup/scripts. Each test copies the skill's
master/ to a temporary folder, so the skill's master lists are never touched.
"""
import contextlib
import datetime
import io
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(ROOT, "skills", "raw-data-cleanup")
# The starter master (no institute, no company): the tests copy this, never the skill's live master, which holds
# real runs' answers (D68). A change to a list's columns is made here too (F14, D93).
TEST_MASTER = os.path.join(HERE, "master")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
sys.path.insert(0, HERE)

import clean            # noqa: E402
import decide           # noqa: E402
import make_samples     # noqa: E402
import pipeline         # noqa: E402
from master import Master, AUTO_ADDED_NOTE, norm as master_norm   # noqa: E402
from xlsx_io import read_xlsx   # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
LAYOUT_FIELDS = {"header_row", "column_mapping", "column_conflict", "pay_unit", "pay_range", "year_meaning",
                 "year_missing", "table_shape", "table_split", "make_alumni_ids", "refused_acknowledge", "csv_delimiter", "year_overlap", "identical_rows"}


def sample(name):
    return os.path.join(SAMPLES, name)


def sheet(path, name):
    """A workbook sheet as a list of dicts."""
    for sh in read_xlsx(path):
        if sh.name == name:
            head = sh.grid[0]
            return [dict(zip(head, r + [None] * (len(head) - len(r)))) for r in sh.grid[1:]]
    raise KeyError(name)


def demo_answer(item):
    """The made-up ops person's answers for the demo files. Returns (decision, value, by, reason)."""
    f, raw = item["field"], item["raw_value"]
    if f == "column_mapping":
        return ("changed", "unused", "Asha", "")
    if f in ("pay_unit", "company", "table_shape", "year_meaning", "make_alumni_ids", "refused_acknowledge", "header_row"):
        return ("approved", None, "Asha", "")
    if f == "offer_tag":
        return ("changed", "part_of_name", "Asha", "")
    if f == "branch":
        name = {"cse": "Computer Science and Engineering",
                "ece": "Electronics and Communication Engineering"}.get(raw)
        return ("changed", name, "Asha", "") if name else None
    if f == "degree":
        return ("changed", "Integrated Dual Programme|Bachelor|Engineering|integrated dual programme", "Asha", "")
    if f == "role":
        if raw in ("Software Engineer", "Senior Software Engineer"):
            return ("changed", "%s|Software Engineering" % raw, "Asha", "")
        return ("left_blank", None, "Asha", "")
    if f == "seniority":
        # a title no keyword rule places (fix plan step 10): the person gives the market level once
        return ("changed", "Entry", "Asha", "") if raw == "Software Engineer" else ("unknown", None, "Asha", "")
    if f == "missing_degree":
        # the demo placements have only a branch column: the same branch is B.Tech elsewhere, or the person says so
        return ("approved", None, "Asha", "") if item["suggestion"] else ("changed", "B.Tech", "Asha", "")
    if f == "missing_branch":
        return ("unknown", None, "Asha", "")
    if f == "sector":
        if raw == "Self":
            return ("changed", "not_a_company", "Asha", "")
        if raw == "Northwind Systems":
            return ("changed", "IT Services", "Asha", "")
        if raw == "Lakeside University":
            return ("changed", "Education", "Asha", "")
        return ("left_blank", None, "Asha", "")
    return None


def demo_held(h):
    r = h["hold_reason"]
    if r == "out_of_scope":
        return ("approved", None)
    if r == "two_companies_in_cell":
        return ("changed", "keep=both")             # one row, two companies (ruling P45)
    if r == "company_missing":
        return ("rejected", None)
    if r == "pay_unreadable":
        return ("changed", "pay=7")
    if r == "duplicate_id_conflict":
        return ("rejected", None) if "Team Lead" in h["raw_values"] else None
    if r == "batch_unreadable":
        return ("removed", None)
    return None


class Base(unittest.TestCase):
    # Most tests are about one rule (a layout, a pay, a held row), and their small files give a branch and no
    # degree. An earlier sitting for the test institute answered the gap questions, as a real institute's master
    # would hold after its first run: a branch with no degree is B.Tech, a degree with no branch is Unknown.
    # The demo runs and the gap tests start without these answers and go through the questions.
    GAPS_ANSWERED_BEFORE = True

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cleanup_test_")
        self.master = os.path.join(self.tmp, "master")
        shutil.copytree(TEST_MASTER, self.master)
        m = Master(self.master)
        self.inst = m.add_institute("Demo Institute of Technology")
        if self.GAPS_ANSWERED_BEFORE:
            for b in [""] + sorted({r["branch"] for r in m.t["branches"]}):
                m.t["layout_answers"].append({"institute_id": self.inst, "question_key": clean.gap_key("degree", b),
                                              "question": "degree", "answer": "B.Tech", "decided_by": "Asha",
                                              "decided_on": "2026-01-01"})
            for d in sorted({r["degree"] for r in m.t["degrees"]}):
                m.t["layout_answers"].append({"institute_id": self.inst, "question_key": clean.gap_key("branch", d),
                                              "question": "branch", "answer": "Unknown", "decided_by": "Asha",
                                              "decided_on": "2026-01-01"})
            m.save("layout_answers")
        self.minute = 0

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    # Many test files repeat a placement row on purpose. Unless a test is about that question, the person is taken
    # to answer keep_all (each row is a student, the tool's suggestion) as soon as it is asked.
    IDENTICAL_KEPT = True

    def start(self, placements=(), alumni=()):
        self.minute += 1
        now = datetime.datetime(2026, 1, 1, 9, self.minute)
        self.run_dir, self.ops, res = pipeline.pass1(self.master, self.inst, [sample(p) if not os.path.isabs(p) else p for p in placements],
                                                     [sample(p) if not os.path.isabs(p) else p for p in alumni],
                                                     os.path.join(self.tmp, "out"), now=now)
        return self.keep_identical(res)

    def again(self):
        _, self.ops, res = pipeline.pass1(None, None, None, None, run_dir=self.run_dir)
        return self.keep_identical(res)

    def keep_identical(self, res):
        items = [i for i in res.pending_items if i["field"] == "identical_rows"] if self.IDENTICAL_KEPT else []
        if items:
            decide.record(self.run_dir, [items[0]["queue_id"]], "approved", None, "Asha", "")
            _, self.ops, res = pipeline.pass1(None, None, None, None, run_dir=self.run_dir)
        return res

    def decide(self, item, decision, value=None, by="Asha", reason=""):
        return decide.record(self.run_dir, [item["queue_id"]], decision, value, by, reason)

    def sit(self, res, answer=demo_answer, held=demo_held, rounds=12):
        """Answer everything the answer functions cover, re-running pass 1 between rounds."""
        for _ in range(rounds):
            did = 0
            for it in res.pending_items:
                a = answer(it)
                if a:
                    decide.record(self.run_dir, [it["queue_id"]], a[0], a[1], a[2], a[3])
                    did += 1
            for h in res.pending_held:
                a = held(h) if held else None
                if a:
                    decide.record(self.run_dir, [h["held_id"]], a[0], a[1], "Asha", kind="held")
                    did += 1
            res = self.again()
            if not did:
                break
        return res

    def fields(self, res):
        return {i["field"] for i in res.pending_items}

    def layout_items(self, res):
        return [i for i in res.pending_items if i["field"] in LAYOUT_FIELDS]

    def notes(self, res):
        return " ## ".join("%s|%s|%s|%s" % x for x in res.run.summary)

    def mapping(self, res):
        return {r["raw_header"]: r for r in res.run.mapping}

    def write(self, name, text):
        path = os.path.join(self.tmp, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path


# ============================================================ the 13 layout samples (design 16.10)

class LayoutSamples(Base):
    def test_01_header_under_title_rows(self):
        res = self.start(["s01_title_rows.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual(self.mapping(res)["Company"]["header_row"], 4)
        self.assertEqual(res.counts["placements"]["records"], 8)
        self.assertIn("title rows 1, 2", self.notes(res))

    def test_02_two_row_merged_header(self):
        res = self.start(["s02_two_row_header.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        mp = self.mapping(res)
        self.assertEqual(mp["Placement > Company"]["standard_field"], "company")
        self.assertEqual(mp["Placement > Package (LPA)"]["standard_field"], "pay")
        self.assertEqual(mp["Student > Branch"]["standard_field"], "branch")
        self.assertEqual(res.counts["placements"]["records"], 8)

    def test_03_csv_semicolon_windows_1252(self):
        res = self.start(["s03_semicolon_cp1252_2022-23.csv"])
        self.assertEqual(self.layout_items(res), [])
        notes = self.notes(res)
        self.assertIn("semicolon", notes)
        self.assertIn("Windows-1252", notes)
        names = {r["company"] for r in Master(self.master).t["companies"]}
        self.assertIn("Café Lumière Systems", names)
        self.assertIn("Zoë & Søn Motors", names)
        self.assertIn("taken from the file name", notes)

    def test_04_program_and_branch_in_one_column(self):
        res = self.start(["s04_program_branch_one_column.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        degrees = [i for i in res.pending_items if i["field"] == "degree"]
        self.assertEqual([d["raw_value"] for d in degrees], ["integrated dual programme robotics"])
        self.assertEqual(res.counts["placements"]["waiting"], 1)
        res = self.sit(res, held=None)
        self.assertEqual(res.pending_items, [i for i in res.pending_items if i["field"] == "branch"])
        self.assertEqual([i["raw_value"] for i in res.pending_items], ["robotics"])
        got = {(r["degree"], r["branch"]) for r in res.placements}
        self.assertEqual(got, {("B.Tech", "Computer Science and Engineering"), ("B.Tech", "Mechanical Engineering"),
                               ("B.Tech", "Civil Engineering"), ("B.E.", "Information Technology")})

    def test_05_pay_in_rupees_and_per_month(self):
        res = self.start(["s05_pay_units.xlsx"])
        # two headings no alias knows ("Annual CTC (Rs. per annum)", "Salary per month"): each holds a pay word
        # (ctc, salary) and is its sheet's only pay column, so it is read as pay without a question (step 11)
        self.assertEqual([i for i in res.pending_items if i["field"] == "column_mapping"], [])
        how = {r["raw_header"]: r["decided_by"] for r in res.run.mapping}
        self.assertEqual(how["Annual CTC (Rs. per annum)"], "column word")
        self.assertEqual(how["Salary per month"], "column word")
        # the sheet that states no unit holds only numbers of 100000 or more: rupees per year by the
        # fixed rule, so nothing is asked
        self.assertEqual([i for i in res.pending_items if i["field"] == "pay_unit"], [])
        by_year = {}
        for r in res.placements:
            by_year.setdefault(r["graduating_year"], set()).add(r["pay_lpa"])
        self.assertEqual(by_year[2023], {6.5, 4.8, 12})       # rupees per year / 100000
        self.assertEqual(by_year[2022], {5.4, 7.2, 4.56})     # rupees per month x 12 / 100000
        self.assertEqual(by_year[2021], {6.5, 7.2, 4.8})      # no unit stated: 650000 is 6.5 LPA
        rules = {c["rule"] for c in sheet(self.ops, "change_log") if c["column"] == "pay_lpa"}
        self.assertEqual(rules, {"pay_unit_converted"})       # every conversion is logged

    def test_06_year_only_in_sheet_name(self):
        res = self.start(["s06_year_in_sheet_name.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual({r["graduating_year"] for r in res.placements}, {2024})

    def test_07_wide_one_column_per_year(self):
        res = self.start(["s07_wide_by_year.xlsx"])
        # only one known heading ("Company"), but row 1 is plainly the heading: all text, numbers under it (step 11)
        self.assertNotIn("header_row", self.fields(res))
        self.assertIn("Heading row by shape", [x[1] for x in res.run.summary])
        shapes = [i for i in res.pending_items if i["field"] == "table_shape"]
        self.assertEqual(len(shapes), 1)
        self.assertEqual(shapes[0]["suggestion"], "wide_by_year_pay")
        self.assertEqual(res.placements, [])                  # nothing reshaped before a person confirms
        self.decide(shapes[0], "approved")
        res = self.sit(self.again(), held=None)
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual(sorted((r["graduating_year"], r["pay_lpa"]) for r in res.placements),
                         [(2022, 5.5), (2022, 9.5), (2023, 4.2), (2023, 6.5), (2024, 4.8), (2024, 7.25), (2024, 11.75)])

    def counts_sheet(self):
        res = self.start(["s07b_wide_counts.xlsx"])           # row 1 is the heading by its shape: not asked
        shapes = [i for i in res.pending_items if i["field"] == "table_shape"]
        self.assertEqual(shapes[0]["suggestion"], "")         # the tool does not pick: a person does
        self.assertIn("wide_counts_expand", shapes[0]["options"])
        self.assertEqual(res.run.refused, [])                 # not refused on the tool's own reading
        self.assertEqual(res.placements, [])
        with self.assertRaises(decide.DecisionError):
            self.decide(shapes[0], "approved")                # nothing to approve
        return shapes[0]

    def test_07b_wide_counts_left_out_when_a_person_says_so(self):
        self.decide(self.counts_sheet(), "changed", "wide_counts_leave_out")
        res = self.again()
        self.assertEqual(len(res.run.refused), 1)
        self.assertIn("counts of students", res.run.refused[0][2])
        self.assertEqual(res.placements, [])

    def test_07b_wide_counts_expanded_when_a_person_says_so(self):
        self.decide(self.counts_sheet(), "changed", "wide_counts_expand")
        res = self.sit(self.again(), held=None)
        self.assertEqual(res.run.refused, [])
        self.assertEqual(len(res.placements), 12 + 15 + 9 + 3 + 4)       # a cell of 12 is 12 students
        self.assertEqual({r["pay_lpa"] for r in res.placements}, {None})         # no pay is invented
        self.assertEqual(len({r["placement_id"] for r in res.placements}), 43)        # every record has its own ID
        m = Master(self.master)
        placed = {}
        for r in res.placements:
            k = (m.company[r["company_id"]]["company"], r["graduating_year"])
            placed[k] = placed.get(k, 0) + 1
        self.assertEqual(placed[("Northwind Systems", 2022)], 12)
        self.assertEqual(placed[("Globex Engineering", 2023)], 4)
        self.assertNotIn(("Globex Engineering", 2024), placed)           # a blank cell is no students
        batch = {b["graduating_year"]: b for b in res.batches}
        self.assertEqual(batch[2022]["students_placed"], 15)                             # students_placed
        self.assertIsNone(batch[2022]["pay_median"])                                # no pay, so no median
        self.assertIn("have no pay", self.notes(res))

    def test_07b_wide_counts_with_a_cell_that_is_not_a_count(self):
        path = self.write("counts.csv", "Company,2021-22,2022-23\nNorthwind Systems,12,15\nGlobex Engineering,3,few\n")
        res = self.start([path])
        for _ in range(3):
            for i in self.layout_items(res):
                if i["field"] == "table_shape":
                    self.decide(i, "changed", "wide_counts_expand")
                elif i["suggestion"]:
                    self.decide(i, "approved")
            res = self.again()
        self.assertEqual(res.placements, [])
        self.assertIn("not whole numbers", res.run.refused[0][2])

    def test_08_unused_column_is_kept_in_audit(self):
        res = self.start(["s08_unused_column.xlsx"])
        asked = sorted(i["raw_value"] for i in self.layout_items(res))
        self.assertEqual(asked, ["Remarks", "Sr No"])
        res = self.sit(res, held=None)
        self.assertEqual(self.layout_items(res), [])
        mp = self.mapping(res)
        self.assertEqual(mp["Remarks"]["standard_field"], "unused")
        self.assertEqual(mp["Remarks"]["decided_by"], "AI plus person")
        others = [a["other_columns"] for a in res.audit]
        self.assertTrue(any("Remarks=joined late" in o for o in others))
        self.assertTrue(all("Sr No=" in o for o in others))

    def test_09_missing_company_column_is_refused(self):
        res = self.start(["s09_no_company.xlsx"])
        self.assertEqual(len(res.run.refused), 1)
        self.assertIn("No company column found", res.run.refused[0][2])
        self.assertEqual(res.placements, [])
        self.assertEqual(self.fields(res), {"refused_acknowledge"})

    def test_10_repeated_header_is_not_data(self):
        res = self.start(["s10_repeated_header.xlsx"])
        self.assertEqual(res.counts["placements"]["records"], 8)
        self.assertIn("repeated heading rows 6", self.notes(res))

    def test_11_totals_row_is_not_data(self):
        res = self.start(["s11_totals_row.xlsx"])
        self.assertEqual(res.counts["placements"]["records"], 8)
        self.assertIn("footer rows 10, 11", self.notes(res))
        self.assertEqual(res.pending_held, [])

    def test_12_changed_layout_asks_only_what_is_new(self):
        res = self.start(["s12a_layout_v1.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        res = self.start(["s12b_layout_v2.xlsx"])
        self.assertEqual([i["raw_value"] for i in self.layout_items(res)], ["Job Location"])
        self.assertIn("Layout changed", self.notes(res))
        res = self.sit(res, held=None)
        res = self.start(["s12b_layout_v2.xlsx"])            # the same layout again: no questions
        self.assertEqual(self.layout_items(res), [])
        self.assertIn("Layout profile used", self.notes(res))
        self.assertEqual({r["decided_by"] for r in res.run.mapping}, {"layout profile"})

    def test_13_unreadable_files_are_refused_without_a_crash(self):
        res = self.start(["s13_report.pdf", "s13_not_a_workbook.xlsx"])
        reasons = {f: r for f, _, r in res.run.refused}
        self.assertIn("PDF", reasons["s13_report.pdf"])
        self.assertIn("not a workbook", reasons["s13_not_a_workbook.xlsx"])
        self.assertEqual(self.fields(res), {"refused_acknowledge"})

    def test_unknown_headings_ask_for_the_header_row(self):
        path = os.path.join(self.tmp, "odd_2022-23.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("Demo Institute,Placements\nStream Name,Firm,Amount\nCSE,Northwind Systems,6.5\nME,Globex Engineering,4.2\n")
        res = self.start([path])
        items = self.layout_items(res)
        self.assertEqual([i["field"] for i in items], ["header_row"])
        self.assertIn("row 2: Stream Name | Firm | Amount", items[0]["samples"])
        self.assertEqual(res.placements, [])
        self.decide(items[0], "changed", "row 2")
        res = self.again()
        # "Stream Name" holds the column word "stream": the sheet's only branch column, read without a question
        self.assertEqual(sorted(i["raw_value"] for i in self.layout_items(res)), ["Amount", "Firm"])

    def test_two_columns_for_one_field_are_asked(self):
        path = os.path.join(self.tmp, "both_2022-23.csv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("Branch,Department,Company,Package (LPA)\nCivil Engineering,Civil,Northwind Systems,6.5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["column_conflict"])
        self.assertEqual(res.placements, [])


# ============================================================ other shapes from design section 16

class MoreShapes(Base):
    def test_old_excel_xls(self):
        try:
            import xlrd   # noqa: F401
        except ImportError:
            self.skipTest("xlrd is not installed")
        res = self.start(["s14_old_excel.xls"])
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual(self.mapping(res)["Company"]["header_row"], 3)
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [4.2, 5, 6.5])
        self.assertEqual({r["graduating_year"] for r in res.placements}, {2023})

    def test_password_protected_workbook_is_refused(self):
        path = os.path.join(self.tmp, "locked.xlsx")
        with open(path, "wb") as f:
            f.write(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 64 + "EncryptedPackage".encode("utf-16-le") + b"\x00" * 64)
        res = self.start([path])
        self.assertIn("password-protected", res.run.refused[0][2])

    def test_corrupt_workbook_is_refused(self):
        path = os.path.join(self.tmp, "broken.xlsx")
        with open(path, "wb") as f:
            f.write(b"PK\x03\x04 this is not a complete zip file")
        res = self.start([path])
        self.assertIn("corrupt", res.run.refused[0][2])

    def test_stacked_tables_on_one_sheet(self):
        path = self.write("stacked_2022-23.csv",
                          "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6.5\n,,,\n"
                          "Branch,Recruiter,Salary (LPA)\nMechanical Engineering,Globex Engineering,4.2\n")
        res = self.start([path])
        # two tables for one year on one sheet: read as two tables, and the person says how they relate
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_overlap"])
        self.assertIn("(table 2)", res.pending_items[0]["options"])
        self.decide(self.layout_items(res)[0], "changed", "keep_both")
        res = self.again()
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [4.2, 6.5])
        self.assertIn("2 tables found", self.notes(res))

    def test_companies_spread_across_columns(self):
        path = self.write("offers_2022-23.csv",
                          "Program,Branch,Company 1,Package 1,Company 2,Package 2\n"
                          "B.Tech,Civil Engineering,Northwind Systems,6.5,Globex Engineering,7\n"
                          "B.Tech,Mechanical Engineering,Bluepeak Motors,5,,\n")
        res = self.start([path])
        shapes = [i for i in res.pending_items if i["field"] == "table_shape"]
        self.assertEqual([s["suggestion"] for s in shapes], ["wide_by_company"])
        self.assertEqual(res.placements, [])
        res = self.sit(res, held=None)
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [5, 6.5, 7])
        self.assertIn("2 wide rows became 3 placement records", self.notes(res))

    def test_single_year_in_the_name_is_asked_once(self):
        path = self.write("Placements 2023.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6.5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_meaning"])
        self.assertEqual(res.placements, [])
        self.decide(res.pending_items[0], "changed", "start")
        res = self.again()
        self.assertEqual({r["graduating_year"] for r in res.placements}, {2024})
        path2 = self.write("Placements 2024.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,7\n")
        res = self.start([path2])
        self.assertEqual(self.layout_items(res), [])          # same pattern: not asked again
        self.assertEqual({r["graduating_year"] for r in res.placements}, {2025})

    def test_no_year_anywhere_is_asked(self):
        path = self.write("placements.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6.5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_missing"])
        with self.assertRaises(decide.DecisionError):
            self.decide(res.pending_items[0], "changed", "last year")
        self.decide(res.pending_items[0], "changed", "2023")
        self.assertEqual({r["graduating_year"] for r in self.again().placements}, {2023})

    def test_pay_ranges_are_asked_never_assumed(self):
        path = self.write("ranges_2022-23.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6-8\n"
                                                "B.Tech,Civil Engineering,Globex Engineering,5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["pay_range"])
        self.assertEqual(res.pending_items[0]["suggestion"], "")
        self.decide(res.pending_items[0], "changed", "lower")
        self.assertEqual(sorted(r["pay_lpa"] for r in self.again().placements), [5, 6])

    def test_alumni_without_an_id_column(self):
        path = self.write("alumni.csv", "Program,Batch,Company,Designation\nMBA,2020,Northwind Systems,Analyst\nMBA,2020,Northwind Systems,Analyst\n")
        res = self.start([], [path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["make_alumni_ids"])
        self.decide(res.pending_items[0], "approved")
        res = self.again()
        res = self.sit(res, held=None)
        self.assertEqual(len(res.alumni), 2)                  # identical rows stay two records
        self.assertEqual(len({a["uuid"] for a in res.alumni}), 2)
        self.assertIn("Repeated people cannot be detected", self.notes(res))

    def test_side_by_side_tables_are_asked(self):
        path = self.write("side_2022-23.csv",
                          "Program,Company,Package (LPA),,Branch,Recruiter,Salary (LPA)\n"
                          "B.Tech,Northwind Systems,6.5,,Civil Engineering,Globex Engineering,4.2\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["table_split"])
        self.decide(res.pending_items[0], "changed", "separate")
        res = self.again()
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_overlap"])     # two tables, one year
        self.decide(self.layout_items(res)[0], "changed", "keep_both")
        res = self.again()
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [4.2, 6.5])

    def test_workbooks_open_in_another_reader(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl is not installed")
        import warnings
        res = self.start(["s01_title_rows.xlsx"])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wb = openpyxl.load_workbook(self.ops)
        self.assertEqual(wb.sheetnames[:5], ["README", "run_summary", "row_balance", "before_after", "column_mapping"])
        self.assertEqual(wb["column_mapping"]["F2"].value, "Program")


# ============================================================ the whole run on the demo files

class DemoRun(Base):
    FILES = (["demo_placements.xlsx"], ["demo_alumni.csv"])
    GAPS_ANSWERED_BEFORE = False

    def full(self):
        res = self.start(*self.FILES)
        res = self.sit(res)
        upload, res = pipeline.pass2(self.run_dir)
        return upload, res

    def test_pass2_stops_while_items_are_pending(self):
        res = self.start(*self.FILES)
        self.assertTrue(res.pending_items and res.pending_held)
        upload, res = pipeline.pass2(self.run_dir)
        self.assertIsNone(upload)
        self.assertFalse([f for f in os.listdir(pipeline.deliver_dir(self.run_dir)) if f.startswith("upload_")])
        # one item left is still enough to stop it
        res = self.sit(res, answer=lambda i: None if i["raw_value"] == "Business" else demo_answer(i))
        # its role question and its seniority question (no level word, step 10)
        self.assertEqual(sorted((i["raw_value"], i["field"]) for i in res.pending_items),
                         [("Business", "role"), ("Business", "seniority")])
        upload, res = pipeline.pass2(self.run_dir)
        self.assertIsNone(upload)
        res = self.sit(res)
        upload, res = pipeline.pass2(self.run_dir)
        self.assertTrue(os.path.exists(upload))

    def test_rows_balance(self):
        upload, res = self.full()
        rows = sheet(self.ops, "run_summary")
        checks = [r for r in rows if r["measure"] == "Balance check"]
        self.assertEqual([c["value"] for c in checks], ["OK", "OK"])
        # every sheet: rows read = non-data + blank + trailing empty + data
        by = {}
        for r in rows:
            if r["measure"] in ("Rows read", "Non-data rows", "Blank rows", "Trailing empty rows", "Data rows"):
                by.setdefault(r["note"].split(":")[0], {})[r["measure"]] = r["value"]
        self.assertEqual(len(by), 4)
        for where, k in by.items():
            self.assertEqual(k["Rows read"], k["Non-data rows"] + k["Blank rows"] + k["Trailing empty rows"] + k["Data rows"], where)
        # "Rows read" against a count that does not come from the tool: the sample generator's own rows
        import csv
        with open(sample("demo_alumni.csv"), encoding="utf-8-sig", newline="") as f:
            alumni_key = [k for k in by if k.startswith("demo_alumni.csv")][0]
            self.assertEqual(by[alumni_key]["Rows read"], len(list(csv.reader(f))))
        try:
            import openpyxl
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                wb = openpyxl.load_workbook(sample("demo_placements.xlsx"))
            for name in ("2021-22", "2022-23", "2023-24"):
                self.assertEqual(by["demo_placements.xlsx / %s" % name]["Rows read"], wb[name].max_row, name)
        except ImportError:
            pass
        c = res.counts["placements"]
        # 44 + 36 + 33 data rows; the two-company row stays one record (ruling P45)
        self.assertEqual(c["records"], 113)
        self.assertEqual(len(res.placements), c["clean"] + c["fixed"])
        self.assertEqual(c["excluded"], 2)                     # internship-only row, and the row with no company
        self.assertEqual(c["held"] + c["waiting"], 0)
        self.assertEqual(len(sheet(upload, "placements_clean")), len(res.placements))
        self.assertEqual(len(sheet(self.ops, "audit")), len(res.placements) + len(res.alumni))

    def test_run_summary_shows_the_share_of_ai_estimates(self):
        # fix F07: sector and role family each get a line with the share of upload rows resting on an unverified AI answer
        upload, res = self.full()
        lines = {r["measure"]: r["value"] for r in sheet(self.ops, "run_summary")}
        for measure, rows, flag in (("Sector: AI estimate, unverified (placements_clean)", res.placements, "_ai_sector"),
                                    ("Sector: AI estimate, unverified (alumni_clean)", res.alumni, "_ai_sector"),
                                    ("Role family: AI estimate, unverified (alumni_clean)", res.alumni, "_ai_role")):
            n = sum(1 for r in rows if r[flag])
            self.assertTrue(str(lines[measure]).startswith("%d of %d rows (" % (n, len(rows))), (measure, lines[measure]))
        self.assertEqual(lines["Role family: AI estimate, unverified (alumni_clean)"].split(" (")[0],
                         "0 of %d rows" % len(res.alumni))           # in the demo a person signed every answer

    def test_upload_workbook_shape(self):
        upload, res = self.full()
        self.assertEqual([s.name for s in read_xlsx(upload)],
                         ["placements_clean", "alumni_clean", "company_summary", "batch_summary"])
        # the column lists are written out here on purpose: they are the contract in docs/output_structure.md
        self.assertEqual(list(sheet(upload, "placements_clean")[0]),
                         ["placement_id", "graduating_year", "degree", "branch", "offer_type", "company_id",
                          "company_name", "sector", "company_id_2", "company_name_2", "offer_type_2", "pay_lpa",
                          "pay_lpa_2", "note"])                                         # pay_lpa_2: fix F05
        self.assertEqual(list(sheet(upload, "alumni_clean")[0]),
                         ["uuid", "program_group", "degree", "degree_level", "branch", "graduating_year", "company_id",
                          "company_name", "sector", "role", "role_family", "seniority_level"])   # no employer_type: F06
        self.assertEqual(list(sheet(upload, "company_summary")[0]),
                         ["company_id", "company_name", "sector", "students_placed_total", "first_seen_year",
                          "last_seen_year", "years_active", "alumni_count", "recruiter_status", "is_untapped",
                          "has_alumni_today"])
        self.assertEqual(list(sheet(upload, "batch_summary")[0]),
                         ["graduating_year", "students_placed", "students_with_two_offers", "recruiters", "pay_median", "band_lt4",
                          "band_4_6", "band_6_10", "band_10_20", "band_20_plus", "alumni_records",
                          "alumni_at_same_year_recruiters", "stayed_share", "stayed_note"])
        try:
            import openpyxl
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                wb = openpyxl.load_workbook(upload)
            self.assertEqual(wb.sheetnames, ["placements_clean", "alumni_clean", "company_summary", "batch_summary"])
            self.assertEqual(wb["placements_clean"].max_row, len(res.placements) + 1)
        except ImportError:
            pass
        self.assertEqual([s.name for s in read_xlsx(self.ops)],
                         ["README", "run_summary", "row_balance", "before_after", "column_mapping", "held_rows",
                          "review_queue", "company_combining", "identical_rows", "change_log", "audit", "suggestions"])
        for r in sheet(upload, "placements_clean"):
            self.assertIsInstance(r["pay_lpa"], (int, float))
            self.assertTrue(r["company_id"].startswith("C-"))
        batches = {b["graduating_year"]: b for b in sheet(upload, "batch_summary")}
        self.assertEqual(batches[2022]["stayed_note"], "Estimate")
        self.assertEqual(batches[2023]["stayed_note"], "Too Few To Read")
        self.assertIsNone(batches[2023]["stayed_share"])
        self.assertEqual(batches[2024]["stayed_note"], "No Alumni Yet")
        for b in batches.values():
            self.assertEqual(b["students_placed"], b["band_lt4"] + b["band_4_6"] + b["band_6_10"] + b["band_10_20"] + b["band_20_plus"])

    def test_ids_identical_on_second_run_and_after_shuffling(self):
        upload, res = self.full()
        p1 = sorted(r["placement_id"] for r in res.placements)
        a1 = sorted(r["uuid"] for r in res.alumni)
        c1 = sorted(r["company_id"] for r in res.companies)
        self.assertEqual(len(set(p1)), len(p1))
        # second run, same master
        _, res2 = pipeline.pass2(self.run_dir)
        self.assertEqual(sorted(r["placement_id"] for r in res2.placements), p1)
        res3 = self.start(*self.FILES)
        self.assertEqual(res3.pending_items + res3.pending_held, [])    # nothing is asked twice
        self.assertEqual(sorted(r["placement_id"] for r in res3.placements), p1)
        # the same rows in another order, in a fresh master with the same decisions
        other = os.path.join(self.tmp, "shuffled")
        os.makedirs(other)
        make_samples.demo_files(out=other, shuffle=99)
        self.master = os.path.join(self.tmp, "master2")
        shutil.copytree(TEST_MASTER, self.master)
        Master(self.master).add_institute("Demo Institute of Technology")
        res4 = self.start([os.path.join(other, "demo_placements.xlsx")], [os.path.join(other, "demo_alumni.csv")])
        res4 = self.sit(res4)
        _, res4 = pipeline.pass2(self.run_dir)
        self.assertEqual(sorted(r["placement_id"] for r in res4.placements), p1)
        self.assertEqual(sorted(r["uuid"] for r in res4.alumni), a1)
        self.assertEqual(sorted(r["company_id"] for r in res4.companies), c1)

    def test_bracket_i_is_never_read_as_internship(self):
        res = self.start(*self.FILES)
        tags = [i for i in res.pending_items if i["field"] == "offer_tag"]
        self.assertEqual([t["raw_value"] for t in tags], ["Vertex Software (I) Pvt. Ltd."])
        self.assertIn("never read as internship", tags[0]["suggestion_reason"])
        self.assertEqual(tags[0]["suggestion"], "")           # the tool proposes nothing for (I)
        self.assertFalse([h for h in res.pending_held if "Vertex" in h["raw_values"]])
        with self.assertRaises(decide.DecisionError):         # an AI may not decide it
            self.decide(tags[0], "changed", "out_of_scope", by="ai")
        self.sit(res)
        upload, res = pipeline.pass2(self.run_dir)
        names = {c["company_name"] for c in sheet(upload, "company_summary")}
        self.assertIn("Vertex Software (I) Pvt. Ltd.", names)
        notes = {a["offer_note"] for a in sheet(self.ops, "audit") if a["offer_note"]}
        # known tags move to audit; (I) did not become one. "P | I+PPO" is the two-company row kept whole
        self.assertEqual(notes, {"P", "P | I+PPO"})

    def test_identical_rows_are_kept(self):
        upload, res = self.full()
        # sheet 2021-22: the 34 patterned rows repeat every 15, so "B.Tech, CSE, Northwind Systems, 4.5"
        # is there 3 times (rows 0, 15, 30), and the generator adds one more copy: 4 identical rows
        nw = Master(self.master).company_by_alias["northwindsystems"]
        cse = "Computer Science and Engineering"
        same = sorted(r["placement_id"] for r in res.placements if (r["graduating_year"], r["branch"], r["company_id"], r["pay_lpa"]) == (2022, cse, nw, 4.5))
        self.assertEqual(len(same), 4)
        # identical raw cells give one ID: the first row keeps it bare, each repeat adds -02, -03, ...
        first = min(same, key=len)
        self.assertRegex(first, r"^P-2022-[0-9a-f]{6}$")
        self.assertEqual(same, [first] + ["%s-%02d" % (first, n) for n in (2, 3, 4)])

    def test_close_company_names_are_asked_not_merged(self):
        res = self.start(*self.FILES)
        comp = [i for i in res.pending_items if i["field"] == "company"]
        self.assertEqual([c["raw_value"] for c in comp], ["Northwind Systems Pvt Ltd"])
        self.assertEqual(res.counts["placements"]["waiting"], 2)       # that row and the (I) row wait
        # case and spacing alone is merged by the tool
        self.assertEqual(sum(1 for r in Master(self.master).t["companies"] if r["company"].lower().startswith("northwind")), 1)

    def test_alumni_rules(self):
        upload, res = self.full()
        al = sheet(upload, "alumni_clean")
        audit = {a["record_id"]: a for a in sheet(self.ops, "audit")}
        by_title = {}
        for a in al:
            by_title.setdefault(audit[a["uuid"]]["raw_designation"], []).append(a)
        family = {t: rows[0]["role_family"] for t, rows in by_title.items()}
        self.assertEqual(family["Founder & CEO"], "Founder")
        self.assertEqual(family["Co-Founder"], "Founder")
        for t in ("CEO", "Business Analyst", "Product Owner", "Business", "Founder's Office Associate"):
            self.assertNotEqual(family[t], "Founder", t)
        self.assertNotIn("is_founder", al[0])
        self.assertEqual(by_title["Senior Software Engineer"][0]["seniority_level"], "Senior")
        # no level word: asked once in the sitting (step 10); the demo person said Entry
        self.assertEqual(by_title["Software Engineer"][0]["seniority_level"], "Entry")
        self.assertEqual(by_title["Assistant Manager"][0]["seniority_level"], "Mid")
        self.assertEqual(by_title["Director of Engineering"][0]["seniority_level"], "Leadership")
        # 59 rows: one identical repeat merged, one conflicting copy rejected, the #VALUE! batch removed in the sitting
        self.assertEqual(len(al), 56)
        self.assertEqual(res.counts["alumni"]["merged"], 1)
        self.assertEqual([a for a in al if a["graduating_year"] is None], [])          # a year is required (step 7)
        self.assertEqual([h["hold_reason"] for h in res.held if h["table"] == "alumni" and h["decision"] == "rejected"
                          and "Team Lead" not in h["raw_values"]], ["batch_unreadable"])
        # employer_type is not an upload column (fix F06); the run still knows it and counts alumni with it
        unknown = [a for a in res.alumni if a["employer_type"] == "Unknown"]
        self.assertEqual(len(unknown), 2)                                          # "NA" and "Self"
        self.assertEqual([a for a in unknown if a["company_id"]], [])              # no employer, no company ID
        self.assertEqual({a["program_group"] for a in al}, {"Engineering", "Management", "Arts and Science", "Design"})
        comp = {c["company_name"]: c for c in sheet(upload, "company_summary")}
        self.assertEqual(comp["Initech Labs"]["is_untapped"], "Yes")
        self.assertEqual(comp["Initech Labs"]["recruiter_status"], "Never")
        self.assertEqual(comp["Northwind Systems"]["has_alumni_today"], "Yes")
        self.assertEqual(comp["Lakeside University"]["alumni_count"], 0)           # a college is not an employer insight


# ============================================================ defects found by the independent check

class Defects(Base):
    HEAD = "Program,Branch,Company,Package (LPA)\n"

    def test_footer_word_never_drops_a_real_row(self):
        path = self.write("foot_2022-23.csv",
                          "Company,Branch,Package (LPA)\n"
                          "Northwind Systems,Civil Engineering,6.5\n"
                          "Total Fabrication Works,Civil Engineering,5\n"      # inside the data: a record
                          "Globex Engineering,Civil Engineering,4\n"
                          "Total Fabrication Works,Civil Engineering,7\n"      # at the end, filled like a record: held
                          "Total,,22.5\n")                                     # a real footer
        res = self.start([path])
        self.assertEqual(res.counts["placements"]["records"], 4)
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [4, 5, 6.5])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["not_data_unclear"])
        self.assertIn("footer rows 6", self.notes(res))
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "approved", None, "Asha", kind="held")
        self.assertEqual(sorted(r["pay_lpa"] for r in self.again().placements), [4, 5, 6.5, 7])

    def test_two_columns_with_the_same_heading(self):
        path = self.write("dup_2022-23.csv", "Program,Branch,Company,Company,Package (LPA)\n"
                                             "B.Tech,Civil Engineering,Northwind Systems,Globex Engineering,6.5\n")
        res = self.start([path])
        items = {i["raw_value"]: i for i in self.layout_items(res)}
        self.assertEqual(sorted(items), ["Company (column C)", "Company (column D)"])
        self.assertEqual(res.placements, [])
        self.decide(items["Company (column C)"], "changed", "company")
        self.decide(items["Company (column D)"], "changed", "unused")
        res = self.again()
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual(len(res.placements), 1)
        self.assertEqual(Master(self.master).company[res.placements[0]["company_id"]]["company"], "Northwind Systems")

    def test_a_cell_that_is_only_a_comma(self):
        res = self.start([self.write("comma_2022-23.csv", self.HEAD + 'B.Tech,Civil Engineering,Northwind Systems,","\n'
                                                                      "B.Tech,Civil Engineering,Globex Engineering,5\n")])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["pay_unreadable"])
        self.assertEqual(len(res.placements), 1)

    def test_punctuation_is_part_of_a_company_name(self):
        res = self.start([self.write("punct_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,Quill&Feather Labs,6\n"
                                                                      "B.Tech,Civil Engineering,QuillFeather Labs,5\n")])
        asked = [i for i in res.pending_items if i["field"] == "company"]
        self.assertEqual([i["raw_value"] for i in asked], ["QuillFeather Labs"])     # asked, never merged by the tool
        self.assertEqual(len(res.placements), 1)
        self.decide(asked[0], "rejected")                                            # a person: it is another company
        res = self.again()
        self.assertEqual(len({r["company_id"] for r in res.placements}), 2)

    def test_and_or_ampersand_is_asked_never_merged(self):
        res = self.start([self.write("and_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,Harrow & Finch Tools,6\n"
                                                                    "B.Tech,Civil Engineering,Harrow & Finch Tools,7\n"
                                                                    "B.Tech,Civil Engineering,Harrow and Finch Tools,5\n")])
        asked = [i for i in res.pending_items if i["field"] == "company"]
        self.assertEqual([i["raw_value"] for i in asked], ["Harrow and Finch Tools"])
        self.assertEqual(len(res.placements), 2)
        self.decide(asked[0], "approved")                                            # a person: the same company
        res = self.again()
        self.assertEqual(len(res.placements), 3)
        self.assertEqual(len({r["company_id"] for r in res.placements}), 1)

    def test_pay_ends_in_one_form(self):
        res = self.start([self.write("pay_2022-23.csv", "Program,Branch,Company,Package\n"
                                                        "B.Tech,Civil Engineering,Northwind Systems,6.5\n"
                                                        "B.Tech,Civil Engineering,Northwind Systems,800000\n"
                                                        "B.Tech,Civil Engineering,Northwind Systems,45000\n")])
        units = [i for i in res.pending_items if i["field"] == "pay_unit"]
        self.assertEqual(len(units), 1)                       # 6.5 and 45000 state no unit: asked, never assumed
        self.assertEqual(units[0]["rows_affected"], 2)
        self.assertEqual(res.placements, [])
        self.decide(units[0], "changed", "lpa")
        res = self.again()
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [6.5, 8])             # 800000 is 8 LPA
        held = res.pending_held
        self.assertEqual([h["hold_reason"] for h in held], ["pay_unreadable"])       # 45000 LPA cannot be right
        # a typed pay must fit the LPA range too (ruling P40): the row stays held and the person is asked again
        decide.record(self.run_dir, [held[0]["held_id"]], "changed", "pay=250", "Asha", kind="held")
        res = self.again()
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [6.5, 8])
        self.assertIn("pay_confirmed=yes", res.pending_held[0]["suggestion"])
        # a rare pay is taken once the person confirms it
        decide.record(self.run_dir, [held[0]["held_id"]], "changed", "pay=250;pay_confirmed=yes", "Asha", kind="held")
        self.assertEqual(sorted(r["pay_lpa"] for r in self.again().placements), [6.5, 8, 250])

    def test_the_same_thing_learned_by_two_people_is_read_once(self):
        m = Master(self.master)
        m.add_company("Northwind Systems")
        m.flush_companies()
        for name in ("companies", "company_aliases"):
            path = os.path.join(self.master, name + ".csv")
            with open(path, encoding="utf-8") as f:
                lines = f.read().splitlines()
            with open(path, "a", encoding="utf-8", newline="") as f:
                f.write(lines[-1] + "\n")                    # what a git union merge leaves behind
        m = Master(self.master)
        self.assertEqual(len(m.t["companies"]), 1)
        self.assertEqual(len(m.t["company_aliases"]), 1)

    def test_one_institute_id_for_two_institutes_stops_the_run(self):
        with open(os.path.join(self.master, "institutes.csv"), "a", encoding="utf-8", newline="") as f:
            f.write("%s,Another Made-up College,2026-01-01\n" % self.inst)
        with self.assertRaises(SystemExit):
            Master(self.master)

    def test_company_name_does_not_depend_on_row_order(self):
        rows = ["B.Tech,Civil Engineering,NORTHWIND SYSTEMS,6\n", "B.Tech,Civil Engineering,Northwind Systems,5\n",
                "B.Tech,Civil Engineering,Northwind Systems,4\n"]
        res = self.start([self.write("order_2022-23.csv", self.HEAD + "".join(rows))])
        self.assertEqual([r["company"] for r in Master(self.master).t["companies"]], ["Northwind Systems"])

    def test_the_same_file_given_twice_is_read_once(self):
        res = self.start(["s01_title_rows.xlsx", "s01_title_rows.xlsx"])
        self.assertEqual(res.counts["placements"]["records"], 8)
        self.assertIn("File skipped", self.notes(res))

    def test_undo_brings_the_question_back(self):
        res = self.start(["s08_unused_column.xlsx"])
        remarks = [i for i in self.layout_items(res) if i["raw_value"] == "Remarks"][0]
        res = self.sit(res, held=None)
        self.assertEqual(self.layout_items(res), [])
        decide.undo(self.run_dir, [remarks["queue_id"]], "Asha")
        res = self.again()
        self.assertEqual([i["raw_value"] for i in self.layout_items(res)], ["Remarks"])
        self.assertEqual(res.placements, [])
        with self.assertRaises(decide.DecisionError):                 # nothing saved any more
            decide.undo(self.run_dir, [remarks["queue_id"]], "Asha")
        self.decide(remarks, "changed", "unused")
        self.assertEqual(self.layout_items(self.again()), [])

    def test_undo_a_held_row(self):
        res = self.start([self.write("held_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,Not disclosed\n")])
        hid = res.pending_held[0]["held_id"]
        decide.record(self.run_dir, [hid], "changed", "pay=7", "Asha", kind="held")
        res = self.again()
        self.assertEqual((res.pending_held, [r["pay_lpa"] for r in res.placements]), ([], [7]))
        decide.undo(self.run_dir, [hid], "Asha")
        res = self.again()
        self.assertEqual(([h["held_id"] for h in res.pending_held], res.placements), ([hid], []))

    def test_an_old_upload_is_removed_when_the_run_no_longer_passes(self):
        res = self.sit(self.start(["s08_unused_column.xlsx"]))
        res = self.sit(res, answer=lambda i: ("left_blank", None, "Asha", "") if i["field"] == "sector" else demo_answer(i))
        upload, res = pipeline.pass2(self.run_dir)
        self.assertTrue(os.path.exists(upload))
        done = pipeline.load_decisions(self.run_dir)
        decide.undo(self.run_dir, [next(iter(done))], "Asha")
        again, res = pipeline.pass2(self.run_dir)
        self.assertIsNone(again)
        self.assertFalse(os.path.exists(upload))

    def test_left_blank_is_a_decision_never_a_saved_value(self):
        path = self.write("alumni.csv", "Alumni ID,Program,Batch,Company,Designation\nu-1,MBA,2020,Northwind Systems,Growth Wrangler\n")
        res = self.start([], [path])
        role = [i for i in res.pending_items if i["field"] == "role"][0]
        done = self.decide(role, "changed", "left_blank")
        # left_blank (the older wording) is the unknown decision: the role family is saved as Unknown, never blank
        self.assertEqual(pipeline.load_decisions(self.run_dir)[role["queue_id"]]["decision"], "unknown")
        self.assertEqual(Master(self.master).role_alias["growth wrangler"]["role_family"], "Unknown")
        for name in ("roles", "role_families", "sectors", "branches", "degrees"):
            text = " ".join(" ".join(r.values()) for r in Master(self.master).t[name]).lower()
            self.assertNotIn("left_blank", text, name)
            self.assertNotIn("left blank", text, name)

    def test_only_a_person_decides(self):
        res = self.start([self.write("held_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,Not disclosed\n"
                                                                     "B.Tech,Civil Engineering,Globex Engineering,5\n")])
        sector =[i for i in res.pending_items if i["field"] == "sector"][0]
        for by in ("ai", "AI", "Claude", "the AI assistant", "bot", ""):
            with self.assertRaises(decide.DecisionError, msg=by):
                self.decide(sector, "changed", "IT Services", by=by)
            with self.assertRaises(decide.DecisionError, msg=by):
                decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "rejected", None, by, kind="held")
        self.decide(sector, "changed", "IT Services", by="Aiden Abbot")      # a person whose name holds "ai" and "bot"

    def test_command_line(self):
        import subprocess

        def cli(script, *args):
            p = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", script)] + list(args),
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            return p.returncode, p.stdout + p.stderr

        out = os.path.join(self.tmp, "cli_out")
        code, text = cli("pipeline.py", "pass1", "--institute", self.inst, "--master", self.master, "--out", out,
                         "--placements", sample("s08_unused_column.xlsx"))
        self.assertEqual(code, 0, text)
        run_dir = [ln.split(":", 1)[1].strip() for ln in text.splitlines() if ln.startswith("Run folder")][0]
        self.assertEqual(os.path.dirname(run_dir), os.path.join(out, "Demo Institute of Technology", "work"))
        code, text = cli("pipeline.py", "show", "--run", run_dir)
        self.assertEqual(code, 0, text)
        self.assertIn("ROUND 1 - LAYOUT", text)
        qid = [w for w in text.split() if w.startswith("Q-")][0]
        self.assertEqual(cli("decide.py", "item", "--run", run_dir, "--id", qid, "--decision", "changed",
                             "--value", "unused", "--by", "Asha")[0], 0)
        self.assertEqual(cli("decide.py", "undo", "--run", run_dir, "--id", qid, "--by", "Asha")[0], 0)
        code, text = cli("pipeline.py", "pass2", "--run", run_dir)
        self.assertEqual(code, 1)
        self.assertIn("Pass 2 stopped", text)
        # wrong input gives a plain message, never a traceback
        for args in (("pipeline.py", "show", "--run", os.path.join(self.tmp, "nowhere")),
                     ("pipeline.py", "pass1", "--institute", self.inst, "--master", self.master, "--placements", self.tmp),
                     ("decide.py", "item", "--run", os.path.join(self.tmp, "nowhere"), "--id", "Q-1", "--decision", "approved", "--by", "Asha"),
                     ("decide.py", "item", "--run", run_dir, "--id", " ", "--decision", "approved", "--by", "Asha"),
                     ("decide.py", "item", "--run", run_dir, "--id", "Q-NOPE", "--decision", "approved", "--by", "Asha")):
            code, text = cli(*args)
            self.assertNotEqual(code, 0, args)
            self.assertNotIn("Traceback", text, args)

    # ---- second independent check

    def test_heading_row_far_down_the_sheet(self):
        text = "Demo Institute placement register\n" + "\n" * 58 + "Stream Name,Firm,Amount\nCSE,Northwind Systems,6.5\n"
        res = self.start([self.write("deep_2022-23.csv", text)])
        # one title cell, blank rows, then an all-text row with numbers under it: the heading by its shape
        self.assertNotIn("header_row", self.fields(res))
        self.assertEqual(sorted(i["raw_value"] for i in self.layout_items(res)), ["Amount", "Firm"])
        self.assertIn("Row 60", " ".join(x[3] for x in res.run.summary if x[1] == "Heading row by shape"))

    def test_wide_sheet_with_single_year_headings_is_asked(self):
        path = self.write("wide.csv", "Company,Branch,2021,2022,2023\nNorthwind Systems,Civil Engineering,5.5,6.5,7.25\n")
        res = self.start([path])
        self.assertTrue(self.layout_items(res))                        # never skipped silently
        self.assertEqual(res.placements, [])
        seen = set()
        for _ in range(4):
            for i in self.layout_items(res):
                seen.add(i["field"])
                if i["field"] == "year_meaning":
                    self.decide(i, "changed", "start")
                else:
                    self.decide(i, "approved")
            res = self.again()
        self.assertIn("table_shape", seen)
        self.assertIn("year_meaning", seen)
        self.assertEqual(sorted((r["graduating_year"], r["pay_lpa"]) for r in res.placements), [(2022, 5.5), (2023, 6.5), (2024, 7.25)])

    def test_footer_word_with_a_hyphen_or_alone_as_the_company(self):
        for last in ("Total-Tech Solutions,Civil Engineering,7", "Total,Civil Engineering,7"):
            path = self.write("foot2_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n" + last + "\n")
            res = self.start([path])
            self.assertEqual(res.counts["placements"]["records"], 2, last)
            self.assertEqual([h["hold_reason"] for h in res.pending_held], ["not_data_unclear"], last)

    def test_range_answer_applies_to_spaced_ranges(self):
        path = self.write("ranges_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,6 - 8\n"
                                                            "B.Tech,Civil Engineering,Globex Engineering,5 to 7\n")
        res = self.start([path])
        self.decide([i for i in res.pending_items if i["field"] == "pay_range"][0], "changed", "lower")
        res = self.again()
        self.assertEqual((sorted(r["pay_lpa"] for r in res.placements), res.pending_held), ([5, 6], []))

    def test_alumni_copies_that_differ_by_punctuation_are_a_conflict(self):
        path = self.write("alumni.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                        "u-1,MBA,2020,Northwind Systems,C++ Developer\n"
                                        "u-1,MBA,2020,Northwind Systems,C# Developer\n"
                                        "u-2,MBA,2020,Northwind Systems,Analyst\n"
                                        "u-2,MBA,2020,northwind  systems,ANALYST\n")
        res = self.start([], [path])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["duplicate_id_conflict"] * 2)
        self.assertEqual(res.counts["alumni"]["merged"], 1)            # case and spaces only: one alumnus

    def test_the_common_spelling_becomes_the_company(self):
        rows = "B.Tech,Civil Engineering,Acme-Corp,6\n" + "B.Tech,Civil Engineering,Acme Corp,5\n" * 4
        res = self.start([self.write("common_2022-23.csv", self.HEAD + rows)])
        self.assertEqual([r["company"] for r in Master(self.master).t["companies"]], ["Acme Corp"])
        self.assertEqual([i["raw_value"] for i in res.pending_items if i["field"] == "company"], ["Acme-Corp"])

    def test_who_counts_as_an_ai(self):
        for by in ("ai", "Claude", "ClaudeAI", "chatgpt", "Copilot", "the AI assistant", "AI agent 2", "gpt4", "GPT-4o",
                   "ClaudeCode", "GitHub Copilot", "Claude Opus", "Sonnet", "OpenAI", "Codex",
                   "Grok", "Grok 4", "xAI", "xAI Grok", "Claude Fable", "Fable", "Gemini CLI"):
            self.assertTrue(decide.is_ai(by), by)
        for by in ("Asha", "Claude Monet", "Ai Tanaka", "Aiden Abbot"):
            self.assertFalse(decide.is_ai(by), by)
        res = self.start(["s08_unused_column.xlsx"])
        item = self.layout_items(res)[0]
        self.decide(item, "changed", "unused")
        with self.assertRaises(decide.DecisionError):
            decide.undo(self.run_dir, [item["queue_id"]], "ai")

    def test_two_runs_in_the_same_minute_get_two_folders(self):
        now = datetime.datetime(2026, 1, 1, 9, 0)
        a = pipeline.pass1(self.master, self.inst, [sample("s01_title_rows.xlsx")], [], os.path.join(self.tmp, "out"), now=now)[0]
        b = pipeline.pass1(self.master, self.inst, [sample("s06_year_in_sheet_name.xlsx")], [], os.path.join(self.tmp, "out"), now=now)[0]
        self.assertNotEqual(a, b)

    def test_held_value_without_a_value_is_refused(self):
        res = self.start([self.write("held_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,,5\n")])
        with self.assertRaises(decide.DecisionError):
            decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "changed", "company=", "Asha", kind="held")

    # ---- third independent check

    def test_first_data_row_is_never_part_of_the_heading(self):
        path = self.write("one_known_2022-23.csv", "Company,Wing,Location,Offer,Remarks\n"
                                                   "Borealis Labs,Civil Engineering,Pune,6.5,\n"
                                                   "Northwind Systems,Civil Engineering,Pune,5,ok\n"
                                                   "Globex Engineering,Civil Engineering,Pune,4,ok\n")
        res = self.start([path])
        # row 1 is the heading by its shape (all text, numbers under "Offer"): row 1 alone, never joined with row 2
        self.assertNotIn("header_row", self.fields(res))
        self.assertTrue(all(">" not in r["raw_header"] for r in res.run.mapping))
        rows ={x[1]: x[2] for x in res.run.summary if x[1] in ("Data rows", "Non-data rows")}
        self.assertEqual(rows, {"Data rows": 3, "Non-data rows": 1})

    def test_summary_rows_after_the_data_never_become_placements(self):
        path = self.write("stats_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n"
                                               "Globex Engineering,Civil Engineering,7\nTotal,,13.5\nAverage,,6.75\nHighest,,7\n")
        res = self.start([path])
        self.assertEqual(res.counts["placements"]["records"], 2)
        self.assertIn("footer rows 4, 5, 6", self.notes(res))
        self.assertEqual([r["company"] for r in Master(self.master).t["companies"]], ["Globex Engineering", "Northwind Systems"])
        # a footer-like row with data after it is held, never a silent record
        path = self.write("mid_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n"
                                             "Total,,6.5\nGlobex Engineering,Civil Engineering,7\n")
        res = self.start([path])
        self.assertEqual(len(res.placements), 2)
        self.assertEqual(len(res.pending_held), 1)

    def test_a_record_id_is_never_given_out_twice(self):
        path = self.write("alumni.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                        "id-1,MBA,2020,Northwind Systems,Analyst\n"
                                        "id-1,MBA,2020,Globex Engineering,Manager\n"
                                        "id-3,MBA,2020,Northwind Systems,Analyst\n"
                                        ",MBA,2020,Northwind Systems,Analyst\n")
        res = self.start([], [path])
        by_reason = {}
        for h in res.pending_held:
            by_reason.setdefault(h["hold_reason"], []).append(h["held_id"])
        for hid in by_reason["duplicate_id_conflict"]:                  # "changed" on both copies, same ID kept
            decide.record(self.run_dir, [hid], "changed", "designation=Analyst", "Asha", kind="held")
        decide.record(self.run_dir, by_reason["record_id_missing"], "changed", "record_id=id-3", "Asha", kind="held")
        res = self.again()
        self.assertEqual(len(res.pending_held), 3)                      # none of the three was accepted
        ids = [a["uuid"] for a in res.alumni]
        self.assertEqual(len(ids), len(set(ids)))
        decide.record(self.run_dir, by_reason["record_id_missing"], "changed", "record_id=id-4", "Asha", kind="held")
        decide.record(self.run_dir, by_reason["duplicate_id_conflict"][:1], "rejected", None, "Asha", kind="held")
        res = self.sit(self.again(), held=None)
        self.assertEqual(res.pending_held, [])
        ids = sorted(a["uuid"] for a in res.alumni)
        self.assertEqual(ids, ["id-%d" % n for n in (1, 3, 4)])

    def test_held_row_year_is_the_graduating_year_as_given(self):
        path = self.write("Placements 2023.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,Not disclosed\n")
        res = self.start([path])
        self.decide(self.layout_items(res)[0], "changed", "start")      # the sheet's year means 2024
        res = self.again()
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "changed", "pay=6;year=2023", "Asha", kind="held")
        self.assertEqual([(r["graduating_year"], r["pay_lpa"]) for r in self.again().placements], [(2023, 6)])

    def test_two_years_that_are_not_one_session_are_not_a_year(self):
        path = self.write("Batch 2019-21.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,6\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_missing"])

    # ---- fourth independent check

    def test_counts_typed_as_text_are_still_counts(self):
        make_samples.xlsx("wide_text.xlsx", [("Offers", [["Company", "Branch", "2021-22", "2022-23"],
                                                         ["Northwind Systems", "Civil Engineering", "12", "15"]],
                                              {"header": False})], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "wide_text.xlsx")])
        item = [i for i in res.pending_items if i["field"] == "table_shape"][0]
        self.assertEqual(item["suggestion"], "")                        # whole numbers: nothing is suggested
        with self.assertRaises(decide.DecisionError):
            self.decide(item, "approved")                               # so there is nothing to approve
        self.decide(item, "changed", "wide_counts_expand")
        res = self.again()
        self.assertEqual(len(res.placements) + res.counts["placements"]["waiting"], 27)

    def test_a_shape_that_was_not_offered_is_refused(self):
        res = self.start([self.write("wide2.csv", "Company,Branch,2021-22,2022-23\nNorthwind Systems,Civil Engineering,5.5,6.5\n")])
        item = [i for i in res.pending_items if i["field"] == "table_shape"][0]
        with self.assertRaises(decide.DecisionError):
            self.decide(item, "changed", "wide_by_company")

    def test_a_data_row_holding_a_heading_word_stays_data(self):
        path = self.write("word_2022-23.csv", "Company,Branch,Package (LPA)\nEmployer,Civil Engineering,\n"
                                              "Recruiter,Civil Engineering,6\nNorthwind Systems,Civil Engineering,5\n")
        res = self.start([path])
        rows = {x[1]: x[2] for x in res.run.summary if x[1] in ("Data rows", "Non-data rows")}
        self.assertEqual(rows, {"Data rows": 3, "Non-data rows": 1})
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["pay_unreadable"])   # visible, not swallowed
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [5, 6])

    def merged_heading(self):
        make_samples.xlsx("merged.xlsx", [("2022-23", [["Hiring partner", None, "Offer"], ["Company", "Wing", "Amount"],
                                                       ["Northwind Systems", "Civil Engineering", 6.5],
                                                       ["Globex Engineering", "Civil Engineering", 5]],
                                           {"header": False, "merges": [(0, 0, 0, 1)]})], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "merged.xlsx")])
        item = self.layout_items(res)[0]
        self.assertEqual((item["field"], item["suggestion"]), ("header_row", "rows 1-2"))
        self.assertTrue(item["options"].startswith("rows 1-2 / row 1 / "), item["options"])
        return item

    def test_two_row_heading_can_be_chosen_as_two_rows(self):
        self.decide(self.merged_heading(), "approved")
        res = self.again()
        self.assertIn("heading rows 1-2", self.notes(res))
        self.assertIn("Hiring partner > Company", self.mapping(res))

    def test_two_row_heading_can_be_chosen_as_its_first_row_alone(self):
        item = self.merged_heading()
        with self.assertRaises(decide.DecisionError):
            self.decide(item, "changed", "rows 2-3")                    # a pair the tool did not offer
        self.assertEqual(self.decide(item, "changed", "row 1"), [(item["queue_id"], "row 1")])
        res = self.again()
        self.assertNotIn("header_row", self.fields(res))
        self.assertIn("heading row 1", self.notes(res))
        self.assertNotIn("heading rows 1-2", self.notes(res))

    def test_a_footer_word_is_never_a_silent_placement(self):
        head = "Sr No,Company,Branch,Package (LPA)\n"
        body = "1,Northwind Systems,Civil Engineering,6.5\n2,Globex Engineering,Civil Engineering,7\n"
        res = self.start([self.write("sr_2022-23.csv", head + body + "3,Total,,13.5\n")])    # a serial number in front
        self.decide(self.layout_items(res)[0], "changed", "unused")
        res = self.again()
        self.assertEqual((res.counts["placements"]["records"], res.pending_held), (2, []))
        self.assertIn("footer rows 4", self.notes(res))
        # exactly a footer word, with other text, inside the data: held, never a company called "Average"
        res = self.start([self.write("avg_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n"
                                                        "Average,Civil Engineering,6\nGlobex Engineering,Civil Engineering,7\n"
                                                        "Total Energies,Civil Engineering,8\nBorealis Labs,Civil Engineering,4\n")])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["not_data_unclear"])
        self.assertIn("Average", res.pending_held[0]["raw_values"])
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [4, 6.5, 7, 8])       # "Total Energies" is a company
        # the footer word in the company cell, behind the program
        res = self.start([self.write("prog_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,6.5\n"
                                                                     "B.Tech,Civil Engineering,Total,6.5\n")])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["not_data_unclear"])
        self.assertEqual(len(res.placements), 1)

    def test_small_rupee_amounts_are_asked_once_for_the_column(self):
        res = self.start([self.write("rs_2022-23.csv", "Program,Branch,Company,Package\n"
                                                       "B.Tech,Civil Engineering,Northwind Systems,Rs 45000\n"
                                                       "B.Tech,Civil Engineering,Globex Engineering,Rs. 50000\n"
                                                       "B.Tech,Civil Engineering,Borealis Labs,6.5 LPA\n")])
        units = [i for i in res.pending_items if i["field"] == "pay_unit"]
        self.assertEqual([u["rows_affected"] for u in units], [2])                   # one question, not two held rows
        self.assertEqual(res.pending_held, [])
        self.decide(units[0], "changed", "rupees_per_month")
        res = self.again()
        self.assertEqual((sorted(r["pay_lpa"] for r in res.placements), res.pending_held), ([5.4, 6, 6.5], []))

    def test_one_copy_of_a_repeated_id_given_a_new_id_frees_the_other(self):
        path = self.write("alumni.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                        "id-1,MBA,2020,Northwind Systems,Analyst\n"
                                        "id-1,MBA,2020,Globex Engineering,Manager\n")
        res = self.start([], [path])
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "changed", "record_id=id-9", "Asha", kind="held")
        res = self.again()
        self.assertEqual(res.pending_held, [])
        self.assertEqual(res.counts["alumni"]["waiting"] + len(res.alumni), 2)
        res = self.sit(res, held=None)
        self.assertEqual(sorted(a["uuid"] for a in res.alumni), ["id-%d" % n for n in (1, 9)])
        audit = {r["record_id"]: r for r in res.audit}
        self.assertEqual(audit["id-9"]["raw_company"], "Northwind Systems")       # raw values as received
        given = [c for c in res.change if c["rule"] == "value_given_in_sitting"]
        self.assertEqual([(c["column"], c["before"], c["after"], c["decided_by"]) for c in given], [("uuid", "id-1", "id-9", "Asha")])

    def test_a_typed_value_is_never_shown_as_the_raw_value(self):
        res = self.start([self.write("typed_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,,Not disclosed\n"
                                                                      "B.Tech,Civil Engineering,Globex Engineering,Not disclosed\n")])
        held = {h["hold_reason"]: h["held_id"] for h in res.pending_held}
        decide.record(self.run_dir, [held["company_missing"]], "changed", "company=Northwind Systems;pay=6", "Asha", kind="held")
        # his ruling (P35): a typed pay of 100000 or more is rupees per year, like a pay in the file
        decide.record(self.run_dir, [held["pay_unreadable"]], "changed", "pay=800000", "Asha", kind="held")
        res = self.again()
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [6, 8])
        raw = sorted((r["raw_company"], r["raw_pay"]) for r in res.audit)                                # raw_company, raw_pay
        self.assertEqual(raw, [("", "Not disclosed"), ("Globex Engineering", "Not disclosed")])
        given = sorted((c["column"], c["before"], c["after"], c["decided_by"]) for c in res.change if c["rule"] == "value_given_in_sitting")
        self.assertEqual(given, [("company", "", "Northwind Systems", "Asha"), ("pay_lpa", "Not disclosed", "6", "Asha"),
                                 ("pay_lpa", "Not disclosed", "8", "Asha")])
        self.assertFalse([c for c in res.change if c["rule"] in ("pay_text_to_number", "pay_unit_converted")])

    def test_pay_too_small_to_be_right_is_held(self):
        res = self.start([self.write("tiny_2022-23.csv", "Program,Branch,Company,Annual CTC\n"
                                                         "B.Tech,Civil Engineering,Northwind Systems,650000\n"
                                                         "B.Tech,Civil Engineering,Globex Engineering,6LPA\n"
                                                         "B.Tech,Civil Engineering,Borealis Labs,6\n")])
        unit = [i for i in res.pending_items if i["field"] == "pay_unit"][0]
        self.assertEqual(unit["rows_affected"], 1)                                   # only the bare 6
        self.decide(unit, "changed", "rupees_per_year")
        res = self.again()
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [6, 6.5])             # "6LPA" states its own unit
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["pay_unreadable"])   # 6 rupees a year
        self.assertIn("below the limit", res.pending_held[0]["suggestion"])

    # ---- fifth independent check (of the fixes above)

    def test_a_row_of_heading_words_under_a_full_heading_stays_data(self):
        path = self.write("words_2022-23.csv", "Program,Branch,Company,Package (LPA),Remarks\n"
                                               "Degree,Civil Engineering,Employer,6 LPA,\n"
                                               "B.Tech,Civil Engineering,Northwind Systems,5,ok\n")
        res = self.start([path])
        # two heading words in one row: never joined silently. The person is asked which row is the heading
        item = self.layout_items(res)[0]
        self.assertEqual((item["field"], item["options"]), ("header_row", "first / second"))
        self.decide(item, "changed", "first")
        res = self.again()
        rows = {x[1]: x[2] for x in res.run.summary if x[1] in ("Data rows", "Non-data rows")}
        self.assertEqual(rows, {"Data rows": 2, "Non-data rows": 1})
        make_samples.xlsx("merged_word.xlsx", [("2022-23", [["Program", "Branch", "Company", None, "Package (LPA)"],
                                                            ["B.Tech", "Civil Engineering", "Employer", "x", "6 LPA"],
                                                            ["B.Tech", "Civil Engineering", "Northwind Systems", "y", 5]],
                                                {"header": False, "merges": [(0, 2, 0, 3)]})], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "merged_word.xlsx")])
        self.assertIn("heading row 1", self.notes(res))
        self.assertNotIn("heading rows 1-2", self.notes(res))

    def test_two_row_answer_in_other_spellings(self):
        for text in ("rows 1\u20132", "rows 1,2", "1 and 2"):
            self.minute += 1
            item = self.merged_heading()
            self.assertEqual(self.decide(item, "changed", text), [(item["queue_id"], "rows 1-2")], text)
            decide.undo(self.run_dir, [item["queue_id"]], "Asha")

    def test_rupee_amounts_glued_or_with_a_slash_dash_are_asked_once(self):
        for a, b in (("Rs45000", "Rs50000"), ('"45,000/-"', '"50,000/-"')):
            res = self.start([self.write("glue_2022-23.csv", "Program,Branch,Company,Package\n"
                                         "B.Tech,Civil Engineering,Northwind Systems,%s\n"
                                         "B.Tech,Civil Engineering,Globex Engineering,%s\n" % (a, b))])
            units = [i for i in res.pending_items if i["field"] == "pay_unit"]
            self.assertEqual(([u["rows_affected"] for u in units], res.pending_held), ([2], []), a)
            self.decide(units[0], "changed", "rupees_per_month")
            self.assertEqual(sorted(r["pay_lpa"] for r in self.again().placements), [5.4, 6], a)
            decide.undo(self.run_dir, [units[0]["queue_id"]], "Asha")

    def test_the_pay_unit_question_names_the_large_values_it_covers(self):
        res = self.start([self.write("mix_2022-23.csv", "Program,Branch,Company,Package\n"
                                     "B.Tech,Civil Engineering,Northwind Systems,Rs 45000\n"
                                     "B.Tech,Civil Engineering,Globex Engineering,Rs 800000\n")])
        unit = [i for i in res.pending_items if i["field"] == "pay_unit"][0]
        self.assertIn("Rs 800000", unit["suggestion_reason"])

    def test_typed_alumni_values_are_logged_with_their_final_value(self):
        path = self.write("alumni.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                        ",MBA,twenty,Northwind Systems,Analyst\n"
                                        "id-2,MBA,2020,Northwind Systems,Analyst\n")
        res = self.start([], [path])
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "changed",
                      "record_id=id-7;batch=2021-22;company= NORTHWIND   systems", "Asha", kind="held")
        res = self.sit(self.again(), held=None)
        given = sorted((c["column"], c["before"], c["after"]) for c in res.change if c["rule"] == "value_given_in_sitting")
        self.assertEqual(given, [("company", "Northwind Systems", "Northwind Systems"),
                                 ("graduating_year", "twenty", "2022"), ("uuid", "", "id-7")])
        self.assertEqual([r["raw_batch"] for r in res.audit if r["record_id"].endswith("id-7")], ["twenty"])    # raw batch as received

    # ---- sixth independent check

    def test_a_data_row_is_not_a_second_heading_row(self):
        # heading words that sit under field names are values; a cell starting with a number is data
        res = self.start([self.write("swallow_2022-23.csv", "Branch,Company,Package (LPA),Remarks\n"
                                                            "Degree,Employer,6 LPA,\n"
                                                            "Civil Engineering,Northwind Systems,5,ok\n")])
        self.assertNotIn("heading rows 1-2", self.notes(res))
        item = self.layout_items(res)[0]                                # never joined silently: asked
        self.assertEqual((item["field"], item["options"]), ("header_row", "first / second"))
        self.decide(item, "changed", "first")
        res = self.again()
        rows = {x[1]: x[2] for x in res.run.summary if x[1] in ("Data rows", "Non-data rows")}
        self.assertEqual(rows, {"Data rows": 2, "Non-data rows": 1})
        make_samples.xlsx("swallow2.xlsx", [("2022-23", [["Company", None, "Offer"], ["Stream", "Pune", "6 LPA"],
                                                         ["Northwind Systems", "Pune", "5 LPA"]],
                                             {"header": False, "merges": [(0, 0, 0, 1)]})], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "swallow2.xlsx")])
        self.assertNotIn("heading rows 1-2", self.notes(res))
        self.assertEqual(res.placements, [])
        # a real two-row heading without merged cells still joins
        make_samples.xlsx("real2.xlsx", [("2022-23", [["Program", "Branch", "Placement", None],
                                                      [None, None, "Company", "Package (LPA)"],
                                                      ["B.Tech", "Civil Engineering", "Northwind Systems", 5]],
                                          {"header": False})], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "real2.xlsx")])
        self.assertIn("heading rows 1-2", self.notes(res))
        self.assertEqual(len(res.placements) + res.counts["placements"]["waiting"], 1)

    def test_a_heading_row_answer_is_read_whole_or_refused(self):
        item = self.merged_heading()
        for text in ("skip row 1, the heading is row 2", "2 rows", "top 2 rows", "1st and 2nd", "rows 2-1", "row 99", "the first"):
            with self.assertRaises(decide.DecisionError, msg=text):
                self.decide(item, "changed", text)
        for text in ("ROWS 1 AND 2", "rows 1 2", "Rows 1 To 2", "row 1 and row 2", "rows 1;2"):
            self.assertEqual(self.decide(item, "changed", text), [(item["queue_id"], "rows 1-2")], text)
        self.assertEqual(self.decide(item, "changed", "Row 1"), [(item["queue_id"], "row 1")])
        self.assertEqual(self.decide(item, "changed", "skip (not data)"), [(item["queue_id"], "skip")])


# ============================================================ rules in isolation

class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Master(TEST_MASTER)

    def test_branch_names_are_standard(self):
        # his ruling (P59): one standard Indian name per branch; raw spellings are aliases of it
        cse = "Computer Science and Engineering"
        for raw, std in (("Computer Science & Engineering", cse), ("Computer Science Engineering", cse),
                         ("Computer Science", "Computer Science"),
                         ("Electronics & Communication Engineering", "Electronics and Communication Engineering"),
                         ("Electrical & Electronics Engineering", "Electrical and Electronics Engineering"),
                         ("Electrical Engineering", "Electrical Engineering"), ("Mechanical", "Mechanical Engineering"),
                         ("Artificial Intelligence & Data Science", "Artificial Intelligence and Data Science")):
            self.assertEqual(self.m.branch_lookup(master_norm(raw), "")["branch"], std, raw)
        names = {r["branch"] for r in self.m.t["branches"]}
        self.assertNotIn("Computer Science Engineering", names)
        # fix F11: no general row merges Computer Engineering into CSE; each institute is asked in its own sitting
        self.assertIsNone(self.m.branch_lookup(master_norm("Computer Engineering"), ""))
        self.assertNotIn("Computer Engineering", names)

    def test_founder_titles(self):
        # his ruling (P46): Founder family = Founder, Co-founder, Owner, Business Owner, Proprietor, Entrepreneur
        for t in ("Founder", "Co-Founder", "Owner", "Business Owner", "Founder & CEO", "CEO and Co-founder",
                  "Co-Founder and Chief Growth Officer", "Owner / Director", "Proprietor", "Entrepreneur"):
            self.assertTrue(clean.is_founder(self.m, t), t)
        for t in ("CEO", "Chief Executive Officer", "Business Analyst", "Senior Business Analyst", "Product Owner",
                  "Process Owner", "Solution Owner", "Software Engineer", "Business", "Business Head", ""):
            self.assertFalse(clean.is_founder(self.m, t), t)
        # not a founder title but a founder-like word: the role question says so (asked once, saved in roles)
        for t in ("Business", "Founder's Office Associate", "Business Head", "Store Owner Associate"):
            self.assertTrue(clean.founder_like(self.m, t), t)
        for t in ("Product Owner", "Business Analyst", "Founder", "Software Engineer", ""):
            self.assertFalse(clean.founder_like(self.m, t), t)

    def test_pay(self):
        p = clean.parse_pay
        self.assertEqual(p(6.5, "lpa", "")[0], 6.5)
        self.assertEqual(p(650000, "rupees_per_year", "")[0], 6.5)
        self.assertEqual(p(45000, "rupees_per_month", "")[0], 5.4)
        self.assertEqual(p("6.5 LPA", "per_cell", "")[0], 6.5)
        self.assertEqual(p("Rs. 6,50,000 per annum", "per_cell", "")[0], 6.5)
        self.assertIsNone(p("Not disclosed", "lpa", "")[0])
        self.assertIsNone(p(None, "lpa", "")[0])
        self.assertIsNone(p("6-8", "lpa", "")[0])              # a range is held unless a person set a rule
        self.assertEqual(p("6-8", "lpa", "middle")[0], 7)
        # fixed rule: 100000 or more can only be rupees per year, whatever the heading says
        self.assertEqual(p(650000, "per_cell", "")[0], 6.5)
        self.assertEqual(p(650000, "lpa", "")[0], 6.5)
        self.assertEqual(p("8,00,000", "lpa", "")[0], 8)
        self.assertEqual(p(100000, None, "")[0], 1)
        self.assertIn("fixed rule", p(650000, "lpa", "")[1])
        self.assertEqual(p(150000, "rupees_per_month", "")[0], 18)   # a stated monthly unit is kept
        # below 100000 size decides nothing
        self.assertIsNone(p(45000, "per_cell", "")[0])
        self.assertIsNone(p(99999, None, "")[0])
        self.assertIsNone(p(45000, "lpa", "")[0])              # too large for LPA, too small for rupees: held
        self.assertIsNone(p(250, "lpa", "")[0])
        self.assertEqual(p(150, "lpa", "")[0], 150)
        self.assertEqual(p(250, "lpa", "", lpa_max=float("inf"))[0], 250)   # a person typed it
        self.assertIsNone(p(50000000, "rupees_per_year", "")[0])            # 500 LPA: a person confirms
        self.assertIsNone(p("5,6", "lpa", "")[0])              # not one number
        self.assertIsNone(p("-5", "lpa", "")[0])               # a minus sign is never dropped
        self.assertIsNone(p(-5, "lpa", "")[0])
        self.assertIsNone(p(",", "lpa", "")[0])
        self.assertEqual(p("6,50,000", "rupees_per_year", "")[0], 6.5)
        self.assertEqual(p("650,000", "rupees_per_year", "")[0], 6.5)
        for bad in ("5,60", "12,50", "~6", "6+", "6?", "(6)", "6%", ">6", "≥6", "≈6", "±6", "−6", "–6", "$6",
                    "6 lakhs per month"):
            self.assertIsNone(p(bad, "lpa", "")[0], bad)
        self.assertEqual(p("6 - 8", "lpa", "lower")[0], 6)
        self.assertEqual(p("6 to 8 LPA", "lpa", "upper")[0], 8)
        # a unit glued to the number is still the cell's unit, whatever the column says
        self.assertEqual(p("6LPA", "rupees_per_year", "")[0], 6)
        self.assertEqual(p("6lakhs", "per_cell", "")[0], 6)
        self.assertEqual(p("6 L", "rupees_per_year", "")[0], 6)
        self.assertEqual(p("Rs.45000pm", "per_cell", "")[0], 5.4)
        # a lone L is lakh only straight after a number; lakh per month is never one number
        for bad in ("1.2 L per month", "2 L pm", "0.6L/month", "1.2 lakh per month"):
            self.assertIsNone(p(bad, "per_cell", "")[0], bad)
        from layout import pay_unit_from_text as unit
        self.assertEqual([unit(t) for t in ("Size L", "L1", "L&T 6", "6 L", "6L", "45,000/- per annum")],
                         [None, None, None, "lpa", "lpa", "rupees_per_year"])
        self.assertIn("below the limit", p(4, "rupees_per_year", "", lpa_min=0.5)[2])
        # a cell is read only as [rupee word] number [to number] [unit words]; anything else is held
        for bad in (".5", ".75 LPA", "L1", "6 L p m", "1.2 L p. m.", "1.2 lakh p/m", "6 L/m", "6 USD", "6k", "5 6"):
            self.assertIsNone(p(bad, "lpa", "")[0], bad)
        for bad in ("40-50k", "1-1.5 Cr", "6-8 USD", "2-3 years"):
            self.assertIsNone(p(bad, "lpa", "middle")[0], bad)
        self.assertEqual(p("Rs.5 lakh", "per_cell", "")[0], 5)
        self.assertEqual(p("45000/m", "per_cell", "")[0], 5.4)
        # "per annum" in the cell wins over a monthly column; rupees written under an LPA column are held
        self.assertEqual(p("600000 per annum", "rupees_per_month", "")[0], 6)
        self.assertEqual(p("95000 pa", "rupees_per_month", "")[0], 0.95)
        self.assertEqual(p("6.5 per annum", "lpa", "")[0], 6.5)
        for bad in ("Rs 150", "Rs. 45.000", "45,000/-"):
            self.assertIn("written in rupees", p(bad, "lpa", "")[2], bad)
        self.assertEqual(p("Rs 6.5 lakh", "lpa", "")[0], 6.5)
        self.assertEqual(p("INR 800000", "lpa", "")[0], 8)
        # zero never leaves, also when it only becomes zero by rounding; with a lower limit a tiny pay is held
        self.assertIsNone(p(0.00001, "lpa", "")[0])
        self.assertIsNone(p(4, "rupees_per_year", "")[0])
        self.assertIsNone(p(6, "rupees_per_year", "", lpa_min=0.5)[0])
        self.assertEqual(p(0.6, "lpa", "", lpa_min=0.5)[0], 0.6)
        self.assertEqual(p(0.2, "lpa", "", lpa_min=0)[0], 0.2)              # a person typed it
        # a range is sized by its lower end, the same for every range rule
        for rule in ("lower", "middle", "upper"):
            self.assertIsNone(p("50000-150000", "per_cell", rule)[0], rule)
            self.assertIsNone(p("50000-150000", "lpa", rule)[0], rule)
        self.assertEqual(p("50000-150000", "rupees_per_month", "middle")[0], 12)
        self.assertEqual(p("600000-800000", "lpa", "middle")[0], 7)

    def test_seniority_is_not_read_from_owner_or_founder_words(self):
        s = lambda t: clean.seniority(self.m, t)               # noqa: E731
        for t in ("Product Owner", "Founder", "Co-Founder", "Owner", "Software Engineer"):
            self.assertEqual(s(t), "", t)
        self.assertEqual(s("Senior Product Owner"), "Senior")

    def test_company_cell(self):
        c = lambda t: clean.read_company_cell(self.m, t)       # noqa: E731
        self.assertEqual(c("Acme (P)")["tag"], "P")
        self.assertEqual(c("Acme (I + PPO)")["status"], "ok")
        self.assertEqual(c("Acme (I)")["status"], "review")
        self.assertEqual(c("Acme Software (I) Pvt. Ltd.")["status"], "review")
        self.assertEqual(c("Acme (P) Ltd")["status"], "review")           # inside the name: may mean Private
        self.assertEqual(c("Acme (Internship)")["status"], "out_of_scope")
        self.assertEqual(c("Acme (P); Globex (PPO)")["status"], "two_companies")
        self.assertEqual(c("Acme Castings / Globex Engineering")["status"], "two_companies")
        self.assertEqual(c("Acme A/S")["status"], "ok")                   # a slash inside a name is not two companies
        self.assertEqual(c("NA")["status"], "missing")
        self.assertEqual(c("Acme (Unit 2)")["status"], "review")

    def test_master_is_not_prefilled_with_institute_data(self):
        for name in ("institutes", "companies", "company_aliases", "roles", "layouts", "layout_answers", "held_decisions"):
            self.assertEqual(self.m.t[name], [], name)
        self.assertFalse([r for r in self.m.t["branches"] if r["institute_id"]])
        self.assertFalse([r for r in self.m.t["column_aliases"] if r["institute_id"]])


# ============================================================ seventh independent check (before the first real run)

class Check7(Base):
    """One test per open issue of the seventh check. `p` reads a cell under an LPA column with the usual limits."""

    @staticmethod
    def p(value, unit="lpa", rule=""):
        return clean.parse_pay(value, unit, rule, lpa_min=0.5)

    def held(self, value, unit="lpa", rule=""):
        lpa, _, problem = self.p(value, unit, rule)
        self.assertIsNone(lpa, value)
        self.assertTrue(problem, value)
        return problem

    def test_issue1_a_length_of_time_is_not_a_pay(self):
        self.held("1 year")
        self.held("2 years")
        self.held("6 month")
        for rule in ("lower", "upper", "middle"):
            self.held("1-2 year", rule=rule)
        self.assertEqual(self.p("6 per annum")[0], 6)             # "per annum" is still a unit
        self.assertEqual(self.p("600000 a year", "per_cell")[0], 6)

    def test_issue1_a_dangling_dash_is_not_dropped(self):
        self.held("6 -")
        self.held("6-")
        self.held("6 - LPA")
        self.assertEqual(self.p("45,000/-", "rupees_per_month")[0], 5.4)   # "/-" is the rupee mark, not a dash

    def test_issue1_a_date_is_not_a_pay_range(self):
        for rule in ("lower", "upper", "middle"):
            self.assertIn("date or a year", self.held("12-2023", rule=rule))
        self.assertEqual(self.p("15000-25000", "rupees_per_month", "lower")[0], 1.8)  # a real rupee range still reads

    def test_issue1_a_letter_after_the_number_is_not_dropped(self):
        for bad in ("6a", "6 p", "6 a", "6 m", "6 per"):
            self.held(bad)
        self.assertEqual(self.p("6 p.a.")[0], 6)
        self.assertEqual(self.p("45000 p.m.", "per_cell")[0], 5.4)

    def test_issue2_held_for_the_true_reason_not_the_lower_limit(self):
        self.assertIn("too small to be a salary", self.held("Rs 6.5 per annum"))
        for bad in ("6 month", "10 a.m.", "6.50,000"):
            self.assertIn("cannot be read as one number", self.held(bad), bad)
        # the same cells are held when there is no lower limit at all
        for bad in ("Rs 6.5 per annum", "6 month", "10 a.m.", "6.50,000"):
            self.assertIsNone(clean.parse_pay(bad, "lpa", "", lpa_min=0)[0], bad)
        self.assertEqual(self.p("Rs.6,50,000", "per_cell")[0], 6.5)           # "Rs." before the digits is not a decimal point
        self.assertEqual(self.p("Rs.6,50,000 per annum", "per_cell")[0], 6.5)

    def test_issue3_a_pay_cell_with_no_number_never_crashes(self):
        for empty in (float("nan"), float("inf"), float("-inf")):
            self.assertIn("not a number", self.held(empty))
        for text in ("NA", "-", "--", "Not disclosed", "TBD", "as per norms", "#VALUE!", "LPA", "Rs.", "/-", " ", ""):
            for unit in ("lpa", "per_cell", "rupees_per_year", "rupees_per_month", None):
                self.held(text, unit)
        # in a file: the row is held for a person, the run goes on
        res = self.start([self.write("nopay_2022-23.csv", "Program,Branch,Company,Package (LPA)\n"
                                     "B.Tech,Civil Engineering,Northwind Systems,Not disclosed\n"
                                     "B.Tech,Civil Engineering,Globex Engineering,1 year\n"
                                     "B.Tech,Civil Engineering,Initrode Analytics,6 -\n"
                                     "B.Tech,Civil Engineering,Bluepeak Motors,5\n")])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["pay_unreadable"] * 3)
        self.assertEqual(res.counts["placements"]["records"], 4)

    def test_issue4_ordinary_spellings_are_read(self):
        self.assertEqual(self.p("CTC 6.5 LPA", "per_cell")[0], 6.5)
        self.assertEqual(self.p("CTC: 6.5 LPA", "per_cell")[0], 6.5)
        self.held("Rs 6-8 LPA")                                   # a range: held until a person sets the rule
        self.assertEqual(self.p("Rs 6-8 LPA", "per_cell", "lower")[0], 6)
        self.assertEqual(self.p("6 LPA - 8 LPA", "per_cell", "upper")[0], 8)
        self.assertEqual(self.p("6 lakh to 8 lakh", "per_cell", "middle")[0], 7)
        self.held("6 USD - 8 USD", rule="middle")
        # the range question is raised for these spellings too
        res = self.start([self.write("spell_2022-23.csv", "Program,Branch,Company,Package\n"
                                     "B.Tech,Civil Engineering,Northwind Systems,Rs 6-8 LPA\n"
                                     "B.Tech,Civil Engineering,Globex Engineering,6 LPA - 8 LPA\n"
                                     "B.Tech,Civil Engineering,Initrode Analytics,CTC 6.5 LPA\n")])
        item = [i for i in res.pending_items if i["field"] == "pay_range"][0]
        self.assertEqual(item["rows_affected"], 2)
        self.decide(item, "changed", "lower")
        res = self.sit(self.again(), held=None)
        self.assertEqual(sorted(r["pay_lpa"] for r in res.placements), [6, 6, 6.5])

    def test_issue5_an_unsure_two_row_heading_is_asked_not_joined(self):
        res = self.start(["s15_two_row_ambiguous.xlsx"])
        self.assertNotIn("heading rows 1-2", self.notes(res))
        self.assertEqual(res.counts["placements"]["records"], 0)            # nothing is read before the answer
        item = self.layout_items(res)[0]
        self.assertEqual((item["field"], item["suggestion"]), ("header_row", "rows 1-2"))
        self.assertTrue(item["options"].startswith("rows 1-2 / row 1 / "), item["options"])
        self.assertIn("may be the first data row", item["suggestion_reason"])
        # answer 1: the first row alone. Row 2 is then data, and is not lost
        self.decide(item, "changed", "row 1")
        res = self.again()
        self.assertIn("heading row 1", self.notes(res))
        rows = {x[1]: x[2] for x in res.run.summary if x[1] in ("Data rows", "Non-data rows")}
        self.assertEqual(rows, {"Data rows": 3, "Non-data rows": 1})
        # answer 2: both rows. Remembered, so the same file is not asked again
        decide.undo(self.run_dir, [item["queue_id"]], "Asha")
        res = self.again()
        self.decide(self.layout_items(res)[0], "changed", "rows 1-2")
        res = self.again()
        self.assertIn("heading rows 1-2", self.notes(res))
        self.assertFalse([i for i in self.layout_items(res) if i["field"] == "header_row"])
        res = self.start(["s15_two_row_ambiguous.xlsx"])
        self.assertFalse([i for i in self.layout_items(res) if i["field"] == "header_row"])

    def test_issue5_a_clear_two_row_heading_still_joins_without_a_question(self):
        res = self.start(["s02_two_row_header.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        self.assertIn("heading rows 1-2", self.notes(res))

    def test_issue6_a_heading_row_answer_is_read_whole_or_refused(self):
        res = self.start(["s15_two_row_ambiguous.xlsx"])
        item = self.layout_items(res)[0]
        for text in ("2 rows", "top 2 rows", "rows 2-1", "row 99", "the first", "row 1 or 2", "1.5", "rows 1-3"):
            with self.assertRaises(decide.DecisionError, msg=text):
                self.decide(item, "changed", text)
        self.assertEqual(self.decide(item, "changed", "ROWS 1 AND 2"), [(item["queue_id"], "rows 1-2")])


# ============================================================ ready for the first real-data test

class Overlap(Base):
    """One graduating year in two files or sheets: the tool stops and a person says keep both, keep one or merge."""
    FILES = ["s16a_same_year.xlsx", "s16b_same_year.xlsx"]
    A, B = "s16a_same_year.xlsx > 2022-23", "s16b_same_year.xlsx > 2022-23"

    def ask(self):
        res = self.start(self.FILES)
        items = [i for i in res.pending_items if i["field"] == "year_overlap"]
        self.assertEqual(len(items), 1)
        return res, items[0]

    def balance(self):
        rows = sheet(self.ops, "row_balance")
        self.assertEqual({r["check"] for r in rows}, {"OK"})
        return {r["source_file"]: r for r in rows}

    def test_two_files_for_one_year_stop_before_merging(self):
        res, item = self.ask()
        self.assertEqual(item["rows_affected"], 8)
        self.assertEqual(item["options"], "keep_both | merge | keep_one: %s | keep_one: %s" % (self.A, self.B))
        self.assertEqual(item["suggestion"], "")                       # the tool proposes nothing
        self.assertEqual((res.placements, res.counts["placements"]["waiting"]), ([], 8))
        upload, _ = pipeline.pass2(self.run_dir)
        self.assertIsNone(upload)                                      # nothing reaches the upload before the answer
        for bad in ("both", "keep_one", "keep_one: other.xlsx > 2022-23", "yes"):
            with self.assertRaises(decide.DecisionError, msg=bad):
                self.decide(item, "changed", bad)
        with self.assertRaises(decide.DecisionError):
            self.decide(item, "approved")                              # there is no suggestion to approve
        with self.assertRaises(decide.DecisionError):
            self.decide(item, "changed", "merge", by="ai", reason="looks like a re-send")

    def test_keep_both_counts_every_row(self):
        res, item = self.ask()
        self.decide(item, "changed", "keep_both")
        res = self.again()
        self.assertEqual(len(res.placements), 8)
        self.assertEqual(res.counts["placements"]["left_out"], 0)
        self.assertNotIn("year_overlap", self.fields(res))             # asked once
        self.assertEqual(self.balance()["ALL FILES"]["rows_out"], 8)
        self.assertIn("Decision: keep_both (Asha)", self.notes(res))

    def test_keep_one_leaves_the_other_file_out_and_says_so(self):
        res, item = self.ask()
        self.decide(item, "changed", "keep_one: " + self.A)
        res = self.again()
        self.assertEqual(len(res.placements), 4)
        left = [h for h in res.held if h["hold_reason"] == "overlap_left_out"]
        self.assertEqual(({h["source_file"] for h in left}, len(left)), ({"s16b_same_year.xlsx"}, 4))
        self.assertEqual(res.pending_held, [])                         # left out by a decision: not pending
        b = self.balance()
        self.assertEqual((b["s16a_same_year.xlsx"]["rows_out"], b["s16b_same_year.xlsx"]["left_out_overlap"]), (4, 4))
        res = self.sit(res)
        upload, res = pipeline.pass2(self.run_dir)
        self.assertEqual(len(sheet(upload, "placements_clean")), 4)

    def test_merge_counts_a_record_in_both_files_once(self):
        res, item = self.ask()
        self.decide(item, "changed", "merge")
        res = self.again()
        # 16a: Northwind twice, Globex, Bluepeak. 16b: Northwind and Globex again, plus two new records
        self.assertEqual(len(res.placements), 6)
        nw = Master(self.master).company_by_alias["northwindsystems"]
        self.assertEqual(len([r for r in res.placements if r["company_id"] == nw]), 2)      # the repeat inside 16a is kept
        left = [h for h in res.held if h["hold_reason"] == "overlap_left_out"]
        self.assertEqual([(h["source_file"], h["decision"], h["decided_by"]) for h in left],
                         [("s16b_same_year.xlsx", "left_out", "Asha")] * 2)
        b = self.balance()
        self.assertEqual((b["s16b_same_year.xlsx"]["rows_out"], b["s16b_same_year.xlsx"]["left_out_overlap"]), (2, 2))
        self.assertEqual(b["ALL FILES"]["records"], 8)
        # the answer can be taken back, and the question returns
        decide.undo(self.run_dir, [item["queue_id"]], "Asha")
        self.assertIn("year_overlap", self.fields(self.again()))

    def test_two_sheets_of_one_file_for_one_year_are_asked_too(self):
        head = ["Program", "Branch", "Company", "Package (LPA)"]
        make_samples.xlsx("two_sheets.xlsx", [("2022-23 A", [head, ["B.Tech", "Civil Engineering", "Northwind Systems", 6]]),
                                              ("2022-23 B", [head, ["B.Tech", "Civil Engineering", "Globex Engineering", 5]]),
                                              ("2023-24", [head, ["B.Tech", "Civil Engineering", "Globex Engineering", 5]])],
                          out=self.tmp)
        res = self.start([os.path.join(self.tmp, "two_sheets.xlsx")])
        items = [i for i in res.pending_items if i["field"] == "year_overlap"]
        self.assertEqual([i["rows_affected"] for i in items], [2])     # only 2023 is in two sheets
        self.assertEqual(len(res.placements), 1)                       # the 2024 sheet is not held up

    def test_different_years_are_never_asked(self):
        res = self.start(["demo_placements.xlsx"], ["demo_alumni.csv"])
        self.assertNotIn("year_overlap", self.fields(res))

    def test_two_input_files_with_one_name_are_refused(self):
        other = os.path.join(self.tmp, "copy")
        os.makedirs(other)
        shutil.copy(sample("s16b_same_year.xlsx"), os.path.join(other, "s16a_same_year.xlsx"))
        with self.assertRaises(SystemExit) as e:
            self.start(["s16a_same_year.xlsx", os.path.join(other, "s16a_same_year.xlsx")])
        self.assertIn("same name", str(e.exception))


class RealTestReadiness(Base):
    FILES = (["demo_placements.xlsx", "s13_report.pdf"], ["demo_alumni.csv"])
    GAPS_ANSWERED_BEFORE = False

    def full(self):
        res = self.sit(self.start(*self.FILES))
        return pipeline.pass2(self.run_dir)

    def test_every_sheet_is_balanced_and_nothing_is_lost(self):
        upload, res = self.full()
        rows = sheet(self.ops, "row_balance")
        self.assertEqual(list(rows[0]), pipeline.BALANCE_COLS)
        by = {(r["source_file"], r["source_sheet"]): r for r in rows}
        self.assertEqual(by[("s13_report.pdf", None)]["check"], "NOT READ")
        self.assertIn("PDF", by[("s13_report.pdf", None)]["note"])
        sheets = [r for r in rows if r["state"] == "mapped"]
        self.assertEqual(len(sheets), 4)                               # three placement sheets and the alumni file
        for r in sheets:
            self.assertEqual(r["check"], "OK", r)
            self.assertEqual(r["records"], r["rows_out"] + r["waiting"] + r["held"] + r["out_of_scope"]
                             + r["kept_out_by_decision"] + r["left_out_overlap"] + r["merged_repeats"], r)
        p = [r for r in sheets if r["table"] == "placements"]
        self.assertEqual(sum(r["data_rows_in"] for r in p), 113)       # 44 + 36 + 33, counted by the sample generator
        self.assertEqual(sum(r["rows_out"] for r in p), len(sheet(upload, "placements_clean")))
        self.assertEqual((sum(r["out_of_scope"] for r in p), sum(r["kept_out_by_decision"] for r in p)), (1, 1))
        total = [r for r in rows if r["source_file"] == "ALL FILES" and r["table"] == "placements"][0]
        self.assertEqual((total["records"], total["check"]), (113, "SEE LINES"))      # the pdf was not read
        self.assertIn("2 line(s) above are not OK", total["note"])                    # and the Notes sheet was skipped
        self.assertEqual(by[("demo_placements.xlsx", "Notes")]["check"], "NOT READ")
        a = [r for r in sheets if r["table"] == "alumni"][0]
        self.assertEqual((a["data_rows_in"], a["rows_out"], a["merged_repeats"], a["kept_out_by_decision"]), (59, 56, 1, 2))
        # the same lines are in run_summary, one per file and sheet
        per = [r for r in sheet(self.ops, "run_summary") if r["section"] == "Per sheet"]
        self.assertEqual(len(per), 7)                  # 4 sheets, the skipped Notes sheet, the refused file, the refused count
        self.assertEqual([r["value"] for r in per if r["measure"] == "Refused files or sheets"], [1])

    def test_before_and_after_rows_sit_side_by_side(self):
        upload, res = self.full()
        rows = sheet(self.ops, "before_after")
        self.assertEqual(list(rows[0]), pipeline.BEFORE_AFTER_COLS)
        clean = {r["placement_id"]: r for r in sheet(upload, "placements_clean")}
        audit = {r["record_id"]: r for r in sheet(self.ops, "audit")}
        per_sheet = {}
        for r in rows:
            per_sheet.setdefault((r["source_file"], r["source_sheet"]), []).append(r)
            self.assertEqual(r["raw_company"], audit[r["record_id"]]["raw_company"])       # left: as received
            if r["table"] == "placements":
                self.assertEqual(r["pay_lpa"], clean[r["record_id"]]["pay_lpa"])            # right: as uploaded
        self.assertEqual(len(per_sheet), 4)
        for rows_ in per_sheet.values():
            self.assertTrue(5 <= len(rows_) <= 10)
        self.assertTrue([r for r in rows if r["what_changed"] != "as received"])
        self.assertTrue([r for r in rows if r["what_changed"] == "as received"])

    def test_outputs_go_next_to_the_input_files_never_into_the_skill(self):
        inbox = os.path.join(self.tmp, "inbox")
        os.makedirs(inbox)
        shutil.copy(sample("s08_unused_column.xlsx"), inbox)
        run_dir, ops, _ = pipeline.pass1(self.master, self.inst, [os.path.join(inbox, "s08_unused_column.xlsx")], [])
        inst_dir = os.path.join(inbox, "output", "Demo Institute of Technology")
        self.assertEqual(os.path.dirname(run_dir), os.path.join(inst_dir, "work"))
        self.assertEqual(os.path.dirname(ops), inst_dir)
        with self.assertRaises(SystemExit) as e:
            pipeline.pass1(self.master, self.inst, [sample("s08_unused_column.xlsx")], [], os.path.join(SKILL, "output"))
        self.assertIn("cannot be inside the skill folder", str(e.exception))
        self.assertFalse(os.path.exists(os.path.join(SKILL, "output")))

    def test_a_run_never_changes_the_skill_folder(self):
        import hashlib

        def snapshot():
            out = {}
            for base, dirs, files in os.walk(SKILL):
                dirs[:] = [d for d in dirs if d != "__pycache__"]
                for f in files:
                    with open(os.path.join(base, f), "rb") as fh:
                        out[os.path.relpath(os.path.join(base, f), SKILL)] = hashlib.sha256(fh.read()).hexdigest()
            return out

        before = snapshot()
        self.full()
        pipeline.suggest(self.run_dir, "Pay '6 k' is held", "row 12: 6 k", "clean.py PAY_SHAPE: accept k", "40-50k ranges")
        self.assertEqual(snapshot(), before)

    def test_a_problem_with_the_tool_becomes_a_suggestion_not_an_edit(self):
        self.full()
        sid, written = pipeline.suggest(self.run_dir, "Pay '6 k' is held as unreadable", "demo_placements.xlsx / 2022-23 row 12: 6 k",
                                        "scripts/clean.py PAY_SHAPE: accept 'k' as thousand rupees", "A range like 40-50k would also be read",
                                        today="2026-01-02")
        self.assertEqual((sid, written), ("S-1", True))
        rows = sheet(self.ops, "suggestions")
        self.assertEqual(list(rows[0]), pipeline.SUGGESTION_COLS)
        self.assertEqual([(r["suggestion_id"], r["status"], r["risk"]) for r in rows],
                         [("S-1", "open", "A range like 40-50k would also be read")])
        open_n = [r["value"] for r in sheet(self.ops, "run_summary") if r["measure"] == "Suggestions for the tool"]
        self.assertEqual(open_n, [1])
        self.assertTrue([f for f in os.listdir(pipeline.deliver_dir(self.run_dir)) if f.startswith("upload_")])      # the upload is still there
        pipeline.suggest(self.run_dir, sid="S-1", status="declined", note="Vivek: no, keep holding", today="2026-01-03")
        row = sheet(self.ops, "suggestions")[0]
        self.assertEqual((row["status"], row["decided_on"], row["note"]), ("declined", "2026-01-03", "Vivek: no, keep holding"))
        with self.assertRaises(SystemExit):
            pipeline.suggest(self.run_dir, "only what, no change")
        with self.assertRaises(SystemExit):
            pipeline.suggest(self.run_dir, sid="S-9", status="applied")

    def test_the_skill_folder_holds_everything_it_needs(self):
        for name in ("SKILL.md", "CHANGELOG.md", "requirements.txt", "scripts/pipeline.py", "scripts/decide.py"):
            self.assertTrue(os.path.isfile(os.path.join(SKILL, name)), name)
        from master import HEADERS
        files = sorted(f for f in os.listdir(os.path.join(SKILL, "master")) if f.endswith(".csv"))
        self.assertEqual(files, sorted(k + ".csv" for k in HEADERS))
        self.assertEqual(len(files), 20)                  # 21 since 3.5.0 (company_pairs); 20 since 4.1.0 (F13: no settings)
        # the tests' starter master has the same lists, with the headings the code writes
        self.assertEqual(sorted(f for f in os.listdir(TEST_MASTER) if f.endswith(".csv")), files)
        for f in files:
            with open(os.path.join(TEST_MASTER, f), encoding="utf-8") as fh:
                self.assertEqual(fh.readline().strip().split(","), list(HEADERS[f[:-4]]), f)
        # no script reaches outside the skill folder
        for f in os.listdir(os.path.join(SKILL, "scripts")):
            if f.endswith(".py"):
                with open(os.path.join(SKILL, "scripts", f), encoding="utf-8") as fh:
                    text = fh.read()
                for outside in ("src/", "schema/", "tests/", "samples/", "data/raw"):
                    self.assertNotIn(outside, text, "%s mentions %s" % (f, outside))

    def test_demo_workbooks_are_kept_for_a_look(self):
        # the two workbooks of one made-up run, kept in samples/demo_output/ (ignored by git)
        res = self.sit(self.start(["demo_placements.xlsx"], ["demo_alumni.csv"]))
        upload, res = pipeline.pass2(self.run_dir)
        keep = os.path.join(SAMPLES, "demo_output")
        shutil.rmtree(keep, ignore_errors=True)
        os.makedirs(keep)
        shutil.copy(upload, keep)
        shutil.copy(self.ops, keep)
        self.assertEqual(len(os.listdir(keep)), 2)


# ============================================================ eighth independent check

class Check8(Base):
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"
    ROW = "2022-23,B.Tech,Civil Engineering,%s,%s\n"

    def two(self, b_rows, folder):
        d = os.path.join(self.tmp, folder)
        os.makedirs(d)
        paths = []
        for name, rows in (("a.csv", [("Northwind Systems", 6)]), ("b.csv", b_rows)):
            paths.append(os.path.join(d, name))
            with open(paths[-1], "w", encoding="utf-8") as f:
                f.write(self.HEAD + "".join(self.ROW % r for r in rows))
        return paths

    def test_1_an_overlap_answer_is_not_reused_for_files_with_other_contents(self):
        res = self.start(self.two([("Northwind Systems", 6), ("Initrode Analytics", 9)], "run1"))
        item = [i for i in res.pending_items if i["field"] == "year_overlap"][0]
        self.decide(item, "changed", "keep_one: a.csv > a")
        self.assertNotIn("year_overlap", self.fields(self.again()))
        # same file names, b.csv now holds other rows: the old answer does not cover them
        res = self.start(self.two([("Globex Engineering", 5), ("Bluepeak Motors", 7)], "run2"))
        self.assertIn("year_overlap", self.fields(res))
        self.assertEqual(res.counts["placements"]["left_out"], 0)
        # the very same files again: not asked twice
        res = self.start(self.two([("Northwind Systems", 6), ("Initrode Analytics", 9)], "run3"))
        self.assertNotIn("year_overlap", self.fields(res))

    def test_2_a_held_row_decision_is_not_reused_in_another_sheet(self):
        head = ["Program", "Branch", "Company", "Package (LPA)"]
        row = ["B.Tech", "Civil Engineering", None, 5]
        make_samples.xlsx("one.xlsx", [("2022-23", [head, row])], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "one.xlsx")])
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "changed", "company=Acme Castings", "Asha", kind="held")
        self.assertEqual(self.again().pending_held, [])
        make_samples.xlsx("two.xlsx", [("2023-24", [head, row])], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "two.xlsx")])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["company_missing"])   # asked, not filled in
        self.assertEqual(res.placements, [])
        # two sheets of one workbook with the same row: two held rows, two IDs
        make_samples.xlsx("both.xlsx", [("2020-21", [head, row]), ("2021-22", [head, row])], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "both.xlsx")])
        self.assertEqual(len({h["held_id"] for h in res.pending_held}), 2)
        # the same file again keeps its decision
        res = self.start([os.path.join(self.tmp, "one.xlsx")])
        self.assertEqual(res.pending_held, [])

    def test_3_a_typed_pay_must_fit_the_lpa_range(self):
        res = self.start([self.write("typed.csv", self.HEAD + self.ROW % ("Northwind Systems", "abc"))])
        hid = res.pending_held[0]["held_id"]
        for bad in ("pay=45000", "pay=0.1", "pay=250"):
            decide.record(self.run_dir, [hid], "changed", bad, "Asha", kind="held")
            res = self.again()
            self.assertEqual((res.placements, len(res.pending_held)), ([], 1), bad)
            self.assertIn("must be in LPA", res.pending_held[0]["suggestion"], bad)
        upload, _ = pipeline.pass2(self.run_dir)
        self.assertIsNone(upload)
        decide.record(self.run_dir, [hid], "changed", "pay=800000", "Asha", kind="held")     # fixed rule: 8 LPA
        self.assertEqual([r["pay_lpa"] for r in self.again().placements], [8])

    def test_4_two_tables_on_one_sheet_are_balanced_each(self):
        head = ["Year", "Program", "Branch", "Company", "Package (LPA)"]
        rows = [["2022-23", "B.Tech", "Civil Engineering", "Northwind Systems", 6],
                ["2022-23", "B.Tech", "Civil Engineering", "Globex Engineering", 5]]
        make_samples.xlsx("twice.xlsx", [("S", [head] + rows + [[None] * 5, head[:4] + ["CTC (LPA)"]] + rows)], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "twice.xlsx")])
        item = [i for i in res.pending_items if i["field"] == "year_overlap"][0]
        self.assertEqual(res.placements, [])
        self.decide(item, "changed", "merge")
        res = self.again()
        self.assertEqual(len(res.placements), 2)
        by = {r["source_sheet"]: r for r in sheet(self.ops, "row_balance") if r["source_file"] == "twice.xlsx"}
        self.assertEqual({k: (v["data_rows_in"], v["records"], v["rows_out"], v["left_out_overlap"], v["check"]) for k, v in by.items()},
                         {"S": (2, 2, 2, 0, "OK"), "S (table 2)": (2, 2, 0, 2, "OK")})

    def test_5_every_sheet_has_a_line_in_the_balance(self):
        head = ["Program", "Branch", "Company", "Package (LPA)"]
        make_samples.xlsx("mixed.xlsx", [("2022-23", [head, ["B.Tech", "Civil Engineering", "Northwind Systems", 6]]),
                                         ("Notes", [["Prepared by the placement cell"], ["Figures are provisional"]]),
                                         ("Numbers", [[1, 2, 3], [4, 5, 6]]),
                                         ("Blank", [])], out=self.tmp)
        same = os.path.join(self.tmp, "mixed copy.xlsx")
        shutil.copy(os.path.join(self.tmp, "mixed.xlsx"), same)
        res = self.start([os.path.join(self.tmp, "mixed.xlsx"), same,
                          self.write("ask_2022-23.csv", "Firm name,Wing,Amount\nNorthwind Systems,Civil,6\n")])
        rows = sheet(self.ops, "row_balance")
        by = {(r["source_file"], r["source_sheet"]): (r["state"], r["check"]) for r in rows}
        self.assertEqual(by[("mixed.xlsx", "2022-23")], ("mapped", "OK"))
        for name in ("Notes", "Numbers", "Blank"):
            self.assertEqual(by[("mixed.xlsx", name)], ("skipped", "NOT READ"), name)
        self.assertEqual(by[("mixed copy.xlsx", None)], ("skipped", "NOT READ"))
        self.assertEqual(by[("ask_2022-23.csv", "ask_2022-23")], ("waiting for layout answers", "WAITING"))
        notes = {(r["source_file"], r["source_sheet"]): r["note"] for r in rows}
        self.assertIn("one column", notes[("mixed.xlsx", "Notes")])
        self.assertIn("column_mapping", notes[("ask_2022-23.csv", "ask_2022-23")])     # heading by shape; columns asked
        total = [r for r in rows if r["source_file"] == "ALL FILES"][0]
        self.assertEqual(total["check"], "SEE LINES")

    def test_6_pass_1_after_an_undo_removes_the_old_upload(self):
        res = self.start(["s16a_same_year.xlsx", "s16b_same_year.xlsx"])
        item = [i for i in res.pending_items if i["field"] == "year_overlap"][0]
        self.decide(item, "changed", "keep_both")
        self.sit(self.again())
        upload, _ = pipeline.pass2(self.run_dir)
        self.assertTrue(os.path.exists(upload))
        decide.undo(self.run_dir, [item["queue_id"]], "Asha")
        res = self.again()
        self.assertIn("year_overlap", self.fields(res))
        self.assertFalse([f for f in os.listdir(pipeline.deliver_dir(self.run_dir)) if f.startswith("upload_")])

    def test_7_the_output_folder_guard_ignores_letter_case(self):
        for inside in (os.path.join(SKILL, "out2"), os.path.join(SKILL.lower(), "out2"), os.path.join(SKILL.upper(), "OUT2"),
                       os.path.join(SKILL, "scripts", "..", "out2")):
            with self.assertRaises(SystemExit, msg=inside):
                pipeline.default_out(inside, [])
        self.assertFalse(os.path.exists(os.path.join(SKILL, "out2")))
        self.assertEqual(pipeline.default_out(os.path.join(self.tmp, "o"), []), os.path.abspath(os.path.join(self.tmp, "o")))


class Folders(Base):
    """Fix plan step 2: output/<Institute Name>/ holds the two workbooks; work/<run_id>/ holds the working files."""

    def test_two_workbooks_at_institute_level_and_working_files_in_work(self):
        res = self.sit(self.start(["s08_unused_column.xlsx"]))
        self.sit(res, answer=lambda i: ("left_blank", None, "Asha", "") if i["field"] == "sector" else demo_answer(i))
        upload, _ = pipeline.pass2(self.run_dir)
        inst_dir = os.path.join(self.tmp, "out", "Demo Institute of Technology")
        run_id = os.path.basename(self.run_dir)
        self.assertEqual(sorted(os.listdir(inst_dir)), ["ops_log_%s.xlsx" % run_id, "upload_%s.xlsx" % run_id, "work"])
        self.assertEqual((upload, self.ops), (os.path.join(inst_dir, "upload_%s.xlsx" % run_id),
                                              os.path.join(inst_dir, "ops_log_%s.xlsx" % run_id)))
        self.assertEqual(os.listdir(os.path.join(inst_dir, "work")), [run_id])
        self.assertFalse([f for f in os.listdir(self.run_dir) if f.endswith(".xlsx")])      # no workbook among the working files
        self.assertIn("state.json", os.listdir(self.run_dir))

    def test_an_undo_removes_only_this_runs_upload(self):
        answer = lambda i: ("left_blank", None, "Asha", "") if i["field"] == "sector" else demo_answer(i)  # noqa: E731
        self.sit(self.sit(self.start(["s08_unused_column.xlsx"])), answer=answer)
        first, _ = pipeline.pass2(self.run_dir)
        first_run = self.run_dir
        self.sit(self.sit(self.start(["s08_unused_column.xlsx"])), answer=answer)
        second, _ = pipeline.pass2(self.run_dir)
        self.assertEqual(os.path.dirname(first), os.path.dirname(second))             # one institute folder
        self.assertNotEqual(first, second)
        decide.undo(first_run, [next(iter(pipeline.load_decisions(first_run)))], "Asha")
        self.assertIsNone(pipeline.pass2(first_run)[0])
        self.assertFalse(os.path.exists(first))
        self.assertTrue(os.path.exists(second))                                      # the other run keeps its upload

    def test_a_run_folder_from_the_older_layout_is_refused(self):
        self.start(["s08_unused_column.xlsx"])
        old = os.path.join(self.tmp, "output", "INS0001-20260101T0900")              # 1.0.1: run folder right in output/
        shutil.copytree(self.run_dir, old)
        for call in (lambda: pipeline.pass2(old), lambda: pipeline.pass1(None, None, None, None, run_dir=old),
                     lambda: pipeline.show(old) if pipeline.load_state(old) else None):
            with self.assertRaises(SystemExit) as e:
                call()
            self.assertIn("older version", str(e.exception))
        self.assertEqual(pipeline.main(["pass2", "--run", old]), 2)
        self.assertEqual(decide.main(["undo", "--run", old, "--id", "Q-x", "--by", "Asha"]), 2)
        self.assertFalse([f for f in os.listdir(old) if f.endswith(".xlsx")])

    def test_institute_name_made_safe_for_a_folder(self):
        cases = {"Demo Institute of Technology": "Demo Institute of Technology",
                 'A/B: "C" <D>?*|': "A B C D", "St. Mary's College.": "St. Mary's College",
                 "  two   spaces  ": "two spaces", "CON": "INS9", "": "INS9", "???": "INS9", "Pune\tTech": "Pune Tech"}
        for name, folder in cases.items():
            self.assertEqual(pipeline.folder_name(name, "INS9"), folder, name)


class MasterColumns(Base):
    """Fix plan step 3: new master columns and lists; a master saved by an older version still loads."""

    def test_a_master_from_before_the_new_columns_still_loads(self):
        import csv
        old = os.path.join(self.tmp, "old_master")
        shutil.copytree(self.master, old)
        os.remove(os.path.join(old, "column_words.csv"))                          # a list that did not exist yet
        for name, header, row in (("companies", ["company_id", "company", "sector", "sector_decided", "employer_type", "added_on"],
                                   ["C-1", "Northwind Systems", "IT Services", "yes", "company", "2026-12-06"]),
                                  ("roles", ["alias", "role", "role_family"], ["software engineer", "Software Engineer", "Software Engineering"]),
                                  ("offer_tags", ["scope", "text", "treatment"], ["tag", "PPO", "placement"])):
            with open(os.path.join(old, name + ".csv"), "w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows([header, row])
        m = Master(old)
        self.assertEqual((m.company["C-1"]["verified"], m.company["C-1"]["decided_by"], m.company["C-1"]["note"]), ("", "", ""))
        self.assertEqual(m.role_alias["software engineer"]["decided_by"], "")
        self.assertEqual(m.t["offer_tags"][0]["offer_type"], "")
        self.assertEqual(m.t["column_words"], [])
        cid = m.add_company("Globex Engineering")
        m.flush_companies()
        self.assertEqual(Master(old).company[cid]["verified"], "")                # a new company is not verified

    def test_seeded_lists(self):
        m = Master(self.master)
        labels = {r["text"]: r["offer_type"] for r in m.t["offer_tags"] if r["scope"] == "tag"}
        self.assertEqual({k: v for k, v in labels.items() if v},
                         {"P": "Placement", "PPO": "PPO", "I+PPO": "PPO", "P&I": "Placement"})    # ruling P47
        default = [r for r in m.t["offer_tags"] if r["scope"] == "default"]
        self.assertEqual([(r["offer_type"], r["rule"]) for r in default], [("Placement", "offer_type_default")])
        self.assertIn("Founder", [r["role_family"] for r in m.t["role_families"]])
        self.assertTrue({"process owner", "solution owner", "product owner"} <= set(m.founder["exclusion"]))
        words = {(r["table"], r["word"]): r["field"] for r in m.t["column_words"]}
        self.assertEqual(words[("placements", "ctc")], "pay")
        self.assertFalse([w for _, w in words if " " in w])                         # single words only


class UploadSchema(Base):
    """Fix plan step 4: upload columns, placement_id from raw cells, offer_type, Title Case values."""
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"

    def test_offer_type_comes_from_the_tag_or_the_default(self):
        res = self.start([self.write("offers.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems (PPO),6\n"
                                                               "2022-23,B.Tech,Civil Engineering,Globex Engineering (P),7\n"
                                                               "2022-23,B.Tech,Civil Engineering,Initrode Analytics,8\n")])
        got = {r["company_name"]: r["offer_type"] for r in res.placements}
        self.assertEqual(got, {"Northwind Systems": "PPO", "Globex Engineering": "Placement", "Initrode Analytics": "Placement"})
        for r in res.placements:       # empty until the double-offer step
            self.assertEqual((r["company_id_2"], r["company_name_2"], r["offer_type_2"], r["note"]), (None, None, None, None))

    def test_company_name_and_sector_sit_beside_the_id(self):
        res = self.start([self.write("p.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n"
                                                          "2022-23,B.Tech,Civil Engineering,northwind  systems,7\n")],
                         [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                              "id-1,B.Tech Civil Engineering,2022,Northwind Systems,Analyst\n")])
        sector = [i for i in res.pending_items if i["field"] == "sector"][0]
        self.decide(sector, "changed", "IT Services")
        res = self.again()
        rows = [(r["company_name"], r["sector"]) for r in res.placements + res.alumni]
        self.assertEqual(rows, [("Northwind Systems", "IT Services")] * 3)          # one value per company, every row

    def test_placement_id_is_kept_when_a_reading_changes(self):
        path = self.write("ids.csv", self.HEAD + "2022-23,B.Tech,CSE,Northwind Systems,6\n"
                                                 "2022-23,B.Tech,CSE,Northwind Systems,6\n"
                                                 "2022-23,B.Tech,CSE,Globex Engineering,7\n")
        res = self.start([path])
        branch = [i for i in res.pending_items if i["field"] == "branch"][0]
        self.decide(branch, "changed", "Computer Science and Engineering")
        res = self.again()
        first = sorted(r["placement_id"] for r in res.placements)
        self.assertEqual(len(first), 3)
        base = [i for i in first if i.count("-") == 2]
        self.assertEqual(len(base), 2)                                             # two different rows
        self.assertTrue(all(i.startswith("P-2023-") for i in first))
        self.assertEqual(len([i for i in first if i.endswith("-02")]), 1)          # the identical repeat
        decide.undo(self.run_dir, [branch["queue_id"]], "Asha")
        branch = [i for i in self.again().pending_items if i["field"] == "branch"][0]
        self.decide(branch, "changed", "Computer Engineering")         # the same cells read another way
        res = self.again()
        self.assertEqual({r["branch"] for r in res.placements}, {"Computer Engineering"})
        self.assertEqual(sorted(r["placement_id"] for r in res.placements), first)

    def test_placement_id_differs_between_institutes(self):
        path = self.write("same.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n")
        one = self.start([path]).placements[0]["placement_id"]
        self.inst = Master(self.master).add_institute("Other Institute of Technology")
        two = self.start([path]).placements[0]["placement_id"]
        self.assertNotEqual(one, two)

    def test_coded_values_are_title_case_even_from_an_older_master(self):
        import csv
        old = os.path.join(self.tmp, "old_master")
        shutil.copytree(self.master, old)
        with open(os.path.join(old, "degrees.csv"), "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["alias", "degree", "degree_level", "program_group"], ["b tech", "B.Tech", "bachelor", "Engineering"]])
        with open(os.path.join(old, "companies.csv"), "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["company_id", "company", "sector", "sector_decided", "employer_type", "added_on"],
                                     ["C-1", "Lakeside University", "Education", "yes", "education", "2026-12-06"]])
        m = Master(old)
        self.assertEqual(m.degree_alias["b tech"]["degree_level"], "Bachelor")
        self.assertEqual(m.company["C-1"]["employer_type"], "Education")
        self.assertEqual(Master(self.master).degree_alias["mba"]["degree_level"], "Master")


class FounderFamily(Base):
    """Fix plan step 5: a founder is role family Founder; no separate founder question; not counted as an employee."""
    ALUMNI = "Alumni ID,Program,Batch,Company,Designation\n"

    def test_founders_are_not_counted_as_alumni_at_a_company(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + "id-1,MBA,2020,Northwind Systems,Co-Founder\n"
                                                                "id-2,MBA,2020,Northwind Systems,Proprietor\n"
                                                                "id-3,MBA,2020,Northwind Systems,Product Owner\n")])
        self.assertFalse([i for i in res.pending_items if i["raw_value"] in ("Co-Founder", "Proprietor")])   # never asked
        fam = {a["uuid"]: a["role_family"] for a in res.alumni}
        self.assertEqual((fam["id-1"], fam["id-2"]), ("Founder", "Founder"))
        self.assertNotEqual(fam.get("id-3"), "Founder")
        nw = [c for c in res.companies if c["company_name"] == "Northwind Systems"][0]
        self.assertEqual(nw["alumni_count"], 1)                     # only the Product Owner works there

    def test_a_founder_like_title_is_asked_once_as_a_role(self):
        path = self.write("a.csv", self.ALUMNI + "id-1,MBA,2020,Northwind Systems,Business Head\n")
        res = self.start([], [path])
        role = [i for i in res.pending_items if i["field"] == "role"]
        self.assertEqual(len(role), 1)
        self.assertIn("founder-like word", role[0]["suggestion_reason"])
        self.assertNotIn("founder", self.fields(res))
        self.decide(role[0], "changed", "Business Head|Founder")
        res = self.again()
        self.assertEqual(res.alumni[0]["role_family"], "Founder")
        res = self.start([], [path])                                # a new run: the answer is in the master
        self.assertFalse([i for i in res.pending_items if i["field"] == "role"])
        self.assertEqual(res.alumni[0]["role_family"], "Founder")

    def test_a_founder_answer_saved_by_an_older_version_is_kept(self):
        m = Master(self.master)
        m.t["founder_titles"] += [{"kind": "decided", "text": "chief dreamer", "is_founder": "yes", "decided_by": "Asha", "reason": ""},
                                  {"kind": "decided", "text": "owner relations lead", "is_founder": "no", "decided_by": "Asha", "reason": ""}]
        m.save("founder_titles")
        m = Master(self.master)
        self.assertTrue(clean.is_founder(m, "Chief Dreamer"))
        self.assertFalse(clean.is_founder(m, "Owner Relations Lead"))


class DegreeInBranch(Base):
    """Fix plan step 6: no program column, and the branch cell starts with a degree ("B.Tech Civil Engineering")."""
    HEAD = "Year,Branch,Company,Package (LPA)\n"
    GAPS_ANSWERED_BEFORE = False

    def test_read_program_splits_a_degree_off_the_branch_text(self):
        m = Master(self.master)
        r = clean.read_program(m, self.inst, None, "B.Tech Civil Engineering")
        self.assertEqual((r["degree"], r["level"], r["branch"], r["group"], r["ask"]),
                         ("B.Tech", "Bachelor", "Civil Engineering", "Engineering", None))
        r = clean.read_program(m, self.inst, None, "M.Tech")                       # degree only: the branch is a gap
        self.assertEqual((r["degree"], r["branch"], r["ask"], r["gap"]), ("M.Tech", "", None, ("branch", "M.Tech")))
        r = clean.read_program(m, self.inst, None, "Civil Engineering")            # a plain branch is unchanged
        self.assertEqual((r["degree"], r["branch"], r["gap"]), ("", "Civil Engineering", ("degree", "Civil Engineering")))
        r = clean.read_program(m, self.inst, None, "B.Tech XYZ")                   # the rest is still asked as a branch
        self.assertEqual((r["degree"], r["ask"]), ("B.Tech", ("branch", "xyz")))
        r = clean.read_program(m, self.inst, "MBA", "B.Tech Civil Engineering")     # a program column wins: not split
        self.assertEqual(r["degree"], "MBA")

    def test_a_known_branch_that_looks_like_a_degree_is_not_split(self):
        m = Master(self.master)
        m.t["branches"].append({"institute_id": self.inst, "alias": "ba economics", "branch": "Economics"})
        m.save("branches")
        r = clean.read_program(Master(self.master), self.inst, None, "BA Economics")
        self.assertEqual((r["degree"], r["branch"]), ("", "Economics"))

    def test_placement_rows_get_degree_and_branch(self):
        res = self.start([self.write("p.csv", self.HEAD + "2022-23,B.Tech Civil Engineering,Northwind Systems,6\n"
                                                          "2022-23,B.E. Mechanical Engineering,Globex Engineering,7\n")])
        self.assertFalse([i for i in res.pending_items if i["field"] in ("degree", "branch")])
        got = sorted((r["degree"], r["branch"]) for r in res.placements)
        self.assertEqual(got, [("B.E.", "Mechanical Engineering"), ("B.Tech", "Civil Engineering")])
        log = sorted((c["column"], c["before"], c["after"], c["rule"]) for c in res.change if c["column"] != "graduating_year")
        self.assertEqual(log, [("degree, branch", "B.E. Mechanical Engineering", "B.E. | Mechanical Engineering", "degree_from_branch_text"),
                               ("degree, branch", "B.Tech Civil Engineering", "B.Tech | Civil Engineering", "degree_from_branch_text")])


class ValueAnswers(Base):
    """Fix plan step 7: every value answer takes accept / correct / Unknown / remove rows (remove only where the
    question holds rows back), a required field the file does not give is asked once per gap, and pass 2 never
    makes an upload with a blank required field."""
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"
    GAPS_ANSWERED_BEFORE = False

    def item(self, res, field, raw=None):
        return [i for i in res.pending_items if i["field"] == field and (raw is None or i["raw_value"] == raw)][0]

    def balance_ok(self, res):
        return all(r[13] == "OK" for r in pipeline.row_balance(res) if r[13] not in ("",))

    def test_unknown_and_removed_branch(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,XYZ,Northwind Systems,6\n"
                                                                  "2022-23,B.Tech,QRS,Globex Engineering,5\n"
                                                                  "2022-23,B.Tech,QRS,Initech Labs,7\n")])
        self.decide(self.item(res, "branch", "xyz"), "unknown")
        self.decide(self.item(res, "branch", "qrs"), "removed")
        res = self.again()
        self.assertEqual([(r["branch"], r["pay_lpa"]) for r in res.placements], [("Unknown", 6)])
        gone = [h for h in res.held if h["hold_reason"] == "removed_by_person"]
        self.assertEqual((len(gone), {h["decision"] for h in gone}, {h["decided_by"] for h in gone}), (2, {"removed"}, {"Asha"}))
        self.assertNotIn(gone[0]["held_id"], [h["held_id"] for h in res.pending_held])     # nothing waits on them
        self.assertTrue(self.balance_ok(res))
        self.assertEqual(res.counts["placements"]["excluded"], 2)
        # saved for the institute: a new run of the same file removes them again, unasked
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,QRS,Globex Engineering,5\n")])
        self.assertEqual(([i["field"] for i in res.pending_items if i["field"] == "branch"], len(res.placements)), ([], 0))

    def test_undo_of_a_removal_asks_again(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,QRS,Globex Engineering,5\n")])
        it = self.item(res, "branch", "qrs")
        self.decide(it, "removed")
        res = self.again()
        self.assertEqual([i["field"] for i in res.pending_items if i["field"] == "branch"], [])
        decide.undo(self.run_dir, [it["queue_id"]], "Asha")
        res = self.again()
        self.assertEqual([i["raw_value"] for i in res.pending_items if i["field"] == "branch"], ["qrs"])
        self.assertFalse([h for h in res.held if h["hold_reason"] == "removed_by_person"])

    def test_sector_and_role_take_unknown_never_removed(self):
        res = self.start([], [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                                  "u-1,B.Tech Civil Engineering,2020,Northwind Systems,Growth Wrangler\n")])
        for f in ("sector", "role"):
            with self.assertRaises(decide.DecisionError, msg=f):
                self.decide(self.item(res, f), "removed")
            self.decide(self.item(res, f), "unknown")
        res = self.again()
        a = res.alumni[0]
        self.assertEqual((a["sector"], a["role"], a["role_family"]), ("Unknown", "Growth Wrangler", "Unknown"))

    def test_a_year_is_never_unknown_but_its_rows_can_be_removed(self):
        res = self.start([self.write("offers.csv", "Program,Branch,Company,Package (LPA)\n"
                                                   "B.Tech,Civil Engineering,Northwind Systems,6\n")])
        it = self.item(res, "year_missing")
        with self.assertRaises(decide.DecisionError):
            self.decide(it, "unknown")
        self.decide(it, "removed")
        res = self.again()
        self.assertEqual((res.placements, [h["hold_reason"] for h in res.held]), ([], ["removed_by_person"]))
        self.assertTrue(self.balance_ok(res))

    def test_offer_tag_unknown_keeps_the_placement_with_offer_type_unknown(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems (XQ),6\n")])
        self.decide(self.item(res, "offer_tag"), "unknown")
        res = self.again()
        r = res.placements[0]
        self.assertEqual((r["company_name"], r["offer_type"]), ("Northwind Systems", "Unknown"))

    def test_a_degree_gap_is_suggested_from_the_same_branch_and_saved(self):
        text = self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n2022-23,,Civil Engineering,Globex Engineering,5\n"
        res = self.start([self.write("p_2022-23.csv", text)])
        gap = self.item(res, "missing_degree")
        self.assertEqual(gap["suggestion"], "B.Tech")
        self.assertIn("1 other row", gap["suggestion_reason"])
        self.decide(gap, "approved")
        res = self.again()
        self.assertEqual(sorted(r["degree"] for r in res.placements), ["B.Tech", "B.Tech"])
        # a later run fills it from the master, unasked, and says so in change_log
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,,Civil Engineering,Globex Engineering,5\n")])
        self.assertEqual([i for i in res.pending_items if i["field"] == "missing_degree"], [])
        self.assertEqual([(c["column"], c["after"], c["rule"], c["decided_by"]) for c in res.change if c["column"] == "degree"],
                         [("degree", "B.Tech", "degree_for_branch", "master")])

    def test_no_suggestion_when_the_branch_has_two_degrees_elsewhere(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n"
                                                                  "2022-23,M.Tech,Civil Engineering,Initech Labs,9\n"
                                                                  "2022-23,,Civil Engineering,Globex Engineering,5\n")])
        gap = self.item(res, "missing_degree")
        self.assertEqual(gap["suggestion"], "")
        self.assertIn("more than one degree", gap["suggestion_reason"])
        with self.assertRaises(decide.DecisionError):
            self.decide(gap, "changed", "Bachelor of Magic")         # only a degree the master knows
        self.decide(gap, "changed", "btech")
        res = self.again()
        self.assertEqual(sorted(r["degree"] for r in res.placements), ["B.Tech", "B.Tech", "M.Tech"])

    def test_alumni_with_a_degree_and_no_branch_are_asked_once(self):
        res = self.start([], [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                                  "u-1,MBA,2020,Northwind Systems,Software Engineer\n"
                                                  "u-2,MBA,2021,Northwind Systems,Software Engineer\n")])
        gaps = [i for i in res.pending_items if i["field"] == "missing_branch"]
        self.assertEqual((len(gaps), gaps[0]["rows_affected"]), (1, 2))
        self.decide(gaps[0], "unknown")
        res = self.again()
        self.assertEqual([a["branch"] for a in res.alumni], ["Unknown", "Unknown"])

    def test_an_unreadable_batch_is_held_and_released_by_a_year(self):
        res = self.start([], [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                                  "u-1,B.Tech Civil Engineering,#VALUE!,Northwind Systems,Software Engineer\n"
                                                  "u-2,B.Tech Civil Engineering,,Northwind Systems,Software Engineer\n"
                                                  "u-3,B.Tech Civil Engineering,2020,Northwind Systems,Software Engineer\n")])
        held = {h["raw_values"].split(" | ")[0]: h for h in res.pending_held}
        self.assertEqual({k: h["hold_reason"] for k, h in held.items()}, {"u-1": "batch_unreadable", "u-2": "batch_unreadable"})
        decide.record(self.run_dir, [held["u-1"]["held_id"]], "changed", "batch=2021", "Asha", kind="held")
        decide.record(self.run_dir, [held["u-2"]["held_id"]], "removed", None, "Asha", kind="held")
        res = self.again()
        self.assertEqual(sorted((a["uuid"], a["graduating_year"]) for a in res.alumni), [("u-1", 2021), ("u-3", 2020)])
        self.assertTrue(self.balance_ok(res))

    def test_an_unreadable_batch_can_be_kept_as_unknown(self):
        # fix F01 (ruling P61): a blank or broken batch is kept as Unknown, never as a blank
        res = self.start([], [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                                  "u-1,B.Tech Civil Engineering,#VALUE!,Northwind Systems,Software Engineer\n"
                                                  "u-2,B.Tech Civil Engineering,2020,Northwind Systems,Software Engineer\n")])
        h = res.pending_held[0]
        decide.record(self.run_dir, [h["held_id"]], "unknown", None, "Asha", kind="held")
        res = self.again()
        self.assertEqual(sorted((a["uuid"], str(a["graduating_year"])) for a in res.alumni), [("u-1", "Unknown"), ("u-2", "2020")])
        line = [c for c in res.change if c["rule"] == "value_unknown_in_sitting"]
        self.assertEqual((len(line), line[0]["record_id"]), (1, "u-1"))
        self.assertEqual([b["graduating_year"] for b in res.batches][-1], "Unknown")
        self.assertEqual(pipeline.blank_required(res), [])
        self.assertTrue(self.balance_ok(res))

    def test_unknown_is_refused_for_an_id_or_a_conflict(self):
        res = self.start([], [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                                  ",B.Tech Civil Engineering,2020,Northwind Systems,Software Engineer\n")])
        with self.assertRaises(decide.DecisionError):
            decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "unknown", None, "Asha", kind="held")

    def test_a_placement_kept_with_company_year_or_pay_unknown(self):
        head = "Year,Program,Branch,Company,Package (LPA)\n"
        res = self.start([self.write("p.csv", head + "2022-23,B.Tech,Civil Engineering,NA,6\n"
                                                   "abc,B.Tech,Civil Engineering,Northwind Systems,7\n"
                                                   "2022-23,B.Tech,Civil Engineering,Northwind Systems,6a\n"
                                                   "2021-22,B.Tech,Civil Engineering,Northwind Systems,5\n")])
        reasons = sorted(h["hold_reason"] for h in res.pending_held)
        self.assertEqual(reasons, ["company_missing", "pay_unreadable", "year_unreadable"])
        with self.assertRaises(decide.DecisionError):         # an AI never decides a held row
            decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "unknown", None, "Claude (AI)", kind="held")
        decide.record(self.run_dir, [h["held_id"] for h in res.pending_held], "unknown", None, "Asha", kind="held")
        res = self.again()
        got = sorted((str(p["graduating_year"]), p["company_name"], p["company_id"] is None, str(p["pay_lpa"]))
                     for p in res.placements)
        self.assertEqual(got, [("2022", "Northwind Systems", False, "5"), ("2023", "Northwind Systems", False, "None"),
                               ("2023", "Unknown", True, "6"), ("Unknown", "Northwind Systems", False, "7")])
        self.assertTrue(any(p["placement_id"].startswith("P-Unknown-") for p in res.placements))
        # company Unknown: placed, never a recruiter; year Unknown: its own batch line, out of the year trend
        self.assertEqual([c["company_name"] for c in res.companies], ["Northwind Systems"])
        self.assertEqual(res.companies[0]["students_placed_total"], 3)
        self.assertEqual((res.companies[0]["first_seen_year"], res.companies[0]["last_seen_year"]), (2022, 2023))
        lines = {b["graduating_year"]: b for b in res.batches}
        self.assertEqual((lines[2023]["students_placed"], lines[2023]["recruiters"], lines[2023]["pay_median"]), (2, 1, 6))
        self.assertEqual((lines["Unknown"]["students_placed"], lines["Unknown"]["stayed_note"]), (1, "Year Unknown"))
        self.assertEqual(res.year_range, (2022, 2023))
        self.assertEqual(len([c for c in res.change if c["rule"] == "value_unknown_in_sitting"]), 3)
        self.assertEqual(pipeline.blank_required(res), [])
        self.assertTrue(self.balance_ok(res))

    def test_pass2_never_writes_a_blank_required_field(self):
        res = pipeline.Result()
        res.placements = [{"placement_id": "P-2023-aaaaaa", "graduating_year": 2023, "degree": "", "branch": "Civil Engineering",
                           "offer_type": "Placement", "company_name": "Northwind Systems"}]
        res.alumni = [{"uuid": "u-1", "program_group": "Engineering", "degree": "B.Tech", "degree_level": "Bachelor",
                       "branch": "Unknown", "graduating_year": None}]
        self.assertEqual(pipeline.blank_required(res), ["placements P-2023-aaaaaa: degree", "alumni u-1: graduating_year"])


class DoubleOffer(Base):
    """Fix plan step 8 (ruling P45): two companies in one cell stay one row. A person keeps the first, the second or
    both; both fills company_id_2 / company_name_2 / offer_type_2. One pay: a note. Two pays: a person picks one."""
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"
    TWO = "Acme Castings (P); Globex Engineering (I+PPO)"

    def held_one(self, res):
        self.assertEqual(len(res.pending_held), 1)
        return res.pending_held[0]

    def keep(self, h, value):
        decide.record(self.run_dir, [h["held_id"]], "changed", value, "Asha", kind="held")

    def balance_ok(self, res):
        return all(r[13] == "OK" for r in pipeline.row_balance(res) if r[13] not in ("",))

    def test_keep_both_with_one_pay_is_one_row_with_a_note(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,\"%s\",6\n" % self.TWO)])
        h = self.held_one(res)
        self.assertEqual(h["hold_reason"], "two_companies_in_cell")
        self.assertIn("a = Acme Castings (P), b = Globex Engineering (I+PPO)", h["suggestion"])
        for bad in ("company=Acme Castings || company=Globex Engineering", "keep=c"):
            with self.assertRaises(decide.DecisionError, msg=bad):
                self.keep(h, bad)
        self.keep(h, "keep=both")
        res = self.again()
        self.assertEqual(len(res.placements), 1)
        p = res.placements[0]
        self.assertEqual((p["company_name"], p["offer_type"], p["company_name_2"], p["offer_type_2"], p["pay_lpa"]),
                         ("Acme Castings", "Placement", "Globex Engineering", "PPO", 6))
        self.assertTrue(p["company_id_2"].startswith("C"))
        self.assertTrue(p["note"].startswith("Pay company not clear"))
        kept = [c for c in res.change if c["rule"] == "two_companies_kept"]
        self.assertEqual([(c["after"], c["decided_by"]) for c in kept], [("Acme Castings | Globex Engineering", "Asha")])
        self.assertEqual([a["offer_note"] for a in res.audit], ["P | I+PPO"])
        b = res.batches[0]
        # one student, two offers: counted once in the batch, once at each company
        self.assertEqual((b["students_placed"], b["students_with_two_offers"], b["recruiters"]), (1, 1, 2))
        self.assertEqual({c["company_name"]: c["students_placed_total"] for c in res.companies},
                         {"Acme Castings": 1, "Globex Engineering": 1})
        self.assertTrue(self.balance_ok(res))

    def test_two_pays_are_held_until_a_person_picks_one(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,\"%s\",6 / 8\n" % self.TWO)])
        h = self.held_one(res)
        self.keep(h, "keep=both")
        res = self.again()
        h = self.held_one(res)                                   # the same row, asked again for the pay
        self.assertEqual(h["hold_reason"], "two_companies_in_cell")
        self.assertIn("keep=both;pay=", h["suggestion"])
        self.assertEqual(res.placements, [])
        self.keep(h, "keep=both;pay=8")
        res = self.again()
        p = res.placements[0]
        self.assertEqual((p["pay_lpa"], p["company_name_2"]), (8, "Globex Engineering"))
        self.assertTrue(p["note"].startswith("Two pays in the file"))
        self.assertTrue(self.balance_ok(res))

    def test_two_pays_are_both_kept_when_a_person_gives_each(self):
        # fix F05: keep=both;pay=;pay2= keeps each company's pay; the batch reads the student at the higher pay
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,\"%s\",6 / 8\n" % self.TWO)])
        h = self.held_one(res)
        self.assertIn("keep=both;pay=6;pay2=8 (check the order", h["suggestion"])       # the order written, never applied
        for bad in ("keep=a;pay=6;pay2=8", "keep=both;pay2=8"):
            with self.assertRaises(decide.DecisionError, msg=bad):
                self.keep(h, bad)
        self.keep(h, "keep=both;pay=8;pay2=6")                   # the person says Acme paid 8 and Globex 6
        res = self.again()
        p = res.placements[0]
        self.assertEqual((p["pay_lpa"], p["pay_lpa_2"], p["company_name_2"]), (8, 6, "Globex Engineering"))
        self.assertTrue(p["note"].startswith("Two pays for two companies"))
        self.assertEqual((res.batches[0]["students_placed"], res.batches[0]["pay_median"]), (1, 8))
        given = sorted((c["column"], c["after"]) for c in res.change if c["rule"] == "value_given_in_sitting")
        self.assertEqual(given, [("pay_lpa", "8"), ("pay_lpa_2", "6")])
        self.assertTrue(self.balance_ok(res))

    def test_the_higher_of_two_pays_counts_in_the_median_and_bands(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD
                                     + "2022-23,B.Tech,Civil Engineering,\"%s\",4 / 12\n" % self.TWO
                                     + "2022-23,B.Tech,Civil Engineering,Northwind Systems,5\n")])
        self.keep(self.held_one(res), "keep=both;pay=4;pay2=12")
        b = self.again().batches[0]
        self.assertEqual((b["students_placed"], b["pay_median"]), (2, 8.5))           # median of 5 and 12, not of 4, 5, 12
        self.assertEqual(sum(v for k, v in b.items() if k.startswith("band_")), 2)         # two students in the bands
        self.assertEqual(b["band_lt4"], 0)                                              # 4 LPA is not read for the student

    def test_keep_one_company_or_remove_the_row(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD
                                     + "2022-23,B.Tech,Civil Engineering,\"%s\",6\n" % self.TWO
                                     + "2022-23,B.Tech,Mechanical Engineering,\"%s\",7\n" % self.TWO
                                     + "2022-23,B.Tech,Civil Engineering,Initech Labs | Tessellate Cloud,5\n"
                                     + "2022-23,B.Tech,Civil Engineering,Northwind Systems,4\n"
                                     + "2022-23,B.Tech,Civil Engineering,NA,4\n")])
        missing = [h for h in res.pending_held if h["hold_reason"] == "company_missing"][0]
        with self.assertRaises(decide.DecisionError):                # keep= is only for two companies in one cell
            self.keep(missing, "keep=a")
        self.keep([h for h in res.pending_held if h["raw_values"].endswith(" | 6")][0], "keep=a")
        self.keep([h for h in res.pending_held if h["raw_values"].endswith(" | 7")][0], "keep=b")
        decide.record(self.run_dir, [h["held_id"] for h in res.pending_held if "Initech" in h["raw_values"]],
                      "removed", None, "Asha", kind="held")
        decide.record(self.run_dir, [h["held_id"] for h in res.pending_held if h["hold_reason"] == "company_missing"],
                      "rejected", None, "Asha", kind="held")
        res = self.again()
        got = sorted((p["company_name"], p["offer_type"], p["company_id_2"], p["note"]) for p in res.placements)
        self.assertEqual(got, [("Acme Castings", "Placement", None, None), ("Globex Engineering", "PPO", None, None),
                               ("Northwind Systems", "Placement", None, None)])     # no tag: the Placement default
        self.assertEqual(res.batches[0]["students_with_two_offers"], 0)
        self.assertEqual(res.counts["placements"]["excluded"], 2)
        self.assertTrue(self.balance_ok(res))

    def test_an_older_split_answer_keeps_the_row_held(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,\"%s\",6\n" % self.TWO)])
        h = self.held_one(res)
        Master(self.master).upsert("held_decisions", {"institute_id": self.inst, "held_id": h["held_id"]},
                                   {"institute_id": self.inst, "held_id": h["held_id"], "decision": "changed",
                                    "value": "company=Acme Castings || company=Globex Engineering",
                                    "decided_by": "Asha", "decided_on": "2026-01-01"})
        res = self.again()
        self.assertEqual(res.placements, [])
        self.assertIn("older answer split this row", self.held_one(res)["suggestion"])
        self.assertTrue(self.balance_ok(res))

    def test_three_names_in_a_cell_cannot_use_keep(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,A Co; B Co; C Co,6\n")])
        h = self.held_one(res)
        self.keep(h, "keep=both")
        res = self.again()
        self.assertIn("holds 3 names", self.held_one(res)["suggestion"])
        self.keep(self.held_one(res), "company=B Co")
        res = self.again()
        self.assertEqual([p["company_name"] for p in res.placements], ["B Co"])


class CompanyIdentity(Base):
    """Fix plan step 9: one name inside another is asked with a suggestion; "Acme | India" is asked as one company;
    one held answer covers identical held cells in its sheet; short_form and placement_with_note answers;
    a placeholder company ("Others") has a change_log line. Ruling P51: seeded place list, same-sheet reach."""
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"

    def rows(self, *companies, year="2022-23"):
        return "".join("%s,B.Tech,Civil Engineering,\"%s\",6\n" % (year, c) for c in companies)

    def items(self, res, field):
        return [i for i in res.pending_items if i["field"] == field]

    def test_a_name_inside_another_is_asked_with_a_suggestion(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows(
            "Vantorix", "Vantorix", "Vantorix", "Vantorix Technology Solutions", "Vantorix NextGen", "Initech Labs"))])
        asked = {i["raw_value"]: i for i in self.items(res, "company")}
        self.assertEqual(sorted(asked), ["Vantorix NextGen", "Vantorix Technology Solutions"])
        cog = [c for c in res.m.t["companies"] if c["company"] == "Vantorix"][0]["company_id"]
        for it in asked.values():
            self.assertIn(cog, it["suggestion"])
            self.assertIn("contains", it["suggestion_reason"])
        # confirmed in bulk where they are the same; a hiring track may be called its own company
        self.decide(asked["Vantorix Technology Solutions"], "approved")
        self.decide(asked["Vantorix NextGen"], "rejected")              # 'new': a different company
        res = self.again()
        ids = {p["company_name"]: p["company_id"] for p in res.placements}
        self.assertEqual(len([p for p in res.placements if p["company_id"] == cog]), 4)
        self.assertNotEqual(ids["Vantorix NextGen"], cog)
        self.assertEqual(self.items(res, "company"), [])

    def test_a_place_after_a_bar_is_asked_as_one_company_once_per_cell(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows(*["Harborline Trust Technology|India"] * 8))])
        self.assertEqual(res.pending_held, [])                     # not held as two companies
        it = self.items(res, "one_company")
        self.assertEqual((len(it), it[0]["suggestion"], it[0]["rows_affected"]), (1, "one", 8))
        self.decide(it[0], "approved")
        res = self.again()
        self.assertEqual({p["company_name"] for p in res.placements}, {"Harborline Trust Technology"})
        self.assertEqual(len(res.placements), 8)
        self.assertEqual(len([c for c in res.change if c["rule"] == "place_after_bar"]), 8)

    def test_two_real_companies_after_the_one_company_question(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows("Initech Labs | Pune"))])
        self.decide(self.items(res, "one_company")[0], "changed", "two")
        res = self.again()
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["two_companies_in_cell"])

    def test_one_held_answer_covers_identical_cells_in_the_same_sheet_only(self):
        two = "Acme Castings; Globex Engineering"
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows(two, two, two)),
                          self.write("p_2023-24.csv", self.HEAD + self.rows(two, year="2023-24"))])
        first = [h for h in res.pending_held if "2022-23" in h["source_file"]]
        self.assertEqual(len(first), 3)
        done = decide.record(self.run_dir, [first[0]["held_id"]], "changed", "keep=a", "Asha", kind="held")
        self.assertEqual(len(done), 3)                                 # one answer, three rows, each logged
        res = self.again()
        self.assertEqual(len(res.placements), 3)
        self.assertEqual([h["source_file"] for h in res.pending_held], ["p_2023-24.csv"])   # another sheet: asked

    def test_a_place_learned_from_a_held_answer(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows("Initech Labs; Atlantis"))])
        h = res.pending_held[0]
        with self.assertRaises(decide.DecisionError):
            decide.record(self.run_dir, [h["held_id"]], "changed", "keep=both;place=yes", "Asha", kind="held")
        decide.record(self.run_dir, [h["held_id"]], "changed", "keep=a;place=yes", "Asha", kind="held")
        self.assertIn("atlantis", Master(self.master).places)
        res = self.start([self.write("p_2023-24.csv", self.HEAD + self.rows("Tessellate Cloud | Atlantis", year="2023-24"))])
        self.assertEqual(len(self.items(res, "one_company")), 1)

    def test_short_form_is_kept_as_an_alias(self):
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows("Ridgeway & Lowe (RL)"))])
        it = self.items(res, "offer_tag")[0]
        self.assertIn("short_form", it["options"])
        self.decide(it, "changed", "short_form")
        res = self.again()
        cid = res.placements[0]["company_id"]
        self.assertEqual((res.placements[0]["company_name"], res.placements[0]["offer_type"]), ("Ridgeway & Lowe", "Placement"))
        self.assertEqual([c["rule"] for c in res.change if c["column"] == "company"], ["short_form_alias"])
        # the short form is now another spelling of the company: a later "RL" row is the same company, unasked
        res = self.start([self.write("p_2023-24.csv", self.HEAD + self.rows("RL", year="2023-24"))])
        self.assertEqual([p["company_id"] for p in res.placements], [cid])

    def test_placement_with_note(self):
        cell = "Brightpath Mentors (Interning at Northwind Systems) (15000)"
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows(cell, "Quillfeather (Remote)"))])
        it = {i["raw_value"]: i for i in self.items(res, "offer_tag")}
        with self.assertRaises(decide.DecisionError):
            self.decide(it["Quillfeather (Remote)"], "changed", "placement:Quillfeather")
        self.decide(it[cell], "changed", "placement_with_note")
        self.decide(it["Quillfeather (Remote)"], "changed", "placement_with_note:Quillfeather Labs")
        res = self.again()
        got = {p["company_name"]: p["note"] for p in res.placements}
        self.assertEqual(got, {"Brightpath Mentors": "Interning at Northwind Systems, 15000",
                               "Quillfeather Labs": "Quillfeather (Remote)"})
        self.assertEqual({p["offer_type"] for p in res.placements}, {"Placement"})

    def test_a_placeholder_company_is_logged(self):
        res = self.start([], [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                                  "u-1,B.Tech Civil Engineering,2020,Others,Software Engineer\n")])
        self.assertEqual((res.alumni[0]["company_id"], res.alumni[0]["employer_type"]), (None, "Unknown"))
        self.assertEqual([(c["before"], c["rule"]) for c in res.change if c["column"] == "company"],
                         [("Others", "company_placeholder")])

    def test_freelancer_is_no_employer_but_stays_a_job_title(self):
        """4.3.0: work with no employer (Freelancer, Self employed) is not a company. In alumni the
        company is blank and logged; in placements the row is held as company missing. A job title
        "Freelancer" is still a title."""
        res = self.start([self.write("p_2022-23.csv", self.HEAD + self.rows("Freelancer", "Initech Labs"))],
                         [self.write("a.csv", "Alumni ID,Program,Batch,Company,Designation\n"
                                              "u-1,B.Tech Civil Engineering,2020,Freelance | Self-Employed,Freelancer\n"
                                              "u-2,B.Tech Civil Engineering,2020,Self employed,Software Engineer\n")])
        self.assertEqual([a["company_id"] for a in res.alumni], [None, None])
        self.assertEqual(sorted((c["before"], c["rule"]) for c in res.change if c["column"] == "company"),
                         [("Freelance | Self-Employed", "company_placeholder"), ("Self employed", "company_placeholder")])
        self.assertNotIn("freelancer", {i["raw_value"].lower() for i in self.items(res, "company")})
        self.assertEqual([h["hold_reason"] for h in res.pending_held if h["table"] == "placements"], ["company_missing"])


class AiSuggestions(Base):
    """Fix plan step 10: AI proposals, an earlier master's answers as suggestions, an honest signer, verified answers,
    seniority asked per title with no level word, a warning for one company with two sectors (rulings P46, P52)."""
    ALUMNI = "Alumni ID,Program,Batch,Company,Designation\n"
    ROWS = "id-1,MBA,2020,Northwind Systems,Growth Wrangler\nid-2,MBA,2020,Northwind Systems,Senior Analyst\n"

    def items(self, res, field):
        return [i for i in res.pending_items if i["field"] == field]

    def test_seniority_is_asked_only_for_a_title_with_no_level_word(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + self.ROWS)])
        self.assertEqual([i["raw_value"] for i in self.items(res, "seniority")], ["Growth Wrangler"])
        it = self.items(res, "seniority")[0]
        with self.assertRaises(decide.DecisionError):
            self.decide(it, "changed", "Boss")                      # only the four levels or unknown
        self.decide(it, "changed", "mid")
        res = self.again()
        self.assertFalse(self.items(res, "seniority"))
        self.assertEqual({a["uuid"]: a["seniority_level"] for a in res.alumni}, {"id-1": "Mid", "id-2": "Senior"})
        row = Master(self.master).seniority_title["growth wrangler"]
        self.assertEqual((row["level"], row["decided_by"], row["verified"]), ("Mid", "Asha", "yes"))
        decide.undo(self.run_dir, [it["queue_id"]], "Asha")
        self.assertTrue(self.items(self.again(), "seniority"))     # undo brings the question back

    def test_an_ai_answers_only_sector_role_seniority_and_it_is_not_verified(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + self.ROWS + "id-3,Mystery Degree,2020,Northwind Systems,Analyst\n")])
        degree = self.items(res, "degree")[0]
        with self.assertRaises(decide.DecisionError):
            self.decide(degree, "unknown", by="Claude", reason="not sure")      # a person only
        gw = lambda f: [i for i in self.items(res, f) if i["raw_value"] == "Growth Wrangler"][0]   # noqa: E731
        sector, role, level = self.items(res, "sector")[0], gw("role"), gw("seniority")
        with self.assertRaises(decide.DecisionError):
            self.decide(sector, "changed", "IT Services", by="Claude")         # no reason
        self.decide(sector, "changed", "IT Services", by="Claude", reason="Software firm per its website")
        self.decide(role, "changed", "Growth Wrangler|Marketing", by="Claude", reason="Growth roles are marketing")
        self.decide(level, "changed", "Mid", by="Claude", reason="Market standard")
        m = Master(self.master)
        nw = [c for c in m.t["companies"] if c["company"] == "Northwind Systems"][0]
        self.assertEqual((nw["sector"], nw["decided_by"], nw["verified"]), ("IT Services", "Claude", ""))
        self.assertEqual(m.role_alias["growth wrangler"]["verified"], "")
        res = self.again()
        # used, and listed to confirm; never pending
        self.assertFalse([i for i in res.pending_items if i["field"] == "sector" or i["raw_value"] == "Growth Wrangler"])
        self.assertEqual(sorted(i["field"] for i in res.to_confirm), ["role", "sector", "seniority"])
        self.assertEqual({a["uuid"]: a["sector"] for a in res.alumni}["id-1"], "IT Services")
        self.assertIn("AI answers to confirm|3", self.notes_of_ops())
        # fix F07: the AI-signed sector and role family are counted as a share of the upload rows
        n = len(res.alumni)
        self.assertIn("Sector: AI estimate, unverified (alumni_clean)|%d of %d rows" % (
            sum(1 for a in res.alumni if a["company_name"] == "Northwind Systems"), n), self.notes_of_ops())
        self.assertIn("Role family: AI estimate, unverified (alumni_clean)|%d of %d rows" % (
            sum(1 for a in res.alumni if a["role"] == "Growth Wrangler"), n), self.notes_of_ops())
        conf = {i["field"]: i for i in res.to_confirm}
        with self.assertRaises(decide.DecisionError):
            self.decide(conf["sector"], "approved", by="Claude", reason="sure")  # an AI never confirms itself
        decide.record(self.run_dir, [conf["sector"]["queue_id"], conf["role"]["queue_id"], conf["seniority"]["queue_id"]],
                      "approved", None, "Asha")               # a person's group approval
        m = Master(self.master)
        nw = [c for c in m.t["companies"] if c["company"] == "Northwind Systems"][0]
        self.assertEqual((nw["sector"], nw["decided_by"], nw["verified"]), ("IT Services", "Asha", "yes"))
        self.assertEqual((m.role_alias["growth wrangler"]["role_family"], m.role_alias["growth wrangler"]["verified"]),
                         ("Marketing", "yes"))
        self.assertEqual(m.seniority_title["growth wrangler"]["verified"], "yes")
        self.assertEqual(self.again().to_confirm, [])
        self.assertIn("Sector: AI estimate, unverified (alumni_clean)|0 of %d rows" % n, self.notes_of_ops())

    def notes_of_ops(self):
        return " ## ".join("|".join(str(c) for c in r[2:4]) for r in sheet_grid(self.ops, "run_summary"))

    def test_ai_answers_to_confirm_do_not_stop_pass_2(self):
        res = self.start(["s08_unused_column.xlsx"])
        res = self.sit(res, answer=lambda i: ("changed", "IT Services", "Claude", "per website") if i["field"] == "sector"
                       else demo_answer(i))
        self.assertTrue(res.to_confirm)
        self.assertFalse(res.pending_items)
        upload, res = pipeline.pass2(self.run_dir)
        self.assertTrue(upload and os.path.exists(upload))

    def test_propose_writes_ai_suggestions_and_a_rule_suggestion_stays(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + self.ROWS)])
        sector, level = self.items(res, "sector")[0], self.items(res, "seniority")[0]
        path = self.write("p.csv", "queue_id,suggestion,confidence,reason\n"
                                   "%s,IT Services,high,Its website sells software\n"
                                   "%s,Boss,high,made up\n"
                                   "%s,Mid,maybe,unsure\n"
                                   "Q-NOPE,x,low,y\n" % (sector["queue_id"], level["queue_id"], level["queue_id"]))
        saved, refused = pipeline.propose(self.run_dir, path)
        self.assertEqual((saved, len(refused)), ([sector["queue_id"]], 3))
        res = self.again()
        s = self.items(res, "sector")[0]
        self.assertEqual((s["suggestion"], s["suggested_by"], s["confidence"]), ("IT Services", "ai", "high"))
        self.decide(s, "approved")                                    # a person approves the AI's suggestion
        self.assertEqual(Master(self.master).company[s["store"]["company_id"]]["verified"], "yes")

    def test_suggest_from_an_earlier_master(self):
        old = os.path.join(self.tmp, "old_master")
        shutil.copytree(self.master, old)
        om = Master(old)
        cid = om.add_company("Northwind Systems")
        om.company[cid].update(sector="IT Services", sector_decided="yes", decided_by="Ops Person")
        om.flush_companies()
        om.upsert("roles", {"alias": "growth wrangler"}, {"alias": "growth wrangler", "role": "Growth Wrangler",
                                                          "role_family": "Marketing", "decided_by": "Ops Person"})
        om.upsert("seniority_rules", {"kind": "title", "text": "growth wrangler"},
                  {"kind": "title", "text": "growth wrangler", "level": "Mid"})
        self.minute += 1
        self.run_dir, self.ops, res = pipeline.pass1(self.master, self.inst, [], [self.write("a.csv", self.ALUMNI + self.ROWS)],
                                                     os.path.join(self.tmp, "out"), now=datetime.datetime(2026, 1, 1, 9, 30),
                                                     suggest_from=old)
        res = self.again()
        got = {i["field"]: (i["suggestion"], i["suggested_by"]) for i in res.pending_items
               if i["field"] == "sector" or i["raw_value"] == "Growth Wrangler"}
        self.assertEqual(got["sector"], ("IT Services", "earlier master"))
        self.assertEqual(got["role"], ("Growth Wrangler|Marketing", "earlier master"))
        self.assertEqual(got["seniority"], ("Mid", "earlier master"))
        # nothing is copied: the run's master learns only from a decision
        self.assertEqual(Master(self.master).role_alias.get("growth wrangler"), None)
        with self.assertRaises(SystemExit):
            pipeline.pass1(self.master, self.inst, [], [self.write("b.csv", self.ALUMNI + self.ROWS)],
                           os.path.join(self.tmp, "out"), suggest_from=self.tmp)       # not a master folder

    def test_an_ai_not_a_company_answer_is_on_the_confirm_list(self):
        # found by the step-10 eval: "Self" answered not_a_company by the AI dropped out of the run's companies
        res = self.start([], [self.write("a.csv", self.ALUMNI + "id-1,MBA,2020,Self,Founder\n")])
        sector = self.items(res, "sector")[0]
        self.decide(sector, "changed", "not_a_company", by="Claude", reason="Self-employed, not an employer")
        res = self.again()
        self.assertEqual([(i["field"], i["suggestion"]) for i in res.to_confirm], [("sector", "not a company")])
        self.decide(res.to_confirm[0], "approved")
        self.assertEqual(self.again().to_confirm, [])

    def test_one_company_with_two_sectors_is_warned(self):
        m = Master(self.master)
        cid = m.add_company("Northwind Systems")
        m.company[cid].update(sector="IT Services", sector_decided="yes")
        m.flush_companies()
        m.t["companies"].append(dict(m.company[cid], sector="Consulting"))   # what a git merge of two answers leaves
        m.save("companies")
        res = self.start([], [self.write("a.csv", self.ALUMNI + self.ROWS)])
        self.assertIn("Company with two sectors|Northwind Systems", self.notes(res))


# ============================================================ batch 3: master lists (F10, F11, F12, F13)

class MasterLists(Base):
    """F10: the program group comes from the degree alone. F12: a new sector or role family only by a person, as new:.
    F13: the fixed numbers live in the code (rulings P82, D95)."""
    ALUMNI = "Alumni ID,Program,Batch,Company,Designation\n"
    def items(self, res, field):
        return [i for i in res.pending_items if i["field"] == field]

    def test_a_bare_branch_takes_its_group_from_the_degree_answer(self):
        m = Master(self.master)                    # this branch's degree was never answered for the institute
        m.t["layout_answers"] = [r for r in m.t["layout_answers"]
                                 if r["question_key"] != clean.gap_key("degree", "Computer Science")]
        m.save("layout_answers")
        res = self.start([], [self.write("a.csv", self.ALUMNI + "id-1,Computer Science,2020,Northwind Systems,Analyst\n")])
        gap = self.items(res, "missing_degree")[0]
        self.decide(gap, "changed", "B.Sc")
        a = self.again().alumni[0]
        # before F10 the branch row's group (Engineering) won over the degree's
        self.assertEqual((a["degree"], a["branch"], a["program_group"]), ("B.Sc", "Computer Science", "Arts and Science"))

    def test_a_branch_answer_takes_no_group(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + "id-1,B.Tech Quantum Plumbing,2020,Northwind Systems,Analyst\n")])
        br = self.items(res, "branch")[0]
        with self.assertRaises(decide.DecisionError):
            self.decide(br, "changed", "Quantum Plumbing|Engineering")
        self.decide(br, "changed", "Quantum Plumbing")
        a = self.again().alumni[0]
        self.assertEqual((a["branch"], a["program_group"]), ("Quantum Plumbing", "Engineering"))
        self.assertEqual(list(Master(self.master).t["branches"][-1]), ["institute_id", "alias", "branch"])

    def test_a_sector_not_in_the_list_is_refused_with_the_closest(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + "id-1,MBA,2020,Northwind Systems,Analyst\n")])
        sector = self.items(res, "sector")[0]
        with self.assertRaises(decide.DecisionError) as e:
            self.decide(sector, "changed", "IT Service")                   # a near miss never becomes a new sector
        self.assertIn("IT Services", str(e.exception))
        self.assertIn("new:IT Service", str(e.exception))
        with self.assertRaises(decide.DecisionError):
            self.decide(sector, "changed", "new:Space Tech", by="Claude", reason="rockets")   # an AI never adds one
        before = len(Master(self.master).t["sectors"])
        self.decide(sector, "changed", "it services")                      # the list's own spelling is kept
        self.assertEqual(len(Master(self.master).t["sectors"]), before)
        cid = sector["store"]["company_id"]
        self.assertEqual(Master(self.master).company[cid]["sector"], "IT Services")

    def test_a_person_adds_a_new_sector_and_role_family_with_new(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI + "id-1,MBA,2020,Northwind Systems,Growth Wrangler\n")])
        self.decide(self.items(res, "sector")[0], "changed", "new:Space Tech")
        role = [i for i in self.items(res, "role") if i["raw_value"] == "Growth Wrangler"][0]
        with self.assertRaises(decide.DecisionError) as e:
            self.decide(role, "changed", "Growth Wrangler|Marketting")
        self.assertIn("Marketing", str(e.exception))
        with self.assertRaises(decide.DecisionError):
            self.decide(role, "changed", "Growth Wrangler|new:Growth", by="Claude", reason="growth roles")
        self.decide(role, "changed", "Growth Wrangler|new:Growth")
        m = Master(self.master)
        self.assertIn("Space Tech", [r["sector"] for r in m.t["sectors"]])
        self.assertIn("Growth", [r["role_family"] for r in m.t["role_families"]])
        a = self.again().alumni[0]
        self.assertEqual((a["sector"], a["role_family"]), ("Space Tech", "Growth"))

    def test_the_fixed_numbers_are_in_the_code(self):
        import master as master_module
        self.assertEqual((master_module.RECRUITER_WINDOW_YEARS, master_module.MIN_BATCH_RECORDS,
                          master_module.HEADER_SCAN_ROWS, master_module.CLOSE_MATCH_RATIO, master_module.PAY_RUPEES_FROM,
                          master_module.PAY_LPA_MAX, master_module.PAY_LPA_MIN), (2, 30, 50, 0.88, 100000, 200, 0.5))
        self.assertTrue(master_module.is_master(self.master))
        self.assertFalse(master_module.is_master(self.tmp))
        self.assertFalse(os.path.exists(os.path.join(self.master, "settings.csv")))


# ============================================================ batch 4: where a question comes from (F02)

class SeenIn(Base):
    """F02: every question lists each file > sheet its value was seen in, with row numbers when a sheet has
    10 rows of it or fewer (rulings P62, P83)."""
    ALUMNI = "Alumni ID,Program,Batch,Company,Designation\n"

    def test_a_question_lists_every_file_and_sheet(self):
        small = self.write("small.csv", self.ALUMNI + "id-1,MBA,2020,Northwind Systems,Growth Wrangler\n"
                                                      "id-2,MBA,2020,Globex Engineering,Analyst\n"
                                                      "id-3,MBA,2020,Northwind Systems,Growth Wrangler\n")
        big = self.write("big.csv", self.ALUMNI + "".join("id-%d,MBA,2021,Initech Labs,Growth Wrangler\n" % n
                                                          for n in range(10, 22)))
        res = self.start([], [small, big])
        role = [i for i in res.pending_items if i["field"] == "role" and i["raw_value"] == "Growth Wrangler"][0]
        self.assertEqual(role["rows_affected"], 14)
        # 2 rows in small.csv: their row numbers; 12 rows in big.csv: more than 10, the count only
        self.assertEqual(role["seen_in"], "small.csv > small (rows 2, 4); big.csv > big (12 rows)")
        self.assertEqual((role["source_file"], role["source_sheet"]), ("small.csv", "small"))
        sector = [i for i in res.pending_items if i["field"] == "sector" and i["raw_value"] == "Northwind Systems"][0]
        self.assertEqual(sector["seen_in"], "small.csv > small (rows 2, 4)")     # sector items carry their sources
        grid = sheet_grid(self.ops, "review_queue")
        col = grid[0].index("seen_in")
        self.assertIn("small.csv > small (rows 2, 4); big.csv > big (12 rows)", [r[col] for r in grid[1:]])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            pipeline.show(self.run_dir)
        self.assertIn("seen in   : small.csv > small (rows 2, 4); big.csv > big (12 rows)", out.getvalue())


# ============================================================ step 11: heading words and the heading row

class HeadingWords(Base):
    def test_a_column_word_maps_a_heading_no_alias_knows(self):
        path = self.write("w_2022-23.csv", "Branch,Name of Recruiting Organisation,Package (LPA)\n"
                                           "Civil Engineering,Northwind Systems,6.5\n")
        res = self.start([path])
        self.assertEqual(self.layout_items(res), [])
        row = self.mapping(res)["Name of Recruiting Organisation"]
        self.assertEqual((row["standard_field"], row["decided_by"]), ("company", "column word"))
        self.assertEqual(len(res.placements), 1)

    def test_a_word_another_column_already_claims_is_asked(self):
        path = self.write("w_2022-23.csv", "Branch,Company,Company Type,Package (LPA)\n"
                                           "Civil Engineering,Northwind Systems,Private,6.5\n")
        res = self.start([path])
        items = self.layout_items(res)
        self.assertEqual([i["raw_value"] for i in items], ["Company Type"])
        self.assertIn("so does Company", items[0]["suggestion_reason"])
        self.assertEqual(self.mapping(res)["Company"]["standard_field"], "company")

    def test_words_naming_two_fields_are_asked(self):
        path = self.write("w_2022-23.csv", "Program Stream,Company,Package (LPA)\nB.Tech CSE,Northwind Systems,6.5\n")
        res = self.start([path])
        items = self.layout_items(res)
        self.assertEqual([i["raw_value"] for i in items], ["Program Stream"])
        self.assertIn("more than one field (branch, program)", items[0]["suggestion_reason"])

    def test_a_known_field_whose_values_do_not_fit_keeps_the_question(self):
        # "Placement Year" names year, but the values under it are names: row 1 is not plainly the heading
        path = self.write("w_2022-23.csv", "Placement Year,Wing,Amount\nNorthwind Systems,Civil,6.5\nGlobex Engineering,Civil,4\n")
        res = self.start([path])
        self.assertIn("header_row", self.fields(res))
        self.assertNotIn("Heading row by shape", [x[1] for x in res.run.summary])

    def test_a_row_with_no_numbers_under_it_keeps_the_question(self):
        path = self.write("w_2022-23.csv", "Firm,Wing,Remarks\nNorthwind Systems,Civil,ok\n")
        res = self.start([path])
        self.assertIn("header_row", self.fields(res))

    def test_one_heading_question_for_sheets_of_one_layout(self):
        rows = [["Firm", "Wing", "Remarks"], ["Northwind Systems", "Civil", "ok"]]
        make_samples.xlsx("two.xlsx", [("2021-22", rows), ("2022-23", rows)], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "two.xlsx")])
        items = [i for i in res.pending_items if i["field"] == "header_row"]
        self.assertEqual(len(items), 1)
        self.assertIn("Same layout on 2 sheets: 2021-22, 2022-23", items[0]["raw_value"])
        self.decide(items[0], "approved")
        res = self.again()
        self.assertNotIn("header_row", self.fields(res))               # one answer, both sheets
        self.assertEqual({(r["source_sheet"], r["raw_header"]) for r in res.run.mapping if r["raw_header"] == "Firm"},
                         {("2021-22", "Firm"), ("2022-23", "Firm")})

    def test_a_typed_row_number_is_saved_for_every_sheet_of_the_layout(self):
        rows = [["Firm", "Wing", "Remarks"]] + [["Northwind Systems", "Civil", "ok"]] * 3
        make_samples.xlsx("two.xlsx", [("2021-22", rows), ("2022-23", rows)], out=self.tmp)
        res = self.start([os.path.join(self.tmp, "two.xlsx")])
        item = [i for i in res.pending_items if i["field"] == "header_row"][0]
        self.assertNotIn("row 4", item["options"])
        self.assertEqual(len(item["store"]["row_keys"]), 2)
        self.decide(item, "changed", "row 4")                           # a row the tool did not offer
        m = Master(self.master)
        self.assertEqual({m.answer(self.inst, k) for k in item["store"]["row_keys"]}, {"4"})


# ============================================================ step 12: trailing empty rows

class TrailingRows(Base):
    def counts(self, res, where):
        return {x[1]: x[2] for x in res.run.summary
                if x[1] in ("Rows read", "Blank rows", "Trailing empty rows", "Data rows") and str(x[3]).startswith(where)}

    def test_empty_rows_after_the_data_are_reported_apart(self):
        path = self.write("t_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n"
                                           ",,\nGlobex Engineering,Civil Engineering,7\n" + ",,\n" * 5)
        res = self.start([path])
        k = self.counts(res, "t_2022-23.csv")
        self.assertEqual(k, {"Rows read": 9, "Blank rows": 1, "Trailing empty rows": 5, "Data rows": 2})
        note = [x[3] for x in res.run.summary if x[1] == "Trailing empty rows"][0]
        self.assertIn("after the last filled row 4", note)
        self.assertEqual(len(res.placements), 2)                         # nothing lost

    def test_no_trailing_rows_is_a_zero_line(self):
        path = self.write("t_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n")
        k = self.counts(self.start([path]), "t_2022-23.csv")
        self.assertEqual((k["Blank rows"], k["Trailing empty rows"]), (0, 0))

    def test_a_footer_row_is_the_last_filled_row(self):
        path = self.write("t_2022-23.csv", "Company,Branch,Package (LPA)\nNorthwind Systems,Civil Engineering,6.5\n"
                                           "Total,,6.5\n,,\n,,\n")
        res = self.start([path])
        k = self.counts(res, "t_2022-23.csv")
        self.assertEqual((k["Blank rows"], k["Trailing empty rows"], k["Data rows"]), (0, 2, 1))


class AutoAddedCompanies(Base):
    """Verify finding #1 (ruling P58): a company pass 1 saves before a person sees it carries a note and is counted in
    run_summary; a person's sector answer confirms it and clears the note."""
    ALUMNI = "Alumni ID,Program,Batch,Company,Designation\nid-1,MBA,2020,Northwind Systems,Senior Analyst\n"

    def row(self):
        return [c for c in Master(self.master).t["companies"] if c["company"] == "Northwind Systems"][0]

    def count(self):
        return [r[3] for r in sheet_grid(self.ops, "run_summary") if r[2] == "New companies added to master, not confirmed"][0]

    def test_pass_1_marks_a_new_company_until_a_person_answers_its_sector(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI)])
        self.assertEqual((self.row()["note"], self.row()["verified"]), (AUTO_ADDED_NOTE, ""))
        self.assertEqual(self.count(), 1)
        sector = [i for i in res.pending_items if i["field"] == "sector"][0]
        self.decide(sector, "changed", "IT Services")
        self.again()
        self.assertEqual((self.row()["note"], self.row()["verified"]), ("", "yes"))
        self.assertEqual(self.count(), 0)

    def test_an_ai_sector_answer_does_not_confirm_the_company(self):
        res = self.start([], [self.write("a.csv", self.ALUMNI)])
        sector = [i for i in res.pending_items if i["field"] == "sector"][0]
        self.decide(sector, "changed", "IT Services", by="Claude", reason="Software firm per its website")
        self.again()
        self.assertEqual((self.row()["note"], self.row()["verified"]), ("Software firm per its website", ""))
        self.assertEqual(self.count(), 0)       # no longer auto-added: it is on the AI confirm list instead


class SplitCompanies(Base):
    """Fix F04 (ruling P66): one company under its initials, an older name or spaced initials is asked, never merged;
    two companies already in master can be merged by a person's answer, which undo splits again; the AI may propose
    pairs; the ops log lists every company spelling the run combined (company_combining)."""
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"

    def rows(self, *companies):
        return "".join("2022-23,B.Tech,Civil Engineering,\"%s\",6\n" % c for c in companies)

    def items(self, res, field):
        return [i for i in res.pending_items if i["field"] == field]

    def known(self, *names):
        m = Master(self.master)
        ids = [m.add_company(n) for n in names]
        m.flush_companies()
        return ids

    def cid(self, name):
        m = Master(self.master)
        return m.company_by_alias.get(m.company_key(name))

    def combining(self):
        return {(r[1], r[2]): r for r in sheet_grid(self.ops, "company_combining")[1:]}

    def test_new_initials_are_asked_and_kept_under_the_full_name(self):
        res = self.start([self.write("p.csv", self.HEAD + self.rows(*["Quantum Ridge Systems"] * 3 + ["QRS"]))])
        it = self.items(res, "company")
        self.assertEqual([i["raw_value"] for i in it], ["QRS"])
        self.assertIn("initials", it[0]["suggestion_reason"])
        self.decide(it[0], "approved")
        res = self.again()
        self.assertEqual({p["company_name"] for p in res.placements}, {"Quantum Ridge Systems"})
        line = self.combining()[("QRS", "Quantum Ridge Systems")]
        self.assertEqual((line[4], line[6]), (1, "Asha"))
        self.assertIn("same company", line[5])

    def test_a_full_name_given_in_the_answer_renames_the_company_and_undo_restores_it(self):
        res = self.start([self.write("p.csv", self.HEAD + self.rows(*["QRS"] * 3 + ["Quantum Ridge Systems"]))])
        it = self.items(res, "company")[0]
        qrs = self.cid("QRS")
        self.decide(it, "changed", "%s|Quantum Ridge Systems" % qrs)
        res = self.again()
        self.assertEqual({(p["company_id"], p["company_name"]) for p in res.placements}, {(qrs, "Quantum Ridge Systems")})
        self.assertEqual(self.combining()[("QRS", "Quantum Ridge Systems")][4], 3)     # the initials stay a spelling
        decide.undo(self.run_dir, [it["queue_id"]], "Asha")
        self.assertEqual(Master(self.master).company[qrs]["company"], "QRS")
        res = self.again()
        self.assertEqual([i["raw_value"] for i in self.items(res, "company")], ["Quantum Ridge Systems"])

    def test_spaced_initials_and_an_older_name_inside_a_merged_name_are_asked(self):
        res = self.start([self.write("p.csv", self.HEAD + self.rows(
            "JK Bank", "JK Bank", "J K Bank Group & Co.", "KMT", "KMT", "KMTVerdant", "Kestrel Consulting Engineers",
            "KCS"))])
        asked = {i["raw_value"]: i for i in self.items(res, "company")}
        self.assertEqual(sorted(asked), ["J K Bank Group & Co.", "KMTVerdant"])   # KCS is not KCE: not asked
        self.assertIn("starts or ends", asked["KMTVerdant"]["suggestion_reason"])

    def test_two_known_companies_are_asked_merged_and_split_again(self):
        qrs, full = self.known("QRS", "Quantum Ridge Systems")
        res = self.start([self.write("p.csv", self.HEAD + self.rows("QRS", "QRS", "Quantum Ridge Systems"))])
        self.assertEqual(self.items(res, "company"), [])
        pair = self.items(res, "company_pair")
        self.assertEqual(len(pair), 1)
        self.assertEqual((pair[0]["suggestion"], pair[0]["rows_affected"], pair[0]["suggested_by"]), (full, 3, "rule"))
        upload, res2 = pipeline.pass2(self.run_dir)
        self.assertIsNone(upload)                                       # a pair question stops pass 2 like any other
        with self.assertRaises(decide.DecisionError):
            self.decide(pair[0], "approved", by="Claude", reason="same firm")   # only a person merges
        with self.assertRaises(decide.DecisionError):
            self.decide(pair[0], "changed", "C-00000000")
        self.decide(pair[0], "approved")
        m = Master(self.master)
        self.assertNotIn(qrs, m.company)
        self.assertEqual(m.company_by_alias[m.company_key("QRS")], full)
        res = self.again()
        self.assertEqual({p["company_id"] for p in res.placements}, {full})
        self.assertEqual(self.items(res, "company_pair"), [])
        line = self.combining()[("QRS", "Quantum Ridge Systems")]
        self.assertEqual((line[3], line[4], line[6]), (full, 2, "Asha"))
        self.assertIn("Merged", line[5])
        decide.undo(self.run_dir, [pair[0]["queue_id"]], "Asha")
        m = Master(self.master)
        self.assertEqual((m.company[qrs]["company"], m.company_by_alias[m.company_key("QRS")]), ("QRS", qrs))
        res = self.again()
        self.assertEqual(len(self.items(res, "company_pair")), 1)
        self.assertEqual(self.combining(), {})

    def test_a_merge_can_take_a_full_name_and_keeps_a_persons_sector(self):
        jk, jkg = self.known("JK Bank", "J K Bank Group & Co.")
        m = Master(self.master)
        m.company[jk].update(sector="Banking", sector_decided="yes", decided_by="Asha", verified="yes")
        m.save("companies")
        res = self.start([self.write("p.csv", self.HEAD + self.rows("JK Bank", "J K Bank Group & Co."))])
        pair = self.items(res, "company_pair")[0]
        self.assertIn("starts or ends", pair["suggestion_reason"])
        self.decide(pair, "changed", "%s|JK Bank Group" % jkg)
        m = Master(self.master)
        self.assertEqual((m.company[jkg]["company"], m.company[jkg]["sector"]), ("JK Bank Group", "Banking"))
        res = self.again()
        self.assertEqual({p["company_name"] for p in res.placements}, {"JK Bank Group"})

    def test_a_merge_may_keep_one_id_under_the_other_companys_name(self):
        # 3.5.1: a hub ("QRS") kept under the name of the company it absorbs, then another pair folded into it
        qrs, full, prefix = self.known("QRS", "Quantum Ridge Systems", "QRSolutions")
        res = self.start([self.write("p.csv", self.HEAD + self.rows("QRS", "Quantum Ridge Systems", "QRSolutions"))])
        pairs = {tuple(sorted((i["store"]["a"], i["store"]["b"]))): i for i in self.items(res, "company_pair")}
        self.decide(pairs[tuple(sorted((qrs, full)))], "changed", "%s|Quantum Ridge Systems" % qrs)
        self.decide(pairs[tuple(sorted((qrs, prefix)))], "changed", qrs)
        m = Master(self.master)
        self.assertEqual((m.company[qrs]["company"], full in m.company, prefix in m.company), ("Quantum Ridge Systems", False, False))
        res = self.again()
        self.assertEqual({p["company_id"] for p in res.placements}, {qrs})

    def test_different_is_never_asked_again_and_old_checks_are_left_alone(self):
        self.known("KMT", "KMTVerdant", "Vantorix", "Vantorix Technology Solutions")
        res = self.start([self.write("p.csv", self.HEAD + self.rows(
            "KMT", "KMTVerdant", "Vantorix", "Vantorix Technology Solutions"))])
        pair = self.items(res, "company_pair")
        self.assertEqual([p["raw_value"].split(" (")[0] for p in pair], ["KMT"])   # the 'contains' pair was asked earlier
        self.decide(pair[0], "changed", "different")
        res = self.again()
        self.assertEqual(self.items(res, "company_pair"), [])
        res = self.start([self.write("p2.csv", self.HEAD + self.rows("KMT", "KMTVerdant"))])
        self.assertEqual(self.items(res, "company_pair"), [])

    def test_new_on_a_company_question_is_remembered_as_different(self):
        res = self.start([self.write("p.csv", self.HEAD + self.rows("KMT", "KMT", "KMTVerdant"))])
        self.decide(self.items(res, "company")[0], "rejected")
        res = self.again()
        self.assertEqual((self.items(res, "company"), self.items(res, "company_pair")), ([], []))

    def test_the_ai_proposes_pairs_and_a_person_decides(self):
        a, b, c = self.known("Northwind Systems", "Helix Freight", "Orbis Logistics")
        res = self.start([self.write("p.csv", self.HEAD + self.rows("Helix Freight", "Orbis Logistics"))])
        self.assertEqual(self.items(res, "company_pair"), [])
        path = self.write("pairs.csv", "company_a,company_b,keep,confidence,reason\n"
                                       "%s,%s,%s|Orbis Logistics Group,high,Helix was renamed Orbis in 2022\n"
                                       "%s,C-00000000,%s,high,x\n"
                                       "%s,%s,%s,medium,\n" % (b, c, c, a, a, a, b, a))
        saved, refused = pipeline.save_pairs(self.run_dir, path)
        self.assertEqual((len(saved), len(refused)), (1, 2))
        res = self.again()
        pair = self.items(res, "company_pair")
        self.assertEqual((len(pair), pair[0]["suggested_by"], pair[0]["suggestion"]),
                         (1, "ai", "%s|Orbis Logistics Group" % c))
        self.decide(pair[0], "approved")
        res = self.again()
        self.assertEqual({p["company_name"] for p in res.placements}, {"Orbis Logistics Group"})
        self.assertEqual(self.items(res, "company_pair"), [])
        self.assertIn("renamed", self.combining()[("Helix Freight", "Orbis Logistics Group")][5])


def sheet_grid(path, name):
    for sh in read_xlsx(path):
        if sh.name == name:
            return sh.grid
    raise KeyError(name)


class IdenticalRows(Base):
    """Identical placement rows in one sheet: one summary question per run, keep_all or keep_one (owner's ruling,
    raw-data-cleanup 4.3.0). Rows are never removed unless a person chose keep_one."""
    HEAD = "Year,Program,Branch,Company,Package (LPA)\n"
    IDENTICAL_KEPT = False
    ROWS = ("2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n"
            "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n"
            "2022-23 , b.tech,Civil Engineering,northwind systems ,6\n"   # the same once spaces and case are ignored
            "2022-23,B.Tech,Civil Engineering,Globex Engineering,7\n"
            "2022-23,B.Tech,Civil Engineering,Globex Engineering,7\n"
            "2022-23,B.Tech,Civil Engineering,Initrode Analytics,8\n")

    def asked(self, res):
        return [i for i in res.pending_items if i["field"] == "identical_rows"]

    def balance_ok(self, res):
        return all(r[13] == "OK" for r in pipeline.row_balance(res) if r[13])

    def test_one_summary_question_and_the_rows_wait(self):
        res = self.start([self.write("p.csv", self.HEAD + self.ROWS)])
        items = self.asked(res)
        self.assertEqual(len(items), 1)                         # one question for the run, not one per group
        it = items[0]
        self.assertEqual(it["rows_affected"], 5)
        self.assertIn("5 placement rows", it["raw_value"])
        self.assertIn("2 groups", it["raw_value"])
        self.assertEqual(it["suggestion"], "keep_all")
        self.assertEqual(it["source_file"], "p.csv")
        # only the row with no twin goes on; the repeats wait for the answer, and pass 2 is refused
        self.assertEqual([r["company_name"] for r in res.placements], ["Initrode Analytics"])
        self.assertTrue(self.balance_ok(res))
        upload, _ = pipeline.pass2(self.run_dir)
        self.assertIsNone(upload)
        groups = sheet(self.ops, "identical_rows")
        self.assertEqual(sorted((g["times"], g["source_rows"]) for g in groups), [(2, "5, 6"), (3, "2, 3, 4")])

    def test_keep_all_counts_every_row(self):
        res = self.start([self.write("p.csv", self.HEAD + self.ROWS)])
        decide.record(self.run_dir, [self.asked(res)[0]["queue_id"]], "approved", None, "Asha")
        res = self.again()
        self.assertFalse(self.asked(res))
        self.assertEqual(len(res.placements), 6)
        self.assertFalse([h for h in res.held if h["hold_reason"] == "identical_left_out"])
        self.assertIn("Decision: keep_all (Asha)", self.notes(res))
        self.assertTrue(self.balance_ok(res))

    def test_keep_one_leaves_the_repeats_out_and_undo_brings_them_back(self):
        res = self.start([self.write("p.csv", self.HEAD + self.ROWS)])
        qid = self.asked(res)[0]["queue_id"]
        decide.record(self.run_dir, [qid], "changed", "keep_one", "Asha")
        res = self.again()
        self.assertEqual(sorted(r["company_name"] for r in res.placements),
                         ["Globex Engineering", "Initrode Analytics", "Northwind Systems"])
        out = [h for h in res.held if h["hold_reason"] == "identical_left_out"]
        self.assertEqual(sorted(h["source_row"] for h in out), [3, 4, 6])
        self.assertTrue(all(h["decision"] == "left_out" and h["decided_by"] == "Asha" for h in out))
        self.assertFalse(res.pending_held)                      # a person's answer: nothing left to decide
        self.assertTrue(self.balance_ok(res))
        merged = [r for r in pipeline.row_balance(res) if r[3] != "total" and r[0] == "placements"]
        self.assertEqual(merged[0][12], 3)
        decide.undo(self.run_dir, [qid], "Asha")
        self.assertEqual(len(self.asked(self.again())), 1)      # asked again after undo

    def test_rows_in_different_sheets_or_years_are_not_identical(self):
        res = self.start([self.write("a.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n"
                                                          "2021-22,B.Tech,Civil Engineering,Northwind Systems,6\n"),
                          self.write("b.csv", self.HEAD + "2020-21,B.Tech,Civil Engineering,Northwind Systems,6\n")])
        self.assertFalse(self.asked(res))
        self.assertEqual(len(res.placements), 3)

    def test_keep_one_ids_are_unique_and_a_second_pass_gives_the_same_result(self):
        res = self.start([self.write("p.csv", self.HEAD + self.ROWS + self.ROWS)])
        decide.record(self.run_dir, [self.asked(res)[0]["queue_id"]], "changed", "keep_one", "Asha")
        res = self.again()
        ids = [h["held_id"] for h in res.held if h["hold_reason"] == "identical_left_out"]
        self.assertEqual(len(ids), 9)                           # 12 rows in 3 groups: 3 kept
        self.assertEqual(len(set(ids)), 9)
        again = self.again()
        self.assertEqual(sorted(r["placement_id"] for r in again.placements), sorted(r["placement_id"] for r in res.placements))
        self.assertEqual(sorted(h["held_id"] for h in again.held), sorted(h["held_id"] for h in res.held))

    def test_an_expanded_counts_cell_is_never_asked_as_identical_rows(self):
        res = self.start([self.write("counts.csv", "Company,2021-22,2022-23\nNorthwind Systems,12,15\nGlobex Engineering,3,4\n")])
        for _ in range(3):
            for i in self.layout_items(res):
                if i["field"] == "table_shape":
                    self.decide(i, "changed", "wide_counts_expand")
                elif i["suggestion"] and i["field"] != "identical_rows":
                    self.decide(i, "approved")
            res = self.again()
        self.assertFalse(self.asked(res))                       # a cell of 12 is 12 students on purpose
        self.assertEqual(len(res.placements), 12 + 15 + 3 + 4)

    def test_held_rows_a_person_released_are_not_grouped(self):
        res = self.start([self.write("p.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,,6\n"
                                                          "2022-23,B.Tech,Civil Engineering,,6\n")])
        held = [h for h in res.pending_held if h["hold_reason"] == "company_missing"]
        self.assertEqual(len(held), 2)
        # one answer covers both identical held cells; the person has decided these rows, so they are not asked again
        decide.record(self.run_dir, [held[0]["held_id"]], "changed", "company=Northwind Systems", "Asha", kind="held")
        res = self.again()
        self.assertFalse(self.asked(res))
        self.assertEqual(len(res.placements), 2)

    def test_keep_one_with_a_year_overlap_merge(self):
        a = self.write("a.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n" * 2)
        b = self.write("b.csv", self.HEAD + "2022-23,B.Tech,Civil Engineering,Northwind Systems,6\n"
                                            "2022-23,B.Tech,Civil Engineering,Globex Engineering,7\n")
        res = self.start([a, b])
        overlap = [i for i in res.pending_items if i["field"] == "year_overlap"][0]
        self.decide(overlap, "changed", "merge")
        res = self.again()
        decide.record(self.run_dir, [self.asked(res)[0]["queue_id"]], "changed", "keep_one", "Asha")
        res = self.again()
        # a.csv keeps one Northwind row (keep_one), and merge counts the Northwind in both files once
        self.assertEqual(sorted(r["company_name"] for r in res.placements), ["Globex Engineering", "Northwind Systems"])
        self.assertEqual(sorted(h["hold_reason"] for h in res.held), ["identical_left_out", "overlap_left_out"])
        self.assertTrue(self.balance_ok(res))

    def test_a_changed_file_is_asked_again(self):
        path = self.write("p.csv", self.HEAD + self.ROWS)
        res = self.start([path])
        decide.record(self.run_dir, [self.asked(res)[0]["queue_id"]], "approved", None, "Asha")
        self.write("p.csv", self.HEAD + self.ROWS + "2022-23,B.Tech,Civil Engineering,Initrode Analytics,8\n")
        self.assertEqual(len(self.asked(self.start([path]))), 1)   # the answer belongs to the file as it was


if __name__ == "__main__":
    unittest.main()
