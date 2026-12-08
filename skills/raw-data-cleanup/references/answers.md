# Answer formats for the review sitting

Read this before recording the first answer of a sitting. `<skill>` is the skill folder.

Contents:

1. What to pass as `--value`, by item kind
2. Founder titles (no question)
3. Held rows: reasons and what the person can do
4. Taking an answer back

## 1. What to pass as `--value` (with `--decision changed`)

Values use a plain `|` between parts. Put the whole value in double quotes.
`unknown` and `removed` are decisions, not values: write `--decision unknown` or
`--decision removed`, with no `--value` (see SKILL.md for which items take them).
`left_blank` (older wording) is read as `unknown`.

| Item | Value |
|---|---|
| `refused_acknowledge` | No value. `--decision approved` means "run without this sheet or file" |
| `csv_delimiter` | `comma`, `semicolon` or `tab` |
| `header_row` | `row 4` (any row number of the sheet), `rows 1-2` (only where the tool offered that pair), or `skip` if the sheet is not data. Pass only the short form: a sentence is refused. When the item says two rows both look like the heading row: `first` or `second`. One question can cover several sheets of one layout ("Same layout on 3 sheets"): the answer is saved for each |
| `table_split` | `one` or `separate` |
| `table_shape` | One of the answers the item lists, nothing else (`wide_by_year_pay`, `wide_by_company`, `not_wide`, `wide_counts_leave_out`, `wide_counts_expand`) |
| `column_mapping` | Placements: `year`, `program`, `branch`, `company`, `pay`. Alumni: `record_id`, `program`, `batch`, `company`, `designation`. Or `unused` |
| `column_conflict` | The heading of the one column to keep |
| `year_meaning` | `graduating` (2023 means passing out in 2023) or `start` (the session began in 2023) |
| `year_missing` | The graduating year, for example `2023`. Never `unknown`; `removed` keeps every row of that sheet out |
| `pay_unit` | `lpa`, `rupees_per_year` or `rupees_per_month` |
| `pay_range` | `lower`, `upper`, `middle` or `hold` |
| `make_alumni_ids` | `yes` or `no` |
| `year_overlap` | Exactly one of the answers the item lists: `keep_both`, `merge`, or `keep_one: <file> > <sheet>` copied as printed |
| `identical_rows` | `keep_all` (`approved` takes it: every row is a student) or `keep_one` (one row per group of identical rows in one file and sheet) |
| `offer_tag` | `placement` (the bracket is an offer tag), `part_of_name`, `short_form` (the bracket is the company's short form, as in `Ridgeway & Lowe (RL)`: the name is the text outside it and the bracket is saved as another spelling of the company), `placement_with_note` (a placement; the bracket text goes to the upload's `note`) or `placement_with_note:Company name` (that name; the whole cell goes to the note), or `out_of_scope`. `--decision unknown` keeps it as a placement with offer type `Unknown` |
| `one_company` | `one` (approve: the cell is the company and a place, as in `Acme Systems\|India`; the place is logged, never a company) or `two` (two companies: the row is held as `two_companies_in_cell`). Places are in `master/place_words.csv` |
| `company` | Asked when a name is close to a known company, or one name contains the other (`Vantorix Technology Solutions` and `Vantorix`; a hiring track like `Vantorix NextGen` may be its own company). Several at once: `--id Q-1,Q-2`. Usually no value: `approved` = same as the suggested company, `rejected` = a different, new company. To point at another known company: `changed` with its `company_id`. When the new spelling is the full name and the known one is short (initials, an older name): `changed` with `company_id\|Full name`, and the company takes that name; its old name stays a spelling. `rejected` is remembered: the two are never asked about again |
| `degree` | `"Degree\|level\|group"`, for example `"B.Tech\|Bachelor\|Engineering"`. When the text also holds a branch, add the part that is the degree: `"B.Tech\|Bachelor\|Engineering\|b tech"`. When the text is only a branch: `"branch_only:Full branch name"` |
| `branch` | `"Full branch name"` only. Its program group comes from the row's degree, never from the branch |
| `missing_degree` | A degree known in `master/degrees.csv` (`B.Tech`, `btech`), or `approved` to take the suggestion |
| `missing_branch` | A branch name, or `approved` to take the suggestion |
| `company_pair` | Two companies already in master that may be one (fix F04): one is the initials of the other, one name starts or ends with the other, or the AI proposed the pair with a reason. `approved` = merge, keeping the suggested company. `changed` with the `company_id` to keep (one of the two), or `company_id\|Full name` to keep it under its full name. `changed` with `different` (or `rejected`) = two companies; the pair is never asked again. A merge points every spelling of the other company to the kept one and removes the other's row; a sector a person gave only to the other moves to the kept one. Only a person answers |
| `sector` | A sector from `master/sectors.csv`, or `not_a_company`. A sector not in the list is refused with the closest ones (`IT Service` shows `IT Services`); a person adds a truly new one as `new:Space Tech`. An AI never adds one: it answers from the list or `Unknown`. The sector `Education` marks the employer as a college; it then stays out of the employer insights |
| `role` | `"Role\|Role family"`, the family from `master/role_families.csv`. A family not in the list is refused with the closest ones; a person adds a new one as `"Role\|new:Family"`. An AI never adds one. `--decision unknown` keeps the title with role family `Unknown` |
| `seniority` | Asked for a title no level word places ("Software Engineer"): `Entry`, `Mid`, `Senior` or `Leadership`, the level the job market gives that title. `--decision unknown` saves `Unknown`. Saved as a title row in `master/seniority_rules.csv`, never asked again. Founder titles are not asked |
| Confirm list (`ROUND 6`) | An answer an AI saved for `sector`, `role` or `seniority`: `approved` makes it verified (`decided_by` the person, `verified yes`); `changed` gives the right value. A person only. Several at once: `--id Q-1,Q-2` |
| Held row | `"company=...;pay=...;year=..."` (only the fields that change). A row is never split in two (see `two_companies_in_cell` in section 3). Alumni: `"record_id=..."`, `"batch=2021"` |

