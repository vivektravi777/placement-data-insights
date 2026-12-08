# Handoff: build skill-fixer F02, F03, F05 to F15

Status: OPEN, PARKED 2026-12-08 (P85): Vivek wound up the assignment with `SUBMISSION.md`. F03 part c+d, F15,
the fresh-thread verify and the INS0001 rerun are not done; resume from "Next 4" if the work restarts.
(Gate cleared 2026-12-08: INS0001 run complete, P79)
Written: 2026-12-08, from the output and master review thread; updated 2026-12-08 after batches 1 to 4 part 1 and the F03 data step (P79 to P84)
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

Build thread (P79 to P81, popup choices):

- Round 6 of INS0001: "F07 closes it". The run is complete; its handoff was deleted and its leftovers are below.
- F14: "Point at tests/master" (the not-prefilled test); "Keep, add header check"; "CHANGELOG line only" (no version bump).
- F05: "Person gives, tool suggests". F07: "Build the split". F06: "Yes, read counts only".
- Batch 3 (P82): F10 "Drop it"; F11 "Ask at its rerun" (no INS0001 row saved); F12 "new: prefix", "No, person only".
- Batch 4 (P83): F02 "<=10 rows per sheet", "Add seen_in column"; F03 group "Degree"; order "F02 now, then F03 here".
- After F02: "Commit now"; F03 scope "Core set" (~40 common UG/PG degrees, AICTE engineering branches, common
  non-engineering majors); proposal place "docs/f03-proposal/" (CSVs + short README, in git); "Hand off, fresh thread".
- F03 data (P84): Q1 BCA and MCA group "Arts and Science"; Q2 B.Arch and M.Arch "Design"; Q3 Ph.D "Other, any branch";
  Q4 engineering Diploma "Engineering"; Q5 BHMCT "Management"; Q6 "Rename, keep spelling" (Interior Design and
  Decoration becomes Interior Design); review "Approve official, check rest"; common-use rows "Approve all";
  then "Commit, then hand off".
- Each batch: "Commit, then ..." (he chose the commit each time). After batch 2: "Commit, then hand off".

## 3. Done

- [x] Output review: five column doubts answered (company_id, sector, two offers, employer_type, role_family).
- [x] Master review: all 21 lists checked; 17 kept as they are, 3 kept with a fix, 1 to remove.
- [x] Repo review: `samples/` kept; workspace folder removable in two parts.
- [x] F05 to F15 written in `docs/skill-fixer.md` with his words, the real cause (file and line) and the agreed fix.
- [x] Tests measured 2026-12-08: plain run 192 tests, 8 failures, 1 error; step-16 harness 192 OK.
- [x] Batch 1, F14 (commit 905a1eb): `tests/master/`; plain `python -m unittest discover -s tests` = 192 OK.
- [x] Batch 2, F05 F06 F07 = raw-data-cleanup 4.0.0 (D94). 195 tests OK. Demo compare in
      `skills/raw-data-cleanup-workspace/step-17/`: shared columns unchanged; only the intended differences.
- [x] Batch 3, F10 F11 F12 F13 = raw-data-cleanup 4.1.0 (D95). 200 tests OK. Demo compare in `step-18/`: upload
      identical; ops log differs only in two answer-format texts and the pay README line. Committed ea254d8.
- [x] Batch 4 part 1, F02 = raw-data-cleanup 4.2.0 (D96). 201 tests OK; upload identical; review_queue gains
      `seen_in`, sector rows gain their first file. Committed (see git log).
- [x] F03 part a+b, data (P84): `docs/f03-proposal/` = 40 degrees, 91 branches, 137 degree + 193 branch spellings,
      465 degree-branch pairs, README (sources, Q1-Q6 with his rulings). All rows `verified=yes`. Master untouched.

## 4. Next (in order)

0. [x] Gate cleared (P79): the INS0001 run is complete (`.handoffs/first-shared-run-ins0001.md`, round 6). Rule P60: fixes start only
   after the run is complete. Do not start batch 1 before he says the run is done.
1. [x] (P80, D93: 192 OK, not committed yet) Batch 1, F14: starter master in `tests/master/`; tests copy it. Done = `python -m unittest discover -s tests`
   gives 192 OK with no harness. Touches `tests/` only, not the skill.
2. [x] (P81, D94, 4.0.0: 195 OK, not committed yet) Batch 2, upload columns: F05 (`pay_lpa_2`, higher pay in median and bands), F06 (drop `employer_type` from the
   upload), F07 (first read the existing `run_summary` line "AI answers to confirm"; build only if it is not enough).
3. [x] (P82, D95, 4.1.0: 200 OK, commit ea254d8) Batch 3, master lists: F10 (test, then drop `program_group` from `branches.csv` if unused), F11 (remove the general
   row `computer engineering`; save INS0001's own answer first if its files use it), F12 (confirm before adding a new
   sector or role family), F13 (remove `settings.csv`, numbers become constants in code).
4. Batch 4: [x] F02 (4.2.0, D96). F03 (closed degree and branch lists): data first. Research UGC degrees and AICTE
   branches, propose standard lists + spellings + degree-branch link; he confirms; then judge code changes.
   The group source is settled: degree (P83). Scope: core set. Output: `docs/f03-proposal/` (standard degrees,
   standard branches, spellings, degree-branch link, README). Master untouched until he confirms. AI-researched
   values are proposals: he confirms each list. Mark each row's source (UGC / AICTE / common use).
   [x] Data confirmed (P84). NEXT = F03 part c: read the code (`scripts/master.py` lists and headers,
   `scripts/clean.py` `read_program`, `scripts/decide.py` degree/branch answers about line 300, `pipeline.py`
   `ask_program` line 288), and judge F03 "Final fix" steps 1, 3, 4, 5 (`docs/skill-fixer.md` F03) against the
   confirmed data. Show each code change with its cost; he rules each; build through skill-creator; tests in
   `tests/master/` too; demo compare; D-entry; CHANGELOG; then commit on his word (part d).
