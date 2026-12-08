# Key decisions

Who decided, what, and why. Newest last. Counts come from `case-study/audit.py` (at `audit/audit.py` until D65).

| ID | Decision | Decided by | Why |
|---|---|---|---|
| D01 | Raw files are copied into `data/raw/`, never edited, never committed. | Vivek | Confidential institute data. File fingerprints are printed in every issue list so anyone can prove the data was not altered. |
| D02 | Two issue lists from one run: private (`output/`, real values) and public (`docs/`, masked). | Vivek | Proof needs real examples; the submission must not leak them. Masking keeps the shape (`Xxxxx` vs `XXXXX`) so case and spacing problems stay visible. |
| D03 | The audit uses only standard Python. No packages. | Claude | Ops can run it on any machine with Python. Nothing to install, nothing to break across 40 institutes. Cost: the Excel reader is hand-written and handles plain `.xlsx` only, not `.xls` or password-protected files. |
| D04 | Headings are matched through a list in `audit/audit_config.json`. An unknown heading is reported, never guessed. | Claude | Five sheets from one institute already use four heading sets. Guessing silently would put pay in the wrong column for some future institute. |
| D05 | Every issue is tagged Tool / Human / Limit. | Vivek asked; Claude defined | Tool = safe and identical every time. Human = one decision, then saved and reused. Limit = cannot be fixed; must be printed beside the insight. This is what lets ops run mostly unsupervised: they only stop on Human items. |
| D06 | Vivek's 12 issues: 9 right, 3 partly right, 0 wrong. | Checked by Claude | Partly right: (5) "duplicates" cannot be proven or disproven; (7) one UUID repeats, not several; (6) the ID shape is valid but its meaning needed a ruling. |
| D07 | Identical placement rows are never removed. | Vivek | 2,827 of 4,004 rows have an identical twin. With no student ID, a row pasted twice looks the same as two students with the same offer. Deleting would destroy real offers. |
| D08 | Company names are merged by tool only when they differ by case, spacing or hidden characters. Anything else (suffix, division, typo) is proposed and needs human approval. | Claude | A first, looser clean-up wrongly merged a parent group with one of its subsidiaries. A wrong merge corrupts rankings as badly as a missed one, and nobody notices. |
| D09 | Pay is LPA on all sheets. | Vivek (assumption) | Only one sheet states the unit. Values on all sheets fall in 2.4 to 54, which fits LPA. |
| D10 | `B.Tech EE` (2019-20 only) is Electrical Engineering. | Vivek | The data cannot tell. |
| D11 | One UUID = one alumnus. | Vivek | The data cannot prove it; IDs look like masked values. |
| D12 | High pay values (above 40 LPA, 7 rows) are flagged, not treated as errors. | Claude | One or two per year, at plausible top-offer levels. Insights should use the median so they are not swung by them. |
| D13 | The "untapped companies" number from this audit is an upper limit, not an answer. | Claude | It is alumni companies minus placement companies. Every spelling mismatch between the files adds a false "untapped" company. It must be recomputed after names are cleaned. |

## Clean-up tool (design and build)

