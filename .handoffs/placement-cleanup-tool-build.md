# Handoff: placement clean-up tool build

Status: OPEN
Written: 2026-12-06
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety` (GitHub: `vivektravi777/placement-data-insights`, private, branch `master`)

## 1. Goal

Build the placement clean-up tool as a skill (two passes, review sitting, two workbooks) exactly as specified in `docs/design.md` version 2, without touching the real raw files.

## 2. His rulings this thread, in his own words

Read these before anything else. Full verbatim prompts: `docs/prompts.md` P01-P21.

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

## 3. Done

- [x] Part 1 audit: `src/audit.py` (read-only, standard Python), 38 issues. Public masked list `docs/issue_list.md`; private `output/issues_full.md`.
- [x] Repo created and Part 1 pushed (2 commits).
- [x] Assignment brief read (`Downloads\APM_Assignment_Task_Placement_Insights.pdf`).
- [x] Design version 2: `docs/design.md`. All nine doubts ruled (section 15).
- [x] Column-level structure: `docs/output_structure.md` (made-up examples).
- [x] Prompt log to P21; decisions log `docs/decisions.md` (D01-D13, Part 1 only).

## 4. Next (in order)

- [ ] **Get his explicit "go" to build.** He was asked "Do I have your go to build?" and answered with this handoff request. No go was given.
- [ ] Build steps 1-10 in `docs/design.md` section 13: restructure repo and `master/` general lists; Excel reader/writer; made-up samples in `tests/samples/`; master access and IDs; pass 1; decision recorder; pass 2; `skill/SKILL.md`; tests; fresh-agent verification and run note.
- [ ] Stop after each part and check with him.
- [ ] Add D14+ to `docs/decisions.md` for the design-phase decisions (not yet written there).
- [ ] Tell him how to run the skill. He does the first real run.
- [ ] Later, for the submission: regroup the Part 1 issue list by type (structural, row-level, company-name, formatting) and into auto / flag / refuse, as the brief asks; the four written answers.

## 5. Files touched

| File | State |
|---|---|
| `.gitignore`, `CLAUDE.md`, `README.md`, `src/audit.py`, `schema/audit_config.json`, `docs/issue_list.md`, `docs/decisions.md` | Committed and pushed |
| `docs/design.md`, `docs/output_structure.md`, `docs/prompts.md` (P09-P21), this handoff | Committed locally in the handoff commit; NOT pushed |
| `data/raw/*` (2 raw files), `output/issues_full.md`, `output/output_structure.md` (superseded) | Git-ignored, local only |

## 6. Open questions for him

- Go to build?
- Push the handoff commit to GitHub, or keep local?
- For Univariety (not him): do they have their own institute IDs? What do `(P)` and `(I+PPO)` mean officially?

## 7. Do NOT assume

- Do NOT run the pipeline on `data/raw/*`. Tests use made-up files only. He does the first real run.
- Do NOT seed `master/` from the real data. `B.Tech EE = Electrical Engineering` was his ruling in P06 but must NOT be pre-filled; it has to come up in his first run.
- `schema/audit_config.json` and `CLAUDE.md` still contain institute-specific rulings (EE, LPA, assumptions). They are stale against P16 and are to be cleaned in build step 1, not trusted.
- `CLAUDE.md` says "identical rows are separate offers" and program groups "Engineering / Other". Both are superseded: one row = one placed student; five program groups.
- `output/output_structure.md` is superseded (old single-workbook design, real sample rows). Use `docs/output_structure.md`.
- The audit's founder count (199) is wrong: it matched "owner" anywhere. Known and logged; do not reuse it.
- "Damaged characters" in company names was a false alarm (terminal display). There are none.
- The untapped-company number from the audit is an upper limit, not a result.
- Standard Python only (no pandas, no openpyxl) was Claude's decision (D03), not his ruling. If the Excel writer gets painful, ask him before adding a package.
- The founder rule is the one place the AI may decide without a person; every other ambiguous value goes to the sitting.
- Caveman mode and his R1 rule (written context + popup for every decision) apply in the new thread too.
