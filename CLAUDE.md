# Placement data clean-up: raw institute files to clean, upload-ready data

## Role

Claude is Vivek's build partner. Vivek owns requirements and decisions; Claude works out
how. Work one part at a time and stop for his OK before moving on. When unsure, ask.

## Problem

Institutes send raw placement files. Univariety's ops team spends manual effort making
them usable, and will soon do this for 40 institutes with little supervision. The end goal
is clean data that shows top recruiters, roles, sectors, salary bands, and untapped
companies where alumni work.

## Files (kept outside this repo, confidential, never committed)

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
- One placement row = one placed student. Identical rows are kept unless the ops person chooses
  keep one in the tool's summary question (D98).
- One UUID = one alumnus.
- Claude may run `decide.py` signed with Vivek's name only for answers he chose himself in the
  conversation (popup or his words), on his instruction, logged as run by Claude on his order
  (D89). Claude never signs its own answer with a person's name.
- The skill never decides on its own: the AI researches and proposes, a person decides. The
  AI may sign only sector, role and seniority, under its own name, saved unverified until a
  person confirms. Founder titles are a fixed master rule (role family Founder).
- The skill is the only tool: `skills/raw-data-cleanup/` holds its instructions, scripts and
  master lists, and points at nothing outside itself. Outputs go to
  `output/<Institute Name>/` next to the input files (two workbooks; working files in
  `work/<run_id>/`), never inside the skill.
- `skills/raw-data-cleanup/master/` is the one master, in git, real names included (D68): the
  skill pulls before a run and commits it after a sitting. A private trial copy is used only
  when the person asks. The earlier private master comes back only as
  suggestions (`--suggest-from`).
- Skill changes go through skill-creator (D78).
- Change control: the skill never changes itself. A problem with the tool goes to the
  `suggestions` sheet; a change is made only after Vivek's yes to that one item, adds a line
  to the skill's `CHANGELOG.md`, and the tests are rerun and reported before he pushes.
- One graduating year in two files or sheets: the tool stops and the person picks keep both,
  keep one, or merge (a record in both counts once; repeats inside one source are kept).
- Every pay ends in LPA. 100000 or more is rupees per year (fixed rule, no question); a smaller
  number with no unit is asked.
- A sheet of student counts: the ops person picks each time, leave out or expand into rows.
- Full rulings: `docs/design.md` sections 14, 15, 17, 20; `docs/decisions.md` D68 to D80.
- Proof with real values stays in `private/` (ignored). Anything in `docs/` is masked.
- Ops deliverables are Markdown.

## Working rules

- Never modify the raw input files. Never commit a raw file, `private/` or any `output` folder.
- Claude never runs the tool on real files on its own. Tests and demos use `samples/` only.
  A real run happens only when Vivek calls the skill and gives the file paths.
- No real company, person, or institute values in committed files, except the skill's
  `master/` lists (D68). Tests, samples and `docs/` stay masked.
- Log every prompt verbatim in `docs/prompts.md` (local only, git-ignored); key decisions in
  `docs/decisions.md`.
- Vivek commits; do not commit unless he asks.

## Folder map

| Folder | Holds |
|---|---|
| `skills/raw-data-cleanup/` | The skill: `SKILL.md`, `CHANGELOG.md`, `references/`, `scripts/` (the tool), `master/` (20 lists) |
| `skills/raw-data-cleanup-workspace/` | Skill-creator snapshots, compares and eval runs per fix step (ignored) |
| `.handoffs/` | One handoff file per task between threads |
| `.claude/` | Pointer that makes `/raw-data-cleanup` available here; `settings.json` asks before edits to the skill |
| `.agents/` | The same pointer for Codex; `AGENTS.md` is the Codex copy of `CLAUDE.md` and must say the same |
| `GEMINI.md` | Gemini CLI's rules file: points to `AGENTS.md` (Gemini also finds the skill through `.agents/`). Grok Build reads `.claude/` |
| `tests/` | Tests (run against the skill's scripts) and the sample builder |
| `samples/` | Made-up input files; `samples/demo_output/` is ignored |
| `docs/` | Design, output structure, prompt log, decisions |
| `case-study/` | Part 1 evidence, not part of the tool: audit script, its settings, masked issue list |
| `dashboard/` | Insights dashboard (later part) |
| `private/` | Part 1 full issue list with real values (ignored) |
