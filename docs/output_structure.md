# Output structure: every sheet, every column

Status: version 3, built (P25). Upload workbook unchanged. All example values are made up. No real data was used.

Decision per column: **Keep**, **Move** (to an ops sheet) or **Drop**.
All doubts are ruled; see `docs/design.md` section 15.

---

# Upload workbook

## `placements_clean` - one row per placed student

| Column | Type | Example | Decision | Why |
|---|---|---|---|---|
| `placement_id` | text | `INS0001-2021-7F3A9C2E-01` | Keep | Record ID |
| `institute_id` | text | `INS0001` | Keep | Which institute |
| `graduating_year` | whole number | `2021` | Keep | Insights 1, 3, 12, 13 |
| `degree` | text | `B.Tech` | Keep | Scope of the placement data |
| `branch` | text | `Computer Engineering` | Keep | Insight 3 |
| `company_id` | text | `C-4F9A1C07` | Keep | Insights 1, 2, 5, 10-13 |
| `pay_lpa` | number or blank | `7.5` | Keep | Insights 1, 3, 4. Always LPA: `800000` in the file is `8` here. Blank only for a record from a counts sheet a person chose to expand |
| `company` | text | `Northwind Systems` | Drop | Worked out from `company_id`; lives in `company_summary` |
| `sector` | text | `IT Services` | Drop | Worked out from `company_id`; lives in `company_summary` |
| `academic_year` | text | `2020-21` | Drop | Worked out from `graduating_year` |
| `salary_band` | text | `6-10` | Drop | Worked out from `pay_lpa`; applied in `batch_summary` |
| `offer_note` | text | `I+PPO` | Move to `audit` | No insight reads it |
| `source_file`, `source_sheet`, `source_row` | | `2020-21`, `14` | Move to `audit` | Trace, not insight |
| `degree_raw`, `branch_raw`, `company_raw`, `pay_raw` | text | `Northwind systems ` | Move to `audit` | Raw values |
| `row_status`, `status_reasons`, `sector_status` | text | `auto_fixed` | Move to `change_log` | Every uploaded row is settled |

Result: **7 columns**.

## `alumni_clean` - one row per alumni record

| Column | Type | Example | Decision | Why |
|---|---|---|---|---|
| `alumni_record_id` | text | `INS0001-9c1e...` | Keep | Record ID; contains the UUID |
| `institute_id` | text | `INS0001` | Keep | Which institute |
| `program_group` | text | `Engineering` | Keep | Insights 7, 9 |
| `degree` | text | `MBA` | Keep | Insight 9 |
| `degree_level` | text | `master` | Keep | Insight 9 |
| `branch` | text | `Mechanical Engineering` | Keep | Insight 7 |
| `graduating_year` | whole number or blank | `2021` | Keep | Insight 13 |
| `company_id` | text or blank | `C-4F9A1C07` | Keep | Insights 6, 10, 11, 13 |
| `employer_type` | text | `company` / `education` / `unknown` | Keep | Keeps colleges and unknowns out of insights 6 and 10 |
| `role` | text | `Software Engineer` | Keep | Insight 7 |
| `role_family` | text | `Software Engineering` | Keep | Insight 7; the upload has no other place to hold it |
| `seniority_level` | text or blank | `Senior` | Keep | Insight 7 |
| `is_founder` | yes/no | `no` | Keep | Insight 8 |
| `alumni_id` (bare UUID) | text | | Drop | Already inside `alumni_record_id` |
| `company`, `sector` | text | | Drop | Worked out from `company_id` |
| `in_placement_window`, `at_same_year_recruiter` | yes/no | | Drop | Worked out from year and company; counted in `batch_summary` |
| `program_raw`, `batch_raw`, `company_raw`, `designation_raw` | text | | Move to `audit` | Raw values |
| `source_file`, `source_row` | | | Move to `audit` | Trace |
| `row_status`, `status_reasons`, `sector_status`, `role_status` | text | | Move to `change_log` | Every uploaded row is settled |

Result: **13 columns**.

## `company_summary` - one row per company, per institute

