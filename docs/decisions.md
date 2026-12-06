# Key decisions

Who decided, what, and why. Newest last. Counts come from `src/audit.py`.

| ID | Decision | Decided by | Why |
|---|---|---|---|
| D01 | Raw files are copied into `data/raw/`, never edited, never committed. | Vivek | Confidential institute data. File fingerprints are printed in every issue list so anyone can prove the data was not altered. |
| D02 | Two issue lists from one run: private (`output/`, real values) and public (`docs/`, masked). | Vivek | Proof needs real examples; the submission must not leak them. Masking keeps the shape (`Xxxxx` vs `XXXXX`) so case and spacing problems stay visible. |
| D03 | The audit uses only standard Python. No packages. | Claude | Ops can run it on any machine with Python. Nothing to install, nothing to break across 40 institutes. Cost: the Excel reader is hand-written and handles plain `.xlsx` only, not `.xls` or password-protected files. |
| D04 | Headings are matched through a list in `schema/audit_config.json`. An unknown heading is reported, never guessed. | Claude | Five sheets from one institute already use four heading sets. Guessing silently would put pay in the wrong column for some future institute. |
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
- Config file is `schema/audit_config.json`, not `schema/column_aliases.json` as the plan
  said. It holds the heading lists plus the other settings, so one file was simpler.

## Known limits of the audit itself

- Written from one institute's files. Other institutes will bring kinds of mess it has
  not seen. It reports unknown headings and unknown sheet names; it cannot report a
  problem nobody has thought of.
- It assumes row 1 of each sheet is the heading row. A file with a title above the
  headings will show up as "heading not recognised".
- "Nearly the same" company pairs use a similarity score. It misses typos in short names
  and can pair two truly different companies. That is why those are Human items.