(In the table, `\|` stands for a plain `|`.)

An AI may sign only `sector`, `role` and `seniority` items, and only with `--reason`. Its answer is
used, saved with `decided_by` = the AI and `verified` blank, and listed on the confirm list until a
person approves it. A person's answer is saved with `verified yes`.

Levels: `Bachelor`, `Master`, `Doctorate`, `Diploma`, `Unknown` (lower case is read the same).
Program groups: `Engineering`, `Management`, `Design`, `Arts and Science`, `Other`.

Notes that prevent wrong answers:

- **`table_shape` with counts.** When the cells are counts of students (a cell `12` = 12
  students hired, no pay, no branch), the tool suggests nothing and the person picks every
  time: `wide_counts_leave_out` (no rows come from this sheet; the gap is shown and must be
  accepted) or `wide_counts_expand` (a cell `12` becomes 12 placement rows with no pay). Show
  both outcomes with one row of their sheet. The cost of expand: those students are counted,
  but sit in no salary band.
- **`pay_unit`** is asked only for numbers below 100000 with no unit stated, and for amounts
  like `Rs 45000` that say rupees but not per year or per month.
- **A pay typed for a held row** is in LPA (`pay=6.5`). A typed pay of 100000 or more is read
  as rupees per year, so `pay=800000` is 8 LPA. Tell the person this before they type a pay.
  A typed pay must fit the LPA range like any other (0.5 to 200 LPA): `pay=45000` is not
  saved, the row stays held and says why. Ask the person for the pay in LPA. Only when they
  confirm the figure really is the pay (a rare package), record it as
  `"pay=250;pay_confirmed=yes"`. Never add `pay_confirmed=yes` yourself.
- **A held-row decision belongs to that row in that file and sheet.** The same-looking row in
  another sheet or year is held and asked on its own.
- **`year_overlap`, what merge does.** Within that year, records are compared on their clean
  values (degree, branch, company, pay). Each distinct record is kept as many times as the
  source that has it most. Rows left out are listed in `held_rows` with the reason
  `overlap_left_out`. Two real students with identical rows, one in each file, would count
  once: say this to the person before they choose merge.
- **`identical_rows`, what keep_one does.** Rows are compared on their raw cells (spaces
  trimmed, case ignored) inside one file and sheet, never across sheets or years. Copies
  from an expanded counts cell and held rows the person released are never grouped. The first
  row of each group is kept; the others are listed in `held_rows` with the reason
  `identical_left_out` and counted as merged in `row_balance`. Two real students with the
  same branch, company and pay would count once: say this to the person before they choose
  keep_one. With `keep_all` (the suggestion) nothing is removed.

## 2. Founder titles (no question)

A title with a part listed as a founder title in `master/founder_titles.csv` (Founder,
Co-founder, Owner, Business Owner, Proprietor, Entrepreneur) gets role family `Founder` by
rule and is not asked. Product, Process and Solution Owner are employees. A new title with a
founder-like word ("Business Head") comes up as a `role` item that says so: the person
answers `"Business Head|Founder"` if the alumnus runs their own business, or another family.
The answer is saved in `master/roles.csv` and not asked again.

