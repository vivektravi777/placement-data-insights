# Skill fixer: issues found while running `raw-data-cleanup`

Status: OPEN (logging only; no fixes yet)
Started: 2026-12-07 (P60)

## Scope (Vivek's ruling, P60)

- Vivek runs the skill on real files. Each problem he hits is logged here.
- Claude's job per issue: understand it, find the real cause, agree the final fix with Vivek, log it.
- No skill changes while logging. Fixes start only after the run is complete and this list is complete.
- After those fixes, the skill is frozen.
- This file is masked (company, person and institute names replaced). Real values for each issue
  live in `private/skill-fixer-evidence.md` (git-ignored), under the same issue ID.

Status words: `NEW` (logged, cause not known) · `CAUSE FOUND` · `FIX AGREED` (Vivek approved the fix) ·
`FIXED` (built, tests rerun) · `DROPPED` (not a skill problem, or Vivek said no).

## Summary

| ID | Seen at (step / sheet) | Issue, short | Status |
|---|---|---|---|
| F01 | Sitting, alumni held rows | Blank or broken required value (year, company, pay) has no "keep as Unknown" answer | FIXED (3.4.0) |
| F02 | Sitting, every round | Questions do not say which file and sheet the doubt comes from | FIX AGREED |
| F03 | Master, degree and branch lists | No closed standard list; free-text answers can create duplicates; no degree to branch link | FIX AGREED (data first) |
| F04 | Pass 1 company check, run INS0001 | One company split under its initials, an older name, or spaced initials; no way to merge two known companies | FIXED (3.5.0) |
| F05 | Upload, `placements_clean`, two-offer rows | A second pay has no column; with two pays only one reaches the upload | FIXED (P81, D94) |
| F06 | Upload, `alumni_clean` | `employer_type` is the tool's own addition and repeats what `sector` and a blank company already say | FIXED (P81, D94) |
| F07 | Upload, `sector` and `role_family` | Most values are AI-signed and unverified; the reader of the output is not clearly told | FIXED (P81, D94) |
| F08 | Upload, `company_id` columns | The campus and the platform do not know the ID | DROPPED (keep for now) |
| F09 | Master, after a rename or merge | No list of institutes whose earlier upload now carries an old company name | NEW (parked) |
| F10 | Master, `branches.csv` | The `program_group` column is nearly unused; the group comes from the degree | FIX AGREED (test first) |
| F11 | Master, `branches.csv` general rows | A starter row merges "computer engineering" into "Computer Science and Engineering" for every institute, with no question | FIX AGREED |
| F12 | Master, `sectors.csv` and `role_families.csv` | The two pick-lists are not enforced; a mistyped sector or family is saved as a new one with no question | FIX AGREED |
| F13 | Master, `settings.csv` | All 7 values equal the defaults in the code; the file changes nothing today | FIX AGREED (remove) |
| F14 | Tests, `tests/test_tool.py` | The tests copy the live master, which now holds a real run's answers: 8 failures and 1 error. They pass only through a harness kept in the ignored workspace folder | FIXED (P80, D93) |
| F15 | Repo, `skills/raw-data-cleanup-workspace/` | 23 MB of skill-creator snapshots and eval runs, not in git. Steps 01 to 15 are not needed; step 16 is needed until F14 is fixed | FIX AGREED (remove, in two parts) |

## Detail

<!-- One block per issue, newest last. Template:

### F01 - <short title>

- **Seen at:** pass 1 / sitting / pass 2; step; sheet or output file
- **What Vivek saw:** (masked)
- **His words:** "..."
- **Real cause:** file and line in the skill, or rule in SKILL.md / master
- **Options:**

  | Option | What changes | Trade-off |
  |---|---|---|

- **Final fix (agreed):** ...
- **Status:** NEW
-->

### F01 - Blank required values: no "keep as Unknown" answer for year or company

- **Seen at:** review sitting; `held_rows`, hold reason `batch_unreadable`; 25 alumni rows with batch `#VALUE!`.
- **What Vivek saw:** the skill asked "keep with a blank year is not possible (year is required; pass 2 stops on a blank). Which way?"
- **His words (P61):** "if any batch here are missing or course names are missing, any company names are missing ... I want to keep it in nil. I don't want to completely delete that row ... Should have to ask to user ... there should be an option for remove, mark as a nil."
- **Real cause:** answer options differ by field. Year and company were kept strict by ruling P50 ("Never for a year", SKILL.md decision table).

  | Blank field | Where held / asked | Answers today | Unknown (nil)? |
  |---|---|---|---|
  | Alumni batch | `held_rows`, `batch_unreadable` (`scripts/pipeline.py` line 431) | give year, `removed` | No |
  | Placement year | `held_rows`, `year_unreadable` | give year, `rejected` | No |
  | Company name | `held_rows`, `company_missing` | give company, `rejected` | No |
  | Degree / branch / course | `review_queue`, `missing_degree` / `missing_branch` | give, `unknown`, `removed` | Yes |
  | Sector / role / seniority | `review_queue` | give, `unknown` | Yes |

  `removed` / `rejected` never deletes a row: the raw file is untouched and the row stays listed in
  the ops log `held_rows` (`removed_by_person`). It is only kept out of the upload.