| Column | Type | Example | Decision | Why |
|---|---|---|---|---|
| `company_id` | text | `C-4F9A1C07` | Keep | Join key for both row sheets |
| `institute_id` | text | `INS0001` | Keep | Counts are per institute |
| `company` | text | `Northwind Systems` | Keep | The one place the name lives |
| `sector` | text or blank | `IT Services` | Keep | Insights 5, 6 |
| `students_placed_total` | whole number | `42` | Keep | Insight 2 |
| `first_seen_year` | whole number or blank | `2020` | Keep | Insight 12 |
| `last_seen_year` | whole number or blank | `2023` | Keep | Insight 2 |
| `years_active` | whole number | `3` | Keep | Insight 2 |
| `alumni_count` | whole number | `9` | Keep | Insights 6, 10, 11. Excludes founders, colleges, unknown |
| `recruiter_status` | text | `repeat` | Keep | Insights 2, 12 read it; needs the window rule |
| `is_untapped` | yes/no | `no` | Keep | Insight 10 reads it |
| `has_alumni_today` | yes/no | `yes` | Keep | Insight 11 reads it |
| `placement_years` | text | `2020, 2021, 2023` | Drop | Worked out from `placements_clean` |
| `pay_min`, `pay_median`, `pay_max` | number | | Drop | None of the 13 reads pay per company; worked out from `placements_clean` |
| `data_year_from`, `data_year_to` | whole number | | Move to `run_summary` | Same on every row |
| `sector_status` | text | | Move to `change_log` | Settled before upload |
| Match notes, alias list | text | | Move to `review_queue` and `change_log` | Ops detail |

Result: **12 columns**.

`recruiter_status` values, with a 2-year window, checked in this order: `never` (no campus
placement), `new` (first seen in the latest 2 years, unless the data starts there),
`stopped` (2 or more years, none in the latest 2), `one_time` (one year only, before the
window), `repeat` (2 or more years, including the latest 2).

## `batch_summary` - one row per graduating year

| Column | Type | Example | Decision | Why |
|---|---|---|---|---|
| `institute_id` | text | `INS0001` | Keep | Which institute |
| `graduating_year` | whole number | `2021` | Keep | Insights 1, 13 |
| `students_placed` | whole number | `310` | Keep | Insight 1 |
| `recruiters` | whole number | `74` | Keep | Insight 1 |
| `pay_median` | number or blank | `6.5` | Keep | Insights 1, 4. Over records that have pay; blank when none has |
| `band_lt4`, `band_4_6`, `band_6_10`, `band_10_20`, `band_20_plus` | whole number | `40, 110, 95, 55, 10` | Keep | Insight 4. One column per band in `master/salary_bands.csv`. A record with no pay is in no band |
| `alumni_records` | whole number | `22` | Keep | Insight 13 sample size |
| `alumni_at_same_year_recruiters` | whole number | `6` | Keep | Insight 13 |
| `stayed_share` | number or blank | blank | Keep | Insight 13. Blank under 30 records |
| `stayed_note` | text | `too few to read` | Keep | `estimate`, `too few to read`, or `no alumni yet` |
| `pay_max` | number | | Drop | You asked for bands and median, not the highest package |

Result: **14 columns**.

---

# Ops log workbook

Every column here is kept: this workbook is the full record.

## `README`

| Column | Example | Why |
|---|---|---|
| `topic` | `What is held` | Heading |
| `text` | `Rows that cannot be trusted...` | Explanation, assumptions in force, how to run the sitting |

## `run_summary`

| Column | Example | Why |
|---|---|---|
| `run_id` | `INS0001-20261206T1530` | Ties both workbooks together |
| `section` | `Placements` | Grouping |
| `measure` | `Rows read` | What is counted |
| `value` | `340` | The number |
| `note` | `12 blank rows removed` | Explanation |

Measures include: rows read, non-data rows (title, header, repeated header, footer, with
row numbers), blank, clean, auto-fixed, held; non-data + blank + clean + held = rows read;
pending items; file fingerprints; master folder; data year range; pass reached.

Layout measures (P23): file type, csv delimiter and encoding used; sheets skipped and why;
files or sheets refused and why; layout profile used, or "layout changed"; expected fields
missing (program, branch); alumni IDs built from row values.

## `column_mapping` (new, P23)

One row per column of every table read.

| Column | Example | Why |
|---|---|---|
| `run_id` | `INS0001-20261206T1530` | Which run |
| `source_file` | `placements_2023.xlsx` | Which file |
| `source_sheet` | `2022-23` | Which sheet |
| `table_no` | `1` | Which table, when a sheet holds several |
| `header_row` | `4` | Where the header was found |
| `raw_header` | `Placement > Company` | The heading as received (two-row headers joined) |
| `standard_field` | `company` / `unused` / blank while pending | Where it maps |
| `decided_by` | `alias` / `AI plus person` / `layout profile` / `pending` | How it was decided |
| `note` | `rupees per year, divided by 100000` | Unit, split or reshape applied |

## `held_rows`

| Column | Example | Why |
|---|---|---|
| `held_id` | `H-2B77C1` | Stable ID built from the raw values, so a re-run shows the same item |
| `table` | `placements` | Which file |
| `source_file`, `source_sheet`, `source_row` | `2020-21`, `48` | Where to look |
| `raw_values` | `B.Tech \| Acme(I+PPO), Globex(P) \| 5.5` | The row as received |
| `hold_reason` | `two_companies_in_cell` | Why it is held |
| `to_release` | `Split into two rows or choose one` | What the person must decide |
| `suggestion` | `Looks like one student with two offers` | Help, never applied |
| `decision` | blank / `approved` / `changed` / `rejected` / `released` | Sitting result. `released` = set free by the tool after the other copy of a duplicate ID was rejected |
| `decided_by`, `decided_on` | | Accountability |

