# Technical notes

For people who maintain the tool. The ops guide is `README.md`.

## The skill is the tool

Everything that cleans data lives in one folder, `skills/raw-data-cleanup/`. Someone who
installs only that folder can run it.

```
skills/raw-data-cleanup/
  SKILL.md           what the AI follows, step by step, and what it must never do
  CHANGELOG.md       version and every approved change
  requirements.txt   xlrd (only for old .xls files)
  references/        answer formats for the review sitting
  scripts/           the code (pipeline.py, decide.py, layout.py, clean.py, ...)
  master/            20 CSV lists: fixed rules + everything past sittings have taught it
```

What it does:

```
1 Read file -> 2 Find tables and headers -> 3 Map columns -> 4 Check required fields -> 5 Clean -> 6 Outputs
```

- Stages 1 to 4 turn any layout (xlsx, xls, csv; one file or many) into the same standard
  fields. Cleaning never sees a raw heading.
- **Pass 1** reads the files, applies what `master/` already knows, and writes the **ops log
  workbook**. Anything unclear becomes a question; nothing is guessed.
- **Review sitting**: the skill shows each question to the ops person and records the
  answer in `master/`. An answer is never asked twice.
- **Pass 2** writes the **upload workbook**, only when nothing is pending.

Full design: `docs/design.md`. Every sheet and column: `docs/output_structure.md`.

## The same steps by hand, without an AI app

```
python skills/raw-data-cleanup/scripts/decide.py institute --name "Institute name" --create
python skills/raw-data-cleanup/scripts/pipeline.py pass1 --institute INS0001 --placements "<your folder>/<placements>.xlsx" --alumni "<your folder>/<alumni>.csv"
python skills/raw-data-cleanup/scripts/pipeline.py show  --run "<run folder>"
python skills/raw-data-cleanup/scripts/decide.py item   --run "<run folder>" --id Q-XXXXXX --decision approved --by "Your name"
python skills/raw-data-cleanup/scripts/pipeline.py pass1 --run "<run folder>"
python skills/raw-data-cleanup/scripts/pipeline.py pass2 --run "<run folder>"
```

Add `--master "<folder>"` to the first two commands for a private run. A wrong answer is
taken back with `decide.py undo --run "<run folder>" --id Q-XXXXXX --by "Your name"`, then
pass 1 again. Never edit the master lists by hand.

## Change control: the skill never changes itself

| Guard | What it does | Limit |
|---|---|---|
| Rule in `SKILL.md` | During a run the AI never edits `SKILL.md`, `scripts/`, or the fixed rule files (`placeholders`, `seniority_rules`, `salary_bands`, `sectors`, `role_families`, `offer_tags`, `founder_titles`) | An instruction, not a lock |
| `suggestions` sheet | A script bug, wrong rule or missing case is written down (what went wrong, example row, exact change, risk). At the end the skill asks "Apply this change?" one item at a time | Nothing is applied without the owner's yes |
| `.claude/settings.json` | Claude Code asks before any Edit or Write to those files | Covers the edit tools only, not a shell command; and only in this repo, not in a bare copy of the skill folder |
| `CHANGELOG.md` | Version number; every approved change adds a line (date, what, why, which run found it). Tests are rerun and the result reported before a push | - |
| Test | `test_a_run_never_changes_the_skill_folder` hashes the skill folder before and after a full run | Made-up data only |

Review-sitting decisions still go to the learned lists (`companies`, `roles`, `layouts`, ...)
through `decide.py`, because a person makes them.

## Shared lists (`skills/raw-data-cleanup/master/`)

The team's memory, in git. A company, heading or branch code learned in one sitting is not
asked again, for anyone who pulls the repo.

| When | What happens |
|---|---|
| Before a run | The skill runs `git pull` |
| During the sitting | Every answer is written by `decide.py` |
| After the sitting | The skill shows what changed and, on the person's yes, commits and pushes the lists only |
| Two people learned at the same time | `.gitattributes` keeps both people's rows; an exact repeat is read once |
| A private run | Uses its own copy of the lists in the output folder; nothing reaches the repo |