- **His answer (P61 popups):** "For all the cases, it needs to ask and confirm with that user ... Everywhere, the nil marking option should be there. It should not be only for removal." Nil = `Unknown` (the word the skill already uses). Replaces P50 "Never for a year".
- **Options shown:**

  | Option | What changes | Trade-off |
  |---|---|---|
  | Blank values only (chosen) | `unknown` added for company, pay, placement year, alumni batch | Year insights need an Unknown line; upload year column not all numbers |
  | Also blank UUID | Stand-in ID per row | Breaks "UUID comes from the institute" |
  | Company and pay only | Year stays give-or-remove | Rows with no year never reach the upload |

  Year view: "Own 'Unknown year' line" chosen over "Leave out of year outputs".

- **Final fix (agreed):**
  1. Every held row with a blank or broken value offers four answers in the sitting: give the value, `unknown`, `removed`/`rejected`. Applies to `company_missing`, `pay_unreadable`, `year_unreadable`, `batch_unreadable`.
  2. `unknown` writes `Unknown` (never a blank), saved to master like other answers.
  3. Company = Unknown: row counts in students placed; left out of top recruiters, untapped companies, company_summary.
  4. Pay = Unknown: salary band Unknown; left out of pay averages and bands.
  5. Year = Unknown: `graduating_year` = `Unknown`; placement ID `P-Unknown-<hash>`; batch_summary gets one "Unknown year" line; left out of year trends, the 2-year recruiter window and stayed vs moved.
  6. No change for `record_id_missing`, `duplicate_id_conflict`, `out_of_scope`, `not_data_unclear`, two companies in one cell.
  7. Update SKILL.md decision table, `references/answers.md`, ops log README text, `docs/design.md`, and add a D-entry in `docs/decisions.md` (overrides P50 for year).
- **Check at fix time:** does Univariety's upload import accept text `Unknown` in a year column? Not verified.
- **Built (3.4.0, P66):** decision `unknown` on the four held reasons; three new tests; 183 tests pass on the committed master; demo outputs unchanged except held-row help text. D87.
- **Status:** FIXED

### F02 - Sitting questions do not show the source file and sheet

- **Seen at:** review sitting, round 3 (branch / degree proposals table); applies to every round.
- **What Vivek saw:** the skill asked "Approve all my other branch/degree proposals in the table, B.Tech for the 8 missing-degree branches, and Unknown branch for MBA/BBA/B.Des/M.Des?" with no file names.
- **His words (P62):** "if there are multiple files are inputted, as a user, I'm not able to understand from which file they are getting this conflict. So each question should have to be show that file name from where this doubt is coming. Then only user can easily validate and tell that answer."
- **Real cause:**

  | Where | What happens | Code |
  |---|---|---|
  | One question, many files | A question covers a value wherever it appears; only the first file and sheet are kept, later ones only add to `rows_affected` | `scripts/layout.py` `item()` (line 47) |
  | Sector questions | No source file passed at all | `scripts/pipeline.py` line 823 |
  | Held rows in `show` | Prints sheet and row, not the file name | `scripts/pipeline.py` line 1391 |
  | AI's tables in chat | SKILL.md "For every item show" lists raw value, samples, rows, suggestion, answers; no file or sheet | `SKILL.md` line 186 |

