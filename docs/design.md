# Design: placement clean-up tool

Status: version 3, built (P25); skill 3.3.2 after the fixes from the first real run (P46 to P55, section 20). Tested on made-up files only; real runs are Vivek's. What the build added beyond the rulings: section 18.
Column-by-column detail: `docs/output_structure.md`.

## 1. What this is

A reusable tool, packaged as a skill, that turns an institute's raw placement and alumni
files into a lean, upload-ready workbook. The repo holds the tool and shared master
lists. It never holds an institute's raw files or outputs.

| Person | Gets | Never sees |
|---|---|---|
| Univariety ops team | Ops log workbook; runs the review sitting; uploads the result | - |
| Institute | Insights the platform builds from the upload workbook | Either workbook |

## 2. Two workbooks per run

Both carry the same `run_id`. They sit in `<folder of the first input file>/output/<Institute Name>/`
as `ops_log_<run_id>.xlsx` and `upload_<run_id>.xlsx`; the run's working files sit in
`output/<Institute Name>/work/<run_id>/` (P46).

| Workbook | For | Sheets | Made in |
|---|---|---|---|
| Ops log | Ops team | `README`, `run_summary`, `column_mapping`, `held_rows`, `review_queue`, `change_log`, `audit`, `row_balance`, `before_after`, `suggestions` | Pass 1, refreshed in pass 2 |
| Upload | The platform | `placements_clean`, `alumni_clean`, `company_summary`, `batch_summary`. Nothing else | Pass 2 only |

## 3. Two passes with a review sitting

Pipeline order inside pass 1 (P23). Stages 1 to 4 are the layout stage (section 16).
Cleaning only ever sees standard fields, never raw headers.

| # | Stage | Section |
|---|---|---|
| 1 | Read file | 16.2 |
| 2 | Find tables and headers | 16.3 |
| 3 | Map columns to standard fields | 16.4, 16.5 |
| 4 | Check required fields | 16.6 |
| 5 | Cleaning | 4 to 9 |
| 6 | Outputs | 2 |

| Step | What happens | Who decides |
|---|---|---|
| Intake | Ops person picks or confirms the institute. A new institute gets an ID once | Person |
| Pass 1 | Read raw files. Apply everything `master/` already settles; log each fix in `change_log`. Everything ambiguous goes to `review_queue` or `held_rows`. Writes the ops log workbook only | Tool |
| Review sitting | The AI researches each value question first and proposes an answer with a confidence and reason. The skill shows each pending item (raw value, suggestion, rows affected) and takes the decision: approved, changed, unknown (saved as `Unknown`), removed (the rows are kept out, listed in `held_rows`), or rejected. Each decision is saved to `master/` | Person. The AI may sign only sector, role and seniority, under its own name, when the person asks; those answers are used but unverified until a person confirms them (P46, P52) |
| Pass 2 | Runs only if nothing is pending. Otherwise stops and lists what is pending. Writes the upload workbook and refreshes the ops log | Tool |

Pass 1 can be re-run at any time. It reads only the raw files and `master/`, so "pending"
is always worked out fresh. A decision saved once is never asked again, for any institute.

## 4. The column rule (upload workbook)

A column stays only if the upload or one of the 13 insights needs it.

| Action | Applies to |
|---|---|
| Keep | Record IDs, `company_id` with `company_name` and `sector` beside it, clean values in Title Case. No `institute_id` column (one upload is one institute) |
| Move to `audit` | Every raw value, `source_file`, `source_sheet`, `source_row`, `offer_note` |
| Move to `change_log` | Status (clean, auto-fixed), reasons, sector or role status, what changed and why |
| Drop | Values worked out from another column (for example `salary_band`) |

Every row in the upload workbook is settled, so it has no status column. `pay_lpa` is a number.

## 5. The 13 insights and where they are read

| # | Insight | Sheet | Columns |
|---|---|---|---|
| 1 | Year over year | `batch_summary` | `students_placed`, `students_with_two_offers`, `recruiters`, `pay_median` |
| 2 | Top, repeat, stopped recruiters | `company_summary` | `students_placed_total`, `years_active`, `last_seen_year`, `recruiter_status` |
| 3 | Branches | `placements_clean` | `branch`, `pay_lpa`, `graduating_year` |
| 4 | Salary bands and median | `batch_summary` | band count columns, `pay_median` |
| 5 | Placement sector mix | `placements_clean` + `company_summary` | `company_id` -> `sector` |
| 6 | Where alumni work | `alumni_clean` | `company_id`, `company_name`, `sector` (colleges: sector `Education`; no employer: blank `company_id`. `employer_type` left the upload in 4.0.0, F06) |
| 7 | Roles and seniority | `alumni_clean` | `role`, `role_family`, `seniority_level`, `branch`, `degree`, `program_group` |
| 8 | Entrepreneurs | `alumni_clean` | `role_family` = Founder (`is_founder` dropped, P46) |
| 9 | Courses beyond B.Tech | `alumni_clean` | `program_group`, `degree`, `degree_level` |
| 10 | Untapped companies | `company_summary` | `alumni_count`, `students_placed_total`, `is_untapped` |
| 11 | Recruiters that keep alumni | `company_summary` | `has_alumni_today` |
| 12 | New recruiters | `company_summary` | `first_seen_year`, `recruiter_status` |
| 13 | Stayed vs moved (estimate) | `batch_summary` | `alumni_records`, `alumni_at_same_year_recruiters`, `stayed_share`, `stayed_note` |

All 13 are covered.

## 6. IDs

Stable across runs. Never a row counter.

| ID | Built from | Example | Stored |
|---|---|---|---|
| `institute_id` | Assigned once when the institute is first confirmed. Univariety's own ID if they have one (open question for them). Stored with the institute name; intake matches by name and asks for the ID only when unclear | `INS0001` | `master/institutes.csv` |
| `company_id` | Assigned once, the first time a company is saved to the master. Looked up by spelling on every later run | `C-4F9A1C07` | `master/companies.csv`, spellings in `master/company_aliases.csv` |
| `placement_id` | `P-` + graduating year + 6 hex characters from the institute and the row's raw cell values; the first of identical rows is bare, repeats get `-02`, `-03` (P46, P48) | `P-2020-a3f9c2`, `P-2020-a3f9c2-02` | Not stored; rebuilt identically each run |
| `uuid` (alumni) | The alumni UUID from the file, unchanged, no prefix | `bf532eef-...` | Not stored |
| `run_id` | `institute_id` + date and time pass 1 started | `INS0001-20261206T1530` | Both workbooks |

How a company gets its ID:

