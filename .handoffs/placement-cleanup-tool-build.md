# Handoff: placement clean-up tool build

Status: OPEN
Written: 2026-12-06
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety` (GitHub: `vivektravi777/placement-data-insights`, private, branch `master`)

## 1. Goal

Build the placement clean-up tool as a skill (two passes, review sitting, two workbooks) exactly as specified in `docs/design.md` version 2, without touching the real raw files.

## 2. His rulings this thread, in his own words

Read these before anything else. Full verbatim prompts: `docs/prompts.md` P01-P34.

- "I own the requirements and decisions; you figure out how to do it. Work one part at a time and check with me before moving on."
- "Anything you're unsure about, ask me. Don't assume." / "Ask me before you decide it."
- "the input data, the raw data and output data we don't want to make upload to Git ... this repo will consider tool."
- "Now we will keep this decisions/issues prompter in the repo ... once it is all ready, we will take it out, so there should be no dependency with this repo at last."
- Master lists: "we need to keep a master repo ... If the confidence is less, it will ask."
- Branches: "It adds an institute column to the branches master and keeps one shared file. Lookup checks the institute's own row first, then falls back to the global row. Ambiguous or unknown codes get flagged, never guessed ... AI can suggest a meaning, but only a person can approve it."
- "Assumption: each placement row is one placed student, so we report 'students placed'."
- Sheet year: "each sheet has 2 years. For example, 2020 and 2021. So that the graduation year, the batch year is 2021."
- Stayed vs moved: "for any batch under 30 records show the count and 'too few to read' instead of a percentage. 2024 shows 'no alumni yet'."
- "Hold only rows that can't be trusted (missing company, unreadable pay, two companies in one cell, out-of-scope rows). A row missing only an AI-suggested sector or role stays in the clean data with that field blank and a reason."
- "Salary bands live in master/salary_bands.csv: <4, 4-6, 6-10, 10-20, 20+ LPA."
- "Seniority: Entry / Mid / Senior / Leadership from designation keywords; blank if unclear."
- "Two workbooks per run (same run_id on both)": ops log (README, run_summary, held_rows, review_queue, change_log, audit) and upload (placements_clean, alumni_clean, company_summary, batch_summary). "Nothing else goes in it."
- "Pass 1 makes only the ops log workbook ... Pass 2 makes the upload workbook only if nothing is pending. If anything is pending, stop and list it."
- "A column stays only if the upload or one of the 13 insights needs it." "Every row in the upload workbook is settled, so no status column."
- "'(I)' can mean India ... so never read '(I)' alone as internship. Unclear tags go to review_queue."
- "The skill never decides on its own. When nothing is pending, it offers to run pass 2."
- "Never use a plain row counter that changes between runs."
- "Don't process the current raw files ... while building. No outputs from them, and no cleaned copies." "Don't pre-fill master/ with answers taken from the real files." "I'll do the first real run myself and review the output."
- Founders: "Founder, CEO, co-founder, and business: these keywords are considered as an owner of the business ... business analyst job title, employee title ... need the ai reasoning to take the call here ... If there is complete ambiguity ... ask that operation agent in the sitting." "Maybe later, the ops team will update."
- Institutes: "University ID and university name both will be there. If they are telling the university name also, it should have to pick it ... If it is completely ambiguous, then only it will ask for the ID."
- Popup choices (his clicks): finer program groups (Engineering, Management, Design, Arts and Science, Other); recruiter window 2 years; master files CSV; strict auto-apply (exact known spelling only); review sheet for seeding; company name and sector once in `company_summary`; keep the three flags; group sector and role items in the sitting; generated `company_id`; plain titles blank unless listed; Engineering alumni only in `batch_summary`; no fake sample data shipped for users (made-up files for tests are allowed, P16).
- Shared master (P32): "whenever any files are running, if anything new is landing, it should be updated properly in the master ... Next time, if any new files are running, these same companies will not be a blocker ... Any other team members also using it, if they are cloning the repo, should have to get the latest update from the repo." Popup: shared in git, but this submission's own run uses `--master output/master` so no real name is committed.
- Pay (P32): "if there is 8 lakh, there is an 800000 sort of format, so it should be considered as 8 lakh. Standard structuring is required." Popup: fixed rule, 100000 or more = rupees per year, no question; smaller values held or asked.
- Counts sheet (P34): "Ops person picks each time" (leave out, or expand into rows).
- Popup clicks (P32-P33): remove all six seed headings; "&" vs "and" is asked; skill renamed `raw-data-cleanup`.
- MVP (P29): one repo for ops and builders; ops use only the skill.

## 3. Done

- [x] Part 1 audit: `src/audit.py` (read-only, standard Python), 38 issues. Public masked list `docs/issue_list.md`; private `output/issues_full.md`.
- [x] Repo created and Part 1 pushed (2 commits).
- [x] Assignment brief read (`Downloads\APM_Assignment_Task_Placement_Insights.pdf`).
- [x] Design version 2: `docs/design.md`. All nine doubts ruled (section 15).
- [x] Column-level structure: `docs/output_structure.md` (made-up examples).
- [x] Prompt log to P21; decisions log `docs/decisions.md` (D01-D13, Part 1 only).
- [x] P23/P24: layout stage designed and ruled (`docs/design.md` sections 16, 17).
- [x] P25: go given. Build steps 1-11 done: `master/` general lists, `src/` tool, `skill/SKILL.md` (`row-data-cleanup`, P26), `tests/` (made-up samples), README. Founder rule changed (CEO alone is not a founder).
- [x] End-to-end demo on made-up samples: `output/demo/` (ignored). Never run on `data/raw/`.
- [x] Decisions D14-D29 written. Build details beyond the rulings: `docs/design.md` section 18 (29 rows).
- [x] Three independent checks by fresh agents (14, 12 and 8 defects). All but the limits in design section 18 rows 28, 29, 34, 35 are fixed, with tests (66 tests pass). `decide.py undo` added.
- [x] P31-P34: six open items ruled and built (D33-D41). 72 tests pass.
- [x] Fourth independent check (fresh agent) on the post-third-check fixes plus the P32-P34 changes. Record ID uniqueness, held-row year, pay marks, "&" vs "and", shared master, rename: not broken. It CONFIRMED 14 defects, listed in section 4. None is fixed yet.
- [x] P35: all 14 defects of the fourth check fixed (D42-D45). Three more fresh-agent checks on the fixes: checks 5 and 6 found further gaps (mostly old pay-reading bugs), all fixed; the pay reader now accepts one shape and holds the rest (design 18 rows 40-54). 89 tests pass. `output/demo/` rebuilt from made-up samples.

## 4. Next (in order)

- [ ] Check 7 (fresh agent) is back. NOT fixed, waiting for his say (P36):
  1. Pay, wrong number reaches the output (`src/clean.py` `PAY_SHAPE`, unit words): `1 year` reads as 1 LPA, `1-2 year` with a range rule as 2; `6 -` and `6 - LPA` as 6; `12-2023` with rule `lower` as 12; `6a`, `6 p` as 6.
  2. Pay, held only because of the 0.5 LPA floor: `Rs 6.5 per annum` under an LPA column, `6 month`, `10 a.m.`, `6.50,000`.
  3. Pay: a numeric cell holding NaN crashes (`ValueError`, `src/clean.py` near the final `int(lpa)`).
  4. Pay, ordinary spellings held (over-cautious, not wrong): `CTC 6.5 LPA`, `Rs 6-8 LPA`, `6 LPA - 8 LPA`.
  5. Heading join (`src/layout.py` `find_tables`): "Company" merged over 2 columns + "Offer", then a text-only row `Stream | Pune | NA`, is still joined silently as heading rows 1-2.
  6. Heading-row answers: hold (91 strings tried).
- [ ] Vivek does the first real run himself: `/raw-data-cleanup`, as a run that must not be shared (`--master output/master`). Pass 1 first. Do not trust the upload until check 7 is settled.
- [ ] Fixes after the real run: only for issues he finds in the output, and only on his say. Nothing silent.
- [ ] His call: should a typed pay keep the 200 / 0.5 LPA limits? Today `pay=99999` is saved as 99999 LPA (design 18 row 54).
- [ ] Claude's own details he can overturn: 200 LPA ceiling, 0.5 LPA floor (D44), monthly unit wins over the 100000 rule, exact footer word always held (D45), tool stops on one institute ID with two names.
- [ ] Vivek reviews the demo workbooks (`output/demo/`) and design section 18.
- [x] P37: everything up to check 7's report is committed and pushed (his call). Later work: commit only when he asks.
- [ ] Later, for the submission: regroup the Part 1 issue list by type and into auto / flag / refuse, as the brief asks; the four written answers; the dashboard.

## 5. Files touched

| File | State |
|---|---|
| Tool (`src/`), `tests/`, `master/` general lists, `skill/`, `.claude/skills/raw-data-cleanup/`, docs, `case-study/`, this handoff | Committed and pushed in the P37 commit |
| `data/raw/*` (2 raw files), `output/*` (demo run, his real runs, `output/master`) | Git-ignored, local only |

## 6. Open questions for him

- Should a typed pay keep the pay limits (section 4)?
- For Univariety (not him): do they have their own institute IDs? What do `(P)` and `(I+PPO)` mean officially?

## 7. Do NOT assume

- Do NOT run the pipeline on `data/raw/*`. Tests use made-up files only. He does the first real run.
- Do NOT seed `master/` from the real data. `B.Tech EE = Electrical Engineering` was his ruling in P06 but must NOT be pre-filled; it has to come up in his first run.
- `schema/audit_config.json` and `CLAUDE.md` were cleaned of institute-specific rulings in build step 1.
- `xlrd` is installed on this machine (P24 ruling). There is no Excel here, so the workbooks were checked with a second reader (openpyxl), not opened in Excel.
- `output/output_structure.md` is superseded (old single-workbook design, real sample rows). Use `docs/output_structure.md`.
- The audit's founder count (199) is wrong: it matched "owner" anywhere. Known and logged; do not reuse it.
- "Damaged characters" in company names was a false alarm (terminal display). There are none.
- The untapped-company number from the audit is an upper limit, not a result.
- Standard Python only (no pandas, no openpyxl) was Claude's decision (D03), not his ruling. If the Excel writer gets painful, ask him before adding a package.
- The founder rule is the one place the AI may decide without a person; every other ambiguous value goes to the sitting.
- Caveman mode and his R1 rule (written context + popup for every decision) apply in the new thread too.
