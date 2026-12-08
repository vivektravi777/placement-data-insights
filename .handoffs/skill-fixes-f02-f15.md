# Handoff: build skill-fixer F02, F03, F05 to F15

Status: OPEN (waiting: starts after the INS0001 run is complete)
Written: 2026-12-08, from the output and master review thread
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety`, branch `master`
Full detail of every fix: `docs/skill-fixer.md` (F05 to F15 written in that thread). This file is masked.

## 1. Goal

Build the agreed fixes in `docs/skill-fixer.md` through skill-creator, one batch at a time, with tests rerun and
reported after each batch and Vivek's OK before the next.

## 2. His rulings this thread (his words, or the popup choice he clicked)

- Purpose of the thread: "We should not edit any code or any setup right now ... the purpose of this task is just
  to review that entire structure and understand get better about that tool."
- Where the rulings live: "There is a file called Skill Fix in the docs. Can we combine with that Skill Fix?"
  Then "Write F05-F09 now".
- Prompt log: "Do not log". This thread is not in `docs/prompts.md` or `docs/decisions.md`; `docs/skill-fixer.md`
  is the only record. The D-entries each fix needs are written at build time.
- F05 second pay: "Add pay_lpa_2". Which pay counts: "Higher pay".
- F06: "Drop from upload" (`employer_type` leaves `alumni_clean`, stays in the master).
- F07 AI-signed values: "Leave as is, label it". Label place: "In the workbook run_summary".
- F08 `company_id`: "Let's keep that company ID right now. We'll remove it later if it's required."
- F10: "Log as candidate". F11: "Log it for removal".
- F12: "Log: ask before adding". F13 `settings.csv`: "Log for removal" (Claude recommended keep).
- Unread master columns and the founder list leftover: "Leave them" / "Leave it".
- F14: "Clean master in tests/". F15 workspace: "Not now, keep logged".
- Timing: "Finish the run first". Order: "Yes, this order". Thread: "Handoff, then fresh thread".
- Commit of this review: "Claude commits on my word".

## 3. Done

- [x] Output review: five column doubts answered (company_id, sector, two offers, employer_type, role_family).
- [x] Master review: all 21 lists checked; 17 kept as they are, 3 kept with a fix, 1 to remove.
- [x] Repo review: `samples/` kept; workspace folder removable in two parts.
- [x] F05 to F15 written in `docs/skill-fixer.md` with his words, the real cause (file and line) and the agreed fix.
- [x] Tests measured 2026-12-08: plain run 192 tests, 8 failures, 1 error; step-16 harness 192 OK.

## 4. Next (in order)

0. Gate: the INS0001 run is complete (`.handoffs/first-shared-run-ins0001.md`, round 6). Rule P60: fixes start only
   after the run is complete. Do not start batch 1 before he says the run is done.
1. Batch 1, F14: starter master in `tests/master/`; tests copy it. Done = `python -m unittest discover -s tests`
   gives 192 OK with no harness. Touches `tests/` only, not the skill.
2. Batch 2, upload columns: F05 (`pay_lpa_2`, higher pay in median and bands), F06 (drop `employer_type` from the
   upload), F07 (first read the existing `run_summary` line "AI answers to confirm"; build only if it is not enough).
3. Batch 3, master lists: F10 (test, then drop `program_group` from `branches.csv` if unused), F11 (remove the general
   row `computer engineering`; save INS0001's own answer first if its files use it), F12 (confirm before adding a new
   sector or role family), F13 (remove `settings.csv`, numbers become constants in code).
4. Batch 4: F02 (source file and sheet on every question), F03 (closed degree and branch lists).
5. Batch 5, F15: delete `skills/raw-data-cleanup-workspace/` `skill-snapshot/` and `step-01` to `step-15`, then
   `step-16` once batch 1 is proven. Not recoverable: ask him before deleting.
6. After all batches: a fresh thread verifies (R5 step 5). Then rerun INS0001 pass 2 so the upload has the new columns.

Per batch: skill-creator (D78); `CHANGELOG.md` line; D-entry; tests rerun and reported; demo outputs compared on
`samples/`; stop for his OK.

## 5. Files touched

| File | Committed? |
|---|---|
| `docs/skill-fixer.md` (F05 to F15, notes, one correction) | No: Claude commits on his word |
| `.handoffs/skill-fixes-f02-f15.md` (this file) | No: same commit |

No code, skill file, master list or setup was changed in the review thread.

## 6. Open questions for him

- F05: when the file does not say which pay belongs to which company, Claude proposed "in the order written". Not ruled.
- F07 against round 6: he ruled "leave as is, label it" for the AI-signed values. The INS0001 handoff's round 6 is
  "confirm the AI-signed values (3,026), or decide who in ops does it". Does his F07 ruling close round 6, or does
  round 6 still run?
- F12: how a person confirms a new sector (Claude proposed a `new:` prefix), and whether the AI may add a new
  sector or role family at all.
- F06: why his `alumni_clean` showed many `Unknown`. The output workbook was never opened in the review.
- F09 (re-upload list after a merge): parked until a second institute.
- F08: does Univariety's platform accept extra columns, and how does it identify a company? A question for Univariety.

## 7. Do NOT assume

- The INS0001 handoff's "Next 1" (his review of the output workbooks, P78) was done in this thread. That file was not
  updated; tick it there when the run handoff is next touched.
- That handoff says "7 failures and 1 error"; measured 2026-12-08 it is 8 failures and 1 error. Same cause (F14).
- Every "if removed" claim in the review came from reading code. Only the test counts were run.
- F07 may end as DROPPED: `run_summary` already has an "AI answers to confirm" line. Claude first proposed the label
  without checking that; read the line on a real run before building anything.
- F13 goes against Claude's recommendation. He accepted the cost: tuning a number later is a code change.
- F13 touches `CLAUDE.md` and `AGENTS.md` ("21 lists" becomes 20). The two must stay the same.
- `step-16` in the workspace is the only clean copy of the pre-run master outside git history. Do not delete it before
  batch 1 is built and proven.
- The skill-fixer note on "an institute file with its own company code column" was corrected once: the person is asked
  through the unknown-heading question, not the "two columns for one field" question.
