# Univariety APM assignment: Placement Data -> Insights

## Role

Claude is Vivek's build partner. Vivek owns requirements and decisions; Claude works out
how. Work one part at a time and stop for his OK before moving on. When unsure, ask.

## Problem

Institutes send raw placement files. Univariety's ops team spends manual effort making
them usable, and will soon do this for 40 institutes with little supervision. The end goal
is clean data that shows top recruiters, roles, sectors, salary bands, and untapped
companies where alumni work.

## Files (in `data/raw/`, confidential, never committed)

- `Task_A_Raw_Placement_Data_5_Years.xlsx` - 5 sheets (2019-20 to 2023-24), one row per
  offer, B.Tech only.
- `Task_A_Alumni_Data.csv` - UUID, Program Name, Batch, Current Company, Current Designation.

## Confirmed by Univariety

- Alumni `Batch` = graduation year.
- Placement sheet "2022-23" = graduating year 2023 (the later year).
- No shared student ID. Never match people across files; compare only at
  company / branch / year level.
- Keep all alumni programs; add `program_group` (Engineering, Management, Design, Arts and
  Science, Other). Only engineering graduates are used for branch comparisons.

## Vivek's rulings

- The repo is the tool. Nothing in `master/` is pre-filled from any institute's data;
  institute-specific answers (for example what `B.Tech EE` means, or a sheet's pay unit)
  come up in that institute's review sitting and are saved there.
- One placement row = one placed student. Identical rows are kept, never removed.
- One UUID = one alumnus.
- The skill never decides on its own. The only exception is a clear founder title.
- The skill is the only tool: `skills/raw-data-cleanup/` holds its instructions, scripts and
  master lists, and points at nothing outside itself. Outputs go to an `output` folder next
  to the input files, never inside the skill.
- `skills/raw-data-cleanup/master/` is the team's shared memory in git: the skill pulls before
  a run and commits it after a sitting. The run on this assignment's files is a private run
  (`--master "<input folder>/output/master"`), so nothing from them reaches the repo.
- Change control: the skill never changes itself. A problem with the tool goes to the
  `suggestions` sheet; a change is made only after Vivek's yes to that one item, adds a line
  to the skill's `CHANGELOG.md`, and the tests are rerun and reported before he pushes.
- One graduating year in two files or sheets: the tool stops and the person picks keep both,
  keep one, or merge (a record in both counts once; repeats inside one source are kept).
- Every pay ends in LPA. 100000 or more is rupees per year (fixed rule, no question); a smaller
  number with no unit is asked.
- A sheet of student counts: the ops person picks each time, leave out or expand into rows.
- Full rulings: `docs/design.md` sections 14, 15, 17.
- Proof with real values stays in `private/` (ignored). Anything in `docs/` is masked.
- Ops deliverables are Markdown.

## Working rules

- Never modify files in `data/raw/`. Never commit `data/raw/`, `private/` or any `output` folder.
- Claude never runs the tool on `data/raw/`. Tests and demos use `samples/` only.
  Vivek does the real runs.
- No real company, person, or institute values in committed files.
- Log every prompt verbatim in `docs/prompts.md`; key decisions in `docs/decisions.md`.
- Vivek commits; do not commit unless he asks.

## Folder map

| Folder | Holds |
|---|---|
| `skills/raw-data-cleanup/` | The skill: `SKILL.md`, `CHANGELOG.md`, `references/`, `scripts/` (the tool), `master/` (18 lists) |
| `.claude/` | Pointer that makes `/raw-data-cleanup` available here; `settings.json` asks before edits to the skill |
| `tests/` | Tests (run against the skill's scripts) and the sample builder |
| `samples/` | Made-up input files; `samples/demo_output/` is ignored |
| `docs/` | Design, output structure, prompt log, decisions |
| `audit/` | Part 1 audit script and its settings |
| `case-study/` | Masked issue list from this assignment's data |
| `dashboard/` | Insights dashboard (later part) |
| `data/raw/` | Original files and their run outputs (ignored) |
| `private/` | Part 1 full issue list with real values (ignored) |