The lists already hold the company names confirmed in earlier shared runs. Raw files and
output workbooks are never in this repo.

## Tests

Made-up files only (`samples/`). The tests copy a starter master from `tests/master/` to a
temporary folder, so the real lists are never touched.

```
python -m unittest discover -s tests -v
```

- `python tests/make_samples.py` rebuilds the sample files in `samples/` (it overwrites
  them; `s14_old_excel.xls` is a fixed file and is not rebuilt).
- One test keeps the two workbooks of a made-up demo run in `samples/demo_output/`
  (ignored by git), so there is always a fresh example to open.

## Optional: a quick data audit

```
python case-study/audit.py --placement <your folder>/<placement>.xlsx --alumni <your folder>/<alumni>.csv
```

Lists the problems in a pair of raw files before any clean-up. Writes
`private/issues_full.md` (real examples, private) and `case-study/issue_list.md` (masked,
safe to share). It only reads the input files. Settings: `case-study/audit_config.json`.
The skill never uses it.

## Conventions the tool follows

- Alumni `Batch` = graduation year.
- A placement sheet named "2022-23" = graduating year 2023 (the later year).
- No shared student ID between placement and alumni files: comparison only at company /
  branch / year level, never person to person.

## Folders

| Folder | Holds |
|---|---|
| `skills/raw-data-cleanup/` | The skill: instructions, scripts, master lists, changelog |
| `.claude/`, `.agents/` | Pointers so Claude Code, Codex, Gemini CLI and Grok Build find the skill; `.claude/settings.json` holds the edit-permission rules |
| `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` | Project rules for each AI app (`AGENTS.md` says the same as `CLAUDE.md`; `GEMINI.md` points to `AGENTS.md`) |
| `tests/` | Tests, the starter master and the sample builder |
| `samples/` | Made-up input files |
| `docs/` | Design, output structure, decisions, these technical notes |
| `case-study/` | The optional data audit: script, settings, and a masked example issue list |
| `dashboard/` | Dashboard (not started) |
| `private/` | Full audit output with real values (not committed) |

## Rules the tool follows

- Every pay ends in LPA. A number of 100000 or more is rupees per year; a smaller number
  with no unit is asked, never assumed. Text like `1 year` or `6 -` is held, never read.
- One placement row = one placed student. Rows that are identical inside one sheet are
  shown to the ops person as one summary question (every group listed in `identical_rows`):
  keep all (suggested) or keep one per group.
- **One year in two files or sheets:** the tool stops and asks: keep both, keep one, or
  merge (a record in both counts once).
- A company cell with `Others`, `NA`, `Freelancer` or `Self employed` names no employer.
- A pay typed in the sitting must fit the LPA range too (0.5 to 200); outside it the tool
  asks again.

## Which AI apps can run it

Any AI app that can read files and run commands on the computer. Each finds the skill through
a small pointer file that says "read `skills/raw-data-cleanup/SKILL.md` and follow it".

| AI app | Finds the skill through | Project rules file | Start it with |
|---|---|---|---|
| Claude Code | `.claude/skills/raw-data-cleanup/SKILL.md` | `CLAUDE.md` | `/raw-data-cleanup` |
| Codex | `.agents/skills/raw-data-cleanup/SKILL.md` | `AGENTS.md` | `$raw-data-cleanup` |
| Gemini CLI | `.agents/skills/raw-data-cleanup/SKILL.md` | `GEMINI.md` (points to `AGENTS.md`) | `/skills`, or ask for raw-data-cleanup |
| Grok Build | `.claude/` (read the same way as Claude Code) | `CLAUDE.md` | its slash command |

Web chat apps cannot run it: they cannot open a folder or run Python on the computer.
An AI that answers sector, role or seniority items signs with its own name; the tool saves
those answers as not verified (`master.py`, `is_ai`). Tested: Claude Code. Codex, Gemini CLI
and Grok Build: set up from their documentation, not yet tested.
