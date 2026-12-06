# Data issue list

Made by `case-study/audit.py`. The raw files were only read, never changed.
Company and designation values are masked: `X` = capital letter, `x` = small letter, `9` = digit.
`[space]` = a stray space, `[NBSP]` = a hidden non-breaking space, `[?]` = a damaged character.

## Files checked

| File | Fingerprint (SHA-256, first 12) |
|---|---|
| Placement workbook | `82fb3a132d84` |
| Alumni file | `a893734d8d46` |

## Size of the data

| Sheet | Graduating year | Rows in sheet | Blank rows | Real offers | Pay min / median / max (LPA) |
|---|---|---|---|---|---|
| 2019-20 | 2020 | 759 | 0 | 759 | 2.6 / 5.5 / 44 |
| 2020-21 | 2021 | 992 | 179 | 813 | 3 / 7.2 / 41 |
| 2021-22 | 2022 | 813 | 0 | 813 | 3 / 7.25 / 51 |
| 2022-23 | 2023 | 923 | 0 | 923 | 2.4 / 7 / 45.5 |
| 2023-24 | 2024 | 956 | 260 | 696 | 2.5 / 7 / 54 |
| **All sheets** | | 4443 | 439 | **4004** | |

Alumni: **2155** records, 2154 distinct UUIDs, batch years 1986 to 2023, 42 program names, 1525 company spellings, 1273 designation spellings.

## How to read the 'Fix by' column

| Value | Meaning |
|---|---|
| Tool | A script can fix it safely, the same way every time. No judgement needed. |
| Human | A person must decide, once. The decision is saved and the tool reuses it. |
| Limit | Cannot be fixed with these files. Must be written next to the insight it affects. |

Issues found: **38** (Tool 12, Human 17, Limit 9).

## Issue list