| Case | Result |
|---|---|
| Spelling already in `company_aliases.csv` (ignoring case and spaces only; punctuation counts) | Existing ID reused, silently |
| Close to a known company ("Northwind Systems Ltd" vs "Northwind Systems Limited", "Quill&Feather" vs "QuillFeather") | `review_queue`. No new ID |
| One name is the other's initials ("QRS" vs "Quantum Ridge Systems", spaced "Q R S" too), or one core starts or ends with the other, 3 letters or more (an older name inside a merged one) (F04, 3.5.0) | `review_queue` (`company`). No new ID |
| Never seen, nothing close | New ID, saved to the master |
| Two companies already in master, one found by the F04 checks against the other, or proposed by the AI (`pipeline.py pairs`) | `review_queue` (`company_pair`). A person merges them (every spelling points to the kept one; final name = the full name; a renamed or merged firm rolls up to its current name) or says different, saved in `master/company_pairs.csv` and never asked again. Undo splits a merge |

Every raw spelling a run combined into another name is listed in the ops log sheet
`company_combining`: raw spelling, final company, rows, why, decided by (F04, D88).

Limits of `placement_id`, stated plainly:

- It is built from raw cell values, so a later master decision (a branch remapped, two
  companies merged) does not change it. A corrected raw file does.
- Identical rows: the first is bare, then `-02`, `-03`. Which physical row is "02" does not
  matter, because the rows are identical.
- Row order in the file does not affect IDs. The same file uploaded again gives the same IDs.

## 7. Offer tags

| Tag in the company cell | Treatment |
|---|---|
| No tag | One placed student, `offer_type` Placement (rule `offer_type_default`) |
| `(P)`, `(P&I)` / `(PPO)`, `(I+PPO)` | Counts as a placement, `offer_type` Placement / PPO (P47). Tag kept in `audit.offer_note` |
| Two companies in one cell | Held; the person keeps A, B, both (one row, second company in `company_id_2`, `company_name_2`, `offer_type_2`) or removes it. Never split into two rows (P46). Two pays with both kept: the person gives each, `pay_lpa` and `pay_lpa_2`; the tool only suggests the order written. The median and bands read the higher pay (F05, 4.0.0) |
| Internship-only wording | `out_of_scope`, goes to `held_rows` |
| `(I)` alone | Never read as internship. It can mean India, as in "... Software (I) Pvt. Ltd.". Goes to `review_queue` |
| Any other bracket text | `review_queue` |

Too few rows carry tags to report internships as an insight.

## 8. What is held

Only rows that cannot be trusted: company missing, pay unreadable, two companies in one
cell, out-of-scope rows, a UUID repeated with conflicting values, an alumni batch that is
not a year (`batch_unreadable`). A row missing only a sector or a role is not held; the field
is settled in the sitting (a value, or `Unknown`). A missing degree or branch is asked
(`missing_degree`, `missing_branch`), and pass 2 refuses any blank required field. Rows a
person removes stay in `held_rows` as `removed_by_person`, so the row balance still adds up.

A held row whose company, pay, placement year or alumni batch is blank or unreadable can also
be kept with that value `Unknown` (fix F01, D87): a person chooses it, never the tool. Company
Unknown counts as placed but is never a recruiter; pay Unknown is out of the pay figures; year
Unknown gets one `Unknown` line in `batch_summary` and is out of every year trend.

## 9. Where values come from

