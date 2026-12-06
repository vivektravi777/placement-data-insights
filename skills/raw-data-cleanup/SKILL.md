---
name: raw-data-cleanup
description: Turn an institute's raw placement and alumni files (xlsx, xls or csv, any layout, one file or many) into the upload-ready workbook plus an ops log. Runs pass 1, the review sitting with the ops person, and pass 2. Use this whenever someone wants to clean, check, standardise, process or upload an institute's placement or alumni data, hands over raw placement or alumni spreadsheets, or asks what is wrong with such a file, even if they do not name the skill.
---

# raw-data-cleanup

Version 1.0.1 (history in `CHANGELOG.md`).

You run the placement clean-up tool with an ops person. The scripts do the work; you run
them, show the person what needs a decision, and record what they decide.

**The skill folder** is the folder that holds this file. Everything the skill needs is in it:

| Path | Holds |
|---|---|
| `scripts/` | The tool. `pipeline.py` (pass 1, pass 2, show, suggest) and `decide.py` (records decisions) |
| `master/` | 18 CSV lists: fixed rules, plus everything past sittings have taught the tool |
| `references/answers.md` | The exact answer format for every kind of question and held row |
| `requirements.txt` | `xlrd`, needed only for old `.xls` files |

Below, `<skill>` means the path of the skill folder. Write it out in every command, for
example `python "<skill>/scripts/pipeline.py" ...`. Commands work from any folder.

## Rules that never bend

- **You never decide.** Every pending item is decided by the person. You may suggest, and
  you say it is a suggestion and why. The data belongs to an institute and feeds real
  reports; a quiet guess becomes a wrong number nobody can trace.
- **One exception:** a `founder` item marked `AI may decide: yes`. If the title is clearly a
  founder or clearly an employee, decide it with `--by ai --reason "..."`. If unclear, ask.
- **Never guess a meaning** for a column, a short code, a pay unit, a bracket tag or `(I)`.
  The tool has one fixed pay rule: a number of 100000 or more is rupees per year and becomes
  LPA. It is logged in `change_log`. You add no rule to it.
- **Never change the raw files.** Never copy their values into chat beyond what the person
  needs to decide.
- **Pass 2 runs only when nothing is pending**, and only after the person says yes.
- **Outputs never go inside the skill folder.** Leave `--out` off, so they go to an `output`
  folder next to the input files. The tool refuses an output folder inside the skill; it
  does not check any other folder you name, so do not name one unless the person asks.
- If a command prints `NOT SAVED`, read the reason, fix the answer with the person, try again.

## The skill never changes itself

During a run, never edit, by any means (edit tools, shell commands, scripts):

- `SKILL.md`, `CHANGELOG.md`, `references/`, anything in `scripts/`
- the fixed rule files in `master/`: `placeholders.csv`, `seniority_rules.csv`,
  `salary_bands.csv`, `settings.csv`, `sectors.csv`, `role_families.csv`, `offer_tags.csv`,
  `founder_titles.csv`

Why: the same skill will clean many institutes. A fix made in the middle of one run, to make
one file pass, silently changes the result for every later institute, and nobody reviewed it.

What is allowed: `decide.py` saving the person's review-sitting decisions. Those go to the
learned lists (`companies`, `company_aliases`, `roles`, `branches`, `degrees`,
`column_aliases`, `layouts`, `layout_answers`, `held_decisions`, `institutes`), and a decision
may add one row to `sectors`, `role_families`, `offer_tags` or `founder_titles`. That is the
person deciding, through the script, never you editing a file.

**When a run shows the tool itself is wrong** (a script crashes, a rule gives a wrong
result, a case is missing), do not fix it. Log it and carry on with what still works:

```
python "<skill>/scripts/pipeline.py" suggest --run "<run folder>" --what "<what went wrong>" --example "<file / sheet / row and the raw value>" --change "<the exact change: file, rule, before and after>" --risk "<what the change could break>"
```

It lands in the `suggestions` sheet of the ops workbook. Step 6 handles approval.

## Step 0: lists and privacy

`master/` is the team's shared memory. If the skill folder is inside a git repo, run
`git pull` first so you have what other sittings have learned. If the pull fails or
reports a conflict, stop and tell the person. If there is no git repo, skip this.

Ask the person at intake: **may this run's company and institute names be saved into the
shared lists?**