| ID | File | Issue | Count | Severity | Fix by | Why it matters | What ops does |
|---|---|---|---|---|---|---|---|
| P01 | Placement | Column headings differ between sheets | 4 | High | Tool | Sheets cannot be stacked into one table until every heading maps to one standard name. | Tool maps headings using case-study/audit_config.json. Stray spaces in headings are ignored. |
| P04 | Placement | Blank rows inside the data | 439 | Medium | Tool | Row counts overstate the number of offers if blank rows are counted. | Tool drops rows where every cell is empty and reports how many. |
| P05 | Placement | Branch is written differently across and within sheets | 54 | High | Human | Branch-wise counts and salary bands split across labels. Short and long forms (for example a short code in one year, the full name in another) need a human-approved map. | Tool fixes case, spacing and dash typing. A person approves one branch map per institute; the tool then applies it and stops on any label not in the map. |
| P06 | Placement | Branch is split over two columns in some sheets | 1 | Medium | Tool | The same field has a different shape in different years. | Tool joins the two columns into one branch field. |
| P07 | Placement | Branch name appears in one sheet only | 11 | Medium | Human | It may be a new branch, a closed branch, or the same branch under another name. Year-on-year branch trends depend on which. | A person confirms each one in the branch map. |
| P08 | Placement | Row does not look like the expected degree (B.Tech) | 2 | Medium | Human | Offers from another degree would be mixed into B.Tech numbers. | A person decides keep or drop. Tool never drops them by itself. |
| P09 | Placement | Branch typed into the degree column | 1 | Low | Tool | The row breaks the two-column pattern of its sheet. | Tool reads the branch from whichever column holds it and reports the row. |
| P10 | Placement | Pay typed as text with a unit | 3 | Medium | Tool | Text cells are skipped by averages and bands, so those offers vanish from salary insights. | Tool strips a trailing LPA / lakh unit and keeps the number. |
| P12 | Placement | Pay outside the usual range (1 to 40 LPA) | 7 | Low | Human | One wrong figure (for example monthly pay, or rupees instead of lakhs) distorts the average and the top band. It may also be a genuine top offer. | Tool flags only. A person confirms. Use the median, not the mean, in insights. |
| P13 | Placement | Pay heading does not state the unit | 4 | Medium | Human | Salary bands assume lakhs per year. A sheet in another unit would be wrong by a large factor. | A person confirms the unit once per institute. See Assumptions. |
| P14 | Placement | Company has stray spaces or hidden characters | 232 | High | Tool | The eye sees one name; the computer counts two. Top-recruiter counts split. | Tool trims spaces and replaces hidden non-breaking spaces. |
| P15 | Placement | Company has curly quotes or accented letters | 1 | Low | Tool | A curly apostrophe and a straight one look alike but do not match. | Tool converts curly quotes to straight ones. Accented letters are kept. |
| P16 | Placement | Same company in different case or spacing | 76 | High | Tool | Same company, different case or spacing. Counts split, so rankings are wrong. | Tool merges names that differ only by case, spacing or hidden characters. |
| P17 | Placement | Same company with different suffix, note or division | 46 | High | Human | Probably one company written with or without 'Ltd', 'India', a bracketed note or a division name. Could also be two separate legal entities. A wrong merge is as harmful as a missed one. | Tool proposes each group. A person approves it once; the approved alias list is reused for every later file. |
| P18 | Placement | Company names that are nearly the same (possible typos) | 7 | Medium | Human | A one-letter typo creates a second company. Two truly different companies can also look alike, so a tool must not merge these. | Tool lists the pairs. A person marks each as same or different. |
| P19 | Placement | Notes typed inside the company cell | 182 | High | Human | A note such as an offer type makes 'Acme(P)' and 'Acme' two recruiters, and hides useful information (offer type) inside a name. | A person approves the list of known tags once. Tool moves known tags to a separate 'note' column. Unknown bracket text is left alone and listed. |
| P20 | Placement | A number is typed inside the company name | 2 | Medium | Human | It may be the real pay or a stipend, and it disagrees with the pay column. | A person decides which figure is right. |
| P21 | Placement | Company cell holds a comma (two companies, or a city) | 4 | Medium | Human | Two offers in one row are counted as one offer at a company that does not exist. | A person splits the row or removes the city. |
| P22 | Placement | Rows identical to another row in the same sheet | 2827 | High | Limit | With no student ID, a pasted-twice row looks exactly like two students hired by the same company at the same pay. Removing 'duplicates' would delete real offers. | Tool never removes repeats. It reports the count so the institute can confirm. State next to offer counts: 'one row = one offer, repeats kept'. |
| P23 | Placement | One company pays several different packages in one year | 102 | Medium | Tool | 'Company X pays N' is not one number. A single figure per company would mislead. | Tool reports minimum, median and maximum per company, never a single value. |
| P24 | Placement | Cells carry web links | 3 | Low | Tool | Harmless, but shows the file was hand-edited. | Tool ignores links and keeps the text. |
| P25 | Placement | No role and no sector column | 2 | High | Limit | 'Top roles' cannot come from the placement file at all. 'Top sectors' needs a company-to-sector list built outside these files. | A person builds and owns a company-to-sector list. Roles come from alumni designations only, and must be labelled 'current role', not 'role offered'. |
| A05 | Alumni | Same UUID on more than one row | 1 | Medium | Human | One person is counted twice. If the rows disagree, one of them is wrong. | Tool removes a repeat only when the rows are fully identical. If they differ, a person picks the right row. |
| A07 | Alumni | Different UUIDs with identical program, batch, company and designation | 20 | Low | Limit | Could be classmates in the same job, or one person entered twice under two IDs. The file cannot tell which. | Tool keeps all. Reported for awareness only. |
| A08 | Alumni | Batch is not a year | 26 | Medium | Human | These alumni drop out of every year-based view. Values such as #VALUE! are Excel formula errors exported as text. | Tool marks the year unknown and keeps the row. The institute supplies the year if it can. |
| A10 | Alumni | Program list mixes engineering and other degrees | 42 | High | Human | Branch comparisons with placement data are valid for engineering graduates only. The grouping below is the tool's proposal from the program name, not a fact. | A person approves the Engineering / Other grouping once per institute. Tool applies it and stops on any new program name. |
| A11 | Alumni | Program names with spelling mistakes or near-twins | 3 | Medium | Human | One branch is counted as two. | A person confirms each pair; the fix goes in the program map. |
| A12 | Alumni | Program does not state the degree level | 1 | Medium | Limit | A program named only by branch could be a bachelor's or a master's degree. Placement data is bachelor's only, so the comparison may mix levels. | State the limit next to branch comparisons. Ask the institute for the degree level if needed. |
| A13 | Alumni | Placeholder instead of a real company or designation | 37 | High | Tool | A placeholder such as 'Others' would appear in the untapped-companies list as if it were an employer. | Tool treats the approved placeholder list as 'unknown' and excludes it from company insights. |
| A14 | Alumni | 'Company' looks like a university or college | 37 | Medium | Human | Likely higher studies or teaching, not a recruiter. It would pollute the untapped-companies list. Some are real employers (a research institute, a company with 'Institute' in its name), so a tool must not drop them blindly. | Tool flags. A person marks each as employer or education. |
| A15 | Alumni | Founder or owner titles | 199 | Medium | Limit | Their 'company' is their own venture, not a recruiter the institute could approach. | Tool tags these rows 'self-run' so untapped-company lists can exclude them. |
| A17 | Alumni | Same company in different case or spacing | 16 | High | Tool | Alumni counts per company split. | Tool merges names that differ only by case or spacing. |
| A18 | Alumni | Same company with different suffix or division | 49 | High | Human | The untapped-companies list double-counts, and a company can look 'untapped' only because it is spelt differently from the placement file. | Tool proposes each group; a person approves. Same alias list as the placement file. |
| A19 | Alumni | No pay, no date of the snapshot, no placed-company column | 3 | High | Limit | 'Current company' is where the person works now, after job changes, higher studies or starting up. It is not where they were placed, and we do not know when 'now' was. | Label alumni insights 'where alumni work today'. Never present them as placement outcomes. |
| X01 | Both | No shared student ID | 1 | High | Limit | A placed student cannot be followed into the alumni file. No 'where did our placed students go' insight is possible. | Compare only at company / branch / year level. Never try to match people. |
| X02 | Both | Few alumni records in the years the placement file covers | 2 | High | Limit | Same-year comparison (offers made vs where that batch works now) rests on a small sample, and on no sample at all for some years. | Show the sample size beside every year comparison. Use all alumni years for 'where alumni work', and say so. |
| X03 | Both | Company names do not line up between the two files | 1270 | High | Human | The untapped-companies list is 'alumni companies minus placement companies'. Every spelling mismatch creates a false 'untapped' company, so this number is an upper limit, not the answer. | One shared, human-approved alias list for both files. Re-run this check after cleaning. |
| X04 | Both | Pay is in one file, designation in the other | 1 | Medium | Limit | No insight can combine role and pay, for example 'salary band by role'. | Keep the two as separate insights with separate labels. |

