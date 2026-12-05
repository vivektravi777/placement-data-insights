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
