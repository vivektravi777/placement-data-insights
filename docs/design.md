# Design: placement clean-up tool

Status: version 2. All doubts ruled (section 15). Awaiting Vivek's go to build. No cleaning code exists.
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

Both carry the same `run_id`.

| Workbook | For | Sheets | Made in |
|---|---|---|---|
| Ops log | Ops team | `README`, `run_summary`, `held_rows`, `review_queue`, `change_log`, `audit` | Pass 1, refreshed in pass 2 |
| Upload | The platform | `placements_clean`, `alumni_clean`, `company_summary`, `batch_summary`. Nothing else | Pass 2 only |

## 3. Two passes with a review sitting

| Step | What happens | Who decides |
|---|---|---|
| Intake | Ops person picks or confirms the institute. A new institute gets an ID once | Person |
| Pass 1 | Read raw files. Apply everything `master/` already settles; log each fix in `change_log`. Everything ambiguous goes to `review_queue` or `held_rows`. Writes the ops log workbook only | Tool |
| Review sitting | The skill shows each pending item (raw value, suggestion with reason, rows affected) and takes the decision: approved, changed, rejected, or left blank on purpose. Each decision is saved to `master/` | Person. The skill never decides |
| Pass 2 | Runs only if nothing is pending. Otherwise stops and lists what is pending. Writes the upload workbook and refreshes the ops log | Tool |

Pass 1 can be re-run at any time. It reads only the raw files and `master/`, so "pending"
is always worked out fresh. A decision saved once is never asked again, for any institute.

## 4. The column rule (upload workbook)

A column stays only if the upload or one of the 13 insights needs it.

| Action | Applies to |
|---|---|
| Keep | Record IDs, `institute_id`, `company_id`, clean values |
| Move to `audit` | Every raw value, `source_file`, `source_sheet`, `source_row`, `offer_note` |
| Move to `change_log` | Status (clean, auto-fixed), reasons, sector or role status, what changed and why |
| Drop | Values worked out from another column (for example `salary_band`) |

Every row in the upload workbook is settled, so it has no status column. `pay_lpa` is a number.

## 5. The 13 insights and where they are read

| # | Insight | Sheet | Columns |
|---|---|---|---|
| 1 | Year over year | `batch_summary` | `students_placed`, `recruiters`, `pay_median` |
| 2 | Top, repeat, stopped recruiters | `company_summary` | `students_placed_total`, `years_active`, `last_seen_year`, `recruiter_status` |
| 3 | Branches | `placements_clean` | `branch`, `pay_lpa`, `graduating_year` |
| 4 | Salary bands and median | `batch_summary` | band count columns, `pay_median` |
| 5 | Placement sector mix | `placements_clean` + `company_summary` | `company_id` -> `sector` |
| 6 | Where alumni work | `alumni_clean` + `company_summary` | `company_id`, `employer_type` -> `company`, `sector` |
| 7 | Roles and seniority | `alumni_clean` | `role`, `role_family`, `seniority_level`, `branch`, `degree`, `program_group` |
| 8 | Entrepreneurs | `alumni_clean` | `is_founder` |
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
| `placement_id` | `institute_id` + graduating year + fingerprint of the row's clean values (degree, branch, `company_id`, pay) + occurrence number among identical rows | `INS0001-2021-7F3A9C2E-03` | Not stored; rebuilt identically each run |
| `alumni_record_id` | `institute_id` + the alumni UUID | `INS0001-bf532eef-...` | Not stored |
| `run_id` | `institute_id` + date and time pass 1 started | `INS0001-20261206T1530` | Both workbooks |

How a company gets its ID:

| Case | Result |
|---|---|
| Spelling already in `company_aliases.csv` (ignoring case and spaces) | Existing ID reused, silently |
| Close to a known company ("Infosys Ltd" vs "Infosys Limited") | `review_queue`. No new ID |
| Never seen, nothing close | New ID, saved to the master |

Limits of `placement_id`, stated plainly:

- It is built from clean values. If a master decision is later changed (a branch remapped,
  two companies merged), the IDs of the affected rows change on the next run.
- Identical rows get occurrence numbers 01, 02, 03. Which physical row is "02" does not
  matter, because the rows are identical.
- Row order in the file does not affect IDs. The same file uploaded again gives the same IDs.

## 7. Offer tags

| Tag in the company cell | Treatment |
|---|---|
| No tag | One placed student |
| `(P)`, `(PPO)`, `(I+PPO)`, `(P&I)` | Counts as a placement. Tag moved to `audit.offer_note` |
| Internship-only wording | `out_of_scope`, goes to `held_rows` |
| `(I)` alone | Never read as internship. It can mean India, as in "... Software (I) Pvt. Ltd.". Goes to `review_queue` |
| Any other bracket text | `review_queue` |

Too few rows carry tags to report internships as an insight.

## 8. What is held

Only rows that cannot be trusted: company missing, pay unreadable, two companies in one
cell, out-of-scope rows, a UUID repeated with conflicting values. A row missing only a
sector or a role is not held; the field is settled in the sitting (a value, or blank on
purpose).

## 9. Where values come from

| Kind | Examples | Person involved |
|---|---|---|
| Rule | Trimming, graduating year from the sheet name, pay as a number, counts, `recruiter_status` | No |
| Master lookup | Company, sector, degree, branch, program group, role, role family, seniority keywords, founder titles, offer tags, salary bands | Only for values not in the master yet |
| Suggestion, person approves | Close company match, sector of a new company, meaning of a new short code, role family of a new title | Always |
| Never automatic | Removing identical rows, filling a missing pay, choosing the pay unit, splitting a two-company cell, reading `(I)` as internship, matching people across files | Person only |