## Proof for each issue

### P01 - Column headings differ between sheets

- 2019-20: `Branch`, `Placed in Company`, `Pay Package in LPA`
- 2020-21: `Program`, `Department`, `Placed Company[space]`, `Package`
- 2021-22: `Branch`, `Name of company[space]`, `Package`
- 2022-23: `Program`, `Name of company`, `Pay Package`
- 2023-24: `Program`, `Name of company`, `Pay Package`
- Headings with stray spaces: 2020-21: `Placed Company[space]`; 2021-22: `Name of company[space]`

### P04 - Blank rows inside the data

- 2020-21: 179 blank rows (sheet rows 815 to 993)
- 2023-24: 260 blank rows (sheet rows 698 to 957)

### P05 - Branch is written differently across and within sheets

- 2019-20: 9 different labels
- 2020-21: 31 different labels
- 2021-22: 8 different labels
- 2022-23: 9 different labels
- 2023-24: 12 different labels
- Same branch, different typing: `BTech - Artificial Intelligence and Data Science` x130 / `BTech-Artificial Intelligence & Data Science` x208 / `BTech-Artificial Intelligence and Data Science` x1
- Same branch, different typing: `B.Tech Chem` x26 / `B.Tech | Chem` x5 / `B.Tech. | Chem` x44 / `B.tech. | Chem` x1
- Same branch, different typing: `B. Tech | Comp` x11 / `B.Tech Comp` x194 / `B.Tech | COMP` x7 / `B.Tech | Comp` x24 / `B.Tech. | COMP` x52 / `B.Tech. | Comp` x85 / `B.tech. | COMP` x12 / `B.tech. | Comp` x9
- Same branch, different typing: `BTech - Computer Engineering` x39 / `BTech-Computer Engineering` x587
- Same branch, different typing: `B. Tech | ECE` x2 / `B.Tech ECE` x93 / `B.Tech | ECE` x45 / `B.Tech. | ECE` x121 / `B.tech. | ECE` x23
- Same branch, different typing: `B.Tech | Indus` x8 / `B.Tech. | Indus` x8 / `B.tech. | Indus` x1
- Same branch, different typing: `B.Tech Instru` x121 / `B.Tech | Instru` x16 / `B.Tech. | Instru` x90 / `B.tech. | Instru` x20
- Same branch, different typing: `B.Tech IT` x59 / `B.Tech | IT` x7 / `B.Tech. | IT` x41 / `B.tech. | IT` x8
- Same branch, different typing: `B.Tech Mech` x135 / `B.Tech | Mech` x38 / `B.Tech. | Mech` x97 / `B.tech. | Mech` x8
- Same branch, different typing: `B.Tech | Production` x4 / `B.Tech. | Production` x19 / `B.tech. | Production` x4

