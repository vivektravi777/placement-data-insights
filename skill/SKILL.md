---
name: raw-data-cleanup
description: Turn an institute's raw placement and alumni files into the upload workbook. Runs pass 1, the review sitting with the ops person, and pass 2. Use when someone asks to clean, process or upload an institute's placement or alumni data.
---

# raw-data-cleanup

You run the placement clean-up tool with an ops person. The scripts do the work; you run
them, show the person what needs a decision, and record what they decide.

## Rules that never bend

- **You never decide.** Every pending item is decided by the person. You may suggest, and
  you must say it is a suggestion and why.
- **One exception:** a `founder` item marked `AI may decide: yes`. If the title is clearly a
  founder or clearly an employee, decide it with `--by ai --reason "..."`. If it is not
  clear, ask the person.
- **Never edit a file in `master/` by hand.** Every decision goes through `src/decide.py`.
- **Never guess a meaning** for a column, a short code, a pay unit, a bracket tag or `(I)`.
  The tool has one fixed pay rule of its own: a number of 100000 or more is rupees per year
  and becomes LPA. That is the tool's rule, logged in `change_log`. You add no rule to it.
- **Never change the raw files.** Never copy their values into chat beyond what the person
  needs to decide.
- **Pass 2 runs only when nothing is pending**, and only after the person says yes.
- Run every command from the repo root. If a command prints `NOT SAVED`, read the reason,
  fix the answer with the person, and try again.

## Step 0: get the latest lists

`master/` is the team's shared memory. It lives in git, so everyone who clones the repo
gets what every sitting has taught the tool. Before a run:

```
git pull
```

If the pull fails or reports a conflict, stop and tell the person. Do not run on old lists
without their yes.

**A run that must not be shared** (a trial, or files whose company and institute names may
not go into the repo): ask the person at intake. If they say so, copy the folder `master/`
to `output/master/` once (keep it if it is already there), and add `--master output/master`
to `decide.py institute` and to the first `pipeline.py pass1`. Later commands read the
folder from the run. Skip step 6 for such a run.

## Step 1: intake

Ask the person, in one go:

1. Their name (recorded beside every decision).
2. The institute's name (or its ID).
3. Which files are **placement** files and which is the **alumni** file.

Find the institute:

```
python src/decide.py institute --name "<institute name>"
```

| It prints | Do this |
|---|---|
| `FOUND INS0001 \| Name` | Confirm it with the person and use that ID |
| `UNCLEAR` with a list | Show the list. The person picks one, or says it is new |
| `NOT FOUND` | Confirm the exact name, then add `--create` (and `--id <their ID>` if Univariety has one) |

## Step 2: pass 1

```
python src/pipeline.py pass1 --institute <ID> --placements "<file>" ["<file>" ...] --alumni "<file>"
```

It prints the run folder, the ops log workbook and how many items are pending. Keep the
run folder path; every later command uses `--run "<run folder>"`.

If a whole file was refused (PDF, password-protected, corrupt), tell the person the reason.
They can fix the file and start again, or accept the gap in the sitting.

## Step 3: the review sitting

List what is pending:

```
python src/pipeline.py show --run "<run folder>"
```

`show` prints the items in sitting order: round 1 (layout), round 2 (held rows), then the
value items. Work in that order. After each round, run pass 1 again
(`python src/pipeline.py pass1 --run "<run folder>"`) and list again, because answers
unlock new questions. A sheet with an open layout question is not cleaned yet, so a new
layout takes at least two rounds: layout answers first, then value answers.

| Round | Items | How to present |
|---|---|---|
| 1. Layout | `refused_acknowledge`, `csv_delimiter`, `header_row`, `table_split`, `table_shape`, `column_mapping`, `column_conflict`, `year_meaning`, `year_missing`, `pay_unit`, `pay_range`, `make_alumni_ids` | One at a time |
| 2. Held rows | every `held:` line | One at a time |
| 3. Identity | `offer_tag`, `company`, `degree`, `branch` | One at a time |
| 4. Founder | `founder` | You decide the clear ones that allow it; ask the rest |
| 5. Sector and role | `sector`, `role` | In groups of about 15: the person approves the group or names the exceptions |

