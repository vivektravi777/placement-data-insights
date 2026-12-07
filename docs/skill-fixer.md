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
- **Status:** FIX AGREED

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
