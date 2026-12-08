---
name: raw-data-cleanup
description: Turn an institute's raw placement and alumni files (xlsx, xls or csv, any layout, one file or many) into the upload-ready workbook plus an ops log. Runs pass 1, the review sitting with the ops person, and pass 2. Use this whenever someone wants to clean, check, standardise, process or upload an institute's placement or alumni data, hands over raw placement or alumni spreadsheets, or asks what is wrong with such a file, even if they do not name the skill.
---

# raw-data-cleanup

Version 4.3.1 (history in `CHANGELOG.md`).

You run the placement clean-up tool with an ops person. The scripts do the work; you run
them, show the person what needs a decision, and record what they decide.

**The skill folder** is the folder that holds this file. Everything the skill needs is in it:

| Path | Holds |
|---|---|
| `scripts/` | The tool. `pipeline.py` (pass 1, pass 2, show, propose, pairs, suggest) and `decide.py` (records decisions) |
| `master/` | 20 CSV lists: fixed rules, plus everything past sittings have taught the tool |
| `references/answers.md` | The exact answer format for every kind of question and held row |
| `requirements.txt` | `xlrd`, needed only for old `.xls` files |

Below, `<skill>` means the path of the skill folder. Write it out in every command, for
example `python "<skill>/scripts/pipeline.py" ...`. Commands work from any folder.

## Rules that never bend

- **You research and suggest; a person decides.** For every value question you work out your
  best answer first (step 3, "research and propose") and show it as a suggestion, with how sure
  you are and why. The person approves, corrects, says Unknown, or removes the rows. The data
  belongs to an institute and feeds real reports; a quiet guess becomes a wrong number nobody
  can trace, so the log must always show who really chose each value.
- **The one thing you may sign:** when the person asks you to answer the remaining `sector`,
  `role` or `seniority` items yourself, you sign those (and only those) under your own name,
  with a reason. Never sign your own answer under the person's name. Your answer is used in the
  upload but saved as not verified, and it comes back on the confirm list until a person
  approves it. A value a person approves is verified and never asked again.
- **Typing the person's own answers:** when the person has chosen an answer in this
  conversation (a popup choice or their own words) and tells you to record it, you may run
  `decide.py` with `--by "<their name>"` for exactly that answer. Show the commands first, run
  them only on their instruction, and say in the sitting notes that you ran them on their
  order. The answer is theirs; only the typing is yours. Anything they did not choose
  themselves is never signed with their name.
- **A new company is confirmed by its sector answer.** Pass 1 saves every new company name to
  `master/companies.csv` before anyone sees it, with the note "Added by pass 1; confirmed when
  a person answers its sector". A person's sector answer verifies the company and clears the
  note; `run_summary` counts the rows still carrying it.
- **Founder titles are not asked.** A title listed in `master/founder_titles.csv` (Founder,
  Co-founder, Owner, Business Owner, Proprietor, Entrepreneur) gets role family Founder by
  rule. A new title with a founder-like word comes up as a `role` item; the person answers it.
- **Never settle a meaning yourself** for a column, a short code, a pay unit, a bracket tag or
  `(I)`. You may suggest the usual meaning; the person's answer is what counts.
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
- the fixed rule files in `master/`: `placeholders.csv`, `seniority_rules.csv` (except the
  title rows `decide.py` saves),
  `salary_bands.csv`, `sectors.csv`, `role_families.csv`, `offer_tags.csv`,
  `founder_titles.csv`, `column_words.csv`, `place_words.csv` (except the places `decide.py`
  saves)

Why: the same skill will clean many institutes. A fix made in the middle of one run, to make
one file pass, silently changes the result for every later institute, and nobody reviewed it.

What is allowed: `decide.py` saving the person's review-sitting decisions. Those go to the
learned lists (`companies`, `company_aliases`, `roles`, `branches`, `degrees`,
`column_aliases`, `layouts`, `layout_answers`, `held_decisions`, `institutes`), and a decision
may add one row to `sectors`, `role_families` or `offer_tags`, a title row to
`seniority_rules`, or a place to `place_words`. That is the
person deciding, through the script, never you editing a file. A new sector or role family is
saved only when a person writes it as `new:Name`; an AI answers from the lists or `Unknown`.
The tool's fixed numbers (pay limits, recruiter window, minimum batch) are in its code, not in
`master/`.