For every item show: the raw value, the samples, how many rows it affects, the tool's
suggestion and reason, and the allowed answers. Add your own reading where it helps
(for an unknown column: what the heading and the sample values look like; for a sector or
a role: your suggested value). Always label it as a suggestion. Then ask.

### Recording an answer

```
python src/decide.py item --run "<run folder>" --id <Q-id> --decision <decision> [--value "<value>"] --by "<person>"
python src/decide.py held --run "<run folder>" --id <H-id> --decision <decision> [--value "<fields>"] --by "<person>"
```

Several items with the same answer: `--id Q-1,Q-2,Q-3`.

`--by` is the person's name, always. The tool refuses a decision signed by an AI.

| `--decision` | Means | Needs `--value` |
|---|---|---|
| `approved` | Take the tool's suggestion. Refused when the item has no suggestion | No |
| `changed` | Use the person's answer | Yes |
| `rejected` | `company`: it is a different, new company. Held row: keep the row out | No |
| `left_blank` | Leave the value empty. Only for `sector`, `role` and `branch` | No |

`left_blank` is a decision, not a value. Write `--decision left_blank`, with no `--value`.

### What to pass as `--value` (with `--decision changed`)

Values use a plain `|` between parts. Put the whole value in double quotes.

- `refused_acknowledge`: no value. `--decision approved` means "run without this sheet or file".
- `header_row`: `row 4` (any row number of the sheet), or `skip` if the sheet is not data. When the tool offers a two-row heading it lists both `rows 1-2` (the two rows joined) and `row 1` (that row alone, row 2 is then data): show the person both sample lines and let them pick. A pair the tool did not offer is refused. Pass only the short form (`row 4`, `rows 1-2`, `skip`): a sentence is refused. When the item says two rows both look like the heading row: `first` or `second`.
- `table_split`: `one` or `separate`.
- `table_shape`: one of the answers the item lists, nothing else (`wide_by_year_pay`, `wide_by_company`, `not_wide`). When the cells are counts of
  students (a cell `12` = 12 students hired, no pay, no branch), the tool suggests nothing and the
  person picks, every time: `wide_counts_leave_out` (no rows come from this sheet; the gap is shown
  and must be accepted) or `wide_counts_expand` (a cell `12` becomes 12 placement rows with no pay).
  Show the person both outcomes with one row of their sheet as the example. Tell them the cost of
  expand: those students are counted, but sit in no salary band.
- `column_mapping`: placements: `year`, `program`, `branch`, `company`, `pay`. Alumni: `record_id`, `program`, `batch`, `company`, `designation`. Or `unused`.
- `column_conflict`: the heading of the one column to keep.
- `year_meaning`: `graduating` (2023 means passing out in 2023) or `start` (the session began in 2023). Asked for a year column, a year in the sheet or file name, and year headings on a wide sheet.
- `year_missing`: the graduating year, for example `2023`.
- `pay_unit`: `lpa`, `rupees_per_year` or `rupees_per_month`. Asked only for numbers below 100000
  with no unit stated, and for amounts like `Rs 45000` that say rupees but not per year or per month.
- `pay_range`: `lower`, `upper`, `middle` or `hold`.
- `make_alumni_ids`: `yes` or `no`.
- `csv_delimiter`: `comma`, `semicolon` or `tab`.
- `offer_tag`: `placement` (the bracket is an offer tag), `part_of_name`, or `out_of_scope`.
- `company`: usually no value: `approved` = same as the suggested company, `rejected` = a different, new company. To point at another known company: `changed` with its `company_id`.
- `degree`: `Degree|level|group`, for example `"B.Tech|bachelor|Engineering"`. When the text also holds a branch, add the part that is the degree: `"B.Tech|bachelor|Engineering|b tech"`. When the text is only a branch: `"branch_only:Full branch name"`.
- `branch`: `"Full branch name"` or `"Full branch name|Program group"`.
- `founder`: `yes` or `no`.
- `sector`: a sector from `master/sectors.csv`, a new sector, or `not_a_company`. The sector `Education` marks the employer as a college; it then stays out of the employer insights.
- `role`: `"Role|Role family"`. `--decision left_blank` keeps the title and leaves the family empty.
- Held row: `"company=...;pay=...;year=..."` (only the fields that change). `pay` is in LPA (`pay=6.5`); a typed pay of 100000 or more is read as rupees per year, so `pay=800000` is 8 LPA. Tell the person this before they type a pay. Two rows from one: `"company=A || company=B"`. Alumni: `"record_id=..."`.

