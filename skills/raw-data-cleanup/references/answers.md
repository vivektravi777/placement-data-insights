# Answer formats for the review sitting

Read this before recording the first answer of a sitting. `<skill>` is the skill folder.

Contents:

1. What to pass as `--value`, by item kind
2. Founder items you may decide
3. Held rows: reasons and what the person can do
4. Taking an answer back

## 1. What to pass as `--value` (with `--decision changed`)

Values use a plain `|` between parts. Put the whole value in double quotes.
`left_blank` is a decision, not a value: write `--decision left_blank`, with no `--value`.

| Item | Value |
|---|---|
| `refused_acknowledge` | No value. `--decision approved` means "run without this sheet or file" |
| `csv_delimiter` | `comma`, `semicolon` or `tab` |
| `header_row` | `row 4` (any row number of the sheet), `rows 1-2` (only where the tool offered that pair), or `skip` if the sheet is not data. Pass only the short form: a sentence is refused. When the item says two rows both look like the heading row: `first` or `second` |
| `table_split` | `one` or `separate` |
| `table_shape` | One of the answers the item lists, nothing else (`wide_by_year_pay`, `wide_by_company`, `not_wide`, `wide_counts_leave_out`, `wide_counts_expand`) |
| `column_mapping` | Placements: `year`, `program`, `branch`, `company`, `pay`. Alumni: `record_id`, `program`, `batch`, `company`, `designation`. Or `unused` |
| `column_conflict` | The heading of the one column to keep |
| `year_meaning` | `graduating` (2023 means passing out in 2023) or `start` (the session began in 2023) |
| `year_missing` | The graduating year, for example `2023` |
| `pay_unit` | `lpa`, `rupees_per_year` or `rupees_per_month` |
| `pay_range` | `lower`, `upper`, `middle` or `hold` |
| `make_alumni_ids` | `yes` or `no` |
| `year_overlap` | Exactly one of the answers the item lists: `keep_both`, `merge`, or `keep_one: <file> > <sheet>` copied as printed |
| `offer_tag` | `placement` (the bracket is an offer tag), `part_of_name`, or `out_of_scope` |
| `company` | Usually no value: `approved` = same as the suggested company, `rejected` = a different, new company. To point at another known company: `changed` with its `company_id` |
| `degree` | `"Degree\|level\|group"`, for example `"B.Tech\|bachelor\|Engineering"`. When the text also holds a branch, add the part that is the degree: `"B.Tech\|bachelor\|Engineering\|b tech"`. When the text is only a branch: `"branch_only:Full branch name"` |
| `branch` | `"Full branch name"` or `"Full branch name\|Program group"` |
| `founder` | `yes` or `no` |
| `sector` | A sector from `master/sectors.csv`, a new sector, or `not_a_company`. The sector `Education` marks the employer as a college; it then stays out of the employer insights |
| `role` | `"Role\|Role family"`. `--decision left_blank` keeps the title and leaves the family empty |
| Held row | `"company=...;pay=...;year=..."` (only the fields that change). Two rows from one: `"company=A \|\| company=B"`. Alumni: `"record_id=..."` |

(In the table, `\|` stands for a plain `|`.)

Levels: `bachelor`, `master`, `doctorate`, `diploma`, `unknown`.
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

## 2. Founder items you may decide

Only when `show` prints `AI may decide: yes` for the item, and only when the title is clear:

```
python "<skill>/scripts/decide.py" item --run "<run folder>" --id <Q-id> --decision changed --value no --by ai --reason "<one line: why this title is or is not a founder>"
```

`--reason` is required with `--by ai`. If the title is not clear, ask the person and record
it under their name. At the end of the round, tell the person which ones you decided and why.

## 3. Held rows

| Reason | The person can |
|---|---|
| `company_missing`, `year_unreadable` | Give the value (`changed`), or `rejected` to keep the row out |
| `pay_unreadable` saying "cannot be read as one number" | The cell is not a plain pay: a length of time (`1 year`), half a range (`6 -`), a stray letter (`6a`), a time (`10 a.m.`), or text with no number. Give the pay in LPA (`pay=6.5`), or reject |
| `pay_unreadable` saying "looks like a date or a year" | A cell like `12-2023` is not a pay range. Give the pay in LPA, or reject |
| `pay_unreadable` saying "is a range" | The person chose `hold` for ranges, or no rule is set. Give the pay in LPA, or reject |
| `pay_unreadable` saying "above the limit" | Too large for LPA and too small for yearly rupees (45000 under an LPA heading), or a rare package. Give the pay in LPA (`pay=5.4`), or reject |
| `pay_unreadable` saying "written in rupees" | The cell says rupees (`Rs 150`) but the column is in LPA, or the rupee amount is too small to be a salary (`Rs 6.5 per annum`). Give the pay in LPA, or reject |
| `pay_unreadable` saying "below the limit" | The pay works out below 0.5 LPA, usually a wrong unit. Give the pay in LPA, or reject |
| `pay_unreadable` saying "not a number" | An empty or broken numeric cell. Give the pay in LPA, or reject |
| `two_companies_in_cell` | Split into two rows, choose one company, or reject |
| `out_of_scope` | `approved` keeps it out; `changed` with a company turns it into a placement |
| `not_data_unclear` | The row starts with, or its company is, a footer word ("Total", "Average"). `approved` = it is a real row; `rejected` = it is a footer or note |
| `duplicate_id_conflict` | Reject the wrong copy, or give a copy that is another person its own ID (`record_id=...`). When one copy still has the ID, the tool releases it |
| `record_id_missing` | Give `record_id=...`, or reject |
| `overlap_left_out` | Not pending. The row was left out by the person's answer to a `year_overlap` item. To bring it back, undo that answer and decide again |

## 4. Taking an answer back

```
python "<skill>/scripts/decide.py" undo --run "<run folder>" --id <Q-id or H-id> --by "<person>"
```

Then run pass 1 again. The item comes back as pending and is answered afresh. Undo works for
decisions made in this run, and only under a person's name. Never fix a wrong answer by
editing a master file.

Limit: undo removes the answer, not everything that grew from it. A new sector name typed by
mistake stays in `master/sectors.csv`, and a company created under an undone answer stays in
`master/companies.csv`. Tell the person when this happens, and log it with
`pipeline.py suggest` so the owner can clean the list.