Hold reasons: `company_missing`, `pay_unreadable`, `two_companies_in_cell`, `out_of_scope`,
`duplicate_id_conflict`, `not_data_unclear` (a row that may be a footer or may be data),
`year_unreadable`, `record_id_missing`.
Unknown headings are no longer held; they are layout questions in `review_queue`.

## `review_queue`

| Column | Example | Why |
|---|---|---|
| `queue_id` | `Q-91AF03` | Stable ID |
| `table` | `both` | Which file |
| `source_file`, `source_sheet` | `2022-23` | Where the item comes from (layout items) |
| `field` | `company` | What kind of value. Layout items: `refused_acknowledge`, `csv_delimiter`, `header_row`, `table_split`, `table_shape`, `column_mapping`, `column_conflict`, `year_meaning`, `year_missing`, `pay_unit`, `pay_range`, `make_alumni_ids`. Value items: `offer_tag`, `company`, `degree`, `branch`, `founder`, `sector`, `role` |
| `raw_value` | `Northwind Systems Ltd` | The value in doubt |
| `rows_affected` | `11` | Size of the decision |
| `blocks_rows` | `yes` | Whether rows wait on it |
| `suggestion` | `Same as Northwind Systems Limited` | Proposed answer |
| `suggestion_reason` | `Differs only by legal suffix` | Why |
| `suggested_by` | `rule` / `ai` | Where the suggestion came from |
| `confidence` | `high` / `medium` / `low` | How sure |
| `samples` | `650000, 720000, 480000` | 5 to 10 sample values, or the top 3 candidate header rows |
| `answer_options` | `lpa / rupees_per_year / rupees_per_month` | The answers the item accepts |
| `decision` | blank / `approved` / `changed` / `rejected` / `left_blank` | Sitting result |
| `final_value` | `C-4F9A1C07` | What was saved to the master |
| `decided_by`, `decided_on` | | Accountability |

## `change_log`

| Column | Example | Why |
|---|---|---|
| `run_id` | | Which run |
| `table` | `placements` | Which file |
| `record_id` | `INS0001-2021-7F3A9C2E-01` | Which record |
| `column` | `company` | What changed |
| `before` | `northwind systems ` | Raw value |
| `after` | `Northwind Systems` | Clean value |
| `rule` | `alias_from_master` | Which rule. `value_given_in_sitting` = a person typed the value for a held row: `before` is the raw value, `after` the final value |
| `action` | `auto_fixed` / `decided` | Tool or person |
| `decided_by` | `tool` / `master` / a name | Who |
| `reason` | `Spelling known in the master` | Why |

A record with no line here was clean as received.

## `audit`

One row per record that reached the upload workbook. Shows before and after for any row.

| Column | Example | Why |
|---|---|---|
| `run_id` | | Which run |
| `table` | `placements` | Which file |
| `record_id` | `INS0001-2021-7F3A9C2E-01` | Joins to the upload row |
| `source_file`, `source_sheet`, `source_row` | `2020-21`, `14` | Trace to the raw cell |
| `raw_year` | `2022-23` | Raw, when the year came from a column (blank when it came from the sheet or file name) |
| `raw_program` | `B.Tech.` | Raw |
| `raw_branch` | `Comp` | Raw |
| `raw_company` | `northwind systems (I+PPO)` | Raw |
| `raw_pay` | `7.5 LPA` | Raw |
| `raw_batch` | `2021` | Raw (alumni) |
| `raw_designation` | `Sr. Software Engg` | Raw (alumni) |
| `offer_note` | `I+PPO` | Tag lifted from the company cell |
| `other_columns` | `Sr No=14 \| Remarks=joined late` | Every unused column of the raw row, heading and value. Nothing is dropped |

---

# Sample rows (made up)

`placements_clean`

| placement_id | institute_id | graduating_year | degree | branch | company_id | pay_lpa |
|---|---|---|---|---|---|---|
| INS0001-2021-7F3A9C2E-01 | INS0001 | 2021 | B.Tech | Computer Engineering | C-4F9A1C07 | 7.5 |
| INS0001-2021-7F3A9C2E-02 | INS0001 | 2021 | B.Tech | Computer Engineering | C-4F9A1C07 | 7.5 |
| INS0001-2022-0D51B8A4-01 | INS0001 | 2022 | B.Tech | Mechanical Engineering | C-A07713EE | 4.2 |

