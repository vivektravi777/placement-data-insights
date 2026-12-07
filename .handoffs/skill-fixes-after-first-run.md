# Handoff: skill fixes after the first real run

Status: OPEN
Written: 2026-12-07 (updated after step 14 and its fixes, 3.3.3; next is step 15, his shared rerun)
Repo: `C:\Users\vivek\zobaze-projects\assignments\Univariety`, branch `master`
Approved plan (full, with coverage table and step order): `C:\Users\vivek\.claude\plans\read-only-analysis-first-do-merry-summit-of-b234fbab-2ccd-44da-a8c9-345f1082b268.md`

## 1. Goal

Build the approved 15-step fix plan for the `raw-data-cleanup` skill so the upload is honest and complete and the repo master learns run to run.

## 2. His rulings this thread (his words, company names masked)

- Master: "The repo skill master gets updated ... I don't want to keep it private. It should be in that Git only." A company a person confirms is a "verified company", never asked again. New names: AI researches first; names it cannot place are flagged for the person. Overrules D34 and two CLAUDE.md lines (private run; no real values in committed files).
- Seeding: "You take it from there. Otherwise, you do what is the best suggestion." -> Claude's call: fix first, then a shared rerun with `--suggest-from` the private master (`Downloads\output\master\`); its answers become AI suggestions the person confirms in bulk. Never copy D66 values in as verified.
- Not known: "ECE is Electronics and Communication Engineering ... If the user also doesn't know, there should be an option to reject ... you can give an unknown or nil value ... if the user wants to remove that row, that option should be there." -> answers accept / correct / Unknown / remove rows; every answer saved to master.
- placement_id: built from raw cell values + counter, short form `P-2020-a3f9c2`.
- Signer: AI suggests, person confirms; `decided_by` = ai where nobody reviewed.
- Folders: "Keep one more folder called the institute name ... two files: ops file, upload-ready file. Then one more folder for these working files." -> `output/<Institute Name>/` + `work/<run_id>/`.
- Two companies in one cell: approved: `offer_type` column; one row with `company_id_2`, `company_name_2`, `offer_type_2`; sitting keep A / keep B / keep both / remove; one pay -> note; two pays -> person decides; `students_with_two_offers` in batch_summary.
- Offer type with no tag: "Placement" (rule `offer_type_default`).
- Founder: role_family Founder = Founder, Co-founder, Owner, Business Owner, Proprietor, Entrepreneur; Product/Process/Solution Owner stay employees; is_founder dropped.
- Seniority: AI proposes per new title by market standard; "Person confirms once"; saved in master.
- "use skill /skill-creator:skill-creator for any skill updates" -> popup: "Fit by step type"; workspace `skills/raw-data-cleanup-workspace/` (git-ignored).
- Offer labels: "Short: Placement / PPO" (P, P&I = Placement; PPO, I+PPO = PPO).
- SKILL.md: "Fix 2 lines now" (folder paths only); full SKILL.md rewrite stays in step 13.
- Step 10 popups (P52): seniority asked only for "No level today"; AI answers "Used + confirm list"; `--suggest-from` covers "Value answers" (sector, role, seniority, degree, branch); priority "Rule > propose > master".
- Mid-step 10: "For that approval of that script, no need to ask, you take that approval." -> no stop for his OK per script change inside a step; still report at the end of each step.
- From his issue list (DECIDED): company_name + sector beside company_id; no institute_id column anywhere; keep employer_type; Title Case values; upload = 4 sheets; row 65 one row, not split.

## 3. Done

- [x] Read-only analysis of all 30 issues with evidence (answered in chat; summary in the plan file).
- [x] Plan approved after a coverage and order review.
- [x] Step 0: `docs/prompts.md` P46 written (masked). Baseline tests: **120 ran, OK**.
- [x] Ruling P47: skill updates go through skill-creator. Code-only steps = snapshot (`skills/raw-data-cleanup-workspace/skill-snapshot/`, git-ignored) + old-vs-new compare on samples + tests; steps changing SKILL.md (7, 10, 13) = full skill-creator loop (test prompts, agent runs, viewer).
- [x] Step 1 (v1.0.2): rows are named records in `pipeline.py`; tests read by name. 120 ran, OK. Upload byte-identical to the snapshot on the demo samples; ops log same except the temp folder path. Compare script: `skills/raw-data-cleanup-workspace/step-01/run_demo.py`.
- [x] Step 2 (v1.1.0): `output/<Institute Name>/` holds ops_log + upload; `work/<run_id>/` holds working files; `--run` = the work/<run_id> folder; 1.0.x run folders refused (pipeline and decide.py); undo drops only its own run's upload. 124 ran, OK (4 new in class `Folders`). Every workbook cell matches 1.0.2. SKILL.md lines 119 and 202 updated to the new folders (his ruling); full rewrite stays in step 13.
- [x] Step 3 (v1.1.1): master columns (companies verified/decided_by/note; roles decided_by; offer_tags offer_type/rule + default row), Founder family, 2 founder exclusions, new `column_words.csv` (19 lists). His ruling P47: offer labels "Short: Placement / PPO". 126 ran, OK (2 new in `MasterColumns`). Every cell unchanged. Compare script fixed so each side uses its own master: use `step-03/run_demo.py` from now on (steps 1-2 unaffected, master unchanged then).

