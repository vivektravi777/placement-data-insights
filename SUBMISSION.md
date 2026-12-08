# Submission: Placement Data -> Insights

APM / PM first-round assignment, Univariety. Track: Placement Data -> Insights.

| Part of the brief | Where it is |
|---|---|
| The four written answers | Section 1, below |
| Part 1, documented issue list | Section 2 (grouped summary) and `case-study/issue_list.md` (full list with proof) |
| Part 2, make it usable (before / after) | Section 3 |
| Part 3, safe to run unsupervised | Section 4 |
| Evidence: prompts | Section 5 and `docs/prompts.md` (every prompt, word for word) |
| Demo | Section 6: the skill `skills/raw-data-cleanup/` |

All company, person and institute values in this document and in `docs/` are masked or made
up. The raw files were never changed and are not in the repo.

---

## 1. The four questions

### Q1. Tool and model choice (~80 words)

I used **Claude Code** (Anthropic's coding agent, Claude Opus) as the main builder, and
**Codex** (OpenAI) as a second agent on the same repo, working from the same rules file
(`AGENTS.md`). The job was not a chat answer: it was reading messy Excel files, writing and
testing a repeatable script, and logging every decision. That needs an agent that runs code on
my machine and proves its claims on the real file, not a chat window guessing from a pasted
sample. I would switch if the files could not leave a locked-down environment.

### Q2. Trust and validation (~230 words)

I did not trust any number until it could be checked by a machine, not by my eyes.

- **Nothing lost.** Every run writes a `row_balance` line per file and sheet: rows in = rows
  out + waiting + held + out of scope + kept out + merged. Any line not `OK` blocks the upload.
  The real run: 4,004 placements in, 4,002 out, 2 kept out by a person; 2,155 alumni in, 2,154
  out, 1 kept out.
- **Ground truth first.** Part 1 produced an independent issue list from a separate audit
  script. It became the answer key for the first real run.
- **Schema and range checks.** Pass 2 refuses a blank required field. Pay must end in LPA and
  sit between 0.5 and 200; outside that, the row is held, even when a person typed it, until
  the person confirms the rare value on purpose.
- **Fingerprints.** Every input is hashed, so anyone can prove the raw file was not altered.
- **Trace of every change.** `before_after` and `change_log` show the raw value next to the
  clean one; `company_combining` lists every spelling folded into each company.
- **Confidence made visible.** Values the AI estimated (sector, role) are saved as unverified,
  and `run_summary` prints their share of the upload ("AI estimate, unverified").
- **Tests.** 201 automated tests on about 20 made-up files that copy real messes (title rows,
  two-row headings, pay in rupees, two companies in one cell, a PDF renamed `.xlsx`).
- **Independent checks.** Eight times, a fresh AI agent that had not written the code
  reviewed it against the rules. Each found real defects (for example a real row dropped
  because the company began with "Total").

### Q3. Where I did not trust the AI (~230 words)

**Where it was wrong: merging company names.** The AI's first clean-up merged company
spellings by "looks similar". In the result, a parent group and one of its separately listed
subsidiaries became one recruiter. The rankings looked clean and plausible. That is the danger:
a wrong merge corrupts "top recruiters" as badly as a missed one, and nobody notices.

**How I caught it.** I checked the merged groups against the raw spellings instead of trusting
the summary. A later independent check found a second case: names that differed only by
punctuation were also being merged.

**What I did.** I changed the rule (D08, D26). The tool merges on its own only when names
differ by case, spaces or hidden characters. Anything else (a suffix, a division, a one-letter
difference, "&" vs "and") becomes a question for a person. The answer is saved, so it is never
asked again for any institute. A merge keeps every old spelling, and can be undone.

I also stopped the AI from signing for people. In the first real run, about 3,000 sector and
role values were classified by the AI but logged under the ops person's name. Now the AI may
answer only sector, role and seniority, under its own name, marked unverified.

**Making it automatic.** Built: an unapproved merge is a pending question, and pass 2 will not
write the upload while any question is pending. Every run writes `company_combining` (each
merged spelling and who decided it) and prints the share of upload rows resting on unverified
AI values. Next step, not built yet: a set threshold on that share that stops the upload.

### Q4. Scaling to 100,000 records (~140 words)

What breaks first is **people, not code**.

- **Review load.** One institute raised about 3,300 sector and role items. At 40 institutes
  the review sitting becomes the bottleneck. Ask an engineer for a batch review screen, and
  rules that auto-approve high-confidence repeats.
- **The shared master lists.** Company and branch answers live in CSV files in git. With many
  people editing at once, conflicts and silent duplicates grow. Move them to a database with a
  real company ID and an audit trail.
- **Company matching.** Comparing every name with every other grows with the square of the
  list. It needs indexing, and false "same company" pairs will rise.
- **AI drift.** AI-estimated sectors pile up unverified. Track the unverified share per
  institute and alert when it rises.
- **New file layouts.** Each institute brings mess not seen before; unknown headings must keep
  stopping the run, never be guessed.

---

## 2. Part 1: issue list, grouped

Full list with proof and counts: `case-study/issue_list.md` (38 issues, made by
`case-study/audit.py`, which only reads the files). Fix by: **Tool** = safe and the same every
time; **Human** = a person decides once, the answer is saved and reused; **Limit** = cannot be
fixed with these files, so it is stated next to the insight.

| Group | Issues (ID: issue, count) | Fix by |
|---|---|---|
| **Structural** | P01 headings differ between sheets (4); P06 branch split over two columns (1); P09 branch typed in the degree column (1); P13 pay heading has no unit (4); P25 no role or sector column; A19 no pay, no snapshot date in alumni | Tool: P01, P06, P09. Human: P13. Limit: P25, A19 |
| **Row-level** | P04 blank rows (439); P08 row not B.Tech (2); P22 identical rows (2,827); A05 same UUID twice (1); A07 identical alumni rows under different UUIDs (20); A08 batch is not a year (26) | Tool: P04. Human: P08, A05, A08. Limit: P22, A07 |
| **Company name** | P14 stray or hidden spaces (232); P15 curly quotes (1); P16 same name, different case (76); P17 same company with suffix or division (46); P18 near-identical names (7); P19 notes inside the company cell (182); P20 number inside the name (2); P21 two companies in one cell (4); A13 placeholder company (37); A14 "company" is a college (37); A17 case or spacing (16); A18 suffix or division (49) | Tool: P14, P15, P16, A13, A17. Human: P17, P18, P19, P20, P21, A14, A18 |
| **Formatting and values** | P05 branch spelt many ways (54); P07 branch in one sheet only (11); P10 pay as text with a unit (3); P12 pay outside the usual range (7); P23 one company, many packages (102); P24 web links in cells (3); A10 mixed degree programs (42); A11 program misspellings (3); A12 program has no degree level (1); A15 founder titles (199) | Tool: P10, P23, P24. Human: P05, P07, P12, A10, A11. Limit: A12, A15 |
| **Across both files** | X01 no shared student ID; X02 few alumni in the placement years; X03 company names do not line up (1,270); X04 pay in one file, designation in the other | Human: X03. Limit: X01, X02, X04 |

Totals: Tool 12, Human 17, Limit 9.

---

## 3. Part 2: make it usable

**Approach.** A skill (instructions plus Python scripts) runs in two passes with a review
sitting between them.

1. **Pass 1** reads any layout (xlsx, xls, csv; title rows, two-row headings, wide sheets),
   maps columns to standard fields, cleans what a rule can clean, and turns everything unclear
   into a question. Nothing is guessed.
2. **Review sitting.** The skill puts each question to the ops person with options and a
   recommendation. Every answer is saved in the master lists, so it is never asked twice.
3. **Pass 2** writes the upload workbook, only when nothing is pending.

Outputs: `upload_<run>.xlsx` (placements_clean, alumni_clean, company_summary, batch_summary)
for the platform, and `ops_log_<run>.xlsx` (row_balance, before_after, change_log, held_rows,
review_queue, company_combining, suggestions, ...) for ops.

**Before / after** (from the made-up demo files in `samples/`; the real run's rows are kept
private):

| Raw company | Raw program / branch | Raw pay | -> | Company | Degree | Branch | Pay (LPA) | What changed |
|---|---|---|---|---|---|---|---|---|
| `northwind  systems ` | B.Tech / Computer Science and Engineering | 6.5 | -> | Northwind Systems | B.Tech | Computer Science and Engineering | 6.5 | case and spaces fixed; spelling from the master |
| `Northwind Systems Pvt Ltd` | B.Tech / Mechanical Engineering | 7 | -> | Northwind Systems | B.Tech | Mechanical Engineering | 7 | suffix spelling, from the master (approved earlier) |
| `Tessellate Cloud (P)` | B.Tech / CSE | 9 | -> | Tessellate Cloud | B.Tech | Computer Science and Engineering | 9 | offer tag moved out of the name |
| `Acme Castings (P); Globex Engineering (I+PPO)` | B.Tech / Mechanical Engineering | 5.5 | -> | Acme Castings + second company column | B.Tech | Mechanical Engineering | 5.5 | two companies kept on one row (one student) |
| `Initrode Analytics` | B.Tech / CSE | `Not disclosed` | -> | Initrode Analytics | B.Tech | Computer Science and Engineering | 7 | pay given by a person in the sitting |
| `Quillfeather Labs` | `B.Tech CSE` (one column) | 1200000 | -> | Quillfeather Labs | B.Tech | Computer Science and Engineering | 12 | degree and branch split; rupees per year to LPA |

**Assumptions and rulings** (full log: `docs/decisions.md`):

- One placement row = one placed student. Identical rows are kept, never removed: with no
  student ID, a pasted-twice row looks the same as two students with the same offer.
- Sheet "2022-23" = graduating year 2023. Alumni batch = graduation year (confirmed by
  Univariety).
- Pay ends in LPA. 100000 or more is rupees per year; a smaller number with no unit is asked.
- Companies are counted at parent level; a company taken over counts under its current owner.
- The two files are compared only at company, branch and year level, never person to person.
- AI-estimated sectors and roles stay in the upload, labelled "AI estimate, unverified".

**Real run.** The skill ran on the assignment files: every row balance line OK, 4,002 placement
rows and 2,154 alumni rows out, 1,656 companies, 357 company spellings combined (343 decided by
a person).

---

## 4. Part 3: safe to run unsupervised

| Auto-resolve safely (tool, same every time) | Flag for a person before it goes live | Refuse to auto-resolve, ever |
|---|---|---|
| Headings already known, or a saved layout for this institute | A heading never seen before | Removing identical rows: they may be real students |
| Title rows, blank rows, repeated headings, clear footer rows ("Total") | A row that may or may not be data | Filling a missing pay |
| Trimming spaces, hidden characters, curly quotes | Company names that differ by more than case or spaces (suffix, division, typo, "&") | Choosing a pay unit the file does not state |
| Case-only company differences | A new company's sector; a new job title's role and seniority | Merging two companies on "looks similar" |
| Graduating year from a two-year sheet name | A sheet with a single year or no year | Splitting a two-company cell or picking one company |
| Pay of 100000 or more read as rupees per year | Pay with no unit and under 100000; pay ranges; pay outside 0.5 to 200 LPA | Matching a person across the two files (no shared ID) |
| Offer tags already approved, moved out of the company name | Notes inside a company cell not seen before | Reading a short code (`EE`, `(I)`) from outside knowledge alone |
| Branch spellings already in the master | A new branch spelling or short code | Letting the AI sign a person's name on any answer |
| Unreadable files (PDF, password) refused with a reason | Two files or sheets for one graduating year (keep both, keep one, merge) | Uploading while any row balance line is not OK |

**Why the right column is refused.** Each item there is a guess that looks like a fact once it
is in a dashboard. A wrong merge, an invented pay or a deleted "duplicate" changes the
institute's numbers with no visible trace. A held row costs one question; a wrong value costs
trust.

**What makes it safe without a person on every row:**

- Every answer is saved, so a question is asked once per company or heading, not once per row.
  The second institute that hires from the same companies asks almost nothing.
- Pass 2 will not run while anything is pending.
- The skill never changes itself. A problem with the tool goes to the `suggestions` sheet and
  is changed only after the owner's yes, with a changelog line and a test rerun.

---

## 5. Evidence: prompts

Every prompt, word for word, with the result of each: `docs/prompts.md` (P01 to P84). Key
decisions and who made them: `docs/decisions.md` (D01 to D96). The prompts that shaped the
work most:

| Prompt | What it set |
|---|---|
| P01 | Part 1 brief: check my 12 issues against the data, find what I missed, tag each tool vs human, make the check repeatable |
| P12 | Work backwards from 13 insights the institute must see; map each to a sheet and column |
| P23, P24 | Read any file layout safely; ambiguity is asked, never assumed |
| P46 | After the first real run: the AI proposes, a person decides; four ways out of every question |
| P71 | The AI may run a person's chosen answer, but never sign its own answer with a person's name |

---

## 6. Demo: how to run

One line: open the repo in Claude Code and type `/raw-data-cleanup`, then give the file paths.

Quickest look without real files: `python -m unittest discover -s tests` runs 201 tests on
made-up files and leaves a finished demo run's two workbooks in `samples/demo_output/`. Full
guide, including the same steps by hand: `README.md`.

## 7. Known limits and open work

- Insights dashboard (optional part) is not built.
- Standard degree and branch lists (F03) are researched and confirmed in `docs/f03-proposal/`
  but not yet wired into the tool.
- The delivered upload from the real run was made by tool version 3.5; the current version is
  4.2. A rerun adds the second-pay column and drops `employer_type`.
- No placement rate: the file lists only placed students, not batch size.