### P06 - Branch is split over two columns in some sheets

- 2020-21: degree in one column, department in another

### P07 - Branch name appears in one sheet only

- `BTech-Civil Engineering` only in 2023-24 (x1)
- `BTech-Computer Science & Engineering (ARTIFICIAL INTELLIGENCE)` only in 2023-24 (x32)
- `BTech-Computer Science & Engineering (ARTIFICIAL INTELLIGENCE AND MACHINE LEARNING)` only in 2023-24 (x37)
- `B.Tech EE` only in 2019-20 (x91)
- `B.Tech Ind` only in 2019-20 (x14)
- `B.Tech | Indus` / `B.Tech. | Indus` / `B.tech. | Indus` only in 2020-21 (x17)
- `B.Tech. | MCA` only in 2020-21 (x2)
- `BTech-Mechanical Engineering | Mechanical` only in 2020-21 (x1)
- `B.Tech Prod` only in 2019-20 (x26)
- `B.Tech | Production` / `B.Tech. | Production` / `B.tech. | Production` only in 2020-21 (x27)
- `BTech-Production Engineering` only in 2021-22 (x27)

### P08 - Row does not look like the expected degree (B.Tech)

- `2020-21: B.Tech. | MCA` x2

### P09 - Branch typed into the degree column

- 2020-21 row 802: `BTech-Mechanical Engineering` | `Mechanical`

### P10 - Pay typed as text with a unit

- 2021-22 row 809: `5.5 LPA`
- 2021-22 row 810: `5.5 LPA`
- 2021-22 row 811: `5.5 LPA`

### P12 - Pay outside the usual range (1 to 40 LPA)

- 2019-20 row 199: 44
- 2019-20 row 617: 44
- 2020-21 row 478: 41
- 2020-21 row 479: 41
- 2021-22 row 134: 51
- 2022-23 row 829: 45.5
- 2023-24 row 497: 54

### P13 - Pay heading does not state the unit

- 2020-21: `Package`
- 2021-22: `Package`
- 2022-23: `Pay Package`
- 2023-24: `Pay Package`

### P14 - Company has stray spaces or hidden characters