| ID | Decision | Decided by | Why |
|---|---|---|---|
| D14 | Two workbooks per run, two passes, a review sitting run by the skill. Pass 2 only when nothing is pending. | Vivek (P16) | Ops get the full record; the platform gets only settled rows. |
| D15 | The repo is the tool. `master/` starts with general lists only; nothing is seeded from an institute's files. | Vivek (P16) | The tool must work for 40 institutes, not one. Supersedes D09 and D10 as tool rules: pay unit and `B.Tech EE` are settled in that institute's sitting. |
| D16 | One placement row = one placed student. Supersedes the wording of D07 ("offers"); identical rows are still never removed. | Vivek (P12) | No student ID exists. |
| D17 | A layout stage runs before cleaning: read any file, find the table and header, map columns to standard fields, check required fields, remember layouts. | Vivek (P23) | Institutes send different layouts and change them. Cleaning must never see a raw heading. |
| D18 | Ambiguity is validated with a person in the sitting, never silently assumed; every answer is saved. | Vivek (P24) | "The job is the same; only the input files differ." |
| D19 | `xlrd` is allowed, for reading `.xls` only. Narrows D03. | Vivek (P24) | Old Excel files cannot be read with standard Python. |
| D20 | Pay unit is never taken from the size of the numbers. Asked once per column. | Vivek (P24) | 650000 looks like rupees, but looking is not knowing. |
| D21 | Pass 2 may run with a refused sheet only after a person acknowledges the gap. | Vivek (P24) | A silently missing year would mislead. |
| D22 | CEO alone is not a founder. Founder, Co-founder, Owner, Business Owner are. "Business" alone goes to the sitting. | Vivek (P25) | Changed from P18/P19. |
| D23 | Skill name: `row-data-cleanup`. | Vivek (P26) | |
| D24 | Build details not covered by a ruling are listed in `docs/design.md` section 18. | Claude | Most take the cautious side; listed so Vivek can overturn any. |
| D25 | A row is dropped as a footer only at the very end of a table and only when it clearly is not a record. Otherwise it is data, or held as `not_data_unclear`. | Claude, after the independent check | The first build dropped a real row whose company began with "Total". One placement row = one placed student. |
| D26 | Company spelling key ignores case and spaces only. A difference in punctuation is asked, never merged. | Claude, after the independent check | The first build merged names that differed by punctuation, which design section 6 does not allow. |
| D27 | A college is marked `education` only when a person gives the sector `Education`. The keyword list was removed. | Claude, after the independent check | "The skill never decides on its own." |
| D28 | Founder and owner words were removed from the seniority list. | Claude, after the independent check | "Product Owner" was read as Leadership. |
| D30 | A footer-like row with data after it is held (`not_data_unclear`); summary words (Average, Highest, Median, ...) were added to the footer list. | Claude, after the third check | "Total" and "Average" rows were becoming placements. |
| D31 | A record ID is never given out twice: a held-row decision that reuses an ID is refused. | Claude, after the third check | The upload held the same alumni ID twice. |
| D32 | MVP: one repo for ops and builders. Ops use only the skill `/row-data-cleanup`. Splitting into a self-contained skill, with builders' seed lists kept apart from ops' learned lists, is a later version. | Vivek (P29) | First version; the assignment asks for a working, repeatable clean-up, not packaging. |
| D33 | `master/` is the team's shared memory in git. The skill pulls before a run and commits `master/` after a sitting, on the person's yes. Union merge keeps both people's rows. | Vivek (P32) | "Next time, if any new files are running, these same companies will not be a blocker." |
| D34 | This submission's own run uses a private copy (`--master output/master`), so no real name from the assignment files is committed. | Vivek (P33) | Keeps "no real values in committed files" while the tool is still shared by design. |
| D35 | The six seed headings equal to the assignment files' headings are removed from `master/column_aliases.csv` (7 rows; one heading sat in both tables). | Vivek (P32) | Nothing in `master/` is pre-filled from an institute's data. |
| D36 | Pay ends in one form, LPA. 100000 or more is rupees per year, converted with no question. Narrows D20 to numbers below 100000. | Vivek (P32, P33) | "If there is 8 lakh, there is an 800000 sort of format, so it should be considered as 8 lakh." |
| D37 | A result above 200 LPA is held for a person; the fixed rule does not apply where the unit is stated as rupees per month. | Claude | 45000 under an LPA heading cannot be right either way. Both numbers are settings. |
| D38 | "&" and "and" in a company name: asked, never merged. | Vivek (P32) | Fits D26. |
| D39 | Skill renamed `raw-data-cleanup`. Supersedes D23. | Vivek (P33) | The data is raw data. |
| D40 | A sheet of student counts: the tool suggests nothing; the ops person picks each time, leave out or expand. Expanded records have blank pay. Changes design section 17 row 3. | Vivek (P34) | "Ops person picks each time." |
| D41 | The tool stops when one institute ID belongs to two institutes. | Claude | Follows from D33: two people can add an institute at the same time. |
| D42 | All 14 defects of the fourth independent check are fixed before the first real run. Details: design section 18 rows 40-50. | Vivek (P35) | Output he can trust when he reviews it. |
| D43 | A pay typed by a person for a held row follows the fixed rule too: `pay=800000` is 8 LPA. | Vivek (P35) | One rule for the same number, wherever it comes from. |
| D44 | A result below 0.5 LPA is held for a person (`pay_lpa_min`). | Claude | 6 rupees a year cannot be right; a held row costs one answer. Vivek can change the figure. |
| D45 | A cell that is exactly a footer word ("Average", "Total") is held wherever it sits, never a silent company. | Claude | Cautious side: hold, do not drop and do not accept. |
| D29 | `decide.py undo` added. A decision signed by an AI is refused (except the founder item, with a reason). | Claude, after the independent check | A wrong answer had no fix except editing `master/` by hand; the AI gate could be passed by signing "Claude". |

