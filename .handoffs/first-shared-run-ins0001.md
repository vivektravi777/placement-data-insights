# Handoff: first shared run, institute INS0001

Status: OPEN
Written: 2026-12-07, updated 2026-12-08 (F04 built; pairs merged; names cleaned; master committed; the two
older handoffs closed and their leftovers carried in here, P78)
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety`, branch `master`
Real paths, run folder and names: `private/jcet_run_paths.md` (git-ignored). This file is masked.

## 1. Goal

Build skill-fixer F04 (one company split under its initials, an older name or spaced initials), merge the
3 split pairs of run INS0001 through the tool, show Vivek the company-combining report, rerun pass 1 and
pass 2, report, commit master.

## 2. His rulings this thread (his words)

- Earlier rulings of this run (intake, EE / ECE, brackets, group companies "Mix", "C. Split", D84 to D86):
  see the previous version of this file in git history and `docs/prompts.md` P65.
- Fixer list: "Closed + add F04". The list is F01 to F04; after these, the skill is frozen (P60).
- F04 detection: "C. Rules + AI review". Renamed / merged firm: "Roll up to current name".
  Repair: "Merge answer in tool". Final name of a merged company: "Full company name".
- Report: "which all companies did you merge? What is the final company name? Give a report also at the
  end for my review, so I can just validate how you combined the company names in a table format. If
  anything is wrong, I can correct it." Scope: "All combining this run" (spellings approved as the same,
  group roll-ups, F04 merges). Merges go to master (D68) only through answers he can correct.
- Order: "F01, run, then F04" (after he asked "did we devated from that task or not?").
- Held rows: only a person signs. He ran the 25-row `unknown` command himself (P67).
- Released rows: `PGDM Full Time` branch Unknown; `PGDM` no branch Unknown; `Adhani Groups` = "New company"
  (not the Adani group); `worley india` = same as Worley.

- P75 (his words, masked): "Keep the parent roll-ups as they are ... log as an assumption that companies are counted at
  parent level, with a unit-level split left as a future master-rule change. Also log the takeover mappings ... as an
  assumption. Clean every final company name to one Title Case style with no Pvt Ltd or stray punctuation, and fix typos
  ... then commit the master". Rename list: "Apply all 373". (D90, D91, D92.)

## 3. Done

- [x] F01 built: skill 3.4.0, D87, CHANGELOG, SKILL.md, `references/answers.md`, `docs/design.md`; 183 tests pass
      (run on the committed master via `skills/raw-data-cleanup-workspace/step-15/run_tests.py`); demo outputs
      unchanged except held-row help text. `docs/skill-fixer.md` F01 = FIXED.
- [x] F04 logged in `docs/skill-fixer.md` (FIX AGREED, 6 points + 5a); real pairs in `private/skill-fixer-evidence.md`.
- [x] Pass 1 rerun; 25 rows answered unknown by Vivek; 32 new items (4 by Vivek, 29 signed by Claude, D85); Pending 0.
- [x] Pass 2: placements 4,002 / 4,004 out, alumni 2,154 / 2,155 out, every line OK. batch_summary has an
      `Unknown` line (25 alumni). AI answers to confirm: 3,061.
- [x] Run suggestions: S-1 `applied` (as F01); S-2 `open`, noted as F04.
- [x] Committed (two commits, not pushed): F01 tool change; master + logs + this file.
- [x] F04 built: skill 3.5.0, D88, P68. New `master/company_pairs.csv` (21 lists), `company_pair` question, `pipeline.py pairs`
      (AI pairs), merge / different answers with undo, ops log sheet `company_combining`. 191 tests pass (step-16 harness);
      demo uploads unchanged; skill-creator eval step-16 iteration-1: new 10/10, old 7/10. Committed.

- [x] Pass 1 rerun with F04: 49 rule pairs + 37 AI pairs answered by Vivek (D89: Claude ran his answers); bug fixed as
      3.5.1 (committed with the first 11 answers). S-3 logged (look-alike noise).
- [x] Pass 2: every line OK; placements 4,002, alumni 2,154, companies 1,656. Combining report
      `private/company_combining_ins0001.md` (357 lines). S-2 `applied`.
- [x] D90 parent-level and D91 takeover assumptions logged; run suggestion S-4 (future unit-level split).
- [x] 373 master names cleaned (D92), list approved by Vivek; pass 2 rerun (OK); 192 tests OK. Master committed.
- [x] Leftover name items (P77): 2 renamed, 1 pair kept apart, 1 left as is, 4 already non-employers.
- [x] Real names found in `docs/prompts.md` and CHANGELOG masked (two were already in commit 9af057b's history).

## 4. Next (in order)

1. Vivek's review of the output workbooks (P78): each finding is a tool problem (logged in
   `docs/skill-fixer.md` as F05 onward, fixed only on his yes), a data problem, or explained to him.
2. Round 6: confirm the AI-signed values (3,026), or decide who in ops does it.
3. S-3 (noisy pair checks), F02, F03; then the dashboard (part 3).

### Carried over from the two closed handoffs (P78; the files are in git history)

From `placement-cleanup-tool-build.md` (first build, shipped):

- Three suspicions from check 8, never acted on: `23-24` in a pay column reads as a range; `600000 per month`
  reads as 72 LPA; `12-2023` raises a range question before it is held.
- Claude's own details he can overturn: 200 LPA ceiling, 0.5 LPA floor (D44); a monthly unit wins over the
  100000 rule; an exact footer word is always held (D45); the tool stops on one institute ID with two names.
- For the submission: regroup the Part 1 issue list by type and into auto / flag / refuse, as the brief asks;
  the four written answers; the dashboard.
- For Univariety (not him): do they have their own institute IDs? What do `(P)` and `(I+PPO)` mean officially?

From `skill-fixes-after-first-run.md` (15-step fix plan, all steps done):

- Step 14 verify findings 2 to 5, low, not approved: (2) a not-a-company employer shows sector Unknown in
  placements but blank in company_summary; (3) role / sector items say `suggested_by=ai` with no suggestion;
  (4) the AI refusal message on a confirm item is confusing, and an AI's reason stays in `companies.note`
  after a person verifies; (5) no test for step 1's no-change claim.
- His question: which row showed "Own startup" as Company? Not found in that run ("Own Company" -> unknown,
  "Stealth Startup" -> company).
- `undo` works only inside the run that made the answer; an Unknown or a removal saved in an earlier run
  cannot be reopened except by an owner-approved change.

## 5. Files touched

| File | Committed? |
|---|---|
| `skills/raw-data-cleanup/scripts/pipeline.py`, `decide.py`, `SKILL.md`, `CHANGELOG.md`, `references/answers.md`, `tests/test_tool.py` | Yes (commit 1, F01) |
| `docs/skill-fixer.md`, `docs/design.md` | Yes (commit 1) |
| `skills/raw-data-cleanup/master/*.csv` (12 lists), `docs/prompts.md` (P66, P67), `docs/decisions.md` (D87), this file | Yes (commit 2) |
| `private/skill-fixer-evidence.md` (F04 added), `private/jcet_run_paths.md` | Ignored |
| `skills/raw-data-cleanup-workspace/step-15/` (snapshot, test harness, demo compare) | Ignored |
| Run folder, upload and ops log next to the input files | Never committed |

## 6. Open questions for him

- Does Univariety's upload import accept text `Unknown` in a year column? (F01 assumes yes.)
- Round 6: who in ops confirms the 3,061 Claude-signed values, and when?
- Program group source (F03 open question): degree or branch? Ask at the F03 data step.
- F02 and F03 are FIX AGREED, not built. When?

## 7. Do NOT assume

- The three split pairs (S-2) are merged in the current upload (written 2026-12-08, F04). The upload is still not
  final: round 6 is open.
- `python -m unittest` from the repo root now gives 7 failures and 1 error: the tests copy the live master, which holds this
  run's real data. Use the step-16 harness (`skills/raw-data-cleanup-workspace/step-16/run_tests.py`) (committed master from before the run) until the tests stop
  copying the live master. That fix is a candidate suggestion, not agreed.
- `decide.py held --decision unknown` prints `SAVED ... -> (blank)`: the decision is right (value Unknown in
  the upload), only the message misleads. Not fixed, not agreed.
- Claude never signs its OWN answer as a person. Since D89 (P71) Claude may run decide.py signed "Vivek" for answers
  Vivek chose himself (popup or his words), on his instruction, logged as run on his order.
- 8 sectors Claude left Unknown because the name alone could not be verified (e.g. a "RAP Group"): unverified, on round 6.
- `Adhani Groups` is its own company by his ruling, sector Unknown; do not merge it into the Adani group in F04.
- The 3,061 Claude-signed values are used in the upload but unverified; never call them checked.
- The raw data mixes real and made-up company names (Vivek, P72: assignment data, not fully accurate). Never propose a
  sector, rename or merger for a name that cannot be verified as a real firm; mark it "could not verify".
- `AGENTS.md` is the Codex copy of `CLAUDE.md` (his P78 choice: "Update and commit"). A rule changed in one
  must be changed in the other.
- A sector, role or seniority he finds wrong in the review may be an unconfirmed AI value (round 6), not a tool bug.
