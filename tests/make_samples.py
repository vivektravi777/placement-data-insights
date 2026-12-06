"""Build the made-up sample files in samples/.

Every company, person and institute here is invented. Nothing comes from a real file.

  python tests/make_samples.py

One sample is not built here: s14_old_excel.xls (old Excel format). Writing .xls needs a
package the tool does not use, so that small made-up file is kept as it is.
"""
import io
import os
import random
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "skills", "raw-data-cleanup", "scripts"))
from xlsx_io import write_xlsx   # noqa: E402

OUT = os.path.join(ROOT, "samples")
CSE, ME, CE = "Computer Science and Engineering", "Mechanical Engineering", "Civil Engineering"


def rows(n, companies, pays, program="B.Tech", branches=(CSE, ME, CE)):
    out = []
    for i in range(n):
        out.append([program, branches[i % len(branches)], companies[i % len(companies)], pays[i % len(pays)]])
    return out


COMPANIES = ["Northwind Systems", "Globex Engineering", "Initrode Analytics", "Bluepeak Motors", "Quillfeather Labs"]
PAYS = [4.5, 6, 7.5, 12, 3.6, 21]


def xlsx(name, sheets, out=None):
    write_xlsx(os.path.join(out or OUT, name), sheets)


def layout_samples():
    head = ["Program", "Branch", "Company", "Package (LPA)"]
    body = rows(8, COMPANIES, PAYS)

    # 1 header on row 4 under a title
    xlsx("s01_title_rows.xlsx", [("2022-23", [["Demo Institute of Technology"], ["Placement record 2022-23"], [],
                                               head] + body, {"header": False})])
    # 2 two-row merged header
    xlsx("s02_two_row_header.xlsx", [("2021-22", [["Student", None, "Placement", None],
                                                   ["Program", "Branch", "Company", "Package (LPA)"]] + body,
                                      {"header": False, "merges": [(0, 0, 0, 1), (0, 2, 0, 3)]})])
    # 3 csv, semicolons, Windows-1252
    lines = ["Program;Branch;Company;Package (LPA)"]
    for r in rows(6, ["Café Lumière Systems", "Globex Engineering", "Zoë & Søn Motors"], PAYS):
        lines.append(";".join(str(x) for x in r))
    with io.open(os.path.join(OUT, "s03_semicolon_cp1252_2022-23.csv"), "w", encoding="cp1252", newline="") as f:
        f.write("\r\n".join(lines) + "\r\n")
    # 4 program and branch in one column
    xlsx("s04_program_branch_one_column.xlsx", [("2022-23", [["Course", "Company", "Package (LPA)"],
        ["B.Tech Computer Science and Engineering", "Northwind Systems", 6.5],
        ["B.Tech Mechanical Engineering", "Globex Engineering", 4.2],
        ["Bachelor of Technology - Civil Engineering", "Bluepeak Motors", 5],
        ["B.E. Information Technology", "Initrode Analytics", 7],
        ["Integrated Dual Programme Robotics", "Quillfeather Labs", 8]])])
    # 5 pay in rupees and per month
    xlsx("s05_pay_units.xlsx", [
        ("2022-23", [["Program", "Branch", "Company", "Annual CTC (Rs. per annum)"]] + rows(4, COMPANIES, [650000, 480000, 1200000])),
        ("2021-22", [["Program", "Branch", "Company", "Salary per month"]] + rows(4, COMPANIES, [45000, 60000, 38000])),
        ("2020-21", [["Program", "Branch", "Company", "Package"]] + rows(4, COMPANIES, [650000, 720000, 480000]))])
    # 6 year only in the sheet name
    xlsx("s06_year_in_sheet_name.xlsx", [("2023-24", [head] + body)])
    # 7 one column per year (wide)
    xlsx("s07_wide_by_year.xlsx", [("Recruiters", [["Company", "2021-22", "2022-23", "2023-24"],
                                                    ["Northwind Systems", 5.5, 6.5, 7.25],
                                                    ["Globex Engineering", None, 4.2, 4.8],
                                                    ["Bluepeak Motors", 9.5, None, 11.75]])])
    xlsx("s07b_wide_counts.xlsx", [("Recruiters", [["Company", "2021-22", "2022-23", "2023-24"],
                                                    ["Northwind Systems", 12, 15, 9],
                                                    ["Globex Engineering", 3, 4, None]])])
    # 8 an extra unused column
    xlsx("s08_unused_column.xlsx", [("2022-23", [["Sr No"] + head + ["Remarks"]]
                                     + [[i + 1] + r + ["joined late" if i == 2 else None] for i, r in enumerate(body)])])
    # 9 no company column
    xlsx("s09_no_company.xlsx", [("2022-23", [["Program", "Branch", "Package (LPA)"]] + [[r[0], r[1], r[3]] for r in body])])
    # 10 header repeated mid-data
    xlsx("s10_repeated_header.xlsx", [("2022-23", [head] + body[:4] + [head] + body[4:], {"bold_rows": [5]})])
    # 11 totals row at the bottom
    xlsx("s11_totals_row.xlsx", [("2022-23", [head] + body + [["Total", None, None, 8], ["Prepared by: Placement Cell"]])])
    # 12 same institute, slightly changed layout
    xlsx("s12a_layout_v1.xlsx", [("2021-22", [["Program", "Branch", "Company", "Package (LPA)"]] + body)])
    xlsx("s12b_layout_v2.xlsx", [("2022-23", [["Program", "Branch", "Company", "Package (LPA)", "Job Location"]]
                                  + [r + ["Pune"] for r in body])])
    # 13 files that must be refused
    with open(os.path.join(OUT, "s13_report.pdf"), "wb") as f:
        f.write(b"%PDF-1.4\n% made-up file for a refusal test\n")
    with open(os.path.join(OUT, "s13_not_a_workbook.xlsx"), "wb") as f:
        f.write(b"This is not a real workbook. It is plain text with an Excel name.\n")