- 81 different spellings affected
- `Xxxxxxxxx[space]` x17
- `Xxxxxxxx[space]` x13
- `Xxxxxxx Xxxxx[space]` x13
- `Xxxxxxx[space]` x12
- `Xxxxxxxxx[space]` x10
- `Xxxxxxxxx[space]` x9
- `Xxxxxxx[space]` x9
- `Xxxxxxx Xxxxxx Xxxxxxxxxxx Xxxxxx[space]` x8

### P15 - Company has curly quotes or accented letters

- `Xxxx’x Xxxxx` x1

### P16 - Same company in different case or spacing

- 1364 rows sit in these groups
- `Xxxxxxxx` x166 / `Xxxxxxxx[space]` x1
- `Xxxxxxxxx` x67 / `Xxxxxxxxx[space]` x17
- `XXXXX` x31 / `Xxxxx` x30
- `Xxxxxxxxx` x44 / `Xxxxxxxxx[space]` x9
- `Xxxxxxxxx` x29 / `Xxxxxxxxx[space]` x10 / `xxxxxxxxx` x6 / `xxxxxxxxx[space]` x2
- `Xxxxxx` x38 / `Xxxxxx[space]` x6
- `Xxxxxxxx` x28 / `Xxxxxxxx[space]` x13
- `Xxxxxxx` x28 / `Xxxxxxx[space]` x12

### P17 - Same company with different suffix, note or division

- 571 rows sit in these groups
- `Xxxxxx` x44 / `Xxxxxx(X)` x18 / `Xxxxxx Xxxxx Xxxxxxx Xxxxxxx` x1
- `Xxxxxxx Xxxxxxxxxx Xxxxxxxxx(X+XXX)` x23 / `Xxxxxxx Xxxxxxxxxx Xxxxxxxxx` x20
- `Xxxx Xxxxxxxxxxxx` x33 / `Xxxx Xxxxxxxxxxxx(9.99)` x1
- `XXX` x30 / `XXX (XXX)` x2
- `Xxxxxxxx Xxxxxxxx xxxxxxx` x21 / `Xxxxxxxx Xxxxxxxx xxxxxxx.` x2
- `Xxx X & X` x21 / `XXX X&X` x2
- `XX Xxxxxx` x13 / `X X Xxxxxx` x8
- `Xxxxxxx Xxxxxxxx Xxxxxxxx (X) Xxx. Xxx.` x18 / `Xxxxxxx Xxxxxxxx Xxxxxxxx (X) Xxx. Xxx.(X+XXX)` x1
- `XXXX (Xxxxxxxx)` x10 / `XXXX` x9
- `Xxxxxxxxx` x15 / `Xxxxxxxxx (xxx xxxxxx)` x1

### P18 - Company names that are nearly the same (possible typos)

- `Xxxxxxx Xxxxxx Xxxxxxxxxxx Xxxxxx (XXXX)` ~ `Xxxxxxx xxxxxx xxxxxxxxxxx xxxxxx, Xxxxxx`
- `Xxxxxx Xxxxxxxx` ~ `Xxxxxx Xxxxxxxx (xxxxx 99)`
- `Xxxxxxx Xxxxxxxxxx Xxxxxxx (XXX)` ~ `Xxxxxxx Xxxxxxxxxx Xxxxxxxx`
- `Xxxxxxxx Xx Xxxxxxx` ~ `Xxxxxxxx Xx Xxxxxxxx`
- `Xxxxxx Xxxxxxx` ~ `Xxxxxx Xxxxxxx`
- `XXXX Xxxxxxxxxxxx Xxxxx` ~ `XXX Xxxxxxxxxxxx`
- `Xxxx Xxxxxxxxxxxxx` ~ `Xxxx xxxxxxxxxxxxxx`

### P19 - Notes typed inside the company cell

- Known tags: `P` x43, `I+PPO` x32, `NQT` x2, `I + PPO` x1, `P&I` x1, `off campus` x1
- Other bracket text: 31 different values on 107 rows (hidden here; see private report)

### P20 - A number is typed inside the company name

- 2 rows (values hidden; see private report)

