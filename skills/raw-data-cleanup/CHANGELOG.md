# Changelog: raw-data-cleanup

The skill never changes itself. A run that finds a script bug, a wrong rule or a missing
case writes it to the `suggestions` sheet of the ops workbook. Each change is applied only
after the owner says yes to that one item, and adds a line here.

Version: MAJOR.MINOR.PATCH. PATCH = a fix that changes no output format. MINOR = a new
rule, question or sheet. MAJOR = the upload workbook's columns change.

| Version | Date | What changed | Why | Found by |
|---|---|---|---|---|
| 1.0.0 | 2026-12-06 | First self-contained version: `scripts/`, `master/` (18 lists), `references/`. Outputs go next to the input files. | Anyone who installs only this folder can run it. | Build, before the first real-data test |
| 1.0.0 | 2026-12-06 | Pay reader: a length of time (`1 year`), a dangling dash (`6 -`), a stray letter (`6a`), a date (`12-2023`) and `6.50,000` are held, never read as a number. A numeric cell holding NaN is held instead of crashing. `CTC 6.5 LPA`, `Rs 6-8 LPA`, `6 LPA - 8 LPA` are read. | A wrong pay must not reach the upload. | Independent check 7 |
| 1.0.0 | 2026-12-06 | Two-row heading: joined without a question only when the lower row names two fields or a saved answer says so; otherwise asked. | A first data row was being swallowed as a heading row. | Independent check 7 |
| 1.0.0 | 2026-12-06 | New question `year_overlap`: one graduating year in two files or sheets stops for keep both / keep one / merge. | Two files for one year were double-counted silently. | Owner's requirement |
| 1.0.1 | 2026-12-06 | A year-overlap answer is tied to the files' contents, not only their names. | The same names with other rows reused an old "keep one" and dropped rows unasked. | Independent check 8, defect 1; approved by the owner |
| 1.0.1 | 2026-12-06 | A held row's ID includes its file and sheet. | A decision for one held row was reused for a same-looking row in another year. | Check 8, defect 2; approved |
| 1.0.1 | 2026-12-06 | A typed pay must fit the LPA range (0.5 to 200); outside it the row stays held and the person is asked again. `pay_confirmed=yes` takes a rare pay. | `pay=45000` was saved as 45000 LPA. | Check 8, defect 3; owner's ruling P40 |
| 1.0.1 | 2026-12-06 | Two tables on one sheet for one year raise the overlap question; `row_balance` has a line per table. | They were double-counted and the balance showed 2 rows in, 4 records. | Check 8, defect 4; approved |
| 1.0.1 | 2026-12-06 | `row_balance` has a line for every skipped sheet, duplicate file and sheet waiting on a layout question; the total says `SEE LINES` unless every line is OK. | Sheets could be left out with no line anywhere. | Check 8, defect 5; approved |
| 1.0.1 | 2026-12-06 | Pass 1 removes an upload workbook left by an earlier pass 2. | After an undo the old upload stayed in the run folder. | Check 8, defect 6; approved |
| 1.0.1 | 2026-12-06 | The output-folder guard ignores letter case; pass 1 prints the full script path; long file names keep both ends. SKILL.md wording corrected. | `c:\...` slipped past the guard. | Check 8, defects 7 and 9; approved |
| 1.0.0 | 2026-12-06 | Ops workbook: `row_balance` (rows in and out per file and sheet), `before_after`, `suggestions`. New command `pipeline.py suggest`. | The owner must be able to check that nothing was lost, and approve every change to the tool. | Owner's requirement |