- **Yes (shared run):** use the skill's own `master/`. No `--master` flag.
- **No (private run: a trial, a test, confidential files):** copy `<skill>/master/` to
  `<folder of the input files>/output/master/` once (keep it if it is already there) and add
  `--master "<that folder>"` to `decide.py institute` and to the first `pipeline.py pass1`.
  Later commands read it from the run. Nothing from the run reaches the skill folder.

If the person does not know, treat the run as private. A private run can be repeated as a
shared one; names saved to shared lists cannot be taken back out of git history.

## Step 1: intake

Ask the person, in one go:

1. Their name (recorded beside every decision).
2. The institute's name (or its ID).
3. Which files are **placement** files and which are **alumni** files. Any number of each;
   xlsx, xls or csv. If they give a folder, list its files and confirm each one's kind.
   Never take files from that folder's `output` subfolder: those are earlier results.
4. Shared or private run (step 0).

If a file is `.xls`, make sure `xlrd` is installed (`pip install -r "<skill>/requirements.txt"`).

Find the institute:

```
python "<skill>/scripts/decide.py" institute --name "<institute name>"
```

| It prints | Do this |
|---|---|
| `FOUND INS0001 \| Name` | Confirm it with the person and use that ID |
| `UNCLEAR` with a list | Show the list. The person picks one, or says it is new |
| `NOT FOUND` | Confirm the exact name, then add `--create` (and `--id <their ID>` if there is one) |

## Step 2: pass 1

```
python "<skill>/scripts/pipeline.py" pass1 --institute <ID> --placements "<file>" ["<file>" ...] --alumni "<file>" ["<file>" ...]
```

It prints the run folder (`<folder of the first input file>/output/<run_id>/`), the ops log
workbook, how many items are pending, and a table of rows per file and sheet. Keep the run
folder path; every later command uses `--run "<run folder>"`.

- A whole file refused (PDF, password-protected, corrupt): tell the person the reason. They
  fix the file and start again, or accept the gap in the sitting.
- Two input files with the same name are refused: ask the person to rename one.

## Step 3: the review sitting

```
python "<skill>/scripts/pipeline.py" show --run "<run folder>"
```

`show` prints the items in sitting order. Work in that order. After each round, run pass 1
again (`pipeline.py pass1 --run "<run folder>"`) and list again, because answers unlock new
questions: a sheet with an open layout question is not cleaned yet.

| Round | Items | How to present |
|---|---|---|
| 1. Layout | `refused_acknowledge`, `csv_delimiter`, `header_row`, `table_split`, `table_shape`, `column_mapping`, `column_conflict`, `year_meaning`, `year_missing`, `pay_unit`, `pay_range`, `make_alumni_ids`, `year_overlap` | One at a time |
| 2. Held rows | every `held:` line | One at a time |
| 3. Identity | `offer_tag`, `company`, `degree`, `branch` | One at a time |
| 4. Founder | `founder` | You decide the clear ones that allow it; ask the rest |
| 5. Sector and role | `sector`, `role` | In groups of about 15: the person approves the group or names the exceptions |

For every item show: the raw value, the samples, how many rows it affects, the tool's
suggestion and reason, and the allowed answers. Add your own reading where it helps, always
labelled as a suggestion. Then ask.

Two items need extra care, because a wrong answer changes the counts:

- **`year_overlap`**: one graduating year is in two files, two sheets, or two tables on one
  sheet (shown as `<sheet> (table 2)`). The answer is tied to those exact files: the same
  file names with other contents are asked again. No row of that year
  moves on until the person answers. Show them the sources and row counts, and explain the
  three answers with their own file names: `keep_both` (different students, every row
  counts), `keep_one: <source>` (that source replaces the others), `merge` (one is a re-send
  of the other: a record in both counts once, repeats inside one source are kept). The tool
  suggests nothing here, and neither do you unless the person asks.
- **`header_row` offering `rows 1-2` and `row 1`**: the tool could not tell whether row 2 is
  a second heading row or the first data row. Show both sample lines and let the person pick.

### Recording an answer

```
python "<skill>/scripts/decide.py" item --run "<run folder>" --id <Q-id> --decision <decision> [--value "<value>"] --by "<person>"
python "<skill>/scripts/decide.py" held --run "<run folder>" --id <H-id> --decision <decision> [--value "<fields>"] --by "<person>"
```