## 10. Master files (in the repo, CSV)

Start with general lists only. Nothing is pre-filled from any institute's data.

| File | Starts with | Grows through the sitting |
|---|---|---|
| `master/institutes.csv` | Empty | Yes |
| `master/companies.csv` | Empty | Yes |
| `master/company_aliases.csv` | Empty | Yes |
| `master/sectors.csv` | A general sector list | Rarely |
| `master/degrees.csv` | Common degree codes and spellings | Yes |
| `master/branches.csv` (has `institute_id` column) | Common full branch names | Yes; short codes per institute |
| `master/roles.csv` | Empty | Yes |
| `master/role_families.csv` | A general family list | Rarely |
| `master/seniority_rules.csv` | Level keywords | Rarely |
| `master/founder_titles.csv` | Founder, Co-founder, CEO, Owner, Business, Business Owner; exclusions such as Business Analyst, Product Owner | Yes; AI and sitting decisions are saved here |
| `master/offer_tags.csv` | P, PPO, I+PPO, P&I | Yes |
| `master/placeholders.csv` | Others, NA, N/A, ... | Rarely |
| `master/salary_bands.csv` | <4, 4-6, 6-10, 10-20, 20+ | By ruling only |
| `master/headings.csv` | Known column headings | Yes |
| `master/held_decisions.csv` | Empty | Yes; row-level rulings such as how to split a two-company cell |
| `master/settings.csv` | Recruiter window 2 years; minimum batch 30 | By ruling only |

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
- Vivek does the first real run himself, through the skill.

## 13. Build plan

| # | Step | Result |
|---|---|---|
| 1 | Restructure the repo | `master/` with general lists; institute rulings removed from `schema/audit_config.json`; evidence moved to `case-study/` |
| 2 | Excel reader and writer | `src/xlsx_io.py`, standard Python only, typed cells |
| 3 | Made-up sample files | `tests/samples/` placement workbook (3 sheets, different headings) and alumni file |
| 4 | Master access and IDs | `src/master.py`: lookup, save a decision, create IDs |
| 5 | Pass 1 | `src/pipeline.py pass1` -> ops log workbook |
| 6 | Decision recorder | `src/decide.py`: writes one decision to `master/`; the skill never edits CSVs by hand |
| 7 | Pass 2 | `src/pipeline.py pass2` -> upload workbook; stops if anything is pending |
| 8 | The skill | `skill/SKILL.md`: intake, pass 1, sitting, pass 2 |
| 9 | Tests on the samples | Rows balance; IDs identical on a second run and after shuffling rows; pass 2 stops while items are pending; `(I)` not read as internship |
| 10 | Independent check and run note | A fresh agent verifies; README says how to run the skill |

## 14. Rulings log

| Ref | Ruling |
|---|---|
| P06 | Pay is LPA on all sheets. One UUID = one alumnus. Identical rows are kept |
| P11 | Master lists are CSV. Branch master has an institute column. Apply without asking only on an exact known spelling |
| P12 | 13 insights define the upload. One placement row = one placed student. Sheet `2020-21` = graduating year 2021 |
| P13 | Program groups: Engineering, Management, Design, Arts and Science, Other. Recruiter window 2 years |
| P15 | Under-30 and no-alumni wording. Hold only untrustworthy rows. Bands <4, 4-6, 6-10, 10-20, 20+. New sector and role values pending until approved. Seniority Entry / Mid / Senior / Leadership, blank if unclear. Founder = whole title Founder, Co-founder or Owner. Two-company cells held |
| P16 | Two workbooks, two passes, review sitting run by the skill, lean column rule, offer tag rules, stable IDs, no run on real data while building, master starts with general lists only |

Not carried into the tool: the P06 ruling that `B.Tech EE` = Electrical Engineering. Under
P16 it must come up in the first real run and be settled in the sitting.

## 15. Doubts, all ruled (P17 to P20, 2026-12-06)

| # | Doubt | Ruling |
|---|---|---|
| 1 | Company name and sector on rows | `company_id` on every row; name and sector once per company in `company_summary`. Raw files carry names only; the master maps each spelling to its ID; the upload carries the ID because the platform does not have our master |
| 2 | Three flags in `company_summary` | Keep `recruiter_status`, `is_untapped`, `has_alumni_today` |
| 3 | Sitting volume | Sector and role items are shown in groups (about 15; approve all or name exceptions). Company identity, branch and held rows stay one at a time |
| 4 | `company_id` format | Generated code, for example `C-4F9A1C07` |
| 5 | Founder titles | Founder, Co-founder, CEO, Owner, Business, Business Owner count as founders, alone or combined with another title. Business Analyst, Product Owner and similar job titles are employees. For other titles containing these words the AI reads the title and decides when it is clear, logging the decision and reason and saving it to the master; when unclear it is asked in the sitting. Ops may edit the list later |
| 6 | Plain titles with no level word | Seniority blank unless a person has listed that title in the seniority master |
| 7 | Alumni counted in `batch_summary` | Engineering program group only |
| 8 | Part 1 issue list in the repo | Stays until the end (P10) |
| 9 | Institutes master | Stores institute ID and institute name. At intake the tool matches the name the ops person gives; only when the match is unclear does it ask for the ID |

Doubt 5 is the one place the AI decides without a person. Every such decision is saved,
so a second run gives the same answer and ops can overturn it.