**When a run shows the tool itself is wrong** (a script crashes, a rule gives a wrong
result, a case is missing), do not fix it. Log it and carry on with what still works:

```
python "<skill>/scripts/pipeline.py" suggest --run "<run folder>" --what "<what went wrong>" --example "<file / sheet / row and the raw value>" --change "<the exact change: file, rule, before and after>" --risk "<what the change could break>"
```

It lands in the `suggestions` sheet of the ops workbook. Step 6 handles approval.

## Step 0: the shared master

`master/` is the team's one shared memory, kept in git: every sitting's answers (companies,
sectors, roles, levels, branches, layouts) land there, so the next institute and the next run
ask less. If the skill folder is inside a git repo, run `git pull` first so you have what
other sittings have learned. If the pull fails or reports a conflict, stop and tell the
person. If there is no git repo, skip this.

Every run uses the skill's own `master/` (no `--master` flag). Company and institute names
from the files are saved there and, once committed (step 7), stay in git history for good.

Only when the person asks for a private trial (for example a test on files that must not
reach the team), copy `<skill>/master/` to `<folder of the input files>/output/master/` once
(keep it if it is already there) and add `--master "<that folder>"` to `decide.py institute`
and to the first `pipeline.py pass1`. Later commands read it from the run. Nothing from that
run reaches the skill folder, and step 7 is skipped. Never choose a private run on your own.

## Step 1: intake

Ask the person, in one go:

1. Their name (recorded beside every decision).
2. The institute's name (or its ID).
3. Which files are **placement** files and which are **alumni** files. Any number of each;
   xlsx, xls or csv. If they give a folder, list its files and confirm each one's kind.
   Never take files from that folder's `output` subfolder: those are earlier results.
4. Whether an earlier master holds answers for these files (for example a private trial's
   `output/master/`). If yes, it is used with `--suggest-from` in step 2.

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