- **Options shown:** full list of file > sheet with row counts (Rec.) / first file + "(+N more)" / full list + row numbers.
- **His answer:** "File name, sheet name, and, if it's required, row number also, based on the context."
- **Final fix (agreed):**
  1. Every review item keeps a "seen in" list of every file > sheet it came from, with the row count per sheet (not only the first).
  2. Row numbers added where they help find the cell: always for a held row (one row); for a group question, listed when a sheet has 10 rows or fewer, otherwise the count only. (The 10-row cut is Claude's proposal; confirm when building.)
  3. Sector items carry their sources too.
  4. `show` prints file name for held rows and the full "seen in" list for review items; ops log `review_queue` gets the same list (`source_file` / `source_sheet` columns or one `seen_in` column, decide at build time).
  5. SKILL.md: every question and every table the AI shows in the sitting has a "Seen in" column. A grouped question ("approve all ...") lists each item with its own source.
- **Built (P83):** his rulings "10 rows or fewer" and "Add seen_in column"; 4.2.0 (D96).
- **Status:** FIXED (P83, D96)

### F03 - Degree and branch masters are not a closed standard

- **Seen at:** review of `master/degrees.csv` (48 rows) and `master/branches.csv` (65 rows) during the run.
- **His words (P63):** "each courses and branches and degrees need to standardize ... what all things will coming under the beta [B.Tech], what all things comes coming BCA ... it should not be any guesswork anytime ... if there any new course comes, it we should have to ask to the user ... which degree under which degree it will come ... masters logic is like keep a standardization for everything."
- **Already right:** a new degree or branch text is asked, never guessed, and the answer is saved (`scripts/pipeline.py` `ask_program`, line 250).
- **Real cause (gaps):**

  | Gap | Example | Code |
  |---|---|---|
  | No fixed list of standard names; answer is free text | `BTech\|Bachelor\|Engineering` creates a new standard "BTech" beside "B.Tech" | `scripts/decide.py` degree branch (about line 250): `parts[0]` not checked against existing degrees; branch name same |
  | Common degrees missing | No BCA, B.Pharm, B.Arch, Ph.D, engineering Diploma, MBBS; MCA in group Other | `master/degrees.csv` |
  | No degree to branch link | "B.Tech Psychology" passes | no master list |
  | Standard and spellings in one file | 48 spellings for about 17 degrees | `master/degrees.csv` |
  | Branch rows with no group | 12 institute rows (e.g. `ee`) group blank | `master/branches.csv` |

- **Options shown:** A. standard lists + spelling lists + degree-branch link (Rec.) / B. same files, closed answers / C. seed only.
- **His answer:** "A. Standard + spellings + link"; mismatch: "Ask the person".
- **Final fix (agreed):**
  1. Master split: `degrees.csv` = one row per standard degree (name, full name, level, program group); `degree_aliases.csv` = spelling to standard; `branches.csv` = one row per standard branch (name, program group); `branch_aliases.csv` = spelling (global or per institute) to standard; `degree_branches.csv` = which branch is allowed under which degree.
  2. Seed standards from the official UGC degree list and AICTE branch names: AI proposes, a person confirms (saved unverified until then). Fill missing groups; recheck MCA's group.
  3. Sitting answers for `degree` / `branch` pick from the standard list. Adding a new standard is its own answer, confirmed by the person (name, level, group, and which degrees a new branch sits under).
  4. Degree + branch pair not in `degree_branches.csv`: a question (with file and sheet, F02): approve the pair (saved to the link list), correct it, Unknown, or remove.
  5. Migrate the current master rows into the new files with no loss; tests and docs (`SKILL.md`, `references/answers.md`, `docs/design.md`, D-entry) updated.
- **Follow-up (P64), his words:** "The degrees and branches have to match ... ECE (Electronic and Communication Engineering) is a beta [B.Tech]. Computer Science is a BCA course, but computer engineering is a B.Tech course ... this mapping should have to be there." On the Computer Science popup: "This is one example only. I am telling the concept. You need to do deep research and understand what branches and courses are available. Right now, we don't have in-house data, so you need to create proper data for this. Only master will get a proper update, but it's kept as here. Let's do that first runna, then let's see if it's required to do the editing of the skill or not. In such a way, you record in that fix log."
- **Revised order for F03 (P64):**
  1. **Data first.** Deep research of Indian degrees (UGC list) and branches (AICTE and UGC course names); build the standard degree list, branch list, spellings and the degree to branch link as proposed master data. A person confirms before it is used.
  2. **Then judge.** Run with that master and decide which of the script changes in steps 1, 3, 4 above are still needed. No skill edit is assumed.
- **Found in the current master (P64):** `computer science` sits in group Engineering (`master/branches.csv`); by his rule it is a non-engineering course (B.Sc / BCA). `computer engineering` is merged into Computer Science and Engineering (D82), a B.Tech branch.
- **Open question:** where the program group comes from: the degree (B.Sc = Arts and Science, branch has no group) or the branch (as today). He skipped this popup; ask again at the data step.
- **Answered (P83):** "Degree". Already so in code since F10 (4.1.0).
- **When (P64 popup):** "After the run". The research is the first fix job once the run and this list are complete.
- **Status:** FIX AGREED (data first, code changes to be judged after)

### F04 - One company split under initials, an older name or spaced initials

- **Seen at:** run INS0001, after the sitting (run suggestion S-2). Three companies each sit in master as two companies.
- **What Vivek saw (masked):** an IT services major under its initials (34 rows) and its full name (20); a firm under its pre-merger name (28) and its merged name (30); a bank as "JP Bank" (22) and "J P Bank Group & Co." (14). Real names in `private/skill-fixer-evidence.md`.
- **Real cause:** `CompanyResolver.resolve` (`scripts/clean.py` about line 280) asks about a new name only when (1) its core after removing legal suffixes and "&" equals a known one, (2) its spelling is 88% or more alike, with the same first 2 letters and a length gap of 4 or less, or (3) one name's whole words sit inside the other. There is no initials check, no "part of one word" check (the older name sits inside the merged name as letters, not a word), and the spaced-initials name is too long for check 2. Once both names are in master, the exact-spelling lookup never checks again, and there is no command to merge two known companies.
- **Options shown:** A. rule checks only / B. AI pair review only / C. both (Rec.). Renamed firm: roll up to current name (Rec.) / keep apart by year / ask each time. Repair: merge answer in the tool (Rec.) / hand-edit master / leave.
- **His answers (P66):** "C. Rules + AI review"; "Roll up to current name"; "Merge answer in tool"; build F01 + F04 before pass 2. Plus: "which all companies did you merge? What is the final company name? Give a report also at the end for my review, so I can just validate how you combined the company names in a table format. If anything is wrong, I can correct it."
- **Final fix (agreed):**
  1. Two new rule checks in the company check, both only ask, never merge: initials (the first letters of a name's words, spaced initials joined, equal the other name) and "one core starts or ends with the other" (3 letters or more).
  2. AI pair review after pass 1: the AI reads the run's new companies against master and proposes same-company pairs (initials, renames, mergers, brand vs legal name) with a reason. A person decides each pair.
  3. A renamed or merged firm rolls up to its current name; the raw text stays in the raw column (same idea as D84).
  4. A "same company" answer merges two companies already in master: the old name's spellings point to the kept company, the duplicate company row is removed, the answer is logged like any other.
  5. A merge report for the person, in a table: raw spelling, final company, rows, why, decided by. It covers all company combining in the run (spellings approved as the same, group roll-ups, merges), not only F04 pairs. Corrections go back through the same answer. Saved answers go to master (D68).
  5a. Final name of a merged company = its full company name; initials and older names stay as spellings.
  6. Update SKILL.md, `references/answers.md`, ops log README text, `docs/design.md`, a D-entry; tests added.
- **Order (P66):** "F01, run, then F04": built after pass 2 of run INS0001; the 3 pairs are then merged and pass 2 rerun.
- **Built (P68, D88):** new list `master/company_pairs.csv`; ops log sheet `company_combining` (plus a Markdown copy in `private/` for run INS0001); AI pairs through `pipeline.py pairs`. 191 tests pass (8 new, class `SplitCompanies`); demo uploads unchanged.
- **Status:** FIXED (3.5.0)

<!-- F05 to F09 come from the output review of 2026-12-08: Vivek read the upload workbook and asked what each
     column is for. Review only, nothing built. That thread is not in docs/prompts.md or docs/decisions.md (his
     ruling), so this file is the only record of these rulings. All names below are made up. -->

### F05 - Two offers, two pays: the second pay has no column

- **Seen at:** output review, upload workbook, `placements_clean` (`company_id_2`, `company_name_2`, `offer_type_2`).
- **What Vivek saw:** a row can carry a second company and a second offer type, but only one `pay_lpa`.
- **His words:** "if they are getting two offers, there are offers will be multiple different pays also, so we need a one column like that one also, right? So right now we don't have that one." He also asked whether to split the student into two rows instead: "instead of keeping a one more column, what do you think keeping a one more row for that one?"
- **Real cause:**

  | Where | What happens | Code |
  |---|---|---|
  | Upload columns | No pay column for the second company | `scripts/pipeline.py` `PLACEMENT_COLS` (line 40) |
  | Two-company rule | One pay for both: note "Pay company not clear". Two pays: a person gives the one the row keeps; the other stays only in `audit` | `scripts/pipeline.py` README text (line 1171), ruling D74 |
  | Pay numbers | `pay_median` and the bands read the single `pay_lpa` | `scripts/pipeline.py` `build_summaries` (line 1027) |

- **Options shown:** A. keep as is / B. add `pay_lpa_2`, row stays one student (Rec.) / C. split into two rows (reverses D74 "one placement row = one placed student"; needs a link column so `students_placed` does not double count). Which pay counts: higher pay (Rec.) / first company's pay / both pays.
- **His answers:** "Add pay_lpa_2"; "Higher pay".
- **Final fix (agreed):**
  1. New upload column `pay_lpa_2` in `placements_clean`, blank unless the row has a second company with its own pay. The row stays one student (D74 holds).
  2. Two pays in the file: both are kept, the first company's in `pay_lpa`, the second's in `pay_lpa_2`. The person is no longer asked to pick one.
  3. `pay_median` and the salary bands use the higher of the two pays for that student. The student still counts once.
  4. One pay for both companies: unchanged (`pay_lpa` plus the note "Pay company not clear", `pay_lpa_2` blank).
  5. Update `docs/output_structure.md`, `docs/design.md`, SKILL.md, `references/answers.md`, the ops log README text, a D-entry, `CHANGELOG.md`; tests for the column list and for the median with two pays.
- **Open at build time:** which company's pay goes in which column when the file does not say (Claude's proposal: in the order written).
- **Answered at build (P81):** "Person gives, tool suggests": the held row suggests `keep=both;pay=6;pay2=8` in the order written; a person gives both pays; the tool never applies the order itself.
- **Built:** 4.0.0 (D94). Tests: two pays kept, wrong `pay2` answers refused, the higher pay in the median and bands.
- **Status:** FIXED (P81, D94)

### F06 - `employer_type` in the upload repeats other columns

- **Seen at:** output review, upload workbook, `alumni_clean`.
- **What Vivek saw:** a column of mostly `Company` and `Unknown` values that is not in the raw alumni file.
- **His words:** "what is the purpose of employer type? So this showing mostly company unknowns. Is it relevant or what is the impact it's gonna make?" and "The benefit of keeping this one: is there any benefit? Because it's a new addition from our side, right? Not in the row data, right?"
- **Real cause:**

  | Where | What happens | Code |
  |---|---|---|
  | Where the value comes from | `Education` only when a person gave the company the sector Education; `Unknown` when a person said it is not a company, or the company cell is blank; else `Company` | `scripts/decide.py` (lines 247 to 258), `scripts/pipeline.py` (lines 758 to 768) |
  | What uses it | `alumni_count` counts only `Company` rows that are not founders. Done in memory, from the master, before the file is written | `scripts/pipeline.py` (line 1044) |
  | In the upload | Shown as a column, but it can be read from `sector` (Education) and a blank `company_id` (Unknown) | `scripts/pipeline.py` `ALUMNI_COLS` (line 42) |

- **Options shown:** drop from the upload, keep in the master (Rec.) / keep as is.
- **His answer:** "Drop from upload".
- **Final fix (agreed):**
  1. Remove `employer_type` from `alumni_clean` (13 columns become 12).
  2. `master/companies.csv` keeps its `employer_type` column; the counting does not change.
  3. Update `docs/output_structure.md`, `docs/design.md` (insights 6 and 10 read it today), SKILL.md, a D-entry, `CHANGELOG.md`; tests for the column list.
- **Not checked:** why his file shows many `Unknown`. Claude did not open the output workbook in the review. Likely blank company cells; confirm at build time on the run's own numbers.
- **Checked at build (P81, counts only):** 36 of 2,154 alumni rows were `Unknown`, all with no company. Not many.
- **Built:** 4.0.0 (D94).
- **Status:** FIXED (P81, D94)

### F07 - AI-signed sectors and roles are not clearly labelled in the output

- **Seen at:** output review, upload workbook, `sector` (both row sheets, `company_summary`) and `role_family` (`alumni_clean`).
- **What Vivek asked:** "How did this sector get generated, and how is this sector getting defined by the master file? What are the connections? Is it based on that job role, or is it based on the company?"
- **What the review found:** sector is one value per company in `master/companies.csv`, never from the job role. In the master on 2026-12-08: 1,468 of 1,679 companies and 1,110 of 1,162 role spellings are signed by the AI and not verified by a person.
- **Real cause:** by design (the AI may sign sector, role and seniority, saved unverified until a person confirms). The upload sheets themselves carry no mark of which values are unverified.
- **Options shown:** a person confirms the top recruiters (Rec.) / confirm everything / leave as is and label it. Where the label goes: ops log `run_summary` (Rec.) / dashboard only / both.
- **His answers:** "Leave as is, label it"; "In the workbook run_summary".
- **Correction found while logging:** `run_summary` already has a line "AI answers to confirm" with the note "Saved by an AI, used in the upload, not verified" (`scripts/pipeline.py` line 1454). Claude proposed the label without checking this. So the build step starts by reading that line on a real run.
- **Final fix (agreed, scope to confirm at build):**
  1. Read the existing `run_summary` line. If it already tells the reader how much of the sector and role data is an AI estimate, nothing is built and this becomes DROPPED.
  2. If it is not enough: split it into sectors and roles, and add the share of upload rows that rest on an unverified answer, worded "AI estimate, unverified".
  3. No change to who may sign what.
- **Checked at build (P81):** the existing line is one count of answers (sector, role and seniority mixed), with no share of rows. Not enough: "Build the split".
- **Built:** 4.0.0 (D94): three `run_summary` lines, `Sector: AI estimate, unverified` (placements_clean, alumni_clean) and `Role family: AI estimate, unverified` (alumni_clean), each "n of N rows (x%)". Seniority has no line of its own; it stays in the count line.
- **Status:** FIXED (P81, D94)

### F08 - `company_id` in the upload: keep or move

- **Seen at:** output review, upload workbook, `company_id` and `company_id_2` on the row sheets, `company_id` in `company_summary`.
- **His words:** "our operation team will process the data and will make a proper standard structure. Then uploading to that tool from for the campus or the institutes. They doesn't want this ID because they don't know this ID. So do we need to keep the ID in the upload file?"
- **What the review found (by reading the code, nothing run):**

  | Question | Answer |
  |---|---|
  | Does the tool read the upload back? | No. Matching uses `master/companies.csv` and `company_aliases.csv`; the summaries are worked out in memory before the file is written |
  | Can sheets link by name instead? | Yes inside one upload. No name is used by two IDs in the master (1,679 companies), and a rename to another company's spelling is refused (`scripts/master.py` line 386) |
  | What would need care | The ops log has no `company_id` column today (`AUDIT_COLS`), so "move" means adding one. Tests that check the column list. An old upload and a new one disagree after a rename (see F09) |
  | Not known | Whether the platform accepts extra columns, and how it identifies a company. A question for Univariety |

- **Options shown:** keep as today / move to the ops log (Rec.) / drop from both workbooks / check the platform template first.
- **His answer:** "Let's keep that company ID right now. We'll remove it later if it's required."
- **Final fix:** none. `company_id` stays in the upload (P46 holds). Reopen only if the platform rejects or does not need the column.
- **Status:** DROPPED (keep for now)

### F09 - After a rename or merge, earlier uploads carry the old company name

- **Seen at:** output review, while checking what breaks if `company_id` leaves the upload (F08).
- **The problem (made-up example):** Institute 1 is uploaded with "QRS". Later a person merges it into "Quantum Ridge Systems". Institute 2 is uploaded with the new name. By name, the platform shows two companies. The tool does not list which institutes used the old name and need a rerun and re-upload.
- **Real cause:** `master/company_pairs.csv` logs the merge, and each run's ops log has `company_combining`, but nothing links a company to the institutes whose uploads used it.
- **Options shown:** none yet.
- **His answer:** none; Claude parked it and he did not object.
- **Final fix:** not agreed. Take it up when a second institute is processed.
- **Status:** NEW (parked)

<!-- F10 onward come from the master review of 2026-12-08: Vivek asked what each master list is for and whether
     any part is redundant. Same rules as F05 to F09: review only, nothing built, not in docs/prompts.md. -->

### F10 - `branches.csv`: the `program_group` column is nearly unused

- **Seen at:** master review, `master/branches.csv` (columns `institute_id`, `alias`, `branch`, `program_group`).
- **His words:** "there are multiple master files are there. I want to know the reasons of each one. If there is anything is redundant or not much useful, we need to clear it off."
- **Real cause:** the group of a row comes from its degree (`master/degrees.csv`). The branch row's group is read only when the degree gave none (`scripts/clean.py` line 409). In the master on 2026-12-08 it is blank on 25 of the 33 institute rows.
- **Options shown:** log as a candidate and test before dropping (Rec.) / keep as is.
- **His answer:** "Log as candidate".
- **Final fix (agreed):**
  1. At build time, test whether any row still needs it: a row with a branch and no degree at all, and the `branch_only:` answer (`scripts/decide.py` line 277), which saves a group here.
  2. If no case needs it: drop the column from `branches.csv`, the header list in `scripts/master.py` (line 26), and the answer formats that take `|group`. If a case needs it: keep the column and close this as DROPPED.
- **Not checked:** found by reading the code. No test was run with the column removed.
- **Built (P82):** test result: the branch group was read only for an alumni row whose program is a bare branch, after a person gave its degree (it then overrode the degree's group) or answered unknown. INS0001's 15 saved degree answers are all B.Tech, the same group. His ruling "Drop it": column, `|group` answer form and the read removed.
- **Status:** FIXED (P82, D95)

### F11 - A general starter row merges two branches for every institute

- **Seen at:** master review, `master/branches.csv`, rows with a blank `institute_id` (they apply to every institute).
- **What the review found:** the general row `computer engineering` gives the branch `Computer Science and Engineering`. An institute that runs both as separate branches gets them merged with no question asked. This sits against the ruling that institute-specific answers come up in that institute's own sitting.
- **Options shown:** log it for removal, so each institute is asked (Rec.) / review all 33 starter rows / keep as is.
- **His answer:** "Log it for removal".
- **Final fix (agreed):**
  1. Remove the general row `computer engineering`. An institute that uses that spelling is asked once in its sitting, and the answer is saved under its own `institute_id`.
  2. Institute INS0001: check whether its files use that spelling. If they do, save its answer as an INS0001 row before the general row goes, so its upload does not change.
- **Not agreed:** a review of the other 32 general rows. He chose only this row.
- **Built (P82):** INS0001 writes `Computer Engineering` in both files and, in alumni, also `Computer Science and Engineering`. His ruling "Ask at its rerun": no INS0001 row saved; the question comes up at its rerun.
- **Status:** FIXED (P82, D95)

### F12 - `sectors.csv` and `role_families.csv` are pick-lists the tool does not enforce

- **Seen at:** master review, `master/sectors.csv` (25 rows) and `master/role_families.csv` (21 rows).
- **His words:** "review that all other master files and tell me what also are most not relevant and which all we can remove it if it's not making any impact on the processor."
- **Real cause:**

  | List | What the code does with it | Code |
  |---|---|---|
  | `sectors.csv` | Read only when a sector answer is saved: a value not in the list is added to it, with no question | `scripts/decide.py` (lines 252 to 255) |
  | `role_families.csv` | The same for a role family | `scripts/decide.py` (lines 305 to 308) |
  | Skill instructions | `references/answers.md` names `master/sectors.csv` as the list to answer from, and says a mistake "stays in `master/sectors.csv`". Nothing tells the AI to read `role_families.csv` | `references/answers.md` (lines 42, 125) |

  Made-up example: the answer "IT Service" becomes a 26th sector beside "IT Services". The same kind of gap as F03 (degrees and branches), which does not cover these two lists.
- **State on 2026-12-08:** clean. Every sector and role family in use is in its list (other than `Unknown` and blank).
- **Options shown:** log "ask before adding" (Rec.) / leave as is / log "remove both lists".
- **His answer:** "Log: ask before adding".
- **Final fix (agreed):**
  1. A sector or role family that is not in its list is not saved straight away: the tool says it is new, shows the closest values in the list, and saves it only when the person confirms it is a new one.
  2. Both lists stay. The skill instructions tell the AI to answer from `role_families.csv` the same way they do for `sectors.csv`.
  3. Update `references/answers.md`, SKILL.md, a D-entry, `CHANGELOG.md`; tests for a new value and for a near-miss.
- **Open at build time:** how the confirm is given (Claude's proposal: the same answer again with a `new:` prefix). Whether the AI, which may sign sector and role, may add a new value at all or only a person may.
- **Built (P82):** his rulings "new: prefix" and "No, person only".
- **Status:** FIXED (P82, D95)

### F13 - `settings.csv` repeats the defaults in the code

- **Seen at:** master review, `master/settings.csv` (7 rows: `recruiter_window_years` 2, `min_batch_records` 30, `header_scan_rows` 50, `close_match_ratio` 0.88, `pay_rupees_from` 100000, `pay_lpa_max` 200, `pay_lpa_min` 0.5).
- **Real cause:** every key is read through `Master.setting(key, default)` (`scripts/master.py` line 194), and each default in the code is the same number as in the file (`scripts/clean.py` line 247, `scripts/layout.py` lines 366 and 923, `scripts/pipeline.py` lines 214 to 216 and 1020 to 1021). A missing master file is read as empty, so with the file gone every output is the same.
- **Options shown:** keep, as the one place to tune a number without a code change (Rec.) / log for removal.
- **His answer:** "Log for removal". (Claude recommended keep; he chose removal.)
- **Final fix (agreed):**
  1. Remove `master/settings.csv` and its entry in the header list (`scripts/master.py` line 41). The seven numbers stay as constants in the code, in one place, each with its meaning in a comment.
  2. Cost he accepted: changing a number later (for example the recruiter window from 2 to 3 years) is a code change through skill-creator, not an edit to a list.
  3. Update SKILL.md (line 69 lists `settings.csv`), `docs/design.md`, the folder count "21 lists" in `CLAUDE.md` and `AGENTS.md`, a D-entry, `CHANGELOG.md`; the tests that name `settings.csv`.
- **Not checked:** found by reading the code. The tests were not run with the file removed.
- **Built (P82):** constants in `scripts/master.py`; `settings.csv` was also the test for "is this a master folder" in three places, now `companies.csv`.
- **Status:** FIXED (P82, D95)

### F14 - The tests copy the live master and fail on it

- **Seen at:** repo review, 2026-12-08, while checking whether `skills/raw-data-cleanup-workspace/` can be removed. First noted in `.handoffs/first-shared-run-ins0001.md` section 7 as "a candidate suggestion, not agreed".
- **What was measured (2026-12-08, made-up samples only):**

  | How the tests were run | Result |
  |---|---|
  | `python -m unittest discover -s tests` | 192 tests, 8 failures, 1 error |
  | `python skills/raw-data-cleanup-workspace/step-16/run_tests.py skills/raw-data-cleanup/scripts` | 192 tests, OK |

- **Real cause:** each test copies `skills/raw-data-cleanup/master` to a temporary folder (`tests/test_tool.py` lines 109 and 636). Since the first shared run, that master holds institute INS0001's answers (D68), so tests written for a starter master see companies, branches and layouts they do not expect. The step-16 harness swaps in `step-16/old_skill/master`, a copy of the master from before the run. That copy lives only in the ignored workspace folder (and in git history).
- **Why it matters:** the change-control rule says the tests are rerun and reported before a push. Today that only works through a file that is not in git. On another machine, or after the workspace is deleted, the tests fail.
- **Options shown:**

  | Option | What changes | Trade-off |
  |---|---|---|
  | A. A frozen starter master for the tests, in git (for example `tests/master/`) | The tests copy that folder, never the live master | One more copy of the starter lists to keep in step when a list gains a column |
  | B. Build the starter master in code at test start | No second copy on disk | The starter rows move into Python; harder to read |
  | C. Keep the harness, move it into `tests/` | Smallest change | Still needs a clean master copy somewhere, so it becomes A in practice |

- **His answer:** "Clean master in tests/" (option A), after asking for an example of the problem.
- **Final fix (agreed):**
  1. A starter master for the tests, in git, at `tests/master/`: the lists as they were before any institute's run (starter rows only, no company, no institute). Source: the master at the last commit before the first shared run, or `step-16/old_skill/master`; check the two match.
  2. `tests/test_tool.py` copies `tests/master/` wherever it copies the skill's master today (lines 109 and 636). The live master is never read by the tests.
  3. Done when `python -m unittest discover -s tests` gives 192 tests OK with no harness. Then F15 part 2 can go ahead.
  4. Rule to add to the skill's change notes: a change to a list's columns is made in `tests/master/` too.
- **Not checked:** the 9 failing tests were counted, not read one by one. If any fails for another reason, it shows up in step 3.
- **Built (P80, 2026-12-08):** `tests/master/` copied from `step-16/old_skill/master` (checked against commit 1b9dbcd: the same apart from line endings, plus the header-only `company_pairs.csv`). `tests/test_tool.py` copies it in both places and reads it in `Rules`; "master is not prefilled" now guards it; "skill folder holds everything" still lists the live master's files and also checks that `tests/master/` has the code's headings. Plain `python -m unittest discover -s tests`: 192 tests OK. CHANGELOG line, no version bump (Q3). Status: FIXED. F15 part 2 (delete `step-16`) may now go ahead on his word.
- **Status:** FIX AGREED

### F15 - `skills/raw-data-cleanup-workspace/` can be removed, in two parts

- **Seen at:** repo review, 2026-12-08.
- **His words:** "under the skill raw data cleanup workspace, can we remove this file also? Is it required for us or not? ... if it's removable, then let's add it to that skill fix."
- **What it is:** skill-creator's working folder: `skill-snapshot/` and `step-01/` to `step-16/`, one per fix step, each with a copy of the old skill, old and new outputs on the made-up samples, and compare or eval scripts. 1,046 files, 23 MB. Ignored by git (`.gitignore`: `skills/*-workspace/`), so none of it is in the repo and a deleted file cannot be brought back.
- **What depends on it:**

  | Part | Needed? | Why |
  |---|---|---|
  | `skill-snapshot/`, `step-01/` to `step-15/` | No | Nothing reads them. They are the before and after proof of each fix step; the words of each step are in `CHANGELOG.md` and `docs/decisions.md` |
  | `step-16/` (`run_tests.py`, `old_skill/master`) | Yes, today | The only way the tests pass (F14) |
  | Mentions | To update | `CLAUDE.md` and `AGENTS.md` folder map; `.handoffs/first-shared-run-ins0001.md` names the step-15 and step-16 harness |

- **Final fix (agreed in principle; he asked for removable items to be logged):**
  1. Now, on his word: delete `skill-snapshot/` and `step-01/` to `step-15/`. He does it or tells Claude to; it cannot be undone.
  2. After F14 is fixed and the tests pass without the harness: delete `step-16/` and the folder.
  3. Skill-creator makes the folder again on the next skill change (D78). The `.gitignore` line stays.
  4. Update the folder map in `CLAUDE.md` and `AGENTS.md` only if the folder is to stay gone; update the handoff's harness note.
- **Status:** FIX AGREED (remove, in two parts)

### Checked in the repo review, no issue logged

- **`samples/`:** kept, required. 22 made-up input files, in git, built by `tests/make_samples.py` (one, `s14_old_excel.xls`, is not built by the script and exists only as the committed file). Each `s01` to `s16` file is one hard layout (title rows, two heading rows, a semicolon CSV, pay units, one column per year, a totals row, a PDF, old Excel, the same year in two files); `demo_placements.xlsx` and `demo_alumni.csv` are the end-to-end demo. The tests read them, and they are the only files Claude may run the tool on. `samples/demo_output/` is rebuilt by the tests and ignored; it can be deleted at any time.

### Checked in the master review, no issue logged

- **Kept, required (removing any of them loses saved answers or breaks an output):** `companies.csv`, `company_aliases.csv`, `company_pairs.csv`, `degrees.csv`, `roles.csv`, `seniority_rules.csv`, `founder_titles.csv`, `offer_tags.csv`, `placeholders.csv`, `place_words.csv`, `salary_bands.csv` (the code has no built-in bands), `layouts.csv`, `layout_answers.csv`, `held_decisions.csv`, `institutes.csv`, `column_aliases.csv`, `column_words.csv`.
- **Columns that are written and never read, left alone (his ruling: "Leave them"):** `offer_tags.csv` `rule`; `layouts.csv` `confirmed_by` and `confirmed_on`; `added_on` in `companies.csv` and `institutes.csv`; `added_by` and `added_on` in `place_words.csv` and `column_words.csv`; the `note` text repeated on 1,452 rows of `companies.csv`. Also left alone: the `is_founder` column of `founder_titles.csv` and the unused `decided` path in `scripts/clean.py`.

- **`master/branches.csv` as a whole:** kept. It is the list that turns each branch spelling into one standard name; an institute's own row wins over a general row; a spelling not in it is asked once and saved. Its near-duplicate branch names (free-text answers) are already F03.

### Checked in the review, no issue logged

- **An institute file with its own company code column** (his question: "if that Institute 2 is using another ID for that company, so then how we will handle?"). The IDs are made only by the tool, from the one shared master, so an institute never brings one. If a file does have a "Company Code" heading beside "Company Name": "Company Name" is a known heading (`master/column_aliases.csv`) and takes the company field. "Company Code" is not known; its word "company" names a field another column already holds, so the tool does not map it and asks the person what the column is, with that as a hint (`scripts/layout.py` lines 724 to 811). The person answers `unused` and the column stays in `audit`. Found by reading the code; no sample file tests it. (Corrected 2026-12-08: this note first said the "two columns for one field" question at line 813 fires. It does not; the person is still asked, by the unknown-heading question.)