## Corrections to things said earlier in chat

- Two company names were reported as possibly "damaged characters". The script shows they
  are valid: one curly apostrophe and one accented letter. No damaged characters exist in
  either file. The odd display was the terminal, not the data.
- Config file is `audit/audit_config.json`, not `schema/column_aliases.json` as the plan
  said. It holds the heading lists plus the other settings, so one file was simpler.

## Known limits of the audit itself

- Written from one institute's files. Other institutes will bring kinds of mess it has
  not seen. It reports unknown headings and unknown sheet names; it cannot report a
  problem nobody has thought of.
- It assumes row 1 of each sheet is the heading row. A file with a title above the
  headings will show up as "heading not recognised".
- "Nearly the same" company pairs use a similarity score. It misses typos in short names
  and can pair two truly different companies. That is why those are Human items.

## Ready for the first real-data test (P38, P39)

| # | Decision | Decided by | Why |
|---|---|---|---|
| D46 | The skill is one self-contained folder, `skills/raw-data-cleanup/` (instructions, scripts, 18 master lists). `src/`, root `master/`, `schema/`, `skill/` are gone; a 7-line pointer in `.claude/skills/` makes the slash command work. | Vivek (P38, popup) | One copy of each thing; anyone can install just the folder. |
| D47 | "Fixed" rule files are never hand-edited, but `decide.py` may still add a row to `sectors`, `role_families`, `offer_tags`, `founder_titles` for a decision a person made. Stays at 18 files. | Vivek (popup) | The person decides; splitting the files would add four more. |
| D48 | One graduating year in two files or sheets stops for a person: keep both, keep one, or merge. Merge = each distinct clean record (degree, branch, company, pay) is kept as many times as the source that has it most. Placements only. | Vivek (P38, popup); exact rule by Claude | Two files for a year were double-counted silently. Alumni already follow one UUID = one alumnus. |
| D49 | The tests keep one made-up demo run's two workbooks in `samples/demo_output/` (ignored). | Vivek (popup) | A fresh example to open without a separate sample run. |
| D50 | Outputs go to `<folder of the first input file>/output/<run_id>/`. The tool refuses an output folder inside the skill, and refuses two input files with the same name. | Vivek (P38); details by Claude | Outputs never mix with the tool. Counts and questions name a file by its name. |
| D51 | Pay: `year` and `month` are unit words only after `per` or `a`; `p`, `a`, `m` only as `p a`, `p m`; a dash outside a range, a range ending in a calendar year, and `6.50,000` are held. A rupee amount under 1000 stated in the cell is held as "too small to be a salary". NaN is held, not a crash. | Vivek asked for the fix; rules by Claude | Check 7: `1 year` read as 1 LPA, `6 -` as 6, `12-2023` as 12. |
| D52 | Pay: `CTC 6.5 LPA`, `Rs 6-8 LPA`, `6 LPA - 8 LPA` are read; the range question is raised for the range forms. | Claude (in the approved plan) | Ordinary spellings; holding them only makes work. |
| D53 | A two-row heading is joined without a question only when the lower row names two known fields, or a saved layout or answer says so. Otherwise the person picks `rows 1-2` or `row 1`. | Vivek asked for the fix; rule by Claude | Check 7: a first data row was swallowed as a heading row. |
| D54 | Ops workbook gains `row_balance`, `before_after`, `suggestions`. The same per-sheet lines are in `run_summary` and printed after each pass. | Vivek (P38) | He must be able to check nothing was lost and show before / after. |
| D55 | Change control: SKILL.md rule, `suggestions` sheet with `pipeline.py suggest`, `.claude/settings.json` ask rules, `CHANGELOG.md` with a version. | Vivek (P38) | The skill never changes itself without his yes. |

