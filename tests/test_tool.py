"""Tests on made-up sample files only. Run:  python -m unittest discover -s tests -v

The code under test is the skill: skills/raw-data-cleanup/scripts. Each test copies the skill's
master/ to a temporary folder, so the skill's master lists are never touched.
"""
import datetime
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.join(ROOT, "skills", "raw-data-cleanup")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
sys.path.insert(0, HERE)

import clean            # noqa: E402
import decide           # noqa: E402
import make_samples     # noqa: E402
import pipeline         # noqa: E402
from master import Master   # noqa: E402
from xlsx_io import read_xlsx   # noqa: E402

SAMPLES = os.path.join(ROOT, "samples")
LAYOUT_FIELDS = {"header_row", "column_mapping", "column_conflict", "pay_unit", "pay_range", "year_meaning",
                 "year_missing", "table_shape", "table_split", "make_alumni_ids", "refused_acknowledge", "csv_delimiter", "year_overlap"}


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
        name = {"cse": "Computer Science and Engineering|Engineering",
                "ece": "Electronics and Communication Engineering|Engineering"}.get(raw)
        return ("changed", name, "Asha", "") if name else None
    if f == "degree":
        return ("changed", "Integrated Dual Programme|bachelor|Engineering|integrated dual programme", "Asha", "")
    if f == "role":
        if raw in ("Software Engineer", "Senior Software Engineer"):
            return ("changed", "%s|Software Engineering" % raw, "Asha", "")
        return ("left_blank", None, "Asha", "")
    if f == "founder":
        if raw == "Business":
            return ("changed", "no", "Asha", "")
        return ("changed", "no", "ai", "A staff role in the founder's office, not the founder")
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
        return ("changed", "company=Acme Castings || company=Globex Engineering")
    if r == "company_missing":
        return ("rejected", None)
    if r == "pay_unreadable":
        return ("changed", "pay=7")
    if r == "duplicate_id_conflict":
        return ("rejected", None) if "Team Lead" in h["raw_values"] else None
    return None


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="cleanup_test_")
        self.master = os.path.join(self.tmp, "master")
        shutil.copytree(os.path.join(SKILL, "master"), self.master)
        self.inst = Master(self.master).add_institute("Demo Institute of Technology")
        self.minute = 0

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def start(self, placements=(), alumni=()):
        self.minute += 1
        now = datetime.datetime(2026, 1, 1, 9, self.minute)
        self.run_dir, self.ops, res = pipeline.pass1(self.master, self.inst, [sample(p) if not os.path.isabs(p) else p for p in placements],
                                                     [sample(p) if not os.path.isabs(p) else p for p in alumni],
                                                     os.path.join(self.tmp, "out"), now=now)
        return res

    def again(self):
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
        got = {(r[3], r[4]) for r in res.placements}
        self.assertEqual(got, {("B.Tech", "Computer Science and Engineering"), ("B.Tech", "Mechanical Engineering"),
                               ("B.Tech", "Civil Engineering"), ("B.E.", "Information Technology")})

    def test_05_pay_in_rupees_and_per_month(self):
        res = self.start(["s05_pay_units.xlsx"])
        # two headings are new to the tool ("Annual CTC (Rs. per annum)", "Salary per month"): asked once, as pay
        asked = [i for i in res.pending_items if i["field"] == "column_mapping"]
        self.assertEqual(sorted(i["raw_value"] for i in asked), ["Annual CTC (Rs. per annum)", "Salary per month"])
        self.assertEqual({i["suggestion"] for i in asked}, {"pay"})
        for i in asked:
            self.decide(i, "approved")
        res = self.again()
        # the sheet that states no unit holds only numbers of 100000 or more: rupees per year by the
        # fixed rule, so nothing is asked
        self.assertEqual([i for i in res.pending_items if i["field"] == "pay_unit"], [])
        by_year = {}
        for r in res.placements:
            by_year.setdefault(r[2], set()).add(r[6])
        self.assertEqual(by_year[2023], {6.5, 4.8, 12})       # rupees per year / 100000
        self.assertEqual(by_year[2022], {5.4, 7.2, 4.56})     # rupees per month x 12 / 100000
        self.assertEqual(by_year[2021], {6.5, 7.2, 4.8})      # no unit stated: 650000 is 6.5 LPA
        rules = {c["rule"] for c in sheet(self.ops, "change_log") if c["column"] == "pay_lpa"}
        self.assertEqual(rules, {"pay_unit_converted"})       # every conversion is logged

    def test_06_year_only_in_sheet_name(self):
        res = self.start(["s06_year_in_sheet_name.xlsx"])
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual({r[2] for r in res.placements}, {2024})

    def test_07_wide_one_column_per_year(self):
        res = self.start(["s07_wide_by_year.xlsx"])
        # only one known heading ("Company"), so the heading row itself is asked first
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["header_row"])
        self.assertEqual(res.pending_items[0]["suggestion"], "row 1")
        self.decide(res.pending_items[0], "approved")
        res = self.again()
        shapes = [i for i in res.pending_items if i["field"] == "table_shape"]
        self.assertEqual(len(shapes), 1)
        self.assertEqual(shapes[0]["suggestion"], "wide_by_year_pay")
        self.assertEqual(res.placements, [])                  # nothing reshaped before a person confirms
        self.decide(shapes[0], "approved")
        res = self.sit(self.again(), held=None)
        self.assertEqual(self.layout_items(res), [])
        self.assertEqual(sorted((r[2], r[6]) for r in res.placements),
                         [(2022, 5.5), (2022, 9.5), (2023, 4.2), (2023, 6.5), (2024, 4.8), (2024, 7.25), (2024, 11.75)])

    def counts_sheet(self):
        res = self.start(["s07b_wide_counts.xlsx"])
        self.decide(res.pending_items[0], "approved")         # the heading row
        res = self.again()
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
        self.assertEqual({r[6] for r in res.placements}, {None})         # no pay is invented
        self.assertEqual(len({r[0] for r in res.placements}), 43)        # every record has its own ID
        m = Master(self.master)
        placed = {}
        for r in res.placements:
            k = (m.company[r[5]]["company"], r[2])
            placed[k] = placed.get(k, 0) + 1
        self.assertEqual(placed[("Northwind Systems", 2022)], 12)
        self.assertEqual(placed[("Globex Engineering", 2023)], 4)
        self.assertNotIn(("Globex Engineering", 2024), placed)           # a blank cell is no students
        batch = {b[1]: b for b in res.batches}
        self.assertEqual(batch[2022][2], 15)                             # students_placed
        self.assertIsNone(batch[2022][4])                                # no pay, so no median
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
        others = [a[-1] for a in res.audit]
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
        self.assertEqual(sorted(i["raw_value"] for i in self.layout_items(res)), ["Amount", "Firm", "Stream Name"])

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
        self.assertEqual(sorted(r[6] for r in res.placements), [4.2, 5, 6.5])
        self.assertEqual({r[2] for r in res.placements}, {2023})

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
        self.assertEqual(sorted(r[6] for r in res.placements), [4.2, 6.5])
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
        self.assertEqual(sorted(r[6] for r in res.placements), [5, 6.5, 7])
        self.assertIn("2 wide rows became 3 placement records", self.notes(res))

    def test_single_year_in_the_name_is_asked_once(self):
        path = self.write("Placements 2023.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6.5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_meaning"])
        self.assertEqual(res.placements, [])
        self.decide(res.pending_items[0], "changed", "start")
        res = self.again()
        self.assertEqual({r[2] for r in res.placements}, {2024})
        path2 = self.write("Placements 2024.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,7\n")
        res = self.start([path2])
        self.assertEqual(self.layout_items(res), [])          # same pattern: not asked again
        self.assertEqual({r[2] for r in res.placements}, {2025})

    def test_no_year_anywhere_is_asked(self):
        path = self.write("placements.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6.5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["year_missing"])
        with self.assertRaises(decide.DecisionError):
            self.decide(res.pending_items[0], "changed", "last year")
        self.decide(res.pending_items[0], "changed", "2023")
        self.assertEqual({r[2] for r in self.again().placements}, {2023})

    def test_pay_ranges_are_asked_never_assumed(self):
        path = self.write("ranges_2022-23.csv", "Program,Branch,Company,Package (LPA)\nB.Tech,Civil Engineering,Northwind Systems,6-8\n"
                                                "B.Tech,Civil Engineering,Globex Engineering,5\n")
        res = self.start([path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["pay_range"])
        self.assertEqual(res.pending_items[0]["suggestion"], "")
        self.decide(res.pending_items[0], "changed", "lower")
        self.assertEqual(sorted(r[6] for r in self.again().placements), [5, 6])

    def test_alumni_without_an_id_column(self):
        path = self.write("alumni.csv", "Program,Batch,Company,Designation\nMBA,2020,Northwind Systems,Analyst\nMBA,2020,Northwind Systems,Analyst\n")
        res = self.start([], [path])
        self.assertEqual([i["field"] for i in self.layout_items(res)], ["make_alumni_ids"])
        self.decide(res.pending_items[0], "approved")
        res = self.again()
        res = self.sit(res, held=None)
        self.assertEqual(len(res.alumni), 2)                  # identical rows stay two records
        self.assertEqual(len({a[0] for a in res.alumni}), 2)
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
        self.assertEqual(sorted(r[6] for r in res.placements), [4.2, 6.5])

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
        self.assertFalse([f for f in os.listdir(self.run_dir) if f.startswith("upload_")])
        # one item left is still enough to stop it
        res = self.sit(res, answer=lambda i: None if i["raw_value"] == "Business" else demo_answer(i))
        self.assertEqual([i["raw_value"] for i in res.pending_items], ["Business", "Business"])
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
        # every sheet: rows read = non-data + blank + data
        by = {}
        for r in rows:
            if r["measure"] in ("Rows read", "Non-data rows", "Blank rows", "Data rows"):
                by.setdefault(r["note"].split(":")[0], {})[r["measure"]] = r["value"]
        self.assertEqual(len(by), 4)
        for where, k in by.items():
            self.assertEqual(k["Rows read"], k["Non-data rows"] + k["Blank rows"] + k["Data rows"], where)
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
        # 44 + 36 + 33 data rows, plus one extra record from the split two-company row
        self.assertEqual(c["records"], 114)
        self.assertEqual(len(res.placements), c["clean"] + c["fixed"])
        self.assertEqual(c["excluded"], 2)                     # internship-only row, and the row with no company
        self.assertEqual(c["held"] + c["waiting"], 0)
        self.assertEqual(len(sheet(upload, "placements_clean")), len(res.placements))
        self.assertEqual(len(sheet(self.ops, "audit")), len(res.placements) + len(res.alumni))

    def test_upload_workbook_shape(self):
        upload, res = self.full()
        self.assertEqual([s.name for s in read_xlsx(upload)],
                         ["placements_clean", "alumni_clean", "company_summary", "batch_summary"])
        # the column lists are written out here on purpose: they are the contract in docs/output_structure.md
        self.assertEqual(list(sheet(upload, "placements_clean")[0]),
                         ["placement_id", "institute_id", "graduating_year", "degree", "branch", "company_id", "pay_lpa"])
        self.assertEqual(list(sheet(upload, "alumni_clean")[0]),
                         ["alumni_record_id", "institute_id", "program_group", "degree", "degree_level", "branch",
                          "graduating_year", "company_id", "employer_type", "role", "role_family", "seniority_level",
                          "is_founder"])
        self.assertEqual(list(sheet(upload, "company_summary")[0]),
                         ["company_id", "institute_id", "company", "sector", "students_placed_total", "first_seen_year",
                          "last_seen_year", "years_active", "alumni_count", "recruiter_status", "is_untapped",
                          "has_alumni_today"])
        self.assertEqual(list(sheet(upload, "batch_summary")[0]),
                         ["institute_id", "graduating_year", "students_placed", "recruiters", "pay_median", "band_lt4",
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
                          "review_queue", "change_log", "audit", "suggestions"])
        for r in sheet(upload, "placements_clean"):
            self.assertIsInstance(r["pay_lpa"], (int, float))
            self.assertTrue(r["company_id"].startswith("C-"))
        batches = {b["graduating_year"]: b for b in sheet(upload, "batch_summary")}
        self.assertEqual(batches[2022]["stayed_note"], "estimate")
        self.assertEqual(batches[2023]["stayed_note"], "too few to read")
        self.assertIsNone(batches[2023]["stayed_share"])
        self.assertEqual(batches[2024]["stayed_note"], "no alumni yet")
        for b in batches.values():
            self.assertEqual(b["students_placed"], b["band_lt4"] + b["band_4_6"] + b["band_6_10"] + b["band_10_20"] + b["band_20_plus"])

    def test_ids_identical_on_second_run_and_after_shuffling(self):
        upload, res = self.full()
        p1 = sorted(r[0] for r in res.placements)
        a1 = sorted(r[0] for r in res.alumni)
        c1 = sorted(r[0] for r in res.companies)
        self.assertEqual(len(set(p1)), len(p1))
        # second run, same master
        _, res2 = pipeline.pass2(self.run_dir)
        self.assertEqual(sorted(r[0] for r in res2.placements), p1)
        res3 = self.start(*self.FILES)
        self.assertEqual(res3.pending_items + res3.pending_held, [])    # nothing is asked twice
        self.assertEqual(sorted(r[0] for r in res3.placements), p1)
        # the same rows in another order, in a fresh master with the same decisions
        other = os.path.join(self.tmp, "shuffled")
        os.makedirs(other)
        make_samples.demo_files(out=other, shuffle=99)
        self.master = os.path.join(self.tmp, "master2")
        shutil.copytree(os.path.join(SKILL, "master"), self.master)
        Master(self.master).add_institute("Demo Institute of Technology")
        res4 = self.start([os.path.join(other, "demo_placements.xlsx")], [os.path.join(other, "demo_alumni.csv")])
        res4 = self.sit(res4)
        _, res4 = pipeline.pass2(self.run_dir)
        self.assertEqual(sorted(r[0] for r in res4.placements), p1)
        self.assertEqual(sorted(r[0] for r in res4.alumni), a1)
        self.assertEqual(sorted(r[0] for r in res4.companies), c1)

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
        names = {c["company"] for c in sheet(upload, "company_summary")}
        self.assertIn("Vertex Software (I) Pvt. Ltd.", names)
        notes = {a["offer_note"] for a in sheet(self.ops, "audit") if a["offer_note"]}
        self.assertEqual(notes, {"P"})                        # known tags move to audit; (I) did not become one

    def test_identical_rows_are_kept(self):
        upload, res = self.full()
        # sheet 2021-22: the 34 patterned rows repeat every 15, so "B.Tech, CSE, Northwind Systems, 4.5"
        # is there 3 times (rows 0, 15, 30), and the generator adds one more copy: 4 identical rows
        nw = Master(self.master).company_by_alias["northwindsystems"]
        cse = "Computer Science and Engineering"
        same = sorted(r[0] for r in res.placements if (r[2], r[4], r[5], r[6]) == (2022, cse, nw, 4.5))
        self.assertEqual(len(same), 4)
        self.assertEqual(len({i.rsplit("-", 1)[0] for i in same}), 1)          # one fingerprint
        self.assertEqual([i.rsplit("-", 1)[1] for i in same], ["01", "02", "03", "04"])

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
            by_title.setdefault(audit[a["alumni_record_id"]]["raw_designation"], []).append(a)
        self.assertEqual(by_title["Founder & CEO"][0]["is_founder"], "yes")
        self.assertEqual(by_title["Co-Founder"][0]["is_founder"], "yes")
        self.assertEqual(by_title["CEO"][0]["is_founder"], "no")
        self.assertEqual(by_title["Business Analyst"][0]["is_founder"], "no")
        self.assertEqual(by_title["Product Owner"][0]["is_founder"], "no")
        self.assertEqual(by_title["Senior Software Engineer"][0]["seniority_level"], "Senior")
        self.assertIsNone(by_title["Software Engineer"][0]["seniority_level"])     # no level word: blank
        self.assertEqual(by_title["Assistant Manager"][0]["seniority_level"], "Mid")
        self.assertEqual(by_title["Director of Engineering"][0]["seniority_level"], "Leadership")
        self.assertEqual(len(al), 57)          # 59 rows: one identical repeat merged, one conflicting copy rejected
        self.assertEqual(res.counts["alumni"]["merged"], 1)
        blank_year = [a for a in al if a["graduating_year"] is None]
        self.assertEqual(len(blank_year), 1)                                       # the #VALUE! batch
        unknown = [a for a in al if a["employer_type"] == "unknown"]
        self.assertEqual(len(unknown), 2)                                          # "NA" and "Self"
        self.assertEqual({a["program_group"] for a in al}, {"Engineering", "Management", "Arts and Science", "Design"})
        comp = {c["company"]: c for c in sheet(upload, "company_summary")}
        self.assertEqual(comp["Initech Labs"]["is_untapped"], "yes")
        self.assertEqual(comp["Initech Labs"]["recruiter_status"], "never")
        self.assertEqual(comp["Northwind Systems"]["has_alumni_today"], "yes")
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
        self.assertEqual(sorted(r[6] for r in res.placements), [4, 5, 6.5])
        self.assertEqual([h["hold_reason"] for h in res.pending_held], ["not_data_unclear"])
        self.assertIn("footer rows 6", self.notes(res))
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "approved", None, "Asha", kind="held")
        self.assertEqual(sorted(r[6] for r in self.again().placements), [4, 5, 6.5, 7])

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
        self.assertEqual(Master(self.master).company[res.placements[0][5]]["company"], "Northwind Systems")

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
        self.assertEqual(len({r[5] for r in res.placements}), 2)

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
        self.assertEqual(len({r[5] for r in res.placements}), 1)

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
        self.assertEqual(sorted(r[6] for r in res.placements), [6.5, 8])             # 800000 is 8 LPA
        held = res.pending_held
        self.assertEqual([h["hold_reason"] for h in held], ["pay_unreadable"])       # 45000 LPA cannot be right
        # a typed pay must fit the LPA range too (ruling P40): the row stays held and the person is asked again
        decide.record(self.run_dir, [held[0]["held_id"]], "changed", "pay=250", "Asha", kind="held")
        res = self.again()
        self.assertEqual(sorted(r[6] for r in res.placements), [6.5, 8])
        self.assertIn("pay_confirmed=yes", res.pending_held[0]["suggestion"])
        # a rare pay is taken once the person confirms it
        decide.record(self.run_dir, [held[0]["held_id"]], "changed", "pay=250;pay_confirmed=yes", "Asha", kind="held")
        self.assertEqual(sorted(r[6] for r in self.again().placements), [6.5, 8, 250])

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
        self.assertEqual((res.pending_held, [r[6] for r in res.placements]), ([], [7]))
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
        self.assertEqual(pipeline.load_decisions(self.run_dir)[role["queue_id"]]["decision"], "left_blank")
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
        run_dir = os.path.join(out, os.listdir(out)[0])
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
        items = self.layout_items(res)
        self.assertEqual([i["field"] for i in items], ["header_row"])
        self.decide(items[0], "changed", "row 60")
        res = self.again()
        self.assertNotIn("header_row", self.fields(res))               # answered once, not asked for ever
        self.assertEqual(sorted(i["raw_value"] for i in self.layout_items(res)), ["Amount", "Firm", "Stream Name"])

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
        self.assertEqual(sorted((r[2], r[6]) for r in res.placements), [(2022, 5.5), (2023, 6.5), (2024, 7.25)])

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
        self.assertEqual((sorted(r[6] for r in res.placements), res.pending_held), ([5, 6], []))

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
                   "ClaudeCode", "GitHub Copilot", "Claude Opus", "Sonnet", "OpenAI", "Codex"):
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
        item = self.layout_items(res)[0]
        self.assertEqual((item["field"], item["suggestion"]), ("header_row", "row 1"))
        self.assertNotIn(">", item["samples"].split("||")[0])            # row 1 alone, not joined with row 2
        self.decide(item, "approved")
        res = self.again()
        rows = {x[1]: x[2] for x in res.run.summary if x[1] in ("Data rows", "Non-data rows")}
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
        ids = [a[0] for a in res.alumni]
        self.assertEqual(len(ids), len(set(ids)))
        decide.record(self.run_dir, by_reason["record_id_missing"], "changed", "record_id=id-4", "Asha", kind="held")
        decide.record(self.run_dir, by_reason["duplicate_id_conflict"][:1], "rejected", None, "Asha", kind="held")
        res = self.sit(self.again(), held=None)
        self.assertEqual(res.pending_held, [])
        ids = sorted(a[0] for a in res.alumni)
        self.assertEqual(ids, ["%s-id-%d" % (self.inst, n) for n in (1, 3, 4)])

    def test_held_row_year_is_the_graduating_year_as_given(self):
        path = self.write("Placements 2023.csv", self.HEAD + "B.Tech,Civil Engineering,Northwind Systems,Not disclosed\n")
        res = self.start([path])
        self.decide(self.layout_items(res)[0], "changed", "start")      # the sheet's year means 2024
        res = self.again()
        decide.record(self.run_dir, [res.pending_held[0]["held_id"]], "changed", "pay=6;year=2023", "Asha", kind="held")
        self.assertEqual([(r[2], r[6]) for r in self.again().placements], [(2023, 6)])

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
        self.assertEqual(sorted(r[6] for r in res.placements), [5, 6])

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
        self.assertEqual(sorted(r[6] for r in res.placements), [4, 6.5, 7, 8])       # "Total Energies" is a company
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
        self.assertEqual((sorted(r[6] for r in res.placements), res.pending_held), ([5.4, 6, 6.5], []))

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
        self.assertEqual(sorted(a[0] for a in res.alumni), ["%s-id-%d" % (self.inst, n) for n in (1, 9)])
        audit = {r[1]: r for r in res.audit}
        self.assertEqual(audit["%s-id-9" % self.inst][8], "Northwind Systems")       # raw values as received
        given = [c for c in res.change if c[5] == "value_given_in_sitting"]
        self.assertEqual([(c[2], c[3], c[4], c[7]) for c in given], [("alumni_record_id", "id-1", "id-9", "Asha")])

    def test_a_typed_value_is_never_shown_as_the_raw_value(self):
        res = self.start([self.write("typed_2022-23.csv", self.HEAD + "B.Tech,Civil Engineering,,Not disclosed\n"
                                                                      "B.Tech,Civil Engineering,Globex Engineering,Not disclosed\n")])
        held = {h["hold_reason"]: h["held_id"] for h in res.pending_held}
        decide.record(self.run_dir, [held["company_missing"]], "changed", "company=Northwind Systems;pay=6", "Asha", kind="held")
        # his ruling (P35): a typed pay of 100000 or more is rupees per year, like a pay in the file
        decide.record(self.run_dir, [held["pay_unreadable"]], "changed", "pay=800000", "Asha", kind="held")
        res = self.again()
        self.assertEqual(sorted(r[6] for r in res.placements), [6, 8])
        raw = sorted((r[8], r[9]) for r in res.audit)                                # raw_company, raw_pay
        self.assertEqual(raw, [("", "Not disclosed"), ("Globex Engineering", "Not disclosed")])
        given = sorted((c[2], c[3], c[4], c[7]) for c in res.change if c[5] == "value_given_in_sitting")
        self.assertEqual(given, [("company", "", "Northwind Systems", "Asha"), ("pay_lpa", "Not disclosed", "6", "Asha"),
                                 ("pay_lpa", "Not disclosed", "8", "Asha")])
        self.assertFalse([c for c in res.change if c[5] in ("pay_text_to_number", "pay_unit_converted")])

    def test_pay_too_small_to_be_right_is_held(self):
        res = self.start([self.write("tiny_2022-23.csv", "Program,Branch,Company,Annual CTC\n"
                                                         "B.Tech,Civil Engineering,Northwind Systems,650000\n"
                                                         "B.Tech,Civil Engineering,Globex Engineering,6LPA\n"
                                                         "B.Tech,Civil Engineering,Borealis Labs,6\n")])
        unit = [i for i in res.pending_items if i["field"] == "pay_unit"][0]
        self.assertEqual(unit["rows_affected"], 1)                                   # only the bare 6
        self.decide(unit, "changed", "rupees_per_year")
        res = self.again()
        self.assertEqual(sorted(r[6] for r in res.placements), [6, 6.5])             # "6LPA" states its own unit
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
            self.assertEqual(sorted(r[6] for r in self.again().placements), [5.4, 6], a)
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
        given = sorted((c[2], c[3], c[4]) for c in res.change if c[5] == "value_given_in_sitting")
        self.assertEqual(given, [("alumni_record_id", "", "id-7"), ("company", "Northwind Systems", "Northwind Systems"),
                                 ("graduating_year", "twenty", "2022")])
        self.assertEqual([r[10] for r in res.audit if r[1].endswith("id-7")], ["twenty"])    # raw batch as received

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
        cls.m = Master(os.path.join(SKILL, "master"))

    def test_founder_titles(self):
        f = lambda t: clean.founder(self.m, t)      # noqa: E731
        for t in ("Founder", "Co-Founder", "Owner", "Business Owner", "Founder & CEO", "CEO and Co-founder",
                  "Co-Founder and Chief Growth Officer", "Owner / Director"):
            self.assertEqual(f(t), ("yes", None), t)
        for t in ("CEO", "Chief Executive Officer", "Business Analyst", "Senior Business Analyst", "Product Owner",
                  "Software Engineer", ""):
            self.assertEqual(f(t), ("no", None), t)
        self.assertEqual(f("Business"), ("ask", "person"))
        self.assertEqual(f("Founder's Office Associate"), ("ask", "ai"))
        self.assertEqual(f("Business Head"), ("ask", "ai"))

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
        self.assertEqual(sorted(r[6] for r in res.placements), [6, 6, 6.5])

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
        self.assertEqual(len([r for r in res.placements if r[5] == nw]), 2)      # the repeat inside 16a is kept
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
        self.assertEqual((total["records"], total["check"]), (114, "SEE LINES"))      # the pdf was not read
        self.assertIn("2 line(s) above are not OK", total["note"])                    # and the Notes sheet was skipped
        self.assertEqual(by[("demo_placements.xlsx", "Notes")]["check"], "NOT READ")
        a = [r for r in sheets if r["table"] == "alumni"][0]
        self.assertEqual((a["data_rows_in"], a["rows_out"], a["merged_repeats"], a["kept_out_by_decision"]), (59, 57, 1, 1))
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
        self.assertEqual(os.path.dirname(run_dir), os.path.join(inbox, "output"))
        self.assertEqual(os.path.dirname(ops), run_dir)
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
        self.assertTrue([f for f in os.listdir(self.run_dir) if f.startswith("upload_")])      # the upload is still there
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
        self.assertEqual(len(files), 18)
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
        self.assertEqual([r[6] for r in self.again().placements], [8])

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
        self.assertIn("header_row", notes[("ask_2022-23.csv", "ask_2022-23")])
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
        self.assertFalse([f for f in os.listdir(self.run_dir) if f.startswith("upload_")])

    def test_7_the_output_folder_guard_ignores_letter_case(self):
        for inside in (os.path.join(SKILL, "out2"), os.path.join(SKILL.lower(), "out2"), os.path.join(SKILL.upper(), "OUT2"),
                       os.path.join(SKILL, "scripts", "..", "out2")):
            with self.assertRaises(SystemExit, msg=inside):
                pipeline.default_out(inside, [])
        self.assertFalse(os.path.exists(os.path.join(SKILL, "out2")))
        self.assertEqual(pipeline.default_out(os.path.join(self.tmp, "o"), []), os.path.abspath(os.path.join(self.tmp, "o")))


if __name__ == "__main__":
    unittest.main()