def extra_samples():
    """Samples added for the first real-data test: an unsure two-row heading, and one year in two files."""
    # 15 "Company" merged over two columns, then a text-only row: a second heading row, or the first data row?
    xlsx("s15_two_row_ambiguous.xlsx", [("2022-23", [["Company", None, "Offer"], ["Stream", "Pune", "NA"],
                                                     ["Northwind Systems", "Pune", "5 LPA"],
                                                     ["Globex Engineering", "Pune", "6 LPA"]],
                                         {"header": False, "merges": [(0, 0, 0, 1)]})])
    # 16 two different files for the same graduating year. Two rows are in both files; the first is in 16a twice
    head = ["Program", "Branch", "Company", "Package (LPA)"]
    both = [["B.Tech", CSE, "Northwind Systems", 6], ["B.Tech", ME, "Globex Engineering", 4.5]]
    xlsx("s16a_same_year.xlsx", [("2022-23", [head] + both + [both[0]] + [["B.Tech", CE, "Bluepeak Motors", 5]])])
    xlsx("s16b_same_year.xlsx", [("2022-23", [head] + both + [["B.Tech", CSE, "Initrode Analytics", 7.5],
                                                               ["B.Tech", ME, "Quillfeather Labs", 12]])])


def demo_files(out=None, shuffle=None):
    """A fuller made-up institute: three placement sheets with different headings, plus alumni.

    shuffle: a seed. The same rows are written in a different order (for the ID test).
    """
    out = out or OUT
    rng = random.Random(shuffle)

    def mix(data):
        if shuffle is not None:
            rng.shuffle(data)
        return data
    comp = ["Northwind Systems", "Globex Engineering", "Initrode Analytics", "Bluepeak Motors", "Quillfeather Labs",
            "Harborlight Finance", "Tessellate Cloud", "Marrowbone Foods"]
    top1 = [["Demo Institute of Technology - Placement Cell"], ["Placements 2021-22"], [],
            ["Program", "Branch", "Company Name", "Package (LPA)"]]
    s1 = []
    for i in range(34):
        s1.append(["B.Tech", (CSE, ME, CE)[i % 3], comp[i % 5], [4.5, 6, 7.5, 12, 3.6][i % 5]])
    s1 += [
        ["B.Tech", CSE, "Northwind Systems", 4.5],                   # identical to three earlier rows: kept
        ["B.Tech", CSE, "northwind  systems ", 6.5],                 # case and spaces only
        ["B.Tech", ME, "Northwind Systems Pvt Ltd", 7],              # close match -> review
        ["B.Tech", CSE, "Tessellate Cloud (P)", 9],                  # known offer tag
        ["B.Tech", CSE, "Vertex Software (I) Pvt. Ltd.", 8],         # (I) = India, never internship
        ["B.Tech", CE, "Harborlight Finance (Internship)", 2.4],     # out of scope
        ["B.Tech", ME, "Acme Castings (P); Globex Engineering (I+PPO)", 5.5],   # two companies
        ["B.Tech", CE, None, 4],                                     # company missing
        ["B.Tech", CSE, "Initrode Analytics", "Not disclosed"],      # pay unreadable
        ["B.Tech", CSE, "Initrode Analytics", "7.5 LPA"],            # pay as text
    ]
    s1 = mix(s1)
    s1 = top1 + s1[:40] + [[]] + s1[40:] + [["Total", None, None, 45]]
    s2 = [["Sr No", "Course", "Organisation", "CTC"]]
    courses = ["B.Tech Computer Science and Engineering", "B.Tech Mechanical Engineering", "B.Tech CSE"]
    for i in range(36):
        s2.append([i + 1, courses[i % 3], comp[(i + 2) % 7], [650000, 480000, 1200000, 2100000, 360000][i % 5]])
    s2 = s2[:1] + mix(s2[1:])
    s3 = [["Branch", "Recruiter", "Salary (LPA)", "Remarks"]]
    for i in range(33):
        s3.append([(CSE, ME, CE)[i % 3], comp[(i + 3) % 8], [5, 6.5, 8, 14, 22, 3.8][i % 6], "off campus" if i == 4 else None])
    s3 = s3[:1] + mix(s3[1:])
    notes = [["Notes for the placement office"], ["Figures are provisional."], ["Contact the cell for corrections."]]
    xlsx("demo_placements.xlsx", [("2021-22", s1, {"header": False}), ("2022-23", s2), ("2023-24", s3),
                                  ("Notes", notes, {"header": False})], out)

    def uid(n):
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, "made-up-alumnus-%d" % n))

    a = [["Alumni ID", "Program", "Batch", "Company", "Designation"]]
    titles = ["Software Engineer", "Senior Software Engineer", "Data Analyst", "Design Engineer", "Assistant Manager",
              "Graduate Engineer Trainee", "Product Manager", "Director of Engineering"]
    employers = ["Northwind Systems", "Globex Engineering", "Initech Labs", "Tessellate Cloud", "Orchardline Retail",
                 "Bluepeak Motors", "Initech Labs", "Harborlight Finance"]
    n = 0
    for i in range(34):      # batch 2022: enough to read
        n += 1
        a.append([uid(n), "B.Tech Computer Science and Engineering" if i % 2 else "Bachelor of Technology - Mechanical Engineering",
                  2022, employers[i % 8], titles[i % 8]])
    for i in range(12):      # batch 2023: too few
        n += 1
        a.append([uid(n), "B.Tech Civil Engineering", 2023, employers[(i + 1) % 8], titles[(i + 3) % 8]])
    extra = [
        ["MBA", 2015, "Marrowbone Foods", "Founder & CEO"],
        ["MBA", 2016, "Harborlight Finance", "CEO"],
        ["B.Tech Computer Science and Engineering", 2018, "Kestrel Ventures", "Co-Founder"],
        ["B.Tech Mechanical Engineering", 2019, "Self", "Business"],
        ["M.Sc Data Science", 2020, "Initrode Analytics", "Business Analyst"],
        ["B.Tech Computer Science and Engineering", 2021, "Tessellate Cloud", "Founder's Office Associate"],
        ["B.Des", 2021, "Quillfeather Labs", "Product Owner"],
        ["B.Tech Computer Science and Engineering", "#VALUE!", "Northwind Systems", "Software Engineer"],
        ["B.Tech Mechanical Engineering", 2021, "NA", "Others"],
        ["B.Tech Civil Engineering", 2020, "Lakeside University", "Assistant Professor"],
        ["B.Tech ECE", 2021, "Globex Engineering", "Design Engineer"],
    ]
    for e in extra:
        n += 1
        a.append([uid(n)] + e)
    a.append(list(a[1]))                                              # same UUID, same values: one alumnus
    a.append([a[2][0], a[2][1], a[2][2], "Orchardline Retail", "Team Lead"])   # same UUID, different values
    a = a[:1] + mix(a[1:])
    with io.open(os.path.join(out, "demo_alumni.csv"), "w", encoding="utf-8", newline="") as f:
        for r in a:
            f.write(",".join('"%s"' % str(x).replace('"', '""') for x in r) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    layout_samples()
    extra_samples()
    demo_files()
    print("Samples written to", OUT)


if __name__ == "__main__":
    main()
