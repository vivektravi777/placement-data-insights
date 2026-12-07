# Handoff: first shared run, institute INS0001

Status: OPEN
Written: 2026-12-07, updated 2026-12-08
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

## 4. Next (in order)

1. Build F04 via skill-creator (D78), one CHANGELOG line, tests via `step-15/run_tests.py` style harness
   (the live master holds real data; tests must use the committed-before-run master, see Do NOT assume).
   Parts: initials + starts/ends-with checks in `CompanyResolver.resolve` (`scripts/clean.py` about line 280,
   ask only, never merge); AI pair review after pass 1 (proposals, person decides); a "same company" answer
   that merges two companies already in master (aliases repointed, duplicate row removed, logged); the
   merge report table (raw spelling, final company, rows, why, decided by).
2. Rerun pass 1 on the same run folder. Vivek answers the 3 pairs and any AI-proposed pairs.
3. Produce the company-combining report for all combining in this run (`private/`, real names). He validates;
   corrections go through the same answers.
4. Pass 2 again (on his OK), report (SKILL.md step 5). Mark S-2 applied.
5. Commit master on his yes.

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

- The upload in the output folder is NOT final: TCS / LTI / JP Morgan are each still split in two.
- `python -m unittest` from the repo root now gives 7 failures and 1 error: the tests copy the live master, which holds this
  run's real data. Use the step-15 harness (committed master from before the run) until the tests stop
  copying the live master. That fix is a candidate suggestion, not agreed.
- `decide.py held --decision unknown` prints `SAVED ... -> (blank)`: the decision is right (value Unknown in
  the upload), only the message misleads. Not fixed, not agreed.
- Claude must never sign a held row or any non sector / role / seniority item as a person; give him the command.
- 8 sectors Claude left Unknown because the name alone could not be verified (e.g. a "RAP Group"): unverified, on round 6.
- `Adhani Groups` is its own company by his ruling, sector Unknown; do not merge it into the Adani group in F04.
- The 3,061 Claude-signed values are used in the upload but unverified; never call them checked.
- `.agents/` and `AGENTS.md` are untracked and not from this thread; leave them out of commits.