## After the eighth independent check (P40)

| # | Decision | Decided by | Why |
|---|---|---|---|
| D56 | A year-overlap answer is keyed on the year, the source names and the files' fingerprints. | Vivek approved the fix; key by Claude | Same file names with other rows reused an old answer. |
| D57 | A held row's ID includes its file and sheet (and table number). | Vivek approved; detail by Claude | A decision leaked to a same-looking row in another year. Cost: the same row in a renamed file is asked again. |
| D58 | A typed pay must fit the LPA range. Outside it, the row stays held and the person is asked again; `pay_confirmed=yes` takes a rare pay. Replaces the earlier "typed pay is not checked" (design 18 row 54). | Vivek (P40); the confirm word by Claude | "because the heading is lpa it should need to match in lpa". |
| D59 | Two tables on one sheet are two sources: the same year raises the overlap question, and each has its own balance line. | Vivek approved | Double count with no question. Cost: a sheet with one table per branch is asked once per year. |
| D60 | Every skipped sheet, duplicate file and waiting sheet has a `row_balance` line; the total line is `SEE LINES` unless every line is OK. | Vivek approved | Nothing may be left out silently. |
| D61 | Pass 1 always removes an upload workbook from an earlier pass 2. | Vivek approved | A stale upload outlived an undone answer. |
| D62 | Check 8 defect 8 is not fixed: `6 per annum`, `CTC 6.5`, `1.2 cr`, `45K per month` under a heading with no unit stay held. | Vivek (popup) | Held rows cost an answer; a looser reader can cost a wrong pay. |
| D63 | Root `output/` is removed. The Part 1 full issue list lives in `private/` (ignored); `audit/audit.py` writes there by default. The old demo run and the superseded `output/output_structure.md` were deleted. Replaces the folder named in D02. | Vivek (P42) | The skill writes next to the input files, so the root folder had no live purpose and caused confusion. |
| D64 | Real input files live outside the repo and are named in chat when the skill is called. `data/` and its ignore line are removed. Replaces D01. Claude runs the tool on real files only when Vivek calls the skill and gives the paths. | Vivek (P43) | Files and their outputs outside the repo cannot be committed by mistake. Cost: no ignore line as a safety net if a raw file is dropped into the repo. |
| D65 | `audit/` is folded into `case-study/`: the Part 1 script, its settings and the masked issue list sit together, labelled as evidence and not part of the tool. Both issue lists are kept: the masked one is the Part 1 deliverable, `private/issues_full.md` is the answer key for checking the first real run. | Vivek (P44) | The skill is the only tool; a script at root looked like a second one. |
| D66 | First real run (private, institute recorded as a test placeholder): sector and role values were classified by Claude and recorded through `decide.py` under the ops person's name, without item review. Values Claude could not tell were left blank. Exception to "the skill never decides" for this run only; the skill was not changed. | Vivek (P45), after being told the log would name a person for values they did not see | ~3,000 items with no suggestion; about 200 rounds in chat. Cost: `decided_by` in this run's ops log does not show who really chose sector and role. |
| D67 | Short branch codes with no clear meaning (`ee`, `ece` in the two oldest sheets) are left blank, not guessed. CSE specialisations stay separate branches. | Vivek (P45) | Web research gave the usual meaning; the institute's own files suggested another. |

## After the first real run (P46 to P55)