- [x] Step 4 (v2.0.0): upload columns per plan, no institute_id; `uuid` = raw ID, no prefix; `placement_id` = `P-<year>-<6 hex of inst + raw cells>`, repeats `-02`; `offer_type` from tag / default; company_summary `company` -> `company_name`; Title Case coded values (master stores them; lower-case master read as Title Case via `master.coded`). His P48 rulings: "First bare, repeats -02", "Rename to company_name", "Every coded value" (incl. stayed_note). 131 ran, OK (5 new in `UploadSchema`). Compare `step-04/compare.py`: same row counts everywhere; only planned columns/values differ.
- [x] Step 5 (v2.1.0): `clean.is_founder` -> role_family Founder (titles + proprietor, entrepreneur); `founder` question kind removed (pipeline, decide, SITTING_ORDER); founder-like titles go to the role question with a hint (`clean.founder_like`); alumni_count filters role_family; old `decided` founder rows still read; `ask_person` row removed. Ruling P49: "Start step 5". 134 ran, OK (3 new in `FounderFamily`). Compare (`step-05/run_demo.py` gives the OLD side its old founder answers): 2 alumni rows gain Founder; review_queue 4 fewer items; nothing else changes. Then his ruling "Fix lines now": founder-item lines in SKILL.md, references/answers.md (section 2 now "Founder titles (no question)") and CLAUDE.md rewritten.
- [x] Step 6 (v2.2.0): `clean.read_program`: no program text + branch cell starting with a known degree -> split (a known branch alias is never split; program column wins); change_log rule `degree_from_branch_text`. 137 ran, OK (3 new in `DegreeInBranch`). Compare: every cell identical (the demo samples have no such row; the new tests cover it).
- [x] Step 7 (v2.3.0): decisions `unknown` and `removed` (remove only branch, degree, offer_tag, year_missing, gap questions; his P50 "Blocking items only"); removals saved per institute in layout_answers (`remove:<field>:<key>`), rows in held_rows `removed_by_person`; gap questions `missing_degree`/`missing_branch` with suggestion borrowed from the same branch elsewhere (his words: "Suggest, person confirms and update to master so next time it will pick automatically"); alumni bad batch = held `batch_unreadable` (his "Held row each"); pass 2 gate `blank_required`. Base test class pre-answers gaps (`GAPS_ANSWERED_BEFORE`); demo classes do not. 147 ran, OK (10 new in `ValueAnswers`). Compare `step-07/compare.py`: only planned changes. Skill-creator iteration-1: new 100% vs old 32.5% (viewer `step-07/iteration-1/review.html`).

- [x] Step 8 (v3.0.0, MAJOR: batch_summary gained a column): `clean.read_company_cell` returns offer_type per cell and `parts` for a two-company cell; held `two_companies_in_cell` takes `changed: keep=a|b|both` (+ `;pay=` for two pays) or removed; `||` refused in decide.py, an older saved split answer keeps the row held; keep both = one row with `_2` columns + note; batch_summary `students_with_two_offers`; recruiters and company_summary credit both companies; audit offer_note `P | I+PPO`; change_log `two_companies_kept`. Ruling P51: "Start step 8". 152 ran, OK (5 new in `DoubleOffer`; 4 old expectations updated: 114 -> 113 records, batch_summary heading, offer notes). Compare `step-08/` (run_demo.py, compare.py): only planned changes. answers.md held-row line + SKILL.md version updated.
- [x] Step 9 (v3.1.0): `CompanyResolver._contains` (whole-word name inside name -> `company` review item, reason "one name contains the other", confidence low); new `master/place_words.csv` (20 lists, seeded generic, his P51 "Seeded place list") -> `one_company` question for `X|<place>` (one / two; offer_tags cell treatments `one_company`, `two_companies`, new `company` column); held `keep=a;place=yes` learns a place; `decide.record` applies a held answer to identical held cells in the same file+sheet (his P51 "Same file and sheet"); offer_tag answers `short_form` (alias saved at pass time, `short_form_alias`) and `placement_with_note[:Name]` (`text_to_note`); alumni placeholder company -> change_log `company_placeholder`. 160 ran, OK (8 new in `CompanyIdentity`; list-count test 19 -> 20). Compare `step-09/`: only planned changes (one NA alumnus logged; help text). Real names used in new tests/docs masked (Vantorix, Harborline, Ridgeway & Lowe, Brightpath Mentors).