Several items with the same answer: `--id Q-1,Q-2,Q-3`. `--by` is the person's name, always;
the tool refuses a decision signed by an AI (except the founder items above).

| `--decision` | Means | Needs `--value` |
|---|---|---|
| `approved` | Take the tool's suggestion. Refused when the item has no suggestion | No |
| `changed` | Use the person's answer | Yes |
| `rejected` | `company`: a different, new company. Held row: keep the row out | No |
| `left_blank` | Leave the value empty. Only for `sector`, `role` and `branch` | No |

**Read `references/answers.md` before recording the first answer of a sitting.** It has the
exact `--value` format for every item kind, what each held-row reason means and what the
person can do about it, the founder items you may decide, and how to undo an answer.

Never fill a missing pay yourself. Never remove a repeated row: identical rows are separate
students (only the person's `merge` answer to a `year_overlap` item removes repeats, and
only across two sources).

## Step 4: pass 2

When pass 1 prints `Pending : 0`, tell the person nothing is pending and offer pass 2.
Only on their yes:

```
python "<skill>/scripts/pipeline.py" pass2 --run "<run folder>"
```

If it prints `Pass 2 stopped`, list what is pending and go back to step 3.

## Step 5: report

Use this structure, so the person can check that nothing was lost:

1. **Where the files are.** The run folder, and in it `upload_<run_id>.xlsx` (for the
   platform; four sheets: `placements_clean`, `alumni_clean`, `company_summary`,
   `batch_summary`) and `ops_log_<run_id>.xlsx` (for ops).
2. **Rows in and out, per file and sheet.** Copy the table pass 2 printed (it is also the
   `row_balance` sheet): data rows in, records, rows out, waiting, held, out of scope, kept
   out by a decision, left out by an overlap decision, merged repeats, and the check.
   If any line says `MISMATCH`, stop: do not hand over the upload workbook, say which line,
   and log a suggestion. The `ALL FILES` line says `SEE LINES` when a line above it is not
   `OK`; that is expected when a file or sheet was not read, and you report those next.
3. **Refused or skipped.** Every file or sheet marked `NOT READ`, with its reason: refused
   files, and sheets the tool left out on its own (empty, notes in one column, no heading
   row, a duplicate file). Read each one out. The person confirms none of them held data;
   if one did, that is a gap in the upload.
4. **Before and after.** Point to the `before_after` sheet: a few rows of each sheet as
   received next to the same rows as cleaned. Quote two or three lines if the person wants
   to see it in chat.
5. **What was learned.** New entries now in the master lists (they are not asked again).
6. **Suggestions for the tool**, if any (step 6).

## Step 6: suggestions, one at a time

List them:

```
python "<skill>/scripts/pipeline.py" suggestions --run "<run folder>"
```

If there are none, say so and go on. Otherwise tell the person how many there are. Only the
tool's owner approves changes; if the person in the sitting is not the owner, stop here and
tell them to pass the list on.

With the owner, take each open suggestion in turn. Show what went wrong, the example row,
the exact proposed change and the risk. Ask: **"Apply this change?"** and wait.

- **No:** `pipeline.py suggest --run "<run folder>" --id S-n --status declined --note "<their reason>"`.
- **Yes:** make exactly that change and nothing more. Add a line to `CHANGELOG.md` (date,
  what, why, which run found it) and raise the version there and at the top of this file.
  Run the tests (`python -m unittest discover -s tests` from the repo root, when the skill
  sits in its repo). Tell the owner the result, passed and failed counts, before they push.
  Then mark it: `--id S-n --status applied`. If a test fails, say so and ask whether to keep
  or undo the change; never adjust a test to make it pass without asking.

One suggestion, one answer, one change. Never batch them.

## Step 7: share what was learned

Skip this for a private run, or when the skill folder is not in a git repo.

```
git status --short "<skill>/master/"
```

Show the person which lists changed and ask whether to share them with the team. Only on
their yes:

```
git add "<skill>/master/"
git commit -m "Master lists: <institute ID>, run <run_id>"
git pull
git push
```

Add nothing but the skill's `master/` to the commit. Raw files and output folders are never
committed. If the pull reports a conflict, or pass 1 stops with "the ID ... is used by two
institutes", stop and tell the person: two people changed the same entry and a person must
choose.