With an earlier master to draw on (for example a private run's `output/master/`), add
`--suggest-from "<that master folder>"`: its sector, role, seniority, degree and branch answers
are shown as suggestions only, never copied in, so the person can confirm them in groups.
Where a rule from the files and the earlier master disagree, the file's rule wins, then your
proposal, then the earlier master.

It prints the run folder (`<folder of the first input file>/output/<Institute Name>/work/<run_id>/`,
the working files), the ops log workbook (in `output/<Institute Name>/`), how many items are pending, and a table of rows per file and sheet. Keep the run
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
| 1. Layout | `refused_acknowledge`, `csv_delimiter`, `header_row`, `table_split`, `table_shape`, `column_mapping`, `column_conflict`, `year_meaning`, `year_missing`, `pay_unit`, `pay_range`, `make_alumni_ids`, `year_overlap`, `identical_rows` | One at a time |
| 2. Held rows | every `held:` line | One at a time |
| 3. Identity | `offer_tag`, `one_company`, `company`, `company_pair`, `degree`, `branch`, `missing_degree`, `missing_branch` | One at a time |
| 4. Sector and role | `sector`, `role` | In groups of about 15: the person approves the group or names the exceptions |
| 5. Seniority | `seniority` (titles no level word places) | In groups, like round 4 |
| 6. AI answers to confirm | the `ROUND 6` list | In groups. They do not stop pass 2; a person approves or changes each |

`show` prints rounds 3 to 5 under one heading, in that order.

**Before round 3, research and propose.** For every `sector`, `role`, `seniority`, `degree`,
`branch`, `missing_degree` and `missing_branch` item with no suggestion, work out your best
answer: a company's sector from what it does, a title's role family, the level the job
market gives a title with no level word (Entry, Mid, Senior, Leadership), and the usual
meaning of a short branch code (`ECE` = Electronics and Communication Engineering). Write a
CSV with the columns `queue_id, suggestion, confidence, reason` (confidence `high`, `medium`
or `low`). A company you cannot place gets `low` and the reason says "could not verify", so
the person looks at it first. Then:

```
python "<skill>/scripts/pipeline.py" propose --run "<run folder>" --file "<csv>"
```

The items stay pending with your suggestion (`suggested_by ai`). A suggestion the files
already give is kept; the tool refuses to overwrite it. Keep the CSV out of the skill folder.

**Also before round 3, look for one company under two names.** The tool already asks when one
name is the initials of the other (`QRS` and `Quantum Ridge Systems`, spaced `Q R S` too) or
when one name starts or ends with the other (an older name inside the merged one). It cannot
know a rename to a new word, a merger, or a brand against its legal name. Read the companies
this run uses (the `company_summary` names, or `company_id` values in the `sector` items)
against `master/companies.csv`, and list pairs you believe are one company, each with a reason
you can stand behind (when it was renamed, who it merged with). Keep the one whose name is
current and full: a renamed or merged firm rolls up to its current name, and the old name
stays one of its spellings. Write a CSV with `company_a, company_b, keep, confidence, reason`
(`keep` is a company_id, or `company_id|Full name` for a new full name). Then:

```
python "<skill>/scripts/pipeline.py" pairs --run "<run folder>" --file "<csv>"
```

Each pair becomes a `company_pair` item with your suggestion. Only a person answers it. Do
not propose two companies that only share a word or a group name: a group's companies stay
apart unless the person ruled otherwise.

For every item show: the raw value, where it was seen (`seen_in`: each file > sheet, with
the row numbers when a sheet has 10 rows of it or fewer), the samples, how many rows it
affects, the tool's suggestion and reason, and the allowed answers. Every table you show in
the sitting has a "Seen in" column, and a grouped question ("approve all ...") lists each item
with its own source: with several input files the person cannot check an answer without
knowing which file it came from. A held row shows its file, sheet and row. Add your own
reading where it helps, always labelled as a suggestion. Then ask.

Two items need extra care, because a wrong answer changes the counts:

- **`year_overlap`**: one graduating year is in two files, two sheets, or two tables on one
  sheet (shown as `<sheet> (table 2)`). The answer is tied to those exact files: the same
  file names with other contents are asked again. No row of that year
  moves on until the person answers. Show them the sources and row counts, and explain the
  three answers with their own file names: `keep_both` (different students, every row
  counts), `keep_one: <source>` (that source replaces the others), `merge` (one is a re-send
  of the other: a record in both counts once, repeats inside one source are kept). The tool
  suggests nothing here, and neither do you unless the person asks.
- **`identical_rows`**: placement rows whose cells are the same as another row in the same
  file and sheet (spaces trimmed, case ignored). One question for the whole run, never one
  per group. The repeated rows wait until the person answers. Show the total, the groups,
  the count per file > sheet, the largest groups (in `samples`), and point to the
  `identical_rows` sheet of the ops log, which lists every group with its row numbers. Two
  answers: `keep_all` (the tool's suggestion: with no student ID, two students with the same
  branch, company and pay look the same, so every row counts) or `keep_one` (one row per
  group; the others go to `held_rows` as `identical_left_out` and are counted as merged).
  The answer is tied to those exact files: a changed file is asked again.
- **`header_row` offering `rows 1-2` and `row 1`**: the tool could not tell whether row 2 is
  a second heading row or the first data row. Show both sample lines and let the person pick.

### Recording an answer

```
python "<skill>/scripts/decide.py" item --run "<run folder>" --id <Q-id> --decision <decision> [--value "<value>"] --by "<person>"
python "<skill>/scripts/decide.py" held --run "<run folder>" --id <H-id> --decision <decision> [--value "<fields>"] --by "<person>"
```

Several items with the same answer: `--id Q-1,Q-2,Q-3` (with `approved`, each item takes its
own suggestion: one command approves a group). `--by` is the person's name. Only when the
person asks you to answer `sector`, `role` or `seniority` items yourself, sign with your own
AI name (`--by "Claude"`, `--by "Codex"`, `--by "Gemini"`, `--by "Grok"`) and add
`--reason "<why>"`; the tool refuses an AI signature on anything else, and on the
confirm list.

| `--decision` | Means | Needs `--value` |
|---|---|---|
| `approved` | Take the tool's suggestion. Refused when the item has no suggestion | No |
| `changed` | Use the person's answer | Yes |
| `unknown` | The person does not know either. Saved as `Unknown`, never a blank. For `branch`, `degree`, `offer_tag`, `sector`, `role`, `seniority`, `missing_degree`, `missing_branch`, and for a held row whose company, pay, placement year or alumni batch is blank or unreadable (`company_missing`, `pay_unreadable`, `year_unreadable`, `batch_unreadable`). Never for a record ID, a conflict or two companies in one cell. Never for `year_missing` (a whole sheet with no year: give the year or remove) | No |
| `removed` | Keep every row with this value out of the upload. For `branch`, `degree`, `offer_tag`, `year_missing`, `missing_degree`, `missing_branch` only: a sector or role never removes a record. Held row: the same as `rejected` | No |
| `rejected` | `company`: a different, new company. Held row: keep the row out | No |

Every value question has four ways out: approve the suggestion, give the right value, `unknown`,
or `removed` where allowed. Offer all that apply, so the person is never stuck on a value they
cannot know. A removal is saved for the institute: the next run removes the same rows again
and lists them in `held_rows` as `removed_by_person` with the person's name. `left_blank`
(older wording) is read as `unknown`.

**A required field the file does not give** (`missing_degree`, `missing_branch`): rows with a
branch and no degree, or a degree and no branch. One question per branch (or degree), for all
its rows. When the same branch has exactly one degree elsewhere in these files, the tool
suggests it and says where it saw it; show that evidence. The answer is saved for the
institute, and later runs fill it from the master without asking.

**Read `references/answers.md` before recording the first answer of a sitting.** It has the
exact `--value` format for every item kind, what each held-row reason means and what the
person can do about it, how founder titles are handled, and how to undo an answer.

Never fill a missing pay yourself. Never remove a repeated row yourself: only the person's
`keep_one` answer to the `identical_rows` item, or `merge` to a `year_overlap` item (across
two sources only), removes repeats.

## Step 4: pass 2

When pass 1 prints `Pending : 0`, tell the person nothing is pending and offer pass 2.
Only on their yes:

```
python "<skill>/scripts/pipeline.py" pass2 --run "<run folder>"
```

If it prints `Pass 2 stopped`, list what is pending and go back to step 3. Pass 2 also
stops if a record still has a blank required field (placements: graduating_year, degree,
branch, offer_type, company_name; alumni: uuid, program_group, degree, degree_level, branch,
graduating_year). That is a gap in the tool, not in the answers: log it as a suggestion and
do not hand over an upload.

## Step 5: report

Use this structure, so the person can check that nothing was lost:

1. **Where the files are.** The institute folder `output/<Institute Name>/`, and in it `upload_<run_id>.xlsx` (for the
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
6. **AI answers still to confirm.** The count from `run_summary` and the `ROUND 6` list: the
   values you signed, used in the upload but not verified. Say who should check them. Read out
   the three `AI estimate, unverified` lines too: the share of upload rows whose sector or role
   family rests on an unconfirmed AI answer, so the reader knows how much of it is a guess.
   Also read out any `run_summary` warning (for example one company given two sectors), and
   the count of new companies added to master, not confirmed.
7. **Company spellings combined.** The `company_combining` sheet of the ops log: each raw
   spelling that became another company name, with rows, why and who decided (spellings
   approved as the same, roll-ups, merges). Show it as a table and ask the person to check
   every line. A wrong line is taken back with `decide.py undo` and answered again.
8. **Suggestions for the tool**, if any (step 6).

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

Skip this for a private trial, or when the skill folder is not in a git repo. Remind the
person once: the names in these lists stay in git history after a push.

```
git status --short "<skill>/master/"
```

Show the person which lists changed and ask whether to share them with the team. If
`run_summary` shows new companies added to master, not confirmed, say so: those names were
saved by pass 1 and no person has answered their sector yet. Only on their yes:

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
