# Handoff: skill fixes after the first real run

Status: OPEN
Written: 2026-12-07
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety`, branch `master`

## 1. Goal

Fix the `raw-data-cleanup` skill using what the first real (private) run showed, one approved change at a time.

## 2. His rulings this thread (his words)

- "if you find any issues in the skill or that process, you should not edit it silently. You should have to ask me, get a clarity before editing."
- "Don't change any roles or anything in the skill" (during the run: no skill edits mid-run).
- Sector and role for the run: "Decide all the remaining sector and role items yourself ... Only ask me about the ones you really can't decide" -> then chose "B. Sign as [ops person], no review" after being told the log would name a person for values they did not see (D66).
- EE / ECE codes: research first, "if it's not clear, then ask me" -> "Leave branch blank" (D67).
- Unknown company names: "this is sample data, so some companies may be dummy names ... keep it in the master to not block this action ... completely immature names or something, you can flag."
- S-1: "Keep open, design later".
- "have some things to fix the skill after running that first test run. So can I do that skill sitting on the next another thread?"

## 3. Done

- [x] Private run of the assignment files: pass 1, full review sitting, pass 2. Every `row_balance` line OK. Placements 4,004 in / 4,004 out + 1 split row / 1 out of scope; alumni 2,155 in / 2,154 out / 1 rejected.
- [x] Outputs and private master copy written next to the input files (`<input folder>/output/`), outside the repo. Repo `master/` unchanged.
- [x] Suggestion S-1 logged in the run's `suggestions` sheet (open).
- [x] `docs/prompts.md` P45 and `docs/decisions.md` D66, D67 written (masked).
- [x] A separate session card proposed for designing S-1.

## 4. Next (ordered)

1. Ask him for HIS list of fixes first. The list below is only what Claude saw; his may differ.
2. For each fix, one at a time: show problem, example (masked), exact change, risk -> popup -> on yes: change, `CHANGELOG.md` line, version bump in `CHANGELOG.md` and `SKILL.md`, run `python -m unittest discover -s tests`, report pass/fail counts.
3. Tests and demos use `samples/` only.

Issues Claude noticed during the run (candidates, not decisions):

| # | Problem | Seen as |
|---|---|---|
| a | S-1: no suggestion for sector or role family; first run = ~3,000 blank items | 1,855 sector + 1,173 role items |
| b | No way to keep one row but record two companies (one student, two employers in one cell) | Held row with two companies; he chose split into 2 rows (counts the student twice) |
| c | Offer-tag answers have no "short form / parent name" choice; `placement` was used to strip brackets like "(EY)", so the stored reason reads "offer tag" | 20 bracket cells |
| d | Founder check flags any title containing "business" or "owner"; 31 of 38 founder items were plain employee titles | Founder round |
| e | No honest way to record sector/role decided by AI: `decide.py` refuses `--by ai` outside founder, so D66 signed under a person | D66 |
| f | Heading row asked even when row 1 is plainly the heading, because few heading names are known | 4 header_row items |

## 5. Files touched

| File | State |
|---|---|
| `docs/prompts.md` (P45) | Uncommitted |
| `docs/decisions.md` (D66, D67) | Uncommitted |
| `.handoffs/skill-fixes-after-first-run.md` | This file, uncommitted |
| Skill files | Not touched |
| Run outputs and private master | Outside the repo, never commit |

## 6. Open questions for him

- His own list of fixes.
- Repo `master/` lists are empty because the run was private. Keep them empty (Claude's recommendation), or fill them by a shared rerun? He did not answer; nothing was changed.
- Commit the three uncommitted docs files above?

## 7. Do NOT assume

- The repo `master/` lists being empty is correct, not a bug: private run, by his ruling.
- `decided_by` in that run's ops log names a person for ~3,000 sector and role values Claude decided (D66). Do not treat those as human-reviewed.
- 375 offers (oldest two sheets, codes `ee` / `ece`) have a blank branch on purpose.
- Never put real company, person or institute values in committed files; the run's values live only in `private/` or outside the repo.
- Never run the tool on the real files unless he calls the skill and gives the paths.