### P21 - Company cell holds a comma (two companies, or a city)

- 4 rows (values hidden; see private report)

### P22 - Rows identical to another row in the same sheet

- 2827 of 4004 rows have at least one identical twin
- 791 distinct repeated combinations; the largest repeats 25 times

### P23 - One company pays several different packages in one year

- 102 company-year pairs have more than one pay value
- Widest: 9 different values, from 3 to 12.07 LPA

### P24 - Cells carry web links

- 3 linked cells

### P25 - No role and no sector column

- Columns present: branch, company, pay. Missing: role / designation, sector, student ID, offer date

### A05 - Same UUID on more than one row

- 1 UUIDs repeat, covering 2 rows
- Fully identical repeats: 0. Repeats that disagree: 1 (fields that differ: batch)

### A07 - Different UUIDs with identical program, batch, company and designation

- 20 groups, 42 rows

### A08 - Batch is not a year

- `#VALUE!` x26

### A10 - Program list mixes engineering and other degrees

- Proposed grouping: Engineering 2027 rows, Other 128 rows
- Engineering: `Electronics and Telecommunication Engineering` x507
- Engineering: `Mechanical Engineering` x429
- Engineering: `Computer Engineering` x357
- Engineering: `Information Technology` x144
- Engineering: `Instrumentation and Control Engineering` x140
- Engineering: `Chemical Engineering` x128
- Engineering: `Industrial Engineering` x99
- Engineering: `Production Engineering` x58
- Engineering: `Electronics Engineering` x55
- Other: `Master of Business Administration` x42
- Engineering: `Artificial Intellignece and Data Science` x31
- Engineering: `Computer Engineering Software Engineering` x18
- Engineering: `Computer Science and Engineering` x18
- Other: `Bachelor of Business Administration` x12
- Engineering: `Civil Engineeing` x10
- Engineering: `Computer Science and Engineering Data Science` x10
- Other: `Bachelor of Arts Animation and Multimedia` x9
- Other: `Bachelor of Design` x8
- Engineering: `Automobile Engineering` x7
- Other: `Bachelor of Science Computer Science` x7
- Engineering: `CSE Artificial Intelligence` x7
- Engineering: `CS and Engineering Artificial Intelligence` x6
- Other: `Master of Arts Psychology` x6
- Other: `Master of Computer Applications` x6
- Other: `BA in Travel and Tourism` x5
- Other: `Bachelor of Arts Psychology` x5
- Other: `Bachelor of Arts Journalism and Mass Communication` x4
- Other: `BBA International Business` x3
- Other: `Diploma in Pharmacy` x3
- Other: `Masters in Marketing Management` x3
- Other: `BBA in Hospitality and Tourism Management` x2
- Other: `Bachelor of Arts Interior Design and Decoration` x2
- Other: `Bachelor of Science Statistics Data Science` x2
- Other: `Bachelor of law` x2
- Engineering: `Civil Engineering` x2
- Other: `Master of Science Statistics Data Science` x2
- Other: `Bachelor of Fashion Technology` x1
- Engineering: `CSE Artificial Intelligence and Machine Learning` x1
- Other: `Master of Arts Interior Design and Decoration` x1
- Other: `Master of Design` x1
- Other: `PGDM` x1
- Other: `PGDM Full Time` x1

### A11 - Program names with spelling mistakes or near-twins

- `Civil Engineeing` x10 ~ `Civil Engineering` x2
- Misspelt: `Artificial Intellignece and Data Science` x31
- Misspelt: `Civil Engineeing` x10

### A12 - Program does not state the degree level

- Most common program: `Electronics and Telecommunication Engineering`. Nothing says bachelor's or master's.

### A13 - Placeholder instead of a real company or designation

- Company: `Others` x11, `Freelance | Self-Employed` x1, `Freelancer` x1, `Freelancing` x1, `N/A` x1, `NA` x1, `Stealth Startup` x1
- Designation: `OTHERS` x20

### A14 - 'Company' looks like a university or college

- 34 different names on 37 rows (hidden; see private report)

