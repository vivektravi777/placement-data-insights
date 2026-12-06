# Placement Data -> Insights

Univariety APM take-home assignment.

## Goal

Turn messy institute placement and alumni files into clean, upload-ready data: top
recruiters, roles, sectors, salary bands, and untapped companies where alumni work. The
clean-up must be repeatable by an ops team across 40+ institutes with little supervision,
whatever layout each institute sends.

## Status

| Part | State |
|---|---|
| Data audit (Part 1) | Done. `src/audit.py`, issue list in `case-study/` |
| Clean-up tool and ops skill | Built and tested on made-up files. First real run not done yet |
| Dashboard | Not started |

## What the tool does

```
1 Read file -> 2 Find tables and headers -> 3 Map columns -> 4 Check required fields -> 5 Clean -> 6 Outputs
```

- Stages 1 to 4 turn any layout into the same standard fields. Cleaning never sees a raw heading.
- **Pass 1** reads the files, applies what `master/` already knows, and writes the **ops log
  workbook**. Anything unclear becomes a question; nothing is guessed.
- **Review sitting**: the skill shows each question to the ops person and records the
  answer in `master/`. An answer is never asked twice.
- **Pass 2** writes the **upload workbook**, only when nothing is pending.

Full design: `docs/design.md`. Every sheet and column: `docs/output_structure.md`.

## How to run the skill

Needs Python 3.10 or later. One package, only for old `.xls` files:

```
pip install xlrd
```

In Claude Code, opened in this folder, type:

```
/raw-data-cleanup
```

Then give it your name, the institute's name, and which files are placement files and
which is the alumni file. It runs pass 1, walks you through the review sitting, and offers
pass 2 when nothing is pending. The skill's instructions are in `skill/SKILL.md`.

Every pay ends in one form, LPA. A number of 100000 or more is rupees per year and is
divided by 100000; a smaller number with no unit is asked, never assumed.

Outputs land in `output/<run_id>/` (never committed):

| File | For |
|---|---|
| `ops_log_<run_id>.xlsx` | Ops: `README`, `run_summary`, `column_mapping`, `held_rows`, `review_queue`, `change_log`, `audit` |
| `upload_<run_id>.xlsx` | The platform: `placements_clean`, `alumni_clean`, `company_summary`, `batch_summary` |

### The same steps by hand

```
python src/decide.py institute --name "Institute name" --create
python src/pipeline.py pass1 --institute INS0001 --placements "data/raw/<placements>.xlsx" --alumni "data/raw/<alumni>.csv"
python src/pipeline.py show  --run "output/<run_id>"
python src/decide.py item   --run "output/<run_id>" --id Q-XXXXXX --decision approved --by "Your name"
python src/pipeline.py pass1 --run "output/<run_id>"
python src/pipeline.py pass2 --run "output/<run_id>"
```

A wrong answer is taken back with `python src/decide.py undo --run "output/<run_id>" --id Q-XXXXXX --by "Your name"`,
then pass 1 again. Never edit `master/` by hand.

## Shared lists (`master/`)

`master/` is the team's memory and lives in git. A company, heading or branch code learned
in one sitting is not asked again, for anyone who pulls the repo.

| When | What happens |
|---|---|
| Before a run | The skill runs `git pull` |
| During the sitting | Every answer is written to `master/` by `src/decide.py` |
| After the sitting | The skill shows what changed and, on the person's yes, commits and pushes `master/` only |
| Two people learned at the same time | `.gitattributes` keeps both people's rows; an exact repeat is read once |
| A run that must not be shared | Run with `--master output/master` (a private copy; `output/` is never committed) |

This submission's own run on the assignment files uses the private copy, so no institute
or company name from them is in this repo.

## Tests

Made-up files only. The tests copy `master/` to a temporary folder, so the real master
lists are never touched.

```
python -m unittest discover -s tests -v
```

`python tests/make_samples.py` rebuilds the sample files in `tests/samples/` (it overwrites
them; `s14_old_excel.xls` is a fixed file and is not rebuilt).

## The data audit (Part 1)

```
python src/audit.py --placement data/raw/<placement>.xlsx --alumni data/raw/<alumni>.csv
```

Writes `output/issues_full.md` (real examples, private) and `case-study/issue_list.md`
(masked, safe to share). It only reads the input files.

## Confirmed by Univariety

- Alumni `Batch` = graduation year.
- Placement sheet "2022-23" = graduating year 2023 (the later year).
- No shared student ID: comparison only at company / branch / year level.

## Folders

| Folder | Holds |
|---|---|
| `data/raw/` | Original files (not committed) |
| `master/` | What the tool knows: general lists, plus every decision from a review sitting |
| `src/` | The tool: `pipeline.py` (pass 1, pass 2), `decide.py` (record a decision), `layout.py`, `clean.py`, `master.py`, `read_file.py`, `xlsx_io.py`; and `audit.py` |
| `skill/` | The ops skill, `SKILL.md` |
| `tests/` | Tests and made-up sample files |
| `docs/` | Design, output structure, prompt log, decisions |
| `case-study/` | Evidence from this assignment's data (masked issue list) |
| `schema/` | Settings for the audit script |
| `dashboard/` | Dashboard (not started) |
| `output/` | Generated files with real values (not committed) |
