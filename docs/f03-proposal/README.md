# F03 proposal: standard degrees, branches, spellings and the degree-branch link

Status: CONFIRMED by Vivek (P84). Review (P84): "Approve official, check rest": rows sourced from UGC or AICTE set `verified=yes`; then the `common use` rows and all pairs: "Approve all". Every row is now `verified=yes`. Master still untouched: building it in is the next F03 step.

Nothing here is in `skills/raw-data-cleanup/master/` yet. Scope (P83 ruling): core set.

## Files

| File | Rows | One row is |
|---|---|---|
| `degrees.csv` | 40 | a standard degree: name, full name, level, program group, source |
| `degree_aliases.csv` | 137 | a spelling (already normalised: lower case, punctuation as spaces) that means one standard degree |
| `branches.csv` | 91 | a standard branch, marked `engineering`, `non-engineering`, or both |
| `branch_aliases.csv` | 193 | a spelling that means one standard branch (general rows only, no institute rows) |
| `degree_branches.csv` | 465 | a branch allowed under a degree. A pair not in this list becomes a question |

## Sources

| Source label | What it is | How it was read |
|---|---|---|
| `UGC Specification of Degrees 2014` + `source_ref` | UGC notification of 5 July 2014, schedule row number | UGC Compendium of Regulations 1957-2023, e-book pages 1088-1109 (ugc.gov.in) |
| `UGC 2014, 4th amendment 2022` | Amendment of 3 March 2022 (adds B.F.Tech, MCA becomes 2 years) | Same e-book, page 1109 |
| `AICTE APH 2023-24 core branch` / `emerging area` | AICTE Approval Process Handbook 2023-24, clause 1.5.7, and its FAQ | aicte.gov.in PDFs, text extracted |
| `AICTE APH 2019-20 App. 2.3` | "Approved Nomenclature of Courses", UG Engineering and Technology (228 names) | aicte.gov.in PDF, text extracted |
| `common use` | Not in either official list; the name colleges commonly use | Claude's proposal, check it |

Limits: the 2026 fifth UGC amendment (33 new degrees) was not read. AICTE's appendix is from 2019-20; the 2023-24
handbook's appendix was not in the PDF that was read. The emerging-area branch titles (for example "Artificial
Intelligence and Data Science") are the titles colleges use; AICTE lists only the area ("Artificial Intelligence",
"Data Sciences").

## How it was built

- Degree names already in the master are kept as they are (B.Tech, B.Sc, BA, MBA), so nothing in a past upload is renamed.
- Every general (not institute) spelling, degree and branch already in the master is covered. A script checked this.
- Spellings are made for each name: with and without dots, with and without spaces, spaced initials (`m b a`), the
  full name, "and" left out, "engg" for "engineering".
- Left out on purpose, so they are asked instead: short codes (`cse`, `hr`, `iot`, the rule "short codes are never
  guessed"), and spellings that read as words or other degrees (`me`, `bed`, `med`, `march`, `ms`).
- No spelling means both a degree and a branch. No spelling points at two standards.
- The link: every engineering branch under B.Tech, B.E., M.Tech, M.E. and Diploma (Engineering); any branch under
  Ph.D; the rest pair by pair (for example Computer Science under B.Sc and M.Sc only; BCA takes Computer
  Applications). B.Voc has no link, so every B.Voc pair is asked.
- Branches used by both sides: Biotechnology, Information Technology and Data Science sit under B.Tech and under B.Sc.

## Changes against the current master

| Item | Now | Proposed |
|---|---|---|
| MCA program group | Other | Arts and Science (Q1) |
| New degrees | none | BCA, B.Arch, M.Arch, B.Pharm, M.Pharm, Pharm.D, MBBS, BDS, LLM, BA LLB, B.Ed, M.Ed, Ph.D, Diploma (Engineering), BMS, MMS, BSW, MSW, BHMCT, B.Voc |
| An institute's "Interior Design and Decoration" | own standard name | standard "Interior Design"; the old text stays a spelling (Q6) |
| Branch rows with no group | 12 rows | not needed: the group comes from the degree (P83, F10) |

## Open questions for Vivek

| # | Question | Proposed | Other choices | His ruling (P84) |
|---|---|---|---|---|
| Q1 | Program group of BCA and MCA | Arts and Science | Other (MCA today); Engineering | "Arts and Science" |
| Q2 | Program group of B.Arch and M.Arch | Design | Other; Engineering | "Design" |
| Q3 | Ph.D | group Other, any branch allowed | group from its branch (needs a code change) | "Other, any branch" |
| Q4 | Diploma (Engineering) | group Engineering, level Diploma | group Other (kept out of branch comparisons) | "Engineering" |
| Q5 | Program group of BHMCT | Management | Other | "Management" |
| Q6 | Rename "Interior Design and Decoration" to "Interior Design" | rename, keep the old text as a spelling | keep both as standards | "Rename, keep spelling" |

## Not in this proposal

- Institute-specific spellings (short codes such as `ee`). They stay per institute and move over at build time.
- Script changes. F03's revised order: data first, then judge which of F03's code steps are still needed.