### A15 - Founder or owner titles

- 199 rows (9% of alumni)

### A17 - Same company in different case or spacing

- `Xxxxxxxx` x7 / `XXXXXXXX` x1
- `Xxxxxxxxx` x6 / `xxxxxxxxx` x1
- `XXXX` x6 / `xxxx` x1
- `XxXX` x4 / `XXXX` x2
- `XX` x2 / `xx` x2
- `Xxxx Xxxxx` x2 / `xxxx xxxxx` x1
- `XXXX` x2 / `xxxx` x1
- `XXXXXX Xxxxx` x1 / `Xxxxxx Xxxxx` x1

### A18 - Same company with different suffix or division

- 230 rows sit in these groups
- `Xxxxxxx` x19 / `Xxxxxxx Xxxxxxx` x6
- `Xxxx Xxxxxxxxxxx Xxxxxxxx` x19 / `Xxxx Xxxxxxxxxxx Xxxxxxxx Xxxxxxx` x1
- `Xxxx Xxxxx Xxxxx Xxx. Xxx. (XXXXX)` x6 / `Xxxx Xxxxx` x3 / `XXXX XXXXX XXXXX` x1 / `XXXX XXXXX XXXXX XXXXXXX XXXXXXX` x1
- `Xxxxxxxxx` x8 / `Xxxxxxxxx Xxxxxxxxxxx` x1
- `Xxxxxxx` x3 / `Xxxxxxx Xxx.` x3 / `Xxxxxxx Xxxxx` x2
- `Xxxxxxx Xxxxxx` x6 / `Xxxxxxx Xxxxxx Xxxxx` x2
- `Xxxxx & Xxxxx` x5 / `Xxxxx & Xxxxx XXX (XX)` x2
- `XXXxxxxxXxxxx` x4 / `XXXxxxxx Xxxxx` x3
- `Xxxx Xxxxxx` x4 / `Xxxx Xxxxxx Xxxxxxx` x3
- `Xxxxx` x5 / `Xxxxx Xxxxxxxxxxx` x1

### A19 - No pay, no date of the snapshot, no placed-company column

- Columns present: UUID, program, batch, current company, current designation

### X01 - No shared student ID

- Placement has no ID column at all; alumni has a UUID that appears nowhere else

### X02 - Few alumni records in the years the placement file covers

- Graduating year 2020: 759 offers, 106 alumni records (95 engineering)
- Graduating year 2021: 813 offers, 100 alumni records (95 engineering)
- Graduating year 2022: 813 offers, 171 alumni records (161 engineering)
- Graduating year 2023: 923 offers, 17 alumni records (17 engineering)
- Graduating year 2024: 696 offers, 0 alumni records (0 engineering)
- Alumni records inside placement years: 394 of 2155

### X03 - Company names do not line up between the two files

- Companies after basic clean-up: placement 635, alumni 1450
- In both: 180. Alumni only: 1270. Placement only: 455

## Assumptions in force

- Pay is in LPA (lakhs per year) on every sheet. Only one sheet says so in its heading. Ruled by Vivek, 2026-12-05.
- Sheet name '2022-23' means graduating year 2023 (the later year). Confirmed by Univariety.
- Alumni Batch is the graduation year. Confirmed by Univariety.
- One UUID is one alumnus. Ruled by Vivek, 2026-12-05.
- Every placement row is one offer. Identical rows are kept, never removed. Ruled by Vivek, 2026-12-05.
- 'B.Tech EE' in 2019-20 is Electrical Engineering. Ruled by Vivek, 2026-12-05.

## Open questions for the institute

- What do the tags inside company cells mean, for example (P) and (I+PPO)? Are they offer types that should become their own column?
- Rows marked MCA sit in a B.Tech placement sheet. Keep or drop?
- Some alumni have a Batch that is an Excel error (#VALUE!). Can the institute supply the year?
- Does 'Others' as a company or designation mean unknown, or a real category?
- One row holds two companies in one cell. Is that one student with two offers?