| # | Decision | Decided by | Why |
|---|---|---|---|
| D68 | One master: the skill's `master/` in git, real company and institute names included. A company a person confirms is verified and never asked again. Replaces D34 and the CLAUDE.md lines "private run" and "no real values in committed files" (for `master/` only). | Vivek (P46) | "It should be in that Git only." Cost: names pushed to git stay in its history for good. |
| D69 | Seeding: fix the tool first, then a shared rerun with `--suggest-from` the private master. Its answers are suggestions a person confirms in bulk, never copied in as verified. | Claude, on Vivek's "you do what is the best suggestion" (P46) | The private master's sector and role values were Claude's (D66). |
| D70 | Every value question has four ways out: approve, correct, `Unknown` (saved, never blank) or remove the rows. Remove only for branch, degree, offer tag, year and missing degree or branch. Removed rows are listed in `held_rows` as `removed_by_person`. Replaces D67's "left blank". | Vivek (P46, P50) | "If the user also doesn't know, there should be an option." Blocking items only, so a sector or role never removes a record. |
| D71 | `placement_id` = `P-<year>-<6 hex of institute + raw cells>`; first of identical rows bare, repeats `-02`. | Vivek (P46, P48) | Short and stable; a later master change does not move it. |
| D72 | The AI researches and proposes; a person decides. The AI may sign sector, role and seniority only, under its own name with a reason: used, unverified, on a confirm list that does not block pass 2. `decided_by` shows who really chose. Replaces the founder exception in D29. | Vivek (P46, P52) | D66 put a person's name on values they never saw. |
| D73 | Outputs: `output/<Institute Name>/` holds the ops log and upload workbooks; `work/<run_id>/` the working files. Replaces the folder in D50. | Vivek (P46) | Two files the ops person needs, apart from the tool's working files. |
| D74 | Two companies in one cell: one row, second company in `company_id_2`, `company_name_2`, `offer_type_2`; the person keeps A, B, both, or removes. `students_with_two_offers` in batch_summary. Offer type with no tag = Placement; labels Placement / PPO. | Vivek (P46, P47) | One placement row = one placed student; never split a row. |
| D75 | Founder = role family Founder (Founder, Co-founder, Owner, Business Owner, Proprietor, Entrepreneur); Product, Process, Solution Owner are employees; `is_founder` dropped; no founder question. Narrows D22. | Vivek (P46, P49) | A fixed master rule, not an AI decision. |
| D76 | A title no level word places is asked once (`seniority`); the AI proposes the market level, a person confirms; saved as a title row. | Vivek (P46, P52) | Seniority was blank for most plain titles. |
| D77 | Upload: four sheets, no `institute_id`, `company_name` and `sector` beside `company_id`, Title Case values, `uuid` = raw UUID. | Vivek (P46, P48) | His issue list. |
| D78 | Skill updates go through skill-creator: code-only steps by snapshot compare and tests; SKILL.md steps by the full eval loop. | Vivek (P47) | Proof the change helps, not only that tests pass. |
| D79 | A heading no alias knows takes the one field its words name, only when no other column claims it; a plain first row is the heading without a question; one heading question per layout. | Claude, in the approved plan (P53) | Layout questions on the samples fell 8 -> 4. Cost: broad words (`year`, `role`) may map a column; watch `column word` lines. |
| D80 | SKILL.md 3.3.2: a shared run is the default; a private trial only when the person asks, never chosen by the AI. | Claude, from D68 (P55) | The old default ("if unsure, private") contradicted D68. |
| D81 | A company pass 1 saves to the master carries the note "Added by pass 1; confirmed when a person answers its sector"; a person's sector answer clears it and verifies the company; `run_summary` counts the rows still marked (3.3.3). Chosen over holding new companies in the run until confirmed, and over docs only. | Vivek (P58) | The verify (step 14) found unseen names going into the shared git master with nothing marking them. An abandoned run is undone with `git checkout` on `master/`. |
| D82 | `master/branches.csv` holds one standard Indian (AICTE-style) name per branch; raw spellings are aliases. Computer Science Engineering and Computer Engineering merge into Computer Science and Engineering; "&" spellings get aliases; Computer Science, EE vs EEE, Instrumentation vs E&I, Production vs Industrial, AI&DS vs AI&ML vs Data Science stay apart. Short codes stay per institute. Generic names, not institute data, so the "nothing pre-filled" rule holds (3.3.4). | Vivek (P59), on Claude's per-pair recommendations | One department was split across four names; a B.Sc "Computer Science" must not read as an engineering branch. |
| D83 | `master/companies.csv` stays empty until his shared rerun fills it: pass 1 adds names, the sitting confirms sectors from the private master's suggestions, then master/ is committed. No import of the private master. | Vivek (P59), restating D69 | Names no person has confirmed do not go into git. |
| D84 | Group companies in the `company` check: internal units, labs, captive centres and unlisted subsidiaries roll up to the parent; separately listed or distinct businesses (an energy spin-off, a listed software subsidiary, a listed steel arm, a JV) stay their own company. | Vivek (P65, "Mix") | One rule for top-recruiter counts. Applied to 33 + 9 items in run INS0001. |
| D85 | Sector, role and seniority items with 5 or more rows go to the person in groups of 15; the long tail (under 5 rows) is signed by Claude with a reason, unverified, on the confirm list (D72). | Vivek (P65, "C. Split") | 298 items covered 68% of sector rows; reviewing all 3,330 was about 220 screens. |
| D86 | A job title with no function stated: manager-type (Manager, Director, VP, Associate) = role family Management; engineer-type (Engineer, Senior / Lead / Associate Engineer, Graduate Engineer Trainee, Intern) = Unknown. | Vivek (P65) | The title alone cannot tell software from core engineering; Other would read as a known answer. |
| D87 | A held row with a blank or unreadable company, pay, placement year or alumni batch takes the answer `unknown`: the row is kept with that value `Unknown`, never a blank. Company Unknown counts as placed, never as a recruiter; pay Unknown is out of pay figures; year Unknown has its own batch_summary line and is out of year trends. Not for record IDs, ID conflicts or two companies in one cell. Overrides P50 "never for a year" (raw-data-cleanup 3.4.0, F01). | Vivek (P61) | He wants a row kept as nil rather than removed when a value is missing; 25 alumni rows of run INS0001 had batch `#VALUE!`. |
| D88 | One company under two names (F04, raw-data-cleanup 3.5.0): the company check also asks on initials and on one core starting or ending with the other; two known companies are asked as `company_pair` (rules, or the AI's pairs through `pipeline.py pairs`); only a person merges. A merge keeps the full, current name; old names and initials stay spellings. Answers live in the new `master/company_pairs.csv` (same / different, with what undo needs). Every combined spelling is listed in the ops log sheet `company_combining`. Known pairs that the earlier checks (core, spelling, whole words inside) would catch are not asked again. | Vivek (P66, P68) | Run INS0001 had three companies split in two; there was no way to merge two known companies or to review how names were combined. |
| D89 | Claude may run `decide.py` signed with the person's name for an answer the person chose in the conversation (popup or own words), on their instruction, and logs that it ran it on their order. Claude never signs its own answer with a person's name (D72 unchanged). SKILL.md 3.5.2, CLAUDE.md. | Vivek (P71, "A. Claude runs my answers") | He chose all 49 pair answers in popups and asked Claude to run them; typing long commands was friction, the choice stays his. |
| D90 | Assumption: companies are counted at parent level. A unit, office, hiring track or captive centre of a group is kept rolled into the parent (D84 merges stay as they are). A unit-level split is left as a future master-rule change (run suggestion S-4). | Vivek (P75) | One recruiter count per group. Cost: the data cannot show which unit of a group hires. |
| D91 | Assumption: a company taken over by another is counted under the current owner. The old name stays a spelling, so an offer from before the takeover counts under the buyer. | Vivek (P75) | Top recruiters reflect who employs alumni today. Cost: year trends show the buyer hiring in years when the old firm was still separate. |
| D92 | Master company names follow one style: Title Case; no legal suffix (Pvt Ltd, Private Limited, Ltd, Limited, Inc, LLC, LLP, GmbH, Pty); no stray punctuation; typos fixed. Short capitals stay as acronyms and mixed-case brands stay as written; a name the person gives with its legal word keeps it. Every old name stays a spelling; each rename is logged in `company_pairs.csv` (`spelling:name-style`) and can be undone. Applied to 373 names of run INS0001 from a list he approved. New names from later runs are not styled automatically (a tool change, not made). | Vivek (P75, P76 "Apply all 373") | One clean name per company in the upload and the dashboard. |
| D93 | The tests copy a starter master kept in git at `tests/master/` (21 lists, starter rows only, no institute, no company; taken from the master before the first shared run, commit 1b9dbcd, plus the header-only `company_pairs.csv`). They never read the skill's live master, except one test that checks the live master has all 21 lists and that `tests/master/` has the same headings as the code. A change to a list's columns is made in `tests/master/` too. No skill version change. | Vivek (P80; F14 "Clean master in tests/") | Since D68 the live master holds real runs' answers. The tests failed on it (8 failures, 1 error) and passed only through a harness in the ignored workspace folder. |
