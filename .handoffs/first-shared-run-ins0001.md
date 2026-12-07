# Handoff: first shared run, institute INS0001

Status: OPEN
Written: 2026-12-07
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety`, branch `master`
Real paths, run folder and names: `private/jcet_run_paths.md` (git-ignored). This file is masked.

## 1. Goal

Finish the first shared `/raw-data-cleanup` run on the institute's real files: build F01 so the 25 held
alumni rows can be kept as `Unknown`, rerun pass 1 on the same run folder, run pass 2, report, commit master.

## 2. His rulings this thread (his words)

- Intake: name "Vivek"; institute name as given (now INS0001); the .csv is alumni, the .xlsx (5 sheets) placements; earlier private master: "Don't use it" (no `--suggest-from`).
- UUID column: "same name uuid = one alumnus" -> `record_id`. Pay on 2020-21 to 2023-24: `lpa`.
- 25 alumni rows with batch `#VALUE!`: "Keep Nill", then "the batch Coolum keep "Nill"". Tool cannot (year required). Logged as tool suggestion S-1; same as skill-fixer F01 (agreed there: nil = `Unknown`).
- Two-company cell (2021-22 row 65): "keep=both". Duplicate UUID: reject the copy with the broken batch.
- Branch codes: EE = "Electrical Engineering"; ECE = "Electronics & Communication" (against Claude's note that later years use Electronics and Telecommunication). MCA rows in the B.Tech file: "Remove the 2 rows". Other branch / degree proposals: "Approve all".
- Brackets: approve all (short_form / part_of_name / placement_with_note); staffing agency: "Name outside bracket"; one messy cell: "Placement at" the first company.
- Company checks: approve 248 same, reject 23 different, 3 pointed to the right company. Group companies: "Mix" = roll up internal units / labs / captive centres (22); keep separately listed or distinct businesses apart (11).
- Sector / role / seniority (3,330 items): "C. Split" = he reviews items with 5 or more rows (298); Claude signs the long tail (3,032, under 5 rows) as Claude, unverified, on the round-6 confirm list.
- Big items: all 22 groups approved, one sector changed by him. Manager-type titles with no function: "Management". Engineer-type titles with no function (Engineer, Senior / Lead / Associate Engineer, GET, Intern): "Unknown".
- Finish: "A. Apply S-1, fresh thread". -> Build it as F01 (below), not the narrower S-1.

## 3. Done

- [x] Step 0 git pull (up to date); step 1 intake; institute created INS0001.
- [x] Pass 1; rounds 1 to 5 of the sitting all answered. Last pass 1: placements 4,002 of 4,004 out (2 removed by him), every sheet `OK`; alumni 2,129 out, 1 rejected, 25 held.
- [x] AI proposals saved for all 3,330 value items (`propose`, 0 refused); 3,032 signed by Claude with reason; 298 decided by Vivek.
- [x] Tool suggestions in the run: S-1 (Nill batch; = F01), S-2 (companies split under short form or renamed firm, e.g. an IT major under its initials and its full name).

## 4. Next (in order)

1. Read `docs/skill-fixer.md`. His P60 ruling: fixes start after the run and the issue list are complete, then the skill is frozen. Ask him whether the list is complete, and whether to add S-2 as F04 (that file is owned by the skill-fixer thread; it was uncommitted when this was written).
2. Build F01 exactly as agreed there (via skill-creator, D78; CHANGELOG line; tests run and reported). Also F02 / F03 only if he says so; F03 is data first.
3. Rerun pass 1 on the same run folder (`--run`, path in the private file). Answer the 25 held rows with `unknown` (his "Nill"), `--by "Vivek"`.
4. At `Pending : 0`, ask him, then pass 2. Report per SKILL.md step 5 (row balance, refused/skipped = none so far, before_after, learned, round 6 count 3,032 + run_summary warnings and unconfirmed new companies).
5. Step 6: mark S-1 applied (as F01) and S-2 per his answer, via `pipeline.py suggest --status`.
6. Step 7: show `git status --short skills/raw-data-cleanup/master/`, remind that names stay in git history, commit master only on his yes.

## 5. Files touched

| File | Committed? |
|---|---|
| `skills/raw-data-cleanup/master/*.csv` (12 lists: this run's answers, D68) | No. Step 7, on his yes |
| `docs/prompts.md` (P65 added; P60 to P64 are the skill-fixer thread's, also uncommitted) | No |
| `docs/decisions.md` (D84 to D86) | No |
| `.handoffs/first-shared-run-ins0001.md` (this file) | No |
| `private/jcet_run_paths.md`, `private/jcet_company_review.md`, `private/jcet_value_review.md` | Ignored |
| Run folder + ops log next to the input files | Never committed |

## 6. Open questions for him

- Is the skill-fixer list complete, so fixes can start? Add S-2 as F04?
- F01 check from the fixer log: does the platform import accept text `Unknown` in a year column?
- Round 6: who in ops confirms the 3,032 Claude-signed values, and when?

## 7. Do NOT assume

- S-1 in the run's `suggestions` sheet asks for the word "Nill"; the agreed fix (F01) uses `Unknown`. Build F01.
- The 3,032 Claude-signed values are used in the upload but are unverified; never describe them as checked.
- EE / ECE meanings are his ruling for this institute only (saved per institute), not a master rule.
- `pending.json` only refreshes when pass 1 reruns; read it after a rerun, not after `decide.py`.
- The skill-fixer thread may be editing `docs/skill-fixer.md`, `docs/prompts.md` and `docs/decisions.md`; P and D numbers may clash. Check before adding.
- The research agents' raw files live in the session scratchpad and may be gone; the answers themselves are saved in the run.