| Kind | Examples | Person involved |
|---|---|---|
| Rule | Trimming, graduating year from the sheet name, pay as a number, counts, `recruiter_status` | No |
| Master lookup | Company, sector, degree, branch, program group, role, role family, seniority keywords, founder titles, offer tags, salary bands | Only for values not in the master yet |
| Suggestion, person approves | Close company match, sector of a new company, meaning of a new short code, role family of a new title | Always |
| Never automatic | Removing identical rows (a person's `keep_one` answer only, 4.3.0), filling a missing pay, choosing the pay unit when nothing in the file states it, picking between two columns that map to one field, splitting a two-company cell, reading `(I)` as internship, matching people across files | Person only |

## 10. Master files (in the repo, CSV)

Start with general lists only. Nothing is pre-filled from any institute's data.

| File | Starts with | Grows through the sitting |
|---|---|---|
| `master/institutes.csv` | Empty | Yes |
| `master/companies.csv` | Empty | Yes |
| `master/company_aliases.csv` | Empty | Yes |
| `master/company_pairs.csv` (3.5.0) | Empty | Yes: same / different answers about two companies |
| `master/sectors.csv` | A general sector list | Rarely: a person only, as `new:` (F12) |
| `master/degrees.csv` | Common degree codes and spellings | Yes |
| `master/branches.csv` (has `institute_id` column; no program group since 4.1.0, F10) | Common full branch names; no general row merges two branches (F11) | Yes; short codes per institute |
| `master/roles.csv` | Empty | Yes |
| `master/role_families.csv` | A general family list | Rarely: a person only, as `new:` (F12) |
| `master/seniority_rules.csv` | Level keywords. Founder and owner words are not levels; founder titles get role family Founder | Yes; title rows from the `seniority` question |
| `master/founder_titles.csv` | Founder, Co-founder, Owner, Business Owner, Proprietor, Entrepreneur; exclusions such as Business Analyst, Product, Process and Solution Owner (P25, P46) | Fixed rule; new founder-like titles are asked as `role` items |
| `master/offer_tags.csv` | Placement tags: P, PPO, I+PPO, P&I. Internship-only words: Internship, Intern, Internship only. `(I)` is in neither list | Yes |
| `master/placeholders.csv` | Blank values (Others, NA, N/A, ...), no-employer words for the company cell only (Freelancer, Self employed, 4.3.0), footer words, legal suffixes | Rarely |
| `master/salary_bands.csv` | <4, 4-6, 6-10, 10-20, 20+ | By ruling only |
| `master/column_aliases.csv` (replaces `headings.csv`) | General headings only, for example Company, Company Name, Organisation, Recruiter, Employer | Yes; per institute |
| `master/layouts.csv` | Empty | Yes; one row per confirmed layout |
| `master/layout_answers.csv` | Empty | Yes; one row per table-level answer (header row, pay unit, year meaning, shape, acknowledged gaps) |
| `master/held_decisions.csv` | Empty | Yes; row-level rulings such as how to split a two-company cell |

`master/` is the team's one shared memory and lives in git (P32, P46), real company names
included. The skill pulls before a run and, on the person's yes, commits and pushes `master/`
after the sitting. `.gitattributes` keeps both people's rows when two people add to one list;
an exact repeat is read once. A private trial copy (`--master <input folder>/output/master`)
is used only when the person asks; an earlier master's answers come back into a shared run as
suggestions only (`--suggest-from`).

Added after the first real run (P46 to P54): `companies.csv` carries `verified`,
`decided_by`, `note` (a company a person confirms is verified and never asked again);
`roles.csv` and `seniority_rules.csv` carry `decided_by` and `verified` (title rows hold the
levels people gave plain titles); `role_families.csv` has Founder; `founder_titles.csv` adds
Proprietor and Entrepreneur and excludes Process and Solution Owner; `offer_tags.csv` has
`offer_type` labels and the blank-tag default; new `column_words.csv` (heading words that name
one field) and `place_words.csv` (places, so `Acme|India` is one company). 20 lists; 21 since 3.5.0
(`company_pairs.csv`).

Branch lookup: the institute's own row first, then the global row. Ambiguous or unknown
codes are flagged, never guessed.

## 11. Limits

| Insight | Limit |
|---|---|
| 1 | "Students placed" counts rows. A student with two offers counts twice. No placement rate without batch size |
| 2 | "Stopped" is true only inside the years supplied |
| 5, 6 | Sector exists in neither file; fictional company names cannot be classified |
| 7 | Seniority is read from the job title; blank where unclear |
| 10 | "Untapped" is only as good as the company matching between the two files |
| 11, 13 | Company and batch level only. Never says a person was placed there or stayed |
| 12 | The earliest year in the data cannot be called "new" |
| 13 | Under 30 alumni records: count and "too few to read". None: "no alumni yet" |
| - | The first run for an institute is supervised. It is not "upload and see at once" |

## 12. Build rules (P16)

- No processing of the real raw files while building. No outputs, no cleaned copies.
- Tests use small made-up files that copy the problems found: heading changes, spelling
  variants, offer tags, `(I)` = India, blank rows, `#VALUE!` batch, repeated UUID.
  Layout samples: section 16.10.
- Vivek does the first real run himself, through the skill.

## 13. Build plan

| # | Step | Result |
|---|---|---|
| 1 | Restructure the repo | `master/` with general lists, including `column_aliases.csv` and `layouts.csv`; institute rulings removed from `audit/audit_config.json`; evidence moved to `case-study/` |
| 2 | File readers and Excel writer | `skills/raw-data-cleanup/scripts/xlsx_io.py` (read and write .xlsx, typed cells, merged cells), `skills/raw-data-cleanup/scripts/read_file.py` (file type check, csv delimiter and encoding, every sheet as a grid, `.xls` through `xlrd`) |
| 3 | Made-up sample files | `samples/`: the layout cases of section 16.10, plus the cleaning cases |
| 4 | Master access and IDs | `skills/raw-data-cleanup/scripts/master.py`: lookup, save a decision, create IDs |
| 5 | Layout stage | `skills/raw-data-cleanup/scripts/layout.py`: find tables and header, map columns, reshape, check required fields, layout profiles |
| 6 | Pass 1 | `skills/raw-data-cleanup/scripts/pipeline.py pass1` -> ops log workbook, with `column_mapping` |
| 7 | Decision recorder | `skills/raw-data-cleanup/scripts/decide.py`: writes one decision to `master/`; the skill never edits CSVs by hand |
| 8 | Pass 2 | `skills/raw-data-cleanup/scripts/pipeline.py pass2` -> upload workbook; stops if anything is pending |
| 9 | The skill | `skills/raw-data-cleanup/SKILL.md`: intake, pass 1, sitting (layout items first), pass 2 |
| 10 | Tests on the samples | Layout cases of 16.10; rows balance; IDs identical on a second run and after shuffling rows; pass 2 stops while items are pending; `(I)` not read as internship |
| 11 | Independent check and run note | A fresh agent verifies; README says how to run the skill |

## 14. Rulings log

| Ref | Ruling |
|---|---|
| P06 | Pay is LPA on all sheets. One UUID = one alumnus. Identical rows are kept |
| P11 | Master lists are CSV. Branch master has an institute column. Apply without asking only on an exact known spelling |
| P12 | 13 insights define the upload. One placement row = one placed student. Sheet `2020-21` = graduating year 2021 |
| P13 | Program groups: Engineering, Management, Design, Arts and Science, Other. Recruiter window 2 years |
| P15 | Under-30 and no-alumni wording. Hold only untrustworthy rows. Bands <4, 4-6, 6-10, 10-20, 20+. New sector and role values pending until approved. Seniority Entry / Mid / Senior / Leadership, blank if unclear. Founder = whole title Founder, Co-founder or Owner. Two-company cells held |
| P16 | Two workbooks, two passes, review sitting run by the skill, lean column rule, offer tag rules, stable IDs, no run on real data while building, master starts with general lists only |

| P25 | Go to build steps 1 to 11. CEO alone is not a founder; "Business" alone goes to the sitting. Skill name `row-data-cleanup` (P26; renamed `raw-data-cleanup` in P33) |
| P32 | `master/` is shared through git: what one run learns must not block the next run, for anyone who clones the repo. The six seed headings that equal the assignment files' headings are removed. "&" and "and" in a company name: asked, never merged |
| P33 | This submission's own run uses a private copy of `master/`. Pay ends in one form: 100000 or more is rupees per year, no question (changes the P24 pay ruling). Skill renamed `raw-data-cleanup` |
| P34 | A sheet of student counts: the ops person picks each time, leave out or expand into rows (changes the P24 counts ruling) |
| P23 | Layout stage before cleaning: read any file, find the table and header, map columns to standard fields, check required fields, remember layouts. Upload workbook unchanged; ops log gains `column_mapping` |

Not carried into the tool: the P06 ruling that `B.Tech EE` = Electrical Engineering. Under
P16 it must come up in the first real run and be settled in the sitting.

## 15. Doubts, all ruled (P17 to P20, 2026-12-06)

| # | Doubt | Ruling |
|---|---|---|
| 1 | Company name and sector on rows | Changed by P46: `company_id`, `company_name` and `sector` on every row (one value per company), and once per company in `company_summary`. The upload carries the ID because the platform does not have our master |
| 2 | Three flags in `company_summary` | Keep `recruiter_status`, `is_untapped`, `has_alumni_today` |
| 3 | Sitting volume | Sector and role items are shown in groups (about 15; approve all or name exceptions). Company identity, branch and held rows stay one at a time |
| 4 | `company_id` format | Generated code, for example `C-4F9A1C07` |
| 5 | Founder titles | Changed by P25: Founder, Co-founder, Owner and Business Owner count as founders, alone or combined with another title. CEO alone is not a founder title; it counts only when the same title also has Founder or Co-founder. "Business" alone goes to the sitting. Business Analyst, Product Owner and similar job titles are employees. For other titles containing these words the AI reads the title and decides when it is clear, logging the decision and reason and saving it to the master; when unclear it is asked in the sitting. Ops may edit the list later |
| 6 | Plain titles with no level word | Changed by P46 and P52: asked once as a `seniority` item; the AI proposes the market level, a person confirms; saved as a title row in the seniority master |
| 7 | Alumni counted in `batch_summary` | Engineering program group only |
| 8 | Part 1 issue list in the repo | Stays until the end (P10) |
| 9 | Institutes master | Stores institute ID and institute name. At intake the tool matches the name the ops person gives; only when the match is unclear does it ask for the ID |

Doubt 5 is superseded (P46, step 5): founder titles are a fixed master rule (role family
Founder), and a new founder-like title is asked as a `role` item. No place is left where the
AI decides without a person; an AI answer to sector, role or seniority is saved unverified
and listed for a person to confirm.

## 16. Layout stage: read any file layout safely (P23)

### 16.1 Why

40+ institutes, each with its own layout, and a layout may change next year. A different
shape must never break the tool or make it guess. Every file ends in the same standard
fields, so cleaning, the upload workbook and the dashboard never change.

Principle (P24): the job is always the same; only the input files differ. The skill reads
the context and says what it thinks a sheet or column means, but any ambiguity is
validated with the person in the sitting. It never silently assumes what raw data means.
Every answer is saved, so the system learns and does not ask twice.

| Table | Standard fields |
|---|---|
| Placements | `year`, `program`, `branch`, `company`, `pay` |
| Alumni | `record_id`, `program`, `batch`, `company`, `designation` |

### 16.2 Stage 1: read the file

| Input | Handling |
|---|---|
| `.xlsx` | Read every sheet, including hidden ones (noted in `run_summary`). Formula cells use the stored result. Merged cells are known from the file |
| `.csv` | Encoding tried in order: UTF-8 with BOM, UTF-8, Windows-1252. Delimiter: whichever of comma, semicolon or tab gives the same column count on the first 20 lines. Both choices are logged. If two delimiters fit equally, it is asked |
| `.xls` | Read with the `xlrd` package, the tool's only added package, used for nothing else (P24) |
| File type | Decided from the file's first bytes, not its name. A PDF renamed `.xlsx` is still refused |
| PDF, password-protected, corrupt, any other type | Whole file refused, reason in `run_summary`. No crash |
| Empty sheet, chart-only sheet, sheet with no table (text in one column only) | Skipped, with the reason in `run_summary` |
| Sheet that has a table but none of its headings are recognised | Not skipped silently. Asked: "is this data, or skip it?" |

### 16.3 Stage 2: find the table and its header

How the header row is chosen. The first 50 rows of each sheet are candidates (if none of
them qualifies, the whole sheet is searched). A candidate has at least 2 filled cells,
mostly text. Each is scored on two things:

- **Known fields**: how many different standard fields its cells match in `column_aliases.csv`
  (the institute's own aliases first, then the general ones).
- **Data below**: the next 3 non-blank rows have values under the same columns.

| Confidence | Condition | Result |
|---|---|---|
| Certain | The headings match a saved layout profile for this institute | Automatic, logged |
| High | One row matches 2 or more different standard fields, has data below, and no other row scores the same | Automatic, logged |
| Medium | Best row matches only 1 field, or two rows tie | `review_queue`, top 3 candidate rows shown, best one suggested. The person may name any row of the sheet, not only those 3 |
| Low | No row matches any known field | `review_queue`, top 3 rows by structure shown |

A title row, a college name or a logo row cannot reach "High": it does not match two
standard fields. So a new institute with unfamiliar headings is asked once, then remembered.

| Shape | Handling |
|---|---|
| Title, logo or blank rows above the header | Ignored; row numbers noted in `run_summary` |
| Merged header cells | The merged text applies to every column it spans |
| Two-row header ("Placement" over "Company", "Package") | Joined as "Placement > Company". Matching tries the lower cell first, then the joined text |
| Trailing blank columns | Dropped; they hold nothing |
| Header row repeated in the middle of the data | A row identical to the header is not data. Counted in `run_summary` |
| Footer rows | Only a row at the very end of the table (no data row after it) that starts with a footer word (Total, Grand Total, Average, Highest, Median, Prepared by, Signature, Note; list in `master/placeholders.csv`), and is clearly not a record: the cell is exactly the word, or the word is followed by a colon, or the row has no company. Counted, with row numbers, in `run_summary` |
| A row at the end that starts with a footer word but is filled like a record ("Total Fabrication Works, Civil, 7") | `held_rows`, reason `not_data_unclear`. Never dropped silently |
| A row inside the data that starts with a footer word | Data when it is filled like a record ("Total Energies, Civil, 6"). Held as `not_data_unclear` when it looks like a footer ("Total, , 45" with rows after it). Never dropped, never a silent record |
| Two columns with the same heading | Shown as "Company (column C)" and "Company (column D)"; each is asked |
| Several tables stacked on one sheet (blank rows between, a new header) | Each handled as its own table when each passes the header rule; otherwise asked |
| Tables side by side | Asked |

Rows still balance: rows read = non-data rows (title, header, repeated header, footer) +
blank + clean + held.

### 16.4 Stage 3: map columns to standard fields

Headers are compared after normalising: lower case, NBSP to space, punctuation to space,
repeated spaces collapsed, ends trimmed. "Company  Name." and "company name" are equal.

Lookup order: saved layout profile (exact match) -> the institute's aliases -> general aliases.

| Case | Result | Logged as |
|---|---|---|
| Header is a known alias | Mapped automatically | `alias` |
| Whole layout seen before for this institute | Mapped automatically, no questions | `layout profile` |
| Unknown header | The AI suggests a field from the header name and 5 to 10 sample values, with a reason. `review_queue`. The person confirms; saved to `column_aliases.csv` for that institute | `AI plus person` |
| Two columns map to the same field (for example "Branch" and "Department") | `review_queue`. Never picks one | `AI plus person` |
| A column we do not use (Sr. No., Remarks) | Confirmed once as unused, saved as field `unused`. Its values are kept in `audit` | `alias` afterwards |
| Which table a file is (placements or alumni) | Said at intake: the ops person names the placement files and the alumni file | - |

A decision for one institute is saved with its `institute_id`, so it never changes how
another institute's file is read. General aliases are added only by a person, on purpose.

### 16.5 Shapes that need more than a rename

| Shape | Automatic when | Otherwise |
|---|---|---|
| Year not in a column | Sheet name or file name holds a two-year form ("2022-23", "2022-2023") -> the later year | A single year ("Placements 2023") is asked once: graduating year or not. No year anywhere: asked |
| Program and branch in one column ("B.Tech CSE") | The degree part is in `master/degrees.csv`; the rest goes to branch lookup as usual | Unsplittable values go to `review_queue` |
| Program and branch in two columns | Each maps to its field | - |
| Branch only | `program` left empty; noted in `run_summary` | - |
| Pay unit | The header or the cell states it: "LPA", "in lakhs", "per month", "Rs. per annum", "6.5 LPA" | Unit not stated: asked once per column, with the range of values and a suggestion shown. A number of 100000 or more is rupees per year with no question (fixed rule, P33); below 100000 nothing is converted on the size of the numbers alone |
| Pay conversions | Rupees per year / 100000; rupees per month x 12 / 100000. Each logged in `change_log` | - |
| Pay range ("6-8") | Never | Asked once per column: lower, upper, middle, or hold those rows. Then applied the same way to that column |
| Wide: one column per year, or "Company 1, Company 2, ..." | Only from a saved layout profile | First time: asked. Cells with decimals or a pay unit: pay per year is suggested. Whole numbers look like counts of students: nothing is suggested and the person picks, leave the sheet out or expand it (P34). Saved in the layout profile |

### 16.6 Stage 4: required fields and refusals

| Table | Required | Expected |
|---|---|---|
| Placements | `company`, `pay`, and `year` from a column, the sheet name or the file name | `program` or `branch`. If missing, the file is processed and it is noted in `run_summary` |
| Alumni | `batch`, `company`, and `record_id` | `program`, `designation` |

Alumni with no ID column: the person is asked whether to build IDs from the row's values
(program, batch, company, designation, plus an occurrence number). If yes, `run_summary`
states that repeated people cannot be detected in that file.

If a required field is still missing after the sitting, that sheet or file is refused,
with the reason in `run_summary`. Nothing is guessed. Whether pass 2 may run with a
refused sheet: only after the person acknowledges the missing sheet in the sitting
("proceed without sheet X"); the gap is noted in `run_summary` (P24).

### 16.7 Automatic, review, refused

| Case | Automatic | `review_queue` | Refused |
|---|---|---|---|
| `.xlsx` or `.csv`, readable | Yes | | |
| csv delimiter and encoding | Yes, logged | Only if two delimiters fit equally | |
| PDF, password-protected, corrupt, unknown type | | | Whole file |
| Empty, chart-only or no-table sheet | Skipped, logged | | |
| Sheet with a table but no recognised heading | | "Data or skip?" | |
| Header row, 2+ known fields, no tie | Yes | | |
| Header row, 0 or 1 known field, or a tie | | Top 3 rows shown | |
| Title rows, merged cells, two-row header, trailing blank columns, repeated header | Yes | | |
| Footer row with a clear footer word | Yes, counted | | |
| Row that may or may not be data | | `held_rows` | |
| Stacked tables, each with a clear header | Yes | | |
| Side-by-side tables, or unclear table boundaries | | Yes | |
| Known alias, or saved layout profile | Yes | | |
| Unknown header | | Suggestion, reason, samples | |
| Two columns for one field | | Yes | |
| Unused column | After the first confirmation | First time | |
| Year from a two-year sheet or file name | Yes | | |
| Single year in a name, or no year | | Yes | Sheet, if still no year after the sitting |
| "B.Tech CSE" with a known degree | Yes | Unsplittable values | |
| Pay unit stated in header or cell | Converted, logged | | |
| Pay unit not stated | | Once per column | |
| Pay range | | Once per column | |
| Wide layout | From a saved profile only | First time | |
| Wide sheet whose cells look like student counts, not pay | | The skill says what it sees and asks | Only after the person confirms there is no pay per student |
| Pass 2 with a refused sheet | | Person acknowledges the gap | |
| Layout changed for a known institute | Known parts | Only what is new | |
| Required field missing after the sitting | | | That sheet or file |

### 16.8 Master files added

`master/column_aliases.csv` (replaces `master/headings.csv`)

| Column | Example | Meaning |
|---|---|---|
| `table` | `placements` | `placements` or `alumni`. The same heading can mean different things in each |
| `field` | `company` | A standard field, or `unused` |
| `alias` | `organisation` | The heading, normalised |
| `institute_id` | blank or `INS0001` | Blank = applies to all institutes |
| `added_by`, `added_on` | `seed` / a name | Who and when |

Starts with general headings only. Nothing copied from the real files or from
`case-study/audit_config.json`.

`master/layouts.csv`: one row per confirmed layout

| Column | Example | Meaning |
|---|---|---|
| `layout_id` | `L-3C9E12` | Generated once |
| `institute_id` | `INS0001` | Whose layout |
| `table` | `placements` | Which table |
| `header_signature` | `8A41F0C2` | Fingerprint of the normalised headings, sorted. Column order does not change it; a new, renamed or removed column does |
| `sheet_pattern` | `####-##` | Sheet name with digits masked, so "2021-22" and "2022-23" share one profile |
| `header_rows` | `2` | One-row or two-row header |
| `mapping` | `company name=company; ctc=pay; sr no=unused` | Every heading and its field |
| `year_source` | `sheet_name` | `column`, `sheet_name` or `file_name` |
| `pay_unit` | `rupees_per_year` | `lpa`, `rupees_per_year`, `rupees_per_month`, or `per_cell` (no unit for the column: each cell states its own, or is 100000 or more) |
| `pay_range_rule` | blank | How ranges are read, if confirmed |
| `shape` | `long` | `long`, `wide_by_year_pay`, `wide_counts_leave_out`, `wide_counts_expand`, `wide_by_company` |
| `confirmed_by`, `confirmed_on` | | Who and when |

Same institute, same signature: mapped with no questions. Signature differs: a layout
change is noted in `run_summary`, known headings map from aliases, only new headings are
asked, and a new profile is saved. The old one is kept.

### 16.9 What changes in the outputs

- Upload workbook: no change.
- Ops log: new sheet `column_mapping`; header, table, unit and shape questions in
  `review_queue`; unused columns in `audit`; skipped and refused sheets and files in
  `run_summary`. Columns: `docs/output_structure.md`.
- The sitting: layout questions come first. A sheet with an open layout question is not
  cleaned yet, so a brand-new layout takes two rounds: layout answers, re-run pass 1, then
  value answers. A sheet that maps fully from aliases or a profile is cleaned in the same pass.

### 16.10 Test samples (made up only)

| # | Sample | Must show |
|---|---|---|
| 1 | Header on row 4 under a title | Header found; title rows not data |
| 2 | Two-row merged header | Joined and mapped |
| 3 | csv, semicolons, Windows-1252 | Read correctly; both choices logged |
| 4 | Program and branch in one column | Split; one unsplittable value in review |
| 5 | Pay in rupees, and pay per month | Converted when stated; asked when not |
| 6 | Year only in the sheet name | Later year taken |
| 7 | One column per year (wide) | Asked first time; reshaped after confirmation |
| 8 | An extra unused column | In `audit` and `column_mapping`; not lost |
| 9 | No company column | Sheet refused with the reason |
| 10 | Header repeated mid-data | Not counted as data |
| 11 | Totals row at the bottom | Not counted as data |
| 12 | Same institute, slightly changed layout | Only the new heading is asked |
| 13 | A PDF and a file that is not a real workbook | Refused, no crash |

## 17. Layout doubts, all ruled (P24, 2026-12-06)

| # | Doubt | Ruling |
|---|---|---|
| 1 | `.xls` cannot be read with standard Python alone | Add the `xlrd` package, for reading `.xls` only. Supersedes D03 (standard Python only) for this one case |
| 2 | Pay with no unit stated, where the size of the numbers points one way | Changed in P33. A number of 100000 or more is rupees per year and is converted with no question, whatever the heading says, except where the unit is stated or confirmed as rupees per month (section 18 row 28). Below 100000, size decides nothing: ask once per column, with the suggestion |
| 3 | Wide sheets whose cells are counts of students, not pay | Not refused on the tool's own reading. The skill understands the context, shows what it thinks the data means and validates it with the person in the sitting; the answer is saved. Changed in P34: when the cells are counts, the tool suggests nothing and the person picks, every time: leave the sheet out (refused, gap acknowledged), or expand (a cell of 12 becomes 12 placement rows with no pay) |
| 4 | Pass 2 when one sheet was refused | Allowed after the person acknowledges the missing sheet in the sitting; noted in `run_summary` |

## 18. Build notes (P25): what the code does that the rulings did not spell out

None of these changes a ruling. Each fills a detail the rulings left open. Most take the
cautious side (ask or hold). Rows 6, 9, 14 and 18 are judgement calls, not caution. Say if any is wrong.

| # | Detail | What was built | Why |
|---|---|---|---|
| 1 | Where table-level answers are kept | `master/layout_answers.csv`. `layouts.csv` is the saved profile; `column_aliases.csv` holds column answers | An answer must survive between pass 1 runs before the whole layout is confirmed |
| 2 | Heading match is exact after normalising | "Annual CTC (Rs. per annum)" is not the alias "annual ctc", so it is asked once and saved | The ruling says compare after normalising, nothing looser |
| 3 | A known offer tag inside the name | "Acme (P) Ltd" goes to review; only a tag at the end of the cell ("Acme (P)") is applied | "(P)" inside a name can mean Private |
| 4 | Two companies in one cell | Held when the cell has `;`, `|`, a line break, a slash with spaces around it (`A / B`), or two known offer tags | A comma alone is not enough ("Acme, Inc."), nor a slash inside a name ("Acme A/S") |
| 5 | Two extra hold reasons | `year_unreadable`, `record_id_missing` | A row with no usable year or ID cannot be trusted |
| 6 | Alumni rows with the same ID | Same values: one is kept, the rest logged in `change_log`. Different values: all held | One UUID = one alumnus |
| 7 | Colleges as employers | Never decided from the name. A company becomes `employer_type` = education only when a person gives it the sector `Education` in the sitting | "The skill never decides on its own". Keeps colleges out of insights 6 and 10 |
| 8 | "Self", "Freelance" as a company | In the sector question the person can answer `not_a_company`; the alumnus then has no employer | These are not companies and were not seeded from real data |
| 9 | Salary band edges | Lower edge included, upper excluded: 4.0 is in 4-6 | A value must fall in exactly one band |
| 10 | Year from the sheet name | Noted once per sheet in `run_summary`, not once per row in `change_log` | Otherwise every row counts as "auto-fixed" |
| 11 | `column_mapping.decided_by` | "layout profile" only when the profile existed before the run began. In the run where a person answers, it says "AI plus person" | The sheet should say how it was decided in this run |
| 12 | Who suggests | The scripts give rule-based hints (number size, year-like values). The skill's AI adds its reading in the sitting. Only a person's answer is saved. Superseded in 3.2.0 (s20, fix plan step 10): an AI may also save `sector`, `role` and `seniority` answers, unverified until a person confirms; pass 1 saves new company names, marked until a sector answer confirms them (3.3.3) | The scripts must give the same result every run |
| 13 | Pass 2 with nothing clean | Stops if every file or sheet was refused | An empty upload is never useful |
| 14 | Wide sheet of counts, after the person confirms | Superseded by P34 (D40, row 36): the tool suggests nothing and the person picks each time, leave the sheet out or expand it into rows | Was Claude's reading of P24; Vivek ruled in P34 |
| 15 | Company spelling key | Ignores case and spaces only. "Quill&Feather" and "QuillFeather" are two spellings; the second is asked | Section 6 says case and spaces. Punctuation can separate two real companies |
| 16 | Name saved for a new company | Its most common spelling in the run (ties: alphabetical) | The saved name must not depend on row order |
| 17 | Seniority | Founder, Co-founder and Owner are not level words. "Product Owner" has a blank level | Ownership is read as role family Founder (2.1.0; `is_founder` is gone), not by seniority |
| 18 | Program with no known group | `program_group` = Other | Confirmed list has Other; a blank group would drop the alumnus from every group count |
| 19 | Pay text | Commas are removed only where they group digits (6,50,000). "5,6" and "-5" are unreadable and held | A wrong pay is worse than a held row |
| 20 | Taking an answer back | `decide.py undo` removes the saved answer and the layout profile built on it; the item is asked again | A wrong answer must be fixable without editing `master/` by hand |
| 21 | Who may sign | A decision signed ai / claude / assistant / bot is refused, except a `sector`, `role` or `seniority` item (3.2.0; the founder question is gone since 2.1.0), and that needs a reason; the answer is saved unverified until a person confirms it | "The skill never decides on its own" |
| 22 | Same file given twice | Read once, noted in `run_summary` | Otherwise every student is counted twice |
| 23 | Upload from an earlier pass 2 | Deleted when a later pass 2 stops | A stale upload workbook must not sit beside a run that no longer passes |
| 24 | "Identical" alumni rows | Same ID and same values ignoring case and spaces only. "C++ Developer" and "C# Developer" under one ID are a conflict; both are held | One UUID = one alumnus, but the tool must not pick which copy is right |
| 25 | Pay text with a mark | `~6`, `6+`, `6?`, `(6)`, `6%`, `>6` are unreadable and held | The mark changes the meaning; dropping it would be a guess |
| 26 | Year headings on a wide sheet | "2021-22" is read as 2022. A single year ("2022") is asked once: graduating or start | Same rule as a single year anywhere else (16.5) |
| 27 | Order of new companies | The commonest name in the run is settled first; a rarer look-alike is the one asked | Otherwise a one-off spelling could become the company |
| 28 | Pay in one form (P33) | 100000 or more is rupees per year, divided by 100000, logged as `pay_unit_converted`. This holds under an LPA heading too, but not where the unit is stated as rupees per month. A result above 200 LPA is held (`pay_unreadable`): 45000 under an LPA heading, or a rare package. A pay typed by a person in a held-row decision is not checked against the limits again, but the 100000 rule still applies to it: `pay=800000` is 8 LPA (ruled in P35). The numbers are constants in `scripts/master.py` (F13, 4.1.0) | The 100000 line is Vivek's ruling. The 200 LPA limit and "not for monthly" are Claude's details: say if wrong |
| 30 | Two-row headings | The second row must be all text (or years). Without merged cells or two known field names, the tool never joins two rows on its own | The first data row was being read as part of the heading |
| 31 | A record ID given in a held-row decision | Refused if any other row already has that ID; the row stays held | One UUID = one alumnus; the upload must never hold one ID twice |
| 32 | A year given in a held-row decision | Taken as the graduating year exactly as typed, even on a sheet whose years mean "start" | The question asks for the graduating year |
| 33 | "2019-21" | Not read as a year (two years that are not one session); the year is asked | Reading it as 2019 would be a guess |
| 34 | Known limit: `column_conflict` | Choosing "Organisation" over "Company" marks the heading "Company" unused for the whole institute. A later sheet that has only "Company" is then refused ("No company column found") until the answer is undone | Visible, not silent. A per-layout answer is the proper fix; not built |
| 35 | Known limit: the AI-signature check | Refuses names made only of AI words (ai, Claude, GPT-4o, Copilot). It is a guard against a slip, not a lock | A made-up human name cannot be detected |
| 29 | "and" vs "&" (P32) | The close-match check ignores the word "and", so "Hale & Co" then "Hale and Co" is asked, never merged. Side effect: "Sand and Stone" is also asked against "Sandstone" | A question costs one click; a silent split costs a wrong recruiter count |
| 36 | A counts sheet that is expanded (P34) | Each record has blank pay; branch and program only if the sheet has those columns. It is counted in `students_placed` and in the company's count, and sits in no salary band; a year with no pay at all has a blank `pay_median`. A cell that is not a whole number refuses the sheet. `run_summary` says the records have no pay | No pay is invented. Blank pay in the upload is new and comes only from this choice |
| 37 | Two people add to one master list | `.gitattributes` (`merge=union`) keeps both people's rows; an exact repeat is read once | Otherwise every shared sitting ends in a git conflict |
| 38 | Known limit: two different answers for one entry | If two people give one company two sectors, both rows stay after the merge and the later row wins | Since 3.2.0 `run_summary` warns when one company has two sectors |
| 39 | Two people add an institute at the same time | Both get the same next ID (`INS0003`). The tool stops with a clear message until a person gives one of them a new ID | A shared ID would mix two institutes' answers |
| 40 | Lower pay limit (P35, fourth check) | A result below 0.5 LPA is held (`pay_unreadable`): `6` under a rupees-per-year heading is 6 rupees a year. Zero is checked after rounding, so a pay of 0 never reaches the upload. Not applied to a pay typed by a person. `PAY_LPA_MIN` in `scripts/master.py` (F13, 4.1.0) | The 0.5 figure is Claude's detail: say if wrong |
| 41 | Unit glued to the number | `6LPA`, `6lakhs`, `45000pm` and `6 L` state the cell's unit, the same as `6 LPA`. A lone L counts only straight after a number. `1.2 L per month` is held like `1.2 lakh per month` | `6LPA` under a rupee heading was becoming 0.0001 LPA |
| 42 | Small rupee amounts written as text | `Rs 45000`, `Rs45000` and `45,000/-` (rupees, but per year or per month is not said) are asked once for the column, like a bare number. The question names any values of 100000 or more in the column, because a per-month answer covers them too | Every such row was held one by one |
| 43 | A pay range and the 100000 rule | The rule looks at the lower end of the range, never at a worked-out middle. `50000-150000` is not converted by size under any range rule | The answer `middle` was turning it into 1 LPA while `lower` held it |
| 44 | A second heading row | When the upper row is a heading row by itself (two known field names), the lower row is joined only if it names a field the upper row lacks, in a column whose upper cell is not a field name itself, and has two known names or sits under merged cells. A lower row with a cell that starts with a number ("6 LPA") is never a heading row. "Employer" under "Company" names nothing new, so that row stays data. A lower row with two known names that add nothing ("Degree, ..., Employer") is asked: first row or second | The first data row was being swallowed into the heading |
| 45 | Choosing a two-row heading | The question offers `rows 1-2` (joined) and `row 1` (alone) as separate answers | "row 1" used to mean rows 1 and 2 joined, with no way to say otherwise |
| 46 | Footer words | Looked for in the first cell that holds text, so a serial number in front does not hide it; a company cell that is exactly a footer word also counts. A cell that is exactly a footer word is held (`not_data_unclear`) wherever it sits; only a longer name inside the data ("Total Energies") is plain data | "3, Total, ..." and "Average, Civil Engineering, 6" were becoming placements |
| 47 | Counts typed as text | `"12"` typed as text is read as 12 when judging a wide sheet and when expanding it. Nothing is suggested unless a cell has decimals or a pay unit | Text counts were suggested as pay, and `approved` took it |
| 48 | Shape answers | Only a shape the question offered is accepted | A shape that could not apply was saved and the question came back |
| 49 | A repeated alumni ID | The conflict ends when only one copy still has the ID: the others were rejected or given their own ID | After one copy got a new ID the other stayed held for ever |
| 50 | Values typed for a held row | `audit` keeps the raw values as received. `change_log` has one line per typed field: rule `value_given_in_sitting`, before = raw value, after = final value, decided by the person | The typed value was shown as the raw value |
| 51 | Pay cells are read by one shape | A text cell is read only as: rupee word, number, optional second number of a range, unit words. `.5`, `L1`, `40-50k`, `2-3 years`, `6 USD` do not fit and are held. Lakh with month in one cell is held in every spelling (`6 L p m`) | The old check listed what to refuse, and each new spelling slipped through as a wrong pay |
| 52 | A cell's own words against the column | `600000 per annum` in a column of monthly rupees is rupees per year. `Rs 150` or `45,000/-` under an LPA column is held: the cell says rupees | The column's unit was being applied over what the cell says |
| 53 | Heading-row answers | The whole answer must be `row 4`, `rows 1-2` or `skip`. A sentence such as "skip row 1, the heading is row 2" is refused, never half-read | That sentence was saved as skip, and the whole sheet was dropped |
| 54 | Typed pay (stale, fixed in 1.0.1) | A typed pay is checked against the 0.5 and 200 LPA limits like any other; outside them the row stays held. `pay_confirmed=yes` takes a rare pay (D58, section 19.6) | Kept for the record |

## 19. Ready for the first real-data test (P38, P39)

Paths in the sections above were updated: the tool is `skills/raw-data-cleanup/scripts/`, and
`master/` means `skills/raw-data-cleanup/master/`.

### 19.1 One folder

| In the skill folder | Purpose |
|---|---|
| `SKILL.md`, `references/answers.md` | What the AI follows; answer formats |
| `scripts/` | The tool. Paths come from the script's own location, nothing outside the folder |
| `master/` | 18 lists (20 since 3.3.0: `column_words`, `place_words`; 21 since 3.5.0: `company_pairs`) |
| `CHANGELOG.md`, `requirements.txt` | Version and approved changes; `xlrd` |

Outputs: `<folder of the first input file>/output/<run_id>/`. A private run keeps its own
copy of the lists at `<that output folder>/master/`. Superseded in 1.1.0 (s20): the two
workbooks go to `output/<Institute Name>/`, working files to `output/<Institute Name>/work/<run_id>/`,
and the shared master in git is the default.

### 19.2 One year in two sources

| Step | What happens |
|---|---|
| Detect | After the layout answers, placement rows are grouped by graduating year and source (file > sheet). Two or more sources for a year raise one `year_overlap` item |
| Hold | Every row of that year waits. Pass 2 cannot run |
| `keep_both` | All rows count |
| `keep_one: <source>` | Rows of the other sources are left out |
| `merge` | A clean record (degree, branch, company, pay) is kept as many times as the source that has it most |
| Trace | Left-out rows are in `held_rows` with reason `overlap_left_out`, and on their own line in the counts |

Limits: inside one run only (not against an earlier upload); placements only; one workbook
with a sheet per branch for the same year is asked once per year.

### 19.2a Identical rows inside one source (raw-data-cleanup 4.3.0, D98)

| Step | What happens |
|---|---|
| Detect | Placement rows are grouped by file, sheet, graduating year and raw cells (spaces trimmed, case ignored). Raw cells, so the count is known in pass 1; later answers can only shrink a group. Not grouped: copies from an expanded counts cell (a cell of 12 is 12 students on purpose) and held rows a person released (decided one by one) |
| Ask | One `identical_rows` item for the run: total rows, groups, rows per file > sheet, the five largest groups. Every group is in the ops log sheet `identical_rows` |
| Hold | The repeated rows wait until the answer. Pass 2 cannot run |
| `keep_all` | The suggestion. Every row counts (one row = one student, no student ID to tell two apart) |
| `keep_one` | The first row of each group is kept; the others go to `held_rows` as `identical_left_out` and count as `merged_repeats` |
| Saved | In `layout_answers.csv`, tied to the fingerprints of all the run's placement files: a changed file is asked again. Undo works like other layout answers |

### 19.3 Pay and heading rules changed after check 7

| Cell | Before | Now |
|---|---|---|
| `1 year`, `6 month`, `1-2 year` | 1, 6, 2 LPA | Held |
| `6 -`, `6 - LPA` | 6 LPA | Held |
| `12-2023` with a range rule | 12 | Held ("looks like a date") |
| `6a`, `6 p` | 6 | Held |
| `6.50,000` | Held only by the lower limit | Held by shape |
| `Rs 6.5 per annum` | Held only by the lower limit | Held ("too small to be a salary") |
| numeric NaN | Crash | Held |
| `CTC 6.5 LPA`, `Rs 6-8 LPA`, `6 LPA - 8 LPA` | Held | Read (ranges by the person's range rule) |
| Heading "Company (merged) / Offer" over a text-only row | Joined as rows 1-2 | Asked: `rows 1-2` or `row 1` |

### 19.4 Nothing lost

`row_balance`, one line per file and sheet:
`records = rows out + waiting + held + out of scope + kept out + left out + merged`.
A refused file or sheet is a line with `NOT READ` and the reason.

### 19.5 Change control

| Layer | Rule |
|---|---|
| `SKILL.md` | During a run never edit `SKILL.md`, `scripts/`, or the 8 fixed rule files |
| `pipeline.py suggest` | Writes the problem to `suggestions.json` and the `suggestions` sheet |
| End of run | "Apply this change?" one item at a time; edit only on yes; `CHANGELOG.md` line; tests rerun and reported |
| `.claude/settings.json` | Claude Code asks before an edit to those files |

Limits: the settings file covers the edit tools, not a shell command, and exists only in
this repo. A test hashes the skill folder before and after a full run.

### 19.6 After the eighth independent check (P40)

| Defect | Rule now |
|---|---|
| Overlap answer reused for other contents | The answer key includes each file's fingerprint |
| Held-row decision reused in another sheet | Held ID = institute, table, file, sheet (and table number), raw values, occurrence |
| Typed pay outside the LPA range | Not saved; the row stays held and asks again. `pay_confirmed=yes` takes a rare pay |
| Two tables on one sheet, one year | Two sources: the overlap question is raised; one balance line per table |
| Sheets with no balance line | Skipped sheets, a duplicate file and waiting sheets each get a line (`NOT READ` or `WAITING`); the total is `SEE LINES` unless all lines are `OK` |
| Stale upload after an undo | Pass 1 removes any upload workbook |
| Output guard and letter case | Paths are compared without case |

Not changed (his choice): pay spellings such as `6 per annum` or `1.2 cr` under a heading
with no unit stay held.

Open suspicions from the check, not acted on: `23-24` in a pay column reads as a 23 to 24
LPA range; `600000 per month` reads as 72 LPA; `12-2023` raises a range question before it
is held.

## 20. After the first real run (P46 to P55, skill 1.0.2 to 3.3.2)

The first private run balanced every row but its upload was not upload-ready. Vivek listed
30 issues; the fixes were built in 12 steps, each with tests (120 -> 177) and a compare
against the version before. Decisions D68 to D80.

| Area | Rule now |
|---|---|
| Master | One master in git, real names included. Private trial only on request; `--suggest-from` turns an earlier master into suggestions |
| Who decides | The AI researches and proposes (`pipeline.py propose`); a person decides. The AI may sign sector, role, seniority only, unverified, listed on a confirm list that does not block pass 2 |
| Answers | approve / change / `Unknown` / remove rows (blocking items only) / reject. Every answer saved to the master |
| Folders | `output/<Institute Name>/` holds the two workbooks; `work/<run_id>/` the working files |
| Upload | No `institute_id`; `company_name` and `sector` beside `company_id`; `offer_type`; one row with `_2` columns for two companies; `students_with_two_offers`; Title Case; `uuid` raw; `placement_id` `P-<year>-<6 hex>` |
| Required fields | Asked when missing; pass 2 refuses any blank |
| Founder | Role family Founder by fixed rule |
| Company identity | Name inside name is asked; `X|place` asked as one company; one held answer covers identical cells in the same file and sheet |
| Layout | Heading words name one field when no other column claims it; a plain heading row needs no question; one heading question per layout |
| Row count | Trailing empty rows reported on their own line |
| New companies (3.3.3, D81) | Pass 1 marks each new company in the master until a person's sector answer confirms it; `run_summary` counts the marked rows |
