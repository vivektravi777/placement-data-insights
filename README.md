# Placement Data -> Insights

Univariety APM take-home assignment.

## Goal

Turn messy institute placement files into clean, trustworthy insights: top recruiters,
roles, sectors, salary bands, and untapped companies where alumni work. The clean-up must
be repeatable by an ops team across 40 institutes with little supervision.

## Status

Part 1 (data audit) done. Cleaning, dashboard, and ops skill not started.

## How to run the audit

Needs Python 3.10+ only. No packages to install.

```
python src/audit.py --placement data/raw/<placement>.xlsx --alumni data/raw/<alumni>.csv
```

Writes:

- `output/issues_full.md` - issue list with real examples. Private; not committed.
- `docs/issue_list.md` - same issues with masked examples. Safe to share.

The script only reads the input files. It never changes them.

## Confirmed assumptions

- Alumni `Batch` = graduation year.
- Placement sheet "2022-23" = graduating year 2023.
- No shared student ID: comparison only at company / branch / year level.
- All alumni kept; `program_group` (Engineering / Other) separates them.
- Pay is in LPA on all sheets (assumed; stated on one sheet only).

## Folders

| Folder | Holds |
|---|---|
| `data/raw/` | Original files (not committed) |
| `docs/` | Prompt log, decisions, issue list |
| `schema/` | Column aliases |
| `src/` | Scripts |
| `skill/` | Ops skill (TBD) |
| `dashboard/` | Dashboard (TBD) |
| `output/` | Generated files with real values (not committed) |