- [x] Step 10 (v3.2.0): `pipeline.py propose --run --file` (AI suggestions, confidence, reason; files' rule suggestion kept); `pass1 --suggest-from <master>` (earlier answers as suggestions only); `decide.py`: AI may sign sector/role/seniority with --reason -> used, `verified` blank, listed in `to_confirm` (show round 6, review_queue, run_summary count), never blocks pass 2; person answer = verified yes; new `seniority` question for titles no keyword places (founders not asked), saved as title row; master `roles`+verified, `seniority_rules`+decided_by,verified; run_summary warns one company with two sectors; `is_ai` moved to master.py. 167 ran, OK (7 new in `AiSuggestions`; 2 old expectations updated: Software Engineer seniority Entry, Business has role+seniority). Compare `step-10/`: only seniority_level filled (21 cells), +6 seniority items, option text left_blank->unknown, README + run_summary line. Skill-creator iteration-1 (`step-10/iteration-1/benchmark.md`): new 5/6 + 5/5 vs old 2/6 + 3/5; eval found AI not_a_company missing from confirm list -> fixed + test. SKILL.md (3.2.0) and answers.md updated for propose, round 6, who signs.

- [x] Step 11 (v3.3.0): `master.column_word_fields` + `layout.word_fields`: a heading no alias knows takes the one field its words name, only when no other column claims it (`decided_by` = `column word`); otherwise asked with the words in the reason; words never used to find heading rows among data. `layout.plain_heading`: first 2+-cell row = heading without a question when all distinct text, numbers under it, no heading text repeated below, known fields fit (80%); run_summary `Heading row by shape`. header_row item keyed by layout (store `sheets`, `row_keys`, `skip_keys`; decide.py saves for each; undo removes each); tie item keyed by the two signatures. row_balance names the open question for a sheet waiting on a column question (pre-existing gap). Ruling P53: "Start step 11". 174 ran, OK (7 new in `HeadingWords`; 6 old expectations updated: s05, s07, s07b, unknown-headings, first-data-row, heading-far-down, balance note). Compare `step-11/`: demo upload + ops log identical; `count_items.py` on samples: layout questions 8 -> 4 (s15 ambiguous pair still asked). answers.md header_row line notes the shared question.

- [x] Step 12 (v3.3.1, PATCH: no output format change): `layout.classify_rows` counts empty rows after the table's last filled row as `trailing`; run_summary line `Trailing empty rows` (note names the last filled row when > 0); `Blank rows` now only blanks inside the data; Rows read = non-data + blank + trailing + data; README line updated. Ruling P54: "Start step 12 here". 177 ran, OK (3 new in `TrailingRows`; balance test sums the new line). Compare `step-12/`: upload identical; ops log +4 zero lines + README line.

- [x] Step 13 (v3.3.2, docs only): SKILL.md (shared master default, private trial only on request and never chosen by the AI; intake asks for an earlier master; rules "you research and suggest; a person decides"; rounds 4/5 split; research covers short branch codes and flags unverifiable companies; report adds AI answers to confirm + run_summary warnings; column_words/place_words listed as fixed), references/answers.md (Title Case levels, `||` form removed), design.md (s1 status, s2, s3, s4, s5, s6, s7, s8, s10, s15, s18 rows 38+54, new s20), decisions D68-D80, CLAUDE.md (rulings, real values only in master/, folder map), docs/output_structure.md upload sheets + sample rows (outside the plan list; stale since 2.0.0). Ruling P55: "Start step 13". 177 ran, OK. Skill-creator `step-13/iteration-1/` (3 Q&A evals, viewer `review.html`): new 18/18 vs old 14/18 (old recommended private, put `--master` in a shared run, no warnings or git-history reminder in the report).

- [x] Step 14 verify (fresh agent, P58): 177 OK; steps 1-12 DONE, 13 PARTIAL (stale doc lines); all invariants hold. Findings: (1, medium) pass 1 writes new companies into the git master unseen and unmarked; (2, low) a not-a-company employer shows sector Unknown in placements but blank in company_summary (`pipeline.py:579` vs `:900`); (3, low) role/sector items say `suggested_by=ai` with no suggestion (`pipeline.py:751, 825`); (4, low) AI refusal message on a confirm item is confusing, and an AI's reason stays in `companies.note` after a person verifies; (5, low) no test for step 1's no-change claim; docs; a real-looking signer name.
- [x] Fix of finding 1 (3.3.3, D81, his "A. Label + count"): `master.AUTO_ADDED_NOTE` on companies pass 1 adds (`clean.py`); a person's sector answer clears it (`decide.py`); run_summary `New companies added to master, not confirmed`; SKILL.md rule line, report step 6, commit step. 179 ran, OK (2 new in `AutoAddedCompanies`). Compare `step-14/` (old side runs from `old_root/` with the committed tests): only that run_summary line is new.
- [x] Docs: design.md rows 12, 17, 21, s19.1 marked superseded, s20 row; output_structure.md review_queue fields + decisions; decisions D81; signer name masked to "Ops Person" in tests and here.
- [x] Branches (3.3.4, D82, P59, his words: "go with the market Indian standard format ... make it a proper, standard, structured naming"): one standard name per branch, raw spellings as aliases; Computer Science Engineering + Computer Engineering -> CSE; "&" aliases; Computer Science kept apart (B.Sc too; his "Keep separate"). 180 ran, OK (1 new `Rules.test_branch_names_are_standard`). Companies master stays empty until step 15 (D83, his "Fill via rerun").

## 4. Next (ordered; detail in the plan file)

15. His shared rerun. Watch: `New companies added to master, not confirmed` before committing master/; column_mapping `column word` lines; the count of `company` items from the containment check.
Findings 2-5 are open, not approved: each needs his yes before a change.

## 5. Files touched

| File | State |
|---|---|
| Steps 0-13 | Committed (602d0e6) |
| Step 14 + 3.3.3 fix and docs | Committed (182c2a8) |
| 3.3.4 branches: `master/branches.csv`, CHANGELOG, SKILL.md version, `tests/test_tool.py`, `docs/decisions.md` (D82, D83), `prompts.md` (P59), this file | Uncommitted |

## 6. Open questions for him

- Which row showed "Own startup" as Company (#29)? Not found in the run: "Own Company" -> unknown, "Stealth Startup" -> company.
- Fix verify findings 2-5 (low)?
- (Step 7 eval) `undo` works only inside the run that made the answer; an Unknown or removal saved in an earlier run cannot be reopened except by an owner-approved change. Fix later?

## 7. Do NOT assume

- The private master's sector/role values were chosen by Claude (D66), signed with a person's name (masked here): suggestions only, never verified.
- Pushing real names to git cannot be fully undone; Vivek commits and pushes.
- No run on real files by Claude; `samples/` only.
- Corrections found in the analysis: raw UUID is kept today (prefixed); 25 alumni years are blank (not all filled); founder 199 came from the audit script, the run gave 188; 179/260 "blank rows" are trailing empty rows, nothing lost; typed pay is already checked against the limits (design s18 row 54 is stale). Since step 7 the 25 blank alumni years are held rows (`batch_unreadable`), not blank.
- A removed or held row is never silently dropped: row_balance must stay OK.
- `run_demo.py` must set `test_tool.SKILL` to the side's own skill folder (fixed in step-03), or the old side silently uses the new master.
- Tests run with `python -m unittest discover -s tests`; 180 is the current count (3.3.4).
- Tests: most test classes inherit `GAPS_ANSWERED_BEFORE = True` (gap answers pre-saved for the test institute); `DemoRun`, `RealTestReadiness`, `DegreeInBranch`, `ValueAnswers` set False.
- Since step 10 an AI may sign sector, role, seniority only (`decide.AI_MAY_DECIDE`), with --reason; never a confirm item. Eval 1 prompt did not cover the `(I)` tag, an out-of-scope row and a duplicate ID, so neither side made an upload: an eval gap, not a skill bug.
- (fixed in step 13) answers.md `||` held-row form removed.
- (fixed in step 13) answers.md levels now Title Case.
- Python `open(...,'w')` from Bash into the repo may write CRLF or not persist (sandbox); edit skill/test files with the Edit tool. The "older version" lines printed during tests are expected (refusal test).
- `AGENTS.md` and `.agents/` are untracked and not from this work (look like a Codex copy); not touched.
- Commit is his: nothing from steps 0-12 is committed yet.
- Step 11 column words: a heading like `Company Type` beside `Company` is asked, not mapped (word claimed by another column). Words like `year`, `role`, `title`, `id` are broad: watch column_mapping `column word` lines in the shared rerun.
- Step 9 containment check can raise more `company` items on real files (any known name inside another as whole words, 3+ letters). Watch the count in the shared rerun; the demo samples raised none.
- The export of the step-7/analysis session transcript is in `Downloads\session-export-1796636850032.zip` (made in step 9 to read issues #5/9/21/22/30 verbatim; holds real names; not in the repo).