## 3. Held rows

| Reason | The person can |
|---|---|
| `company_missing`, `year_unreadable` | Give the value (`changed`), `unknown` to keep the row with that value Unknown, or `rejected` to keep the row out |
| Any of `company_missing`, `pay_unreadable`, `year_unreadable`, `batch_unreadable`, answered `unknown` | The row is kept and the value is `Unknown`, never a blank (change_log `value_unknown_in_sitting`). Company Unknown: counted as placed; no company ID; never in company_summary, top recruiters or untapped. Pay Unknown: left out of the median and the bands. Year Unknown: placement ID `P-Unknown-...`; one `Unknown` line in batch_summary (note `Year Unknown`); left out of year trends, the recruiter window, first / last seen year and stayed vs moved. Say this to the person before they choose it |
| `pay_unreadable` saying "cannot be read as one number" | The cell is not a plain pay: a length of time (`1 year`), half a range (`6 -`), a stray letter (`6a`), a time (`10 a.m.`), or text with no number. Give the pay in LPA (`pay=6.5`), or reject |
| `pay_unreadable` saying "looks like a date or a year" | A cell like `12-2023` is not a pay range. Give the pay in LPA, or reject |
| `pay_unreadable` saying "is a range" | The person chose `hold` for ranges, or no rule is set. Give the pay in LPA, or reject |
| `pay_unreadable` saying "above the limit" | Too large for LPA and too small for yearly rupees (45000 under an LPA heading), or a rare package. Give the pay in LPA (`pay=5.4`), or reject |
| `pay_unreadable` saying "written in rupees" | The cell says rupees (`Rs 150`) but the column is in LPA, or the rupee amount is too small to be a salary (`Rs 6.5 per annum`). Give the pay in LPA, or reject |
| `pay_unreadable` saying "below the limit" | The pay works out below 0.5 LPA, usually a wrong unit. Give the pay in LPA, or reject |
| `pay_unreadable` saying "not a number" | An empty or broken numeric cell. Give the pay in LPA, or reject |
| `two_companies_in_cell` | The reason names them `a = ...`, `b = ...`. `changed` with `keep=a` (the first), `keep=b` (the second) or `keep=both` (one row, the second company in `company_id_2`), or `removed`. A row is never split (`||` is refused). Two pays in the pay cell, one per company: give both, `keep=both;pay=6;pay2=8` (`pay` for the first company, `pay2` for the second; `pay2` only with `keep=both` and `pay`). The held row suggests them in the order written: check that order against the file before answering. To keep one pay only: `keep=both;pay=8`. The name not kept is a place: `keep=a;place=yes` saves it to `master/place_words.csv`. Three or more names: give `company=...`. One answer covers every identical held cell in the same file and sheet |
| `out_of_scope` | `approved` keeps it out; `changed` with a company turns it into a placement |
| `not_data_unclear` | The row starts with, or its company is, a footer word ("Total", "Average"). `approved` = it is a real row; `rejected` = it is a footer or note |
| `duplicate_id_conflict` | Reject the wrong copy, or give a copy that is another person its own ID (`record_id=...`). When one copy still has the ID, the tool releases it |
| `record_id_missing` | Give `record_id=...`, or reject |
| `batch_unreadable` | The alumni batch is blank or not a year (`#VALUE!`). Give `batch=2021`, `unknown` (graduating year Unknown), or `removed`. Several rows at once: `--id H-1,H-2` |
| `removed_by_person` | Not pending. The person removed every row with that value. To bring the rows back, undo that answer |
| `overlap_left_out` | Not pending. The row was left out by the person's answer to a `year_overlap` item. To bring it back, undo that answer and decide again |
| `identical_left_out` | Not pending. The row was left out by the person's `keep_one` answer to the `identical_rows` item. To bring it back, undo that answer and decide again |

## 4. Taking an answer back

```
python "<skill>/scripts/decide.py" undo --run "<run folder>" --id <Q-id or H-id> --by "<person>"
```

Then run pass 1 again. The item comes back as pending and is answered afresh. Undo of a
`company_pair` merge splits the two companies again, with their names, sectors and spellings
as they were. Undo of a `company` answer with a full name gives the company its old name back. Undo works for
decisions made in this run, and only under a person's name. Never fix a wrong answer by
editing a master file.

Limit: undo removes the answer, not everything that grew from it. A new sector or role family a
person added with `new:` stays in its list, and a company created under an undone answer stays in
`master/companies.csv`. Tell the person when this happens, and log it with
`pipeline.py suggest` so the owner can clean the list.