5. Batch 5, F15: delete `skills/raw-data-cleanup-workspace/` `skill-snapshot/` and `step-01` to `step-15`, then
   `step-16` once batch 1 is proven. Not recoverable: ask him before deleting.
6. After all batches: a fresh thread verifies (R5 step 5). Then rerun INS0001 (pass 1, since F11 adds a
   `computer engineering` branch question for it) so the upload has the new columns.

### Later: carried from `.handoffs/first-shared-run-ins0001.md` (run DONE, file deleted P79; in git history)

- S-3: noisy pair checks (look-alike company pairs). Run suggestion, not agreed.
- The dashboard (part 3).
- Submission: regroup the Part 1 issue list by type and into auto / flag / refuse; the four written answers.
- Three check-8 suspicions, never acted on: `23-24` in a pay column reads as a range; `600000 per month` reads as
  72 LPA; `12-2023` raises a range question before it is held.
- Claude's own details he can overturn: 200 LPA ceiling, 0.5 LPA floor (D44); a monthly unit wins over the 100000
  rule; an exact footer word is always held (D45); the tool stops on one institute ID with two names.
- Step-14 verify findings 2 to 5 (low, not approved): (2) a not-a-company employer shows sector Unknown in placements
  but blank in company_summary; (3) role / sector items say `suggested_by=ai` with no suggestion; (4) the AI refusal
  message on a confirm item is confusing, and an AI's reason stays in `companies.note` after a person verifies;
  (5) no test for step 1's no-change claim.
- `decide.py held --decision unknown` prints `SAVED ... -> (blank)`; the decision is right, only the message misleads.
- `undo` works only inside the run that made the answer.
- 8 sectors left Unknown because the name could not be verified; the raw data mixes real and made-up names (P72):
  never propose a sector, rename or merger for an unverified name.
- `Adhani Groups` is its own company (his ruling); never merge it into the Adani group.
- INS0001 AI-signed values: count given as 3,026 and 3,061 in the old file, never recounted.
- For Univariety: their own institute IDs? Official meaning of `(P)` and `(I+PPO)`? Does the upload accept text
  `Unknown` in a year column (F01 assumes yes)?
- Open for him: program group source for F03 (degree or branch), asked at the F03 data step. His question "which row
  showed 'Own startup' as Company?" was not found in that run.

Per batch: skill-creator (D78); `CHANGELOG.md` line; D-entry; tests rerun and reported; demo outputs compared on
`samples/`; stop for his OK.

## 5. Files touched

P84: `docs/f03-proposal/` (new, 6 files), `docs/prompts.md` (P84), this file: committed together on his word.


| File | Committed? |
|---|---|
| `docs/skill-fixer.md` (F05 to F15, notes, one correction) | No: Claude commits on his word |
| `.handoffs/skill-fixes-f02-f15.md` (this file) | No: same commit |

No code, skill file, master list or setup was changed in the review thread.

## 6. Open questions for him

- F05: when the file does not say which pay belongs to which company, Claude proposed "in the order written". Not ruled.
- [answered P79] F07 closes round 6: popup "F07 closes it (Recommended)".
- F12: how a person confirms a new sector (Claude proposed a `new:` prefix), and whether the AI may add a new
  sector or role family at all.
- F06: why his `alumni_clean` showed many `Unknown`. The output workbook was never opened in the review.
- F09 (re-upload list after a merge): parked until a second institute.
- F08: does Univariety's platform accept extra columns, and how does it identify a company? A question for Univariety.

## 7. Do NOT assume

- F03 data: the proposal CSVs are in a NEW 5-file layout (degrees with no spellings, separate alias lists, link list).
  Today's master and code still use the old 2-file layout (`degrees.csv` = alias,degree,level,group). Mapping one to
  the other is part c, not done.
- The proposal's spellings were made by rule (dots, spaces, spaced initials, "and" dropped, "engg"), not read from a
  source. Spellings `me`, `bed`, `med`, `march`, `ms` and short codes (`cse`, `hr`, `iot`) were left out on purpose.
- The build script that made the CSVs was in the session scratchpad and is not kept. Edit the CSVs directly.
- Not read: the 2026 fifth UGC amendment (33 new degrees); AICTE's 2023-24 course-name appendix (2019-20 used).
- Q6 renames an INS0001 branch value (Interior Design and Decoration -> Interior Design): its rerun output changes there.
- `docs/f03-proposal/` holds only general rows. INS0001's own branch spellings (`ee`, `comp`, ...) stay per institute
  and must move over at build time.

- Tests now run plainly (`python -m unittest discover -s tests`); the step-16 harness is no longer needed. A change to
  a master list's columns must be made in `tests/master/` too (a test checks the headings).
- INS0001's delivered upload still has the 3.5.x columns (no `pay_lpa_2`, still `employer_type`). It is rerun only
  after all batches (Next 6), and only when Vivek calls the skill.
- Seniority has no "AI estimate" line of its own (his ruling named sectors and roles); it stays in the count line.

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
