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
- Keep all alumni programs; add `program_group` (Engineering / Other). Only engineering
  graduates are used for branch comparisons.

## Vivek's rulings

- `B.Tech EE` in 2019-20 = Electrical Engineering.
- Pay is LPA (lakhs per year) on all five sheets. Recorded as an assumption.
- Identical placement rows are separate offers. Never delete repeats automatically.
- One UUID = one alumnus.
- Proof with real values stays in `output/` (ignored). Anything in `docs/` is masked.
- Ops deliverables are Markdown.

## Working rules

- Never modify files in `data/raw/`. Never commit `data/raw/` or `output/`.
- No real company, person, or institute values in committed files.
- Log every prompt verbatim in `docs/prompts.md`; key decisions in `docs/decisions.md`.
- Vivek commits; do not commit unless he asks.

## Folder map

| Folder | Holds |
|---|---|
| `data/raw/` | Original files (ignored) |
| `docs/` | Prompt log, decisions, issue list |
| `schema/` | Column aliases and, later, target schema |
| `src/` | Scripts (`audit.py` = the repeatable data check) |
| `skill/` | Ops skill (later part) |
| `dashboard/` | Insights dashboard (later part) |
| `output/` | Generated files with real values (ignored) |