Rows 1 and 2 are identical in the raw file: two hires, occurrence 01 and 02.

`alumni_clean`

| alumni_record_id | program_group | degree | degree_level | branch | graduating_year | company_id | employer_type | role | role_family | seniority_level | is_founder |
|---|---|---|---|---|---|---|---|---|---|---|---|
| INS0001-9c1e... | Engineering | (blank) | unknown | Computer Engineering | 2021 | C-4F9A1C07 | company | Senior Software Engineer | Software Engineering | Senior | no |
| INS0001-41ab... | Management | MBA | master | (blank) | 2012 | (blank) | unknown | Founder | (blank) | (blank) | yes |
| INS0001-77d0... | Engineering | (blank) | unknown | Civil Engineering | (blank) | C-A07713EE | company | Product Owner | Product | (blank) | no |

`company_summary`

| company_id | company | sector | students_placed_total | first_seen_year | last_seen_year | years_active | alumni_count | recruiter_status | is_untapped | has_alumni_today |
|---|---|---|---|---|---|---|---|---|---|---|
| C-4F9A1C07 | Northwind Systems | IT Services | 42 | 2020 | 2023 | 3 | 9 | repeat | no | yes |
| C-A07713EE | Globex Engineering | (blank) | 5 | 2020 | 2020 | 1 | 0 | one_time | no | no |
| C-55E2D910 | Initech Labs | Semiconductors | 0 | (blank) | (blank) | 0 | 6 | never | yes | no |

`batch_summary`

| graduating_year | students_placed | recruiters | pay_median | band_lt4 | band_4_6 | band_6_10 | band_10_20 | band_20_plus | alumni_records | alumni_at_same_year_recruiters | stayed_share | stayed_note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2021 | 310 | 74 | 6.5 | 40 | 110 | 95 | 55 | 10 | 84 | 19 | 0.23 | estimate |
| 2023 | 355 | 81 | 7.0 | 35 | 120 | 120 | 65 | 15 | 22 | 6 | (blank) | too few to read |
| 2024 | 290 | 66 | 7.0 | 30 | 95 | 100 | 55 | 10 | 0 | 0 | (blank) | no alumni yet |

## Added for the first real-data test (P38)

Ops log sheet order: `README`, `run_summary`, `row_balance`, `before_after`, `column_mapping`,
`held_rows`, `review_queue`, `change_log`, `audit`, `suggestions`.

### `row_balance` - one row per file and sheet

| Column | Example | Meaning |
|---|---|---|
| `table` | placements | placements or alumni |
| `source_file`, `source_sheet` | demo_placements.xlsx, 2022-23 | `ALL FILES` on the total line |
| `state` | mapped | mapped, waiting for layout answers, refused, total |
| `data_rows_in` | 36 | Data rows read from the sheet |
| `records` | 37 | Records built from them (differs when a wide sheet is reshaped or a held row is split) |
| `rows_out` | 35 | Clean + auto-fixed |
| `waiting`, `held` | 0, 0 | Still open |
| `out_of_scope` | 1 | A person confirmed it is not a placement |
| `kept_out_by_decision` | 1 | Rejected in the sitting |
| `left_out_overlap` | 0 | Left out by a year-overlap answer |
| `merged_repeats` | 0 | Alumni: identical repeats of one ID |
| `check` | OK | OK, MISMATCH, WAITING, NOT READ |
| `note` | | Refusal reason, or why records differ from data rows |

### `before_after` - raw rows next to clean rows

Per sheet: the first 5 records, then up to 5 records the tool changed.

| Left (as received) | | Right (as cleaned) |
|---|---|---|
| `table`, `source_file`, `source_sheet`, `source_row`, `raw_year_or_batch`, `raw_program`, `raw_branch`, `raw_company`, `raw_pay`, `raw_designation` | `->` | `record_id`, `graduating_year`, `degree`, `branch`, `company`, `pay_lpa`, `role`, `what_changed` |

Example: `Acme Castings (P)`, `650000` -> `Acme Castings`, `6.5`, `company: offer_tag_moved; pay_lpa: pay_unit_converted`.

### `suggestions` - problems with the tool itself

`suggestion_id` (S-1), `logged_on`, `what_went_wrong`, `example_row`, `proposed_change`,
`risk`, `status` (open, applied, declined), `decided_on`, `note`.

### `run_summary` and `held_rows` additions

- `run_summary`: section `Per sheet` (one line per file and sheet, same numbers as
  `row_balance`), `Refused files or sheets`, `of which out of scope`,
  `Left out by a year-overlap decision`, `Suggestions for the tool`.
- `held_rows`: reason `overlap_left_out`, decision `left_out`, id `L-XXXXXX`.
- `review_queue`: field `year_overlap`.