Levels: `bachelor`, `master`, `doctorate`, `diploma`, `unknown`.
Program groups: `Engineering`, `Management`, `Design`, `Arts and Science`, `Other`.

### Founder items you may decide

Only when `show` prints `AI may decide: yes` for the item, and only when the title is clear:

```
python src/decide.py item --run "<run folder>" --id <Q-id> --decision changed --value no --by ai --reason "<one line: why this title is or is not a founder>"
```

`--reason` is required with `--by ai`. If the title is not clear, ask the person and record
it under their name. Tell the person, at the end of the round, which ones you decided and why.

### Held rows

| Reason | The person can |
|---|---|
| `company_missing`, `pay_unreadable`, `year_unreadable` | Give the value (`changed`), or `rejected` to keep the row out |
| `pay_unreadable` saying "above the limit" | The number is too large for LPA and too small for yearly rupees (45000 under an LPA heading), or a rare package. The person gives the pay in LPA (`pay=5.4`), or rejects |
| `two_companies_in_cell` | Split into two rows, choose one company, or reject |
| `out_of_scope` | `approved` keeps it out; `changed` with a company turns it into a placement |
| `pay_unreadable` saying "written in rupees" | The cell says rupees (`Rs 150`) but the column is in LPA. The person gives the pay in LPA, or rejects |
| `pay_unreadable` saying "below the limit" | The pay works out below 0.5 LPA, usually a wrong unit (`6` under a rupees-per-year heading). The person gives the pay in LPA, or rejects |
| `not_data_unclear` | The row starts with, or its company is, a footer word ("Total", "Average"). `approved` = it is a real row; `rejected` = it is a footer or note |
| `duplicate_id_conflict` | Reject the wrong copy, or give a copy that is another person its own ID (`record_id=...`). When one copy still has the ID, the tool releases it |
| `record_id_missing` | Give `record_id=...`, or reject |

Never fill a missing pay yourself. Never remove a repeated row: identical rows are separate students.

### Taking an answer back

If the person says an answer was wrong:

```
python src/decide.py undo --run "<run folder>" --id <Q-id or H-id> --by "<person>"
```

Then run pass 1 again. The item comes back as pending and is answered afresh. Undo works
for decisions made in this run, and only under a person's name. Never fix a wrong answer
by editing `master/`.

Limit: undo removes the answer, not everything that grew from it. A new sector name typed
by mistake stays in `master/sectors.csv`, and a company created under an undone answer
stays in `master/companies.csv`. Tell the person when this happens, so it is noted for
whoever looks after the master lists.

## Step 4: pass 2

When pass 1 prints `Pending : 0`, tell the person nothing is pending and offer pass 2.
Only on their yes:

```
python src/pipeline.py pass2 --run "<run folder>"
```

If it prints `Pass 2 stopped`, list what is pending and go back to step 3.

## Step 5: report

Tell the person:

- The two workbooks in the run folder: `ops_log_<run_id>.xlsx` (for ops) and
  `upload_<run_id>.xlsx` (for the platform). Both carry the same `run_id`.
- From the `run_summary` sheet of the ops log: records per table, and how many were clean,
  auto-fixed, kept out and merged. Read the two `Balance check` lines and say what they
  say. If either is not `OK`, stop: do not hand over the upload workbook, and report it.
- Any sheet or file that was refused or skipped, and why.
- What was learned: new entries now in `master/` (they are not asked again).

The upload workbook has four sheets and nothing else: `placements_clean`, `alumni_clean`,
`company_summary`, `batch_summary`.

## Step 6: share what was learned

Skip this step for a run that used `--master output/master`.

Show the person which lists changed:

```
git status --short master/
```

Ask whether to share them with the team. Only on their yes:

```
git add master/
git commit -m "Master lists: <institute ID>, run <run_id>"
git pull
git push
```

Add nothing but `master/` to the commit. `data/raw/` and `output/` are never committed.
If the pull reports a conflict, or pass 1 stops with "the ID ... is used by two institutes",
stop and tell the person: two people changed the same entry and a person must choose.
