# Prompt log

Every prompt Vivek gave, word for word (typos included), in order. Each entry ends with a
one-line result. Popup answers are logged as prompts too, because they are decisions.

## P01 - 2026-12-05 - Part 1 brief: know what is wrong before trusting any number

```text
ROLE
You're my build partner on Univariety's APM assignment "Placement Data -> Insights". I own the requirements and decisions; you figure out how to do it. Work one part at a time and check with me before moving on.

PROBLEM
Institutes send raw placement files. Univariety's ops team spends manual effort making them usable, and will soon need to do this for 40 institutes with little supervision. The end goal is clean data that shows top recruiters, roles, sectors, salary bands and untapped companies where alumni work.

WHAT I HAVE
- A placement file: 5 years of B.Tech offers (2019-20 to 2023-24).
- An alumni file: about 2,000 alumni with their current company and designation.
Both are real and messy. Treat them as confidential and keep them out of anything we publish.

WHAT'S ALREADY CONFIRMED
- Alumni batch = graduation year. Placement year "2022-23" = graduated 2023.
- The two files share no student ID, so people can't be matched one to one.
- All alumni are kept; only engineering grads are used for branch comparisons.

PART 1 GOAL: know exactly what's wrong before we trust any number
These are the issues I found myself, can i share that findings here. I want you to reviw that and tell me anything else i mnissed ior not

What I need from you:
- Check each of my issues against the data. Tell me if I'm right, partly right or wrong, with proof.
- Find what I missed.
- For every issue: why it matters for the insights, and whether a tool can fix it safely or a human must decide.
- Anything you're unsure about, ask me. Don't assume.
- Don't change the data yet.
- Make the check repeatable, because the ops team will run it on every new file.
- Keep a log of my prompts and your key decisions; I'll use it in my submission.

Done = one clear issue list I can hand to the ops team.
```

**Result:** Claude asked how to run Part 1 (audit order, setup, proof, format).

## P04 - 2026-12-05 - Part 1 method answers (popup, closed early by P05)

```text
The scaffold was never built. Do your earlier setup answers still stand (copy files to data/raw, git init with no commit, verbatim prompt log, skeleton README)? -> Still stand (Recommended)
Proof needs real examples from confidential files. Where may real values appear? -> Two versions (Recommended)
What format should the ops team's issue list take? -> Markdown only
```

The fourth question (audit blind first, or Vivek's list first) was not answered; Vivek
pasted his list instead (P05), which settled it: his list first.

**Result:** Private proof in `output/`, masked list in `docs/`, Markdown only.

## P02 - 2026-12-05 - Vivek's own 12 issues

```text
MY ISSUES (found manually)

Placement file
1. Each sheet has different column headings (company, package, branch are named differently every year).
2. Branch / program is not standardised. 2020-21 splits it into two columns, Program and Department.
3. The same company is written in different ways across sheets.
4. Sheet names use a 2-year format (2019-20) but alumni use one year, so it's unclear which year to match.
5. Some values look broken, and there may be duplicates and spelling mistakes.

Alumni file
6. UUID meaning is unclear. I assumed it's a user ID, but that needs checking.
7. Some UUIDs are repeated.
8. Batch year: unclear if it's the joining or graduation year. (Univariety confirmed: graduation year.)
9. Program list is different from the placement file (alumni include other degrees, not only B.Tech).
10. Current company may not be the placed company (job change, higher studies, own startup).

Both files
11. No common ID, so the same student can't be matched across the two files.
12. Pay is only in the placement file; designation is only in the alumni file.
```

**Result:** All 12 checked against the data: 9 right, 3 partly right (issues 5, 6
and 7), 0 wrong. 15 further issues found. See `docs/decisions.md` D06.

## P03 - 2026-12-05 - Four rulings on things the data cannot prove (popup)

```text
'B.Tech EE' appears only in the 2019-20 sheet (91 rows) and in no later year. What does EE mean? -> Electrical Engineering
Only the 2019-20 sheet says 'Pay Package in LPA'. Should all five sheets be treated as LPA (lakhs per year)? -> Yes, all LPA (Recommended)
2,827 of 4,004 placement rows have an identical twin (same branch, company, pay). With no student ID they cannot be told apart from real multiple hires. How should the issue list treat them? -> Keep all (Recommended)
Is one UUID equal to one alumnus? The data cannot prove it; the IDs look like masked values. -> Yes, confirmed
```

**Result:** Recorded as assumptions in `schema/audit_config.json`. Plan for Part 1 approved;
scaffold, audit script and issue list built.

## P04 - 2026-12-05 - Upload

```text
Upload to the Git repo and let me know.
```

**Result:** First commit made locally. No remote repo existed, so Claude asked where to push.

## P08 - 2026-12-05 - Repo choices (popup)

```text
No remote repo exists yet. Should the new GitHub repo under vivektravi777 be private or public? -> Private (Recommended)
What should the GitHub repo be called? -> placement-data-insights
```

**Result:** Private repo created and Part 1 pushed.

## P09 - 2026-12-05 - The repo is a tool, not a data store (voice note)

```text
So here one thing I want to tell you, like here the input data, the raw data and output data we don't want to make upload to Git. So why the Git is like anyone can use this repo and they can use this data repo for to uh, clear their raw data into cl- a clear data, like that is expectation of the repo. So by using this skill, people who are uploading the random data, it will go through that process. So both process, like what all the AI will take as the decisions and what uh, the user will take the decision, it will clear and it will happen. So in what we are trying to do, like in this process, while we are doing this cleanup process and we're taking the data, uh, it will consider as the what all the process we are going through, it will keep as a skill and this a part of that this repo tool. So this repo will consider tool. So next time if any other data are coming like this one, this repo will help the users to simplify the process. This is the expectation of the goal. So did you understand what I meant? So if this is the goal, what all things we need to keep into inside the repo and what all things we don't need to keep out of the repo. Before doing an action, first tell me what did you understand, how what we gonna do.
```

**Result:** Claude restated the goal and proposed a split: tool inside the repo, every institute's data outside.

## P10 - 2026-12-05 - Answers on the split (popup, typed)

```text
Where should your assignment evidence live (prompt log, decisions, and this institute's masked issue list)? -> Now we will keep this decisions/issues prompter in the repo, so it will be useful to refine this tool. Then, once it is all ready, we will take it out, so there should be no dependency with this repo at last. Right now, we will keep it here. Is it fine?

Should human-approved company knowledge (name aliases, sector mapping) be shared in the repo so later institutes reuse it? -> Yes, that's required. Why? Because when each company name comes, we need to keep a master repo. The variations or looks like companies should be a decision I do take. Every time, a human will get more complication, but it should be a master copy we'll keep. If the confidence is less, it will ask.

Similarly, for the course names also, here we asked: EE, Electron, Electrical Engineering. I chose. We need to keep a master copy for all the courses and their short forms. Similarly, their program names also, like B.Tech, MBA. It may be coming as a spelling mistake or type of changes. We'll keep all the fundamental courses also listed. It will look like it will be marked by AI. If that confidence is less, then only it will be asked for human review. This clearing will be easier.

Similarly, for these job roles also, if job roles are making confusion, it will ask. Otherwise, mostly we'll keep a master copy. Where will we keep this one, and how to keep? Anybody using this tool for the future, for their organization, their academics, it should have to work properly.

Should the repo include a small fake sample file so anyone can try the tool without real data? -> None

Did I understand your goal correctly: the repo is a reusable cleaning tool plus skill, and no institute's raw or output data is ever stored in it? -> Yes, correct
```

**Result:** Master lists (companies, courses, programs, roles) become part of the repo. Claude proposed a `master/` folder and how lookups work.

## P11 - 2026-12-05 - Master list rulings, then: propose the output structure (popup, typed)

```text
What format should the master lists (companies, aliases, degrees, branches, roles) use? -> CSV (Recommended)

Short forms like EE can mean different branches at different institutes. How should the master handle that? -> It adds an institute column to the branches master and keeps one shared file. Lookup checks the institute's own row first, then falls back to the global row. Ambiguous or unknown codes get flagged, never guessed, and once someone confirms one, it's saved for that institute. AI can suggest a meaning, but only a person can approve it.

When may the tool apply a master entry without asking a human? -> Strict (Recommended)

How do you want to approve the first master entries from this institute (about 120 company groups and 54 branch labels)? -> Okay, review sheet.

Before writing more cleaning code, I want you to propose the output structure. Don't write code yet. Read the assignment brief and the raw files first.

Context
Institutes send their placement files so the platform can turn them into clean insights. Today, getting a raw file to "upload-ready" takes manual, error-prone work by the ops team. This tool should do it reliably, and later run across 40 institutes mostly unsupervised.

Product goal
An institute uploads its placement file for a year and immediately sees clean, trustworthy insights: top recruiters, roles, sectors, salary bands, and untapped companies where its alumni work but that never hired on campus.

Inputs
- Raw placement file: 5 yearly sheets, with different headers in each sheet.
- Alumni file: about 2,000 alumni with program, batch, current company and designation.

What we expect from the output
1. It must support every insight in the product goal. If an insight needs data the placement file doesn't have, say where it comes from.
2. It must be upload-ready: one consistent schema across all years, standard values from the master/ files, and correct data types.
3. Every row must be traceable back to the raw file.
4. Nothing ambiguous gets guessed silently. Each row should show whether it was auto-fixed, flagged for a person, or refused, and why.
5. It must show a before and after of what the process changed.
6. It must work for any institute, not just this one.
7. Placement and alumni data must not be merged person by person. There is no shared student ID.

What I want from you
- Propose the output files and the columns in each, with one line on why each column exists.
- Say which insight each file or column supports.
- List the assumptions you're making, and any open questions for me.
- Point out anything in my expectations that the data can't support.

Wait for my review before you build anything.
```

**Result:** Claude proposed seven output files in chat. It could not find the assignment brief on disk and said so.

## P12 - 2026-12-06 - Expected outcome: 13 insights, work backwards

Vivek first gave the brief's location: `"C:\Users\vivek\Downloads\APM_Assignment_Task_Placement_Insights.pdf"`

```text
Before we build anything more, here is the expected outcome. Please read it and then update the design doc.

WHO USES WHAT
- Univariety's operations team runs this pipeline on each institute's raw files and uploads the result. The workbook (README, run_summary, placements_clean, alumni_clean, company_summary, held_rows, review_queue, change_log) is for them.
- The institute (placement officer, principal, management) never sees the workbook. They see insights built from the uploaded data.
So we work backwards: the insights below define what the clean upload must contain.

INSIGHTS THE INSTITUTE MUST GET
Placements (placement file, B.Tech):
1. Year over year: students placed, number of recruiters, median pay by graduating year
2. Recruiters: top recruiters, repeat recruiters, recruiters who stopped coming
3. Branches: students placed and median pay by branch
4. Pay: salary bands and median pay, not just the highest package
5. Sectors: sector mix of placements (e.g. IT services share)

Alumni (alumni file, all courses):
6. Where alumni work now: top employers and sectors
7. Roles and seniority by branch and course
8. Entrepreneurs: only titles like Founder, Co-founder, Owner. "Business Analyst" and "Product Owner" are employees, not founders.
9. Courses beyond B.Tech (e.g. MBA), shown separately via a program group

Placement strategy (both files):
10. Untapped companies: alumni work there, no campus placements
11. Recruiters that keep alumni: campus recruiters where alumni still work today
12. New recruiters: companies appearing for the first time in recent years
13. Stayed vs moved (estimate): per batch, alumni now at companies that hired from that same graduating year on campus. Label it an estimate.

ASSUMPTIONS AND LIMITS
- Assumption: each placement row is one placed student, so we report "students placed". If one student held two offers, the count runs slightly high; state this.
- No placement rate: the file lists only placed students, not the total batch size. A rate needs the institute to share batch size.
- The two files connect on company name and on graduating year = alumni batch, never on an individual student (there is no shared student ID). Insights 11 and 13 are company/batch level only.
- The alumni file has no salary, so no "who earns more". Seniority from designation is the stand-in.
- Placement rows have no role column; roles come only from alumni designations.
- Company names must map to the same company_id in both files.

WHAT I WANT FROM YOU
1. A table: each insight -> which sheet and columns compute it.
2. List every column or flag missing from the current design to support these (for example seniority, is_founder, program_group, first_seen_year), and add them to the design.
3. Say which of these values are rules/master lookups and which are AI-suggested and need human review.
4. Flag any insight the data cannot support, with the reason.
Update the design doc only. Don't write code yet.

5. Task_A_Raw_Placement_Data_5_Years - In this file, each sheet has 2 years. For example, 2020 and 2021. So that the graduation year, the batch year is 2021.

When a doubt, ask me and get a clarity.
```

**Result:** Brief read. `docs/design.md` written: 13 insights mapped to sheets and columns, 15 new columns, value sources, limits. Three doubts raised.

## P13 - 2026-12-06 - Three design rulings (popup)

```text
Insight 9 shows courses beyond B.Tech 'via a program group'. Which program_group values should the design use? -> Finer groups
How many recent years define a 'new' recruiter and a recruiter who 'stopped coming'? -> 2 years (Recommended)
Stayed vs moved: alumni records per batch are 106, 100, 171, 17 and 0. How should small batches be handled? -> Show all
```

**Result:** `docs/design.md` updated. Two of three rulings went against Claude's recommendation (finer program groups; show all batches).

## P14 - 2026-12-06 - Review verdict

```text
Changes needed
```

**Result:** Claude asked which parts. Vivek answered with P15.

## P15 - 2026-12-06 - Design approved with rulings; show the final output structure

```text
Approved as the basis for building, with these rulings:

Change: in stayed vs moved, for any batch under 30 records show the count and "too few to read" instead of a percentage. 2024 shows "no alumni yet".

Section 9 rulings:
1. Hold only rows that can't be trusted (missing company, unreadable pay, two companies in one cell, out-of-scope rows). A row missing only an AI-suggested sector or role stays in the clean data with that field blank and a reason.
2. Salary bands live in master/salary_bands.csv: <4, 4-6, 6-10, 10-20, 20+ LPA.
3. Sector and role-family lists live in master/. AI may suggest a value; new values are pending_review until a human approves.
4. Seniority: Entry / Mid / Senior / Leadership from designation keywords; blank if unclear.
5. Founder = whole title is Founder, Co-founder or Owner (case-insensitive). "Product Owner", "Process Owner", "Business Analyst" etc. are employees.
6. Two companies in one cell: hold for human review.

Log these as rulings in the doc.

Next, before any code, show me the final output file structure:
- One Excel workbook per run, one sheet per table. No separate CSV outputs; master/ files stay CSV as inputs.
- For each sheet: its purpose, who uses it (ops team or insights), and every column with type, allowed values and one example value.
- Mark which columns are rule/master lookups, which are AI-suggested and need review, and which are kept raw for audit.
- Show which of the 13 insights each column feeds, and confirm every insight is covered.
- Show 3 sample rows per sheet using real values from our data.

Wait for my approval of this structure before writing any code.
```

**Result:** Rulings logged in `docs/design.md` section 12. Full structure with real sample rows written to `output/output_structure.md` (private). Three doubts raised.

## P16 - 2026-12-06 - Lean upload, two workbooks, two passes, stable IDs, build only

Sent while a three-question popup was open (extra sheet, compound founder titles, plain
titles). The popup closed unanswered; this message answered the first (batch_summary is
in) and left the other two open.

```text
Goal: a lean, upload-ready output, built as a skill. Apply this to every sheet and every file, not only placements. Don't write code until I reply with my go.

1. Two workbooks per run (same run_id on both)
- Ops log workbook, for Univariety's ops team: README, run_summary, held_rows, review_queue, change_log, audit.
- Upload workbook, the refined file: placements_clean, alumni_clean, company_summary, batch_summary. Nothing else goes in it.

2. Two passes with a review sitting
- Pass 1 makes only the ops log workbook.
- The ops team holds a review sitting and settles every item in held_rows and review_queue: approved, changed, rejected, or left blank on purpose. Each decision is saved to master/ so it is never asked again.
- Only ambiguous items go to the sitting. Anything master/ already settles is fixed automatically and logged in change_log.
- Pass 2 makes the upload workbook only if nothing is pending. If anything is pending, stop and list it.

3. One column rule for every sheet in the upload workbook
A column stays only if the upload or one of the 13 insights needs it. Everything else moves to the ops log or is dropped.
- Keep: record IDs, institute_id, company_id, clean values.
- Move to audit: raw columns (any *_raw), source_file, source_sheet, source_row, offer_note.
- Move to change_log: status (clean, auto fixed), flag_reason, sector or role status, what changed and why.
- Drop: values worked out from another column, like salary_band. Bands live in master/salary_bands.csv and are applied in batch_summary or the insights step.
- pay_lpa is stored as a number.
- Every row in the upload workbook is settled, so no status column.

4. Apply the rule to each upload sheet
- placements_clean: one row per placed student.
- alumni_clean: one row per alumni record. Keep program_group, role and seniority; move raw program, raw company and raw designation to audit.
- company_summary: one row per company. Keep the counts and fields the insights read; move match notes and alias details to the ops log.
- batch_summary: one row per year. Keep the numbers, and the "too few to read" or "no alumni yet" notes.

5. Offer tag assumptions
- A row with no tag counts as one placed student.
- (P), (PPO), (I+PPO), (P&I) count as placements. Internship-only rows are out_of_scope.
- "(I)" can mean India, as in "Siemens Industry Software (I) Pvt. Ltd.", so never read "(I)" alone as internship. Unclear tags go to review_queue.
- Too few rows are tagged to report internships as an insight.

6. Review sitting in the skill
- The skill runs the sitting. It shows each review_queue and held_rows item one at a time (raw value, suggestion with reason, rows affected), takes the ops person's decision, and saves it to master/.
- The skill never decides on its own. When nothing is pending, it offers to run pass 2.

7. IDs: stable across runs, never renumbered
- institute_id: kept in master/institutes.csv. The ops person picks or confirms the institute when a file comes in. A new institute gets an ID once, saved to master, and reused after that. If Univariety already has its own institute IDs, use those (open question for them).
- company_id: kept in master/companies.csv, with spellings in master/company_aliases.csv. Each run looks the name up there first and reuses the ID. Only a name never seen before gets a new ID, saved to master. A close match (like "Infosys Ltd" vs "Infosys Limited") goes to review_queue, not a new ID.
- placement_id: there is no student ID or roll number in the placement file, so build it from institute_id + graduating year + the row's clean values + an occurrence number for identical rows (repeated rows are separate hires). The same file uploaded again gives the same IDs.
- alumni_record_id: institute_id + the alumni UUID. A repeated UUID goes to review_queue.
- Never use a plain row counter that changes between runs.

8. Build only, no run on the real data
- Don't process the current raw files (Task_A placement xlsx, alumni csv) while building. No outputs from them, and no cleaned copies.
- For tests, use small made-up sample files that copy the problems we found (header changes, spelling variants, offer tags, "(I)" = India, blank rows, #VALUE! batch, repeated UUID).
- Don't pre-fill master/ with answers taken from the real files. Start master/ with general lists only (degree codes, salary bands, founder titles, seniority rules). The real data's companies, IDs and ambiguities must come up in my first run and go through the review sitting.
- When the tool is complete, tell me how to run the skill. I'll do the first real run myself and review the output.

9. What I need back before any code
- The updated design doc and output structure.
- For each sheet in both workbooks, a table of every column: keep, move (to which ops sheet) or drop, with one line on why.
- Your ID scheme, explained.
- Any doubt or column you're unsure about, as a question to me. Ask me before you decide it.
- The build plan. Then wait for my go.
```

**Result:** `docs/design.md` rewritten as version 2; `docs/output_structure.md` written with made-up examples. Nine doubts listed; asked in rounds.

## P17 - 2026-12-06 - Doubts round 1 (popup, typed)

```text
Company name and sector can be worked out from company_id. Where should they live in the upload workbook? -> In the uploaded raw files, their company IDs will not be there. There will be only company names. In the tool, only the ID and all, we are keeping. For that future scaling with the other institutes or any other files, where do we need to keep it? The upload file: do we need to care about this?
Should company_summary keep the three ready-made flags recruiter_status, is_untapped and has_alumni_today? -> Keep (Recommended)
Your first real run will raise over 3,000 sector and role items. How should the review sitting present them? -> Group non-blocking (Recommended)
What should a company_id look like? -> Generated code (Recommended)
```

**Result:** Claude explained where IDs live (master) and why the upload must carry them.

## P18 - 2026-12-06 - Doubts round 2 (popup, typed)

```text
company_id stays on every upload row. Should the company name and sector also be repeated on every row, or appear once per company in company_summary? -> Once, in company_summary (Recommended)
Titles like 'Founder and CEO' or 'Co-founder and Chief Growth Officer' are not a whole-title match. How should they be treated? -> Founder, CEO, co-founder, and business: these keywords are considered as an owner of the business, like a founder. Other things are considered as an employee. Are there any changes? Maybe later, the ops team will update.
Titles with no level word, like 'Software Engineer' or 'Analyst': what seniority do they get? -> Blank unless listed (Recommended)
For stayed vs moved in batch_summary, which alumni of a batch are counted? -> Engineering only (Recommended)
```

**Result:** Claude flagged that the keyword "business" would catch "Business Analyst", which P12 ruled an employee.

## P19 - 2026-12-06 - Founder keyword and institute name (popup, typed)

```text
You listed 'business' as a founder keyword. A plain keyword match would also catch 'Business Analyst', which you ruled is an employee. What should 'business' mean? -> Business or Business owners so need the ai reasoning to take the call here, business analyst job title, employee title. Only business or business owner, or like a CEO, founder, these are all the things they found themselves, right? If there is complete ambiguity, if this is not clear, then you can ask that operation agent in the sitting.
master/institutes.csv sits in the repo. What should it store beside each institute_id? -> What's the purpose of keeping that institute name, in the master repo?
```

**Result:** Founder rule settled: rule list, exclusion list, AI decides clear cases, sitting for unclear ones. Claude explained why an institute name is needed.

## P20 - 2026-12-06 - Institutes master (popup, typed)

```text
The ops person needs some way to recognise which institute an ID belongs to when its next file arrives. What should master/institutes.csv store? -> University ID and university name both will be there. If they are telling the university name also, it should have to pick it, and the system has to understand. If it is completely ambiguous, then only it will ask for the ID.
```

**Result:** All nine doubts ruled and written into `docs/design.md` section 15. Waiting for Vivek's go.

## P21 - 2026-12-06 - Hand off

```text
Let's say hand off one thread ready. Then we'll run in another thread.
```

**Result:** Handoff written to `.handoffs/placement-cleanup-tool-build.md` and committed with the design docs. Build has not started; no "go" was given yet.

## P22 - 2026-12-06 - Resume in a new thread

```text
continue the handoff placement-cleanup-tool-build
```

**Result:** Claude read the handoff and design, repeated back the goal, rulings and next step, and asked for the go to build. Vivek answered with P23 instead.

## P23 - 2026-12-06 - New first stage: read any file layout safely

```text
New first stage: read any file layout safely. Design this before anything else. Don't write code until I reply with my go.

WHY
Univariety gets files from 40+ institutes. Each sends a different layout, and the same institute may change its layout next year. The tool must never break or silently guess because a file looks different. Every file, whatever its shape, must end up in the same standard fields, so cleaning, the upload workbook and the dashboard never change.

PIPELINE ORDER
1. Read file -> 2. Find tables and headers -> 3. Map columns to standard fields -> 4. Check required fields -> 5. Cleaning (existing design) -> 6. Outputs.
Stages 1 to 4 are this new layer. Cleaning only ever sees standard fields, never raw headers.

1. READ ANY FILE
- Accept .xlsx, .xls and .csv. Handle csv with any common delimiter (comma, semicolon, tab) and encoding (UTF-8, UTF-8 with BOM, Windows-1252).
- Read every sheet in a workbook. Skip sheets that are empty or clearly not data (notes, instructions, charts), and log which were skipped and why.
- Unsupported or unreadable file (PDF, password-protected, corrupt): refuse the whole file with a clear reason in run_summary. Never crash.

2. FIND THE TABLE AND ITS HEADER
- The header may not be on row 1. Title rows, logos, blank rows or a college name may sit above it. Detect the header row by looking for the row that best matches known field names. If unsure, send it to review_queue with the top candidate rows shown.
- Handle merged header cells, two-row headers (like "Placement" over "Company | Package"), trailing blank columns, and repeated header rows in the middle of the data.
- Handle footer rows such as totals, "Prepared by" or signatures, and don't treat them as data.

3. MAP COLUMNS TO STANDARD FIELDS
Standard placement fields: year, program, branch, company, pay. Standard alumni fields: record_id, program, batch, company, designation.
- master/column_aliases.csv: field, alias, institute_id (blank = applies to all). Example: company <- "Company", "Company Name", "Organisation", "Recruiter", "Employer".
- Compare headers after normalising: lower case, trim spaces and punctuation, NBSP to space.
- Known alias: maps automatically and is logged.
- Unknown header: the AI suggests a field using the header name and 5 to 10 sample values (a column of numbers between 2 and 60 looks like pay in LPA; "2023" values look like year or batch). It goes to review_queue with the suggestion, reason and samples. The ops person confirms in the review sitting, and the answer is saved to master/column_aliases.csv for that institute.
- Two columns mapping to the same field, or a field mapped with low confidence: send to review_queue, never pick one silently.
- Columns we don't use: keep them in the audit sheet, never drop them silently.

4. SHAPES THAT NEED MORE THAN A RENAME
- Year not in a column: take it from the sheet name ("2022-23" -> graduating year 2023, per Univariety's answer) or the file name. If neither has it, ask in review_queue.
- Program and branch in one column ("B.Tech CSE"): split using master/degrees.csv and master/branches.csv; anything unsplittable goes to review.
- Program and branch in two columns, or branch only: handle all three.
- Pay in other units (rupees per year like 650000, per month, "6.5 LPA" as text, ranges like "6-8"): convert where the unit is clear, and send to review where it isn't. Never assume.
- Wide layouts (one column per year, or companies spread across columns): detect and reshape to one row per placement, or send to review if the shape is unclear.
- Several tables on one sheet: detect each table separately, or ask.

5. REQUIRED FIELDS AND REFUSALS
- Placements need company plus pay, and year from somewhere (column, sheet name or file name). Program or branch is strongly expected; if missing, process the file but note it in run_summary.
- Alumni need record_id (or a way to make one), batch and company.
- If a required field can't be found after the review sitting, refuse that sheet or file with the reason. Don't guess.

6. REMEMBER LAYOUTS
- After a file's mapping is confirmed, save a layout profile in master/layouts.csv: institute_id, header signature, sheet pattern, mapping. Next upload from that institute with the same layout maps with no questions.
- If an institute's layout changes, notice it (signature doesn't match), map what you can from aliases, and ask only about what's new.

7. WHAT CHANGES IN THE OUTPUTS
- Upload workbook: no change. Same four sheets and columns for every institute.
- Ops log workbook: add a column_mapping sheet (file, sheet, raw header, standard field, how it was decided: alias, AI plus person, or layout profile). Header and table questions appear in review_queue. Unused columns go to audit. Refused files or sheets appear in run_summary with reasons.

8. TESTS (made-up files only, not the real Task_A files)
Build sample files that cover: header on row 4 under a title; two-row merged header; csv with semicolons and Windows-1252 encoding; program and branch in one column; pay in rupees and per month; year only in the sheet name; one column per year (wide layout); an extra unused column; a missing company column (must be refused); a repeated header row mid-data; a totals row at the bottom; the same institute uploading a slightly changed layout.

WHAT I NEED BACK BEFORE ANY CODE
- The design for this stage in the design doc, with the pipeline order.
- The master files it adds (column_aliases.csv, layouts.csv) with their columns.
- How it decides the header row and how confident it must be before asking.
- Which cases are automatic, which go to review_queue, and which are refused, as a table.
- Any doubts, as questions to me. Then wait for my go.
```

**Result:** Layout stage designed in `docs/design.md` section 16 (version 3) and `docs/output_structure.md`. Four doubts put to Vivek (section 17). No code written.

## P24 - 2026-12-06 - Layout doubts (popup, typed)

```text
Old Excel .xls files cannot be read with standard Python alone. How should the tool handle .xls? -> Add xlrd package (Recommended)
A pay column has no unit stated anywhere, but values like 650000 clearly look like rupees. What should the tool do? -> Ask once per column (Recommended)
A wide sheet has companies down the side, years across, and cells holding student counts, so there is no pay per student. What should happen? -> So this skill need a intelligentce and validation to understand the context. Here job same only the input row files will be different so slthe ambiguity need validate with the user in the sitting instead of silently assume the row data column means. Then only the process and matching can do better right. New learning will keep in the system. Is it clear? Ask if you have doubts
One sheet is refused (for example no company column) but the other sheets are fine. May pass 2 run? -> Yes, after acknowledgement (Recommended)
```

**Result:** All four layout doubts ruled and written into `docs/design.md` section 17. Principle added to 16.1: ambiguity is validated in the sitting, never silently assumed; answers are saved. Waiting for Vivek's go.

## P25 - 2026-12-06 - Go to build, and founder change

```text
Go. Build steps 1 to 11 of the build plan in section 13.

Stop when all of this is true, then report and wait:
- All tests pass, including the 13 layout samples in 16.10, rows balance, IDs identical on a second run and after shuffling rows, pass 2 stops while items are pending, and (I) is not read as internship.
- You've run the skill end to end on the made-up samples only: pass 1, a sitting, pass 2. Show me both sample workbooks and the column_mapping sheet.
- The independent check is done and the README says how I run the skill.

Do not run anything on the real Task_A files. I'll do the first real run myself.

If something in the design turns out wrong or unclear while building, stop and ask me rather than changing a ruling.

One change: CEO alone is not a founder title. Keep Founder, Co-founder, Owner and Business Owner. "CEO" counts only when combined with Founder or Co-founder in the same title. "Business" alone goes to the sitting.
```

**Result:** Build started. Founder rule changed in `docs/design.md` sections 10 and 15. The second popup question (count-only wide sheets after confirmation) was not answered; the design keeps "refused under the pay rule" as Claude's reading.

## P26 - 2026-12-06 - Skill name

```text
what is the skill name?
```

```text
What should the ops skill be called? This is the name typed to run it. -> Row-data-cleanup
```

**Result:** Skill is named `row-data-cleanup` (lower case, as skill names must be).

## P27 - 2026-12-06 - How the ops team gets the skill

```text
This tool we are building for this organisation only. So my expectations is the ops team will only use the tool or skill which is relavent for their operations. But for submission we will keep the build repo. So i wants to structure the operation team shoul able to install the skill which relavent for that , and if the team wants to clone and update the tool they can do that too. So this is my expectations so as per the current set up how it will be. What we need to do tell me did you understand what I ment.?
```

**Result:** Understanding repeated back; packaging options put to Vivek. Nothing changed yet.

## P28 - 2026-12-06 - Ops learning and builder updates must not overwrite each other

```text
Here my notice like how you handle. For example, the operation team will know what are the new files are coming, what are the applications are coming, like a new institution, new courses, new employee, new companies, anything are coming, they only upstream know. So in their sitting. So how it will get updated to that proper report. So while the conflict is like the data team or the engineering team, while improving that report, so their learning, operation team's learning should not get missed out. Similarly, if the operation team should not miss the new update from that uh, builder team also. So both the things need to think. So how you handle the conditional let me know.
```

**Result:** Two-layer plan proposed (tool + seed lists owned by builders, learned lists owned by ops). Waiting for Vivek's ruling. Nothing changed yet.

## P29 - 2026-12-06 - Keep one simple repo for the MVP

```text
Okay, let's do one thing for this assignment submission. Make it a simple rep only. Even operations and builder will use the same. So, but operators will only use the skill part. So don't need to complicate this processor because it's the first MVP version. In future, we will split into two models. Is it fine? What do you think? You know that assignment goal also, right? So is it fine?
```

**Result:** Agreed. One repo for ops and builders; ops use only `/row-data-cleanup`. The split (self-contained skill, seed lists vs learned lists) is recorded as a future step, not built.

## P30 - 2026-12-06 - What is written to master, and who reviews it

```text
With one repo, your real run will write real institute and company names into master/. How should that be handled for the submission? -> Only non-existing names will write it to the master, right? For example, only one company name is already there. It will not write it to the master again, right? Do we have any review system before writing to master? Is there any separate tasker that will silently write it?
Should I add a short 'Next version' section to docs/design.md? -> No
What is the next step? -> Fresh-thread check (Recommended)
```

**Result:** Answered: two writes happen without a person (a brand-new company name; a layout profile once its layout is settled). Everything else is written only by `decide.py` from a sitting answer. No "Next version" section. Next step: fresh-thread check.

## P31 - 2026-12-06 - Resume the handoff

```text
continue the handoff placement-cleanup-tool-build
What should I pick up first? -> A. Rule open questions (Recommended)
```

**Result:** Handoff repeated back. Six open items put to Vivek as options.

## P32 - 2026-12-06 - Rulings on master in git, seed headings, pay, "&" vs "and"

```text
Real runs will write real company and institute names into master/, which git tracks. How should that be handled? -> What I am expecting is that whenever any files are running, if anything new is landing, it should be updated properly in the master. For example, if I am running a file and there are new company names, they should be updated to the master. Next time, if any new files are running, these same companies will not be a blocker.

This is my expectation. Everybody will use the same repo only, as per our plan, so it should be properly structured. What is the best approach for this one? Suggest a better option to me.

Once I commit, it should be accessible everywhere, and the ticket should be recorded for everyone, for example, in this master and all. Any other team members also using it, if they are cloning the repo, should have to get the latest update from the repo.

What is the best approach for this? Tell me and ask me what the thing is that you are going to do, with a recommendation.
Six seed headings in master/column_aliases.csv equal the real files' headings. Keep or remove? -> A. Remove all six (Recommended)
A pay cell like 6,50,000 under an LPA heading is taken as 650000 LPA today. What should the tool do? -> It should be kept in the same standard structure. For example, if there is 8 lakh, there is an 800000 sort of format, so it should be considered as 8 lakh. Standard structuring is required.
'Hale & Co' and 'Hale and Co' become two companies with no question today. What should the tool do? -> A. Ask (Recommended)
```

**Result:** Seed headings and "&" vs "and" ruled. Shared master and the pay rule put back to Vivek as precise options.

## P33 - 2026-12-06 - Shared master, fixed pay rule, skill name

```text
master/ becomes the team's shared memory in git. How should real names from your assignment run be handled? -> A. Shared, submission clean (Recommended)
Pay standard form: 800000 becomes 8 LPA. This changes D20. Which rule? -> A. Fixed rule (Recommended)
The skill is named row-data-cleanup as you typed it. Did you mean raw? -> A. Rename to raw-data-cleanup (Recommended)
A wide sheet holds counts of students per company per year (cell 12 = 12 students), with no pay. What should the tool do after a person confirms it is counts? -> Sample is not clear. Can you give me one more simple use case sample to take a call?
```

**Result:** D33, D34, D36, D39. Counts sheet explained again with a sample.

## P34 - 2026-12-06 - Sheet of student counts

```text
Wide counts sheet (Acme Tech | 12 | 15 | 9 = students hired per year, no pay, no branch). After a person confirms it is counts, what should the tool do? -> It should be based on that approval.
For a wide counts sheet, which did you mean by 'based on that approval'? -> I didn't understand. Show me a sample here as a table, then I can understand what it is.
A sheet has only counts (Acme Tech = 3 students, no branch, no pay). What should the tool do with it? -> Ops person picks each time
```

**Result:** D40. All six open items ruled and built: `master/column_aliases.csv`, `master/settings.csv`, `.gitattributes`, `src/{master,clean,layout,pipeline,decide}.py`, `skill/SKILL.md`, tests (72 pass).

## P35 - 2026-12-06 - Resume the handoff; fix before the trial run

```text
continue the handoff placement-cleanup-tool-build

How did you find this issue, sir? So can we run a trial run to before the fixing this one, or do we need to fix this one first?

Should we do a trial run before fixing the 14 defects, or fix first? -> Fix first, then real run (Recommended)
When I fix, which of the 14 defects should I cover? -> All 14 (Recommended)
Defect #11: an ops person types pay=800000 in a held row. How should the tool read it? -> Keep 8 LPA (Recommended)
```

**Result:** D42-D45. All 14 defects of the fourth check fixed in `src/{layout,clean,pipeline,decide}.py`, with `pay_lpa_min` added to `master/settings.csv`. Docs brought in step: design sections 16.5, 16.8, 18 (rows 14, 28, 40-50), `skill/SKILL.md`, `docs/output_structure.md`. 82 tests pass. A fresh agent checks the fixes.

## P36 - 2026-12-06 - Real test now; no silent fixes

```text
all done?

shall i test with real data ? then is it all cominted?

what are the new isuee? shal;lwe stop the fix and lets do te real test?

Stop fixing and do the real-data test now? -> I will run a real data tester. Then, if the issues are finding something in the output, the only fix will happen, right? Or will you do the fixes silently? How is it structured in the current repo?
```

**Result:** Code changes stopped. Vivek does the real pass 1. Later fixes only for issues he finds in the output, on his say. Findings of the running check are reported, not acted on.

## P37 - 2026-12-06 - Commit and push

```text
Everything committed and push it or not?

Commit and push today's work now? -> Commit and push (Recommended)
```

**Result:** The tool, tests, general master lists, skill, docs and handoff committed and pushed. `data/raw/` and `output/` stay out.

## P38 - 2026-12-06 - Make the tool ready for the first real-data test

```text
Goal: make the tool ready for my first real-data test. The skill is the only tool: anyone who installs just the skill folder can give it any institute's raw placement or alumni files (xlsx, xls, csv, any layout, split across files) and get the upload-ready workbook. Keep it simple: one folder, no builder/user split. Show me the plan and wait for my go before changing files.

1. Fix the 6 open issues from the independent check: pay text like "1 year" or "6 -" must not become a number (send to review), a pay cell with no number must not crash (send to review), and the two-row heading case must ask instead of joining. Add a test for each.

2. Overlap rule: if two input files or sheets cover the same institute and graduating year, stop before merging and put it in the review sitting (keep both, keep one, or merge). Add a test with two different files for the same year.

3. Make the skill self-contained at skills/raw-data-cleanup/:
   - SKILL.md
   - scripts/ with all the code it needs (move from src/)
   - master/ with all 18 master files (general lists only, nothing from the real Task_A files); the review sitting keeps saving decisions here
   - requirements.txt
   - nothing that points outside this folder
   - outputs (both workbooks) go to an output folder next to the input files, never inside the skill

4. Repo root keeps only what reviewers need: README, docs/, tests/, samples/ (made-up files), the audit and prompts. Remove src/ and the root master/ once moved, so there's one copy of each. Tests run against the skill's scripts.

5. Change control: the skill never changes itself without my approval.
   - SKILL.md rule: during a run, never edit SKILL.md, scripts/, or the fixed rule files (placeholders, seniority_rules, salary_bands, settings, sectors, role_families, offer_tags, founder_titles). Review-sitting decisions may still be saved to the learned master files, because I make those decisions.
   - When a run finds a script bug, wrong rule or missing case, write it to a suggestions sheet in the ops workbook (what went wrong, example row, exact proposed change, risk), tell me at the end, and ask "Apply this change?" one item at a time. Edit only after my yes.
   - .claude/settings.json with "ask" permissions for any Edit or Write to the skill's SKILL.md, scripts/ and fixed rule files.
   - CHANGELOG.md inside the skill with a version number; every approved change adds a line (date, what, why, which run found it). Rerun tests after each approved change and tell me the result before I push.

6. Real-test readiness: the run summary must show rows in, rows out, held, out of scope and refused per file and sheet, so I can check nothing was lost; and the ops workbook must make before/after easy to show (a few raw rows next to their clean rows).

7. README "Use the skill" section: how I run /raw-data-cleanup from the repo, where outputs appear.

8. Run all tests and stop. Don't run anything on the real Task_A files or do a separate sample run; my test is running the skill on my real raw files myself, inside this repo.

9. Use this skill for /skill-creator:skill-creator  for review and update the /raw-data-cleanup  

Report: final folder tree, test results, the sample run's two workbooks, and a one-line "ready for real test: yes/no" with the reason.

If you have nay doubts ask me

How should /raw-data-cleanup find the skill once it lives at skills/raw-data-cleanup/? -> Pointer stub (Recommended)
founder_titles, offer_tags, sectors and role_families are on your fixed list, but decide.py appends your sitting decisions to them. What should happen? -> Allow appends (Recommended)
When two files cover the same institute and graduating year, what should the 'merge' choice do? -> Union, no repeats (Recommended)
Item 8 says no sample run, but the Report asks for the sample run's two workbooks. Which do you want? -> Keep demo workbooks
```

**Result:** Plan written, with four popup rulings (D46-D49).

## P39 - 2026-12-06 - Review the plan again

```text
Review all the plans once again and let me know if it is good to go.
```

**Result:** Plan re-checked against the code. Five corrections (the overlap question comes at the end of the layout round, not first; the exact merge rule; the range pattern is shared with the range question; the two-row rule narrowed so a clear two-row heading still joins; settings.json written last). Plan approved. Built: D46-D55, design section 19. 113 tests pass.

## P40 - 2026-12-06 - Fresh-agent check, then fixes

```text
The build is done and all 113 tests pass, but nothing is committed. What should happen before your real-data test? -> Fresh-agent check first (Recommended)

The fresh-agent check found 9 defects in the clean-up skill. Which should I fix before your real-data test? -> Fix 1,2,4,5,6,7,9 (Recommended)
Defect 3: when a person types a pay for a held row (for example pay=45000), should the 200 LPA and 0.5 LPA limits still apply? -> The pay is under the lpa range need to validate with the users then it might ask to the user.. because the heading is lpa it' should need to match in lpa
```

**Result:** Check 8 (fresh agent, made-up files only): 9 defects reproduced. Fixed 1, 2, 3, 4, 5, 6, 7, 9 (D56-D61), each with a test in class `Check8`; skill version 1.0.1. Defect 8 (ordinary pay spellings held under a heading with no unit) left as it is, on his choice (D62). 120 tests pass.

## P41 - 2026-12-06 - Commit before the real test

```text
The tool build is done: 120 tests pass, nothing committed, the 7 check-8 fixes have no fresh-agent check of their own. What should happen next? -> Commit, then real test (Recommended)
```

**Result:** Committed the build (skill folder, tests, samples, docs). Nothing from `data/raw/` or `output/`. The real test is his, as a private run.

## P42 - 2026-12-06 - Clean up the old root output folder

```text
Did you push?
```

```text
Push
```

```text
Here I want to clarify few things. So here output of folder files are there, two Excel files are there. So how with these Excel files are created? You randomly create dummy file and build this output, or did you use my input file from my data folder? Like
```

```text
So what is the purpose of this output folder? In output folder there is a demo. Multiple things are there. Why this output folder? What is the purpose of this output folder in this repo?
```

```text
Goal: clean up the old root output/ folder. Check first, show me the plan and wait for my go before changing anything.

1. List everything inside the root output/ folder with a one-line note on each: what it is, and whether anything in the repo (skill, scripts, tests, docs, README, case-study) still reads or links to it.
2. Confirm the skill never writes to the root output/ (it saves to output/<run_id>/ next to the input files) and that no test depends on it.
3. Keep output/issues_full.md: it is my only full Part 1 issue list with real values. Move it to a new gitignored folder private/ (add private/ to .gitignore) and update any reference to its old path. It must never be committed.
4. Everything else in the root output/ (old demo runs, old output_structure.md, etc.) is safe to delete only if steps 1 and 2 show nothing uses it. Flag anything that is unclear and don't delete it.
5. After my go: do the move and delete, run all tests, and confirm git status shows no real data staged.

Before the action let me know anything need to know is there any conflitcs in this action
```

```text
Plan for root output/ ... Go ahead, and what about that file? -> Go, delete it too (Recommended)
```

**Result:** Pushed `2ba0035`. Root `output/` removed: `issues_full.md` moved to `private/` (ignored, checked before the move); the old demo run and the superseded `output_structure.md` deleted. `audit/audit.py`, `CLAUDE.md`, `README.md` and the handoff point at `private/` (D63). The audit was not rerun.

## P43 - 2026-12-06 - Real files move outside the repo

```text
Yes, push
```

```text
My real input files will now live in a folder outside this repo, and I'll add them in chat when I call the skill. Is the data folder, including data/raw and the .gitignore rule for it, still needed for anything? Check whether the skill, scripts, tests or README point to it, and tell me what would break if I removed it. Don't delete or edit anything until I approve.
```

```text
... What should I do, given your real files will live outside the repo? -> Why do I need to remove the data from there? Why can't you delete?
```

```text
Deleting data/raw/ cannot be undone (git has no copy of the two real files). Do you already have both files saved outside this repo? -> Yes, copy exists. Delete
After the folder is gone, keep the data/raw/ line in .gitignore? -> Remove it
```

**Result:** Pushed `491dfc8`. No script or test needed `data/`. Deleted `data/` with both raw files on his word that a copy exists; removed the `data/raw/` ignore line; README, CLAUDE.md, the handoff and the audit comment now say real files live outside the repo (D64).

## P44 - 2026-12-06 - Audit and case-study: keep or remove

```text
Think why this audit and case study files are there in the repo. Think deep and understand all the context and let me know what is the purpose of these two things. Is it relevant or not for that and your operation? as well as check what all the dependencies in other files are, is there any linking with any other documents or files also need to check and let me know. So goal is like, do I need to remove that one or keep it? Is there any reason with why?
```

```text
Out inside the case study, there is a issue list . Is the same issue list file in the private folder also? Both are same or not? If different, let me know why. If the same, let me know why. Then what is the purpose of keeping?
```

```text
... What should I do with them? -> Keep both (Recommended)
... the audit/ folder ... What should happen to it? -> Move it into case-study/ (Recommended)
```

**Result:** Neither the skill nor any test uses the audit or the case study. The two issue lists are one report in two versions (masked in git, real names in `private/`). Both kept. `audit/` moved into `case-study/` and labelled as Part 1 evidence (D65). The audit was not rerun.

## P45 - 2026-12-06 - Real run of the assignment files

```text
/raw-data-cleanup This is the raw input I found from that institute. So I want to you have to understand this both files, and I need to get it a proper clear structure. Then if you have any doubt about this data, you have to ask me. Then if you find any issues in the skill or that process, you should not edit it silently. You should have to ask me, get a clarity before editing.
```

(Files: the 5-year placement workbook and the alumni CSV, both in his Downloads folder.)

Sitting answers (popups, abridged): signer = the ops person name he gave; institute "Univariety Test Institute"; private run. Heading rows and column meanings as suggested; pay unit LPA. Duplicate UUID: "Reject and log in the out put file" -> only the broken copy. Cell with two companies: split into 2 rows. EE/ECE: "Google research ... if it's not clear, then ask me" -> then "Leave branch blank". Sector and role:

```text
Decide all the remaining sector and role items yourself and add them straight to the master files, no AI tags. Only ask me about the ones you really can't decide, and I'll fix any mistakes in a later run. Don't change any roles or anything in the skill, so you take these sample files and countine with that processing.
```

Then, after the cost was shown: "B. Sign as [ops person], no review". Unclear companies:

```text
Okay, this is sample data, so some companies may be dummy names. It should not be an original company, so that's fine. Take it like that one, so keep it in the master. Some of them are created for the dummy data, so keep it in the master to not block this action because of this names. If there are any critical blockers, let me know. In the company names, completely immature names or something, you can flag.
```

**Result:** Pass 2 done, every `row_balance` line OK. Placements 4,004 rows in, 4,004 out plus 1 split row, 1 kept out; alumni 2,155 in, 2,154 out, 1 kept out. Outputs and the private master copy sit in the input folder's `output/`, outside the repo. Suggestion S-1 logged (tool should suggest sector and role); no skill file edited (D66, D67).

## P46 - 2026-12-07 - Skill fixes after the first run: analysis and plan

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "I'll give my own list". Then:

```text
Read-only analysis first. Do not change any code, master file or doc yet . These are the issues I found and my expectations I mentioned here. So you go through this completely, both match with our expectations and what is the current structuring, and let me know what all things need to fix. If you have any doubt, ask me, get a clarity, then only start execution.
```

Attached: his list of 30 issues from run INS0001-20261206T2358 with ground rules (every root cause needs evidence; Confirmed or Likely; DECIDED items get impact and risk only) and the target output (2 files per run; upload = placements_clean, alumni_clean, company_summary, batch_summary; no institute_id; company_name and sector on rows; short stable placement_id; drop is_founder for role_family Founder; no blank required field; Title Case values; honest decided_by). Company names in the list are masked here as [Company A], [Company B] ...; the full text is kept in the session transcript only.

Popup answers (verbatim, company names masked):

- Master: "Let's keep that repo updated. The repo skill master gets updated. ... I don't want to keep it private. It should be in that Git only. ... if another user is giving another file in that company, there are already existing companies. It will be easily validated ... If there are any new companies coming, there will be sitting with the user, like, "Is that a real name or not?" ... this user will confirm, "Yeah, this company is right." Then you have to keep it in the master. Next time, that company will be considered as a verified company."
- Not known: "Actually, ECE is Electronics and Communication Engineering ... If you are not able to understand, you have to ask the user to sit. If the user also doesn't know, there should be an option to reject ... In that blank area, you can give an unknown or nil value. Whatever the user uploads should be added in the master ... If your confidence is less, you have to show your suggestions. ... there should be one more option: if the user wants to remove that row ... That should be based on that user setting."
- placement_id: "Raw cell values (Recommended)". Signer: "AI suggests, person confirms (Recommended)".
- Seeding the master: "This is already saved in that last runs output folder, right? ... You take it from there. Otherwise, you do what is the best suggestion."
- Working files: "... keep it in the output folder- Keep one more folder called the institute name ... We will show two files: ops file, output: upload-ready file. Then one more folder for these working files." Then: "Approve (Recommended)".
- Two companies in one cell: "... mostly happening for the candidate who got two offers from two companies. One thing we are missing in that column is the type of placement ... P, PPO ... sometimes two company names will be there in one cell, but only one LPA ... Only the user can take a decision on this one ... drop one company ... Otherwise, we need to provide one more column ... how many candidates got double offers". Then: "Approve as described (Recommended)".
- Offer type default: "... If it's already there, giving anything in that raw data, we will use it. If it's not there, what should be the default ..." Then: "Placement (Recommended)".
- Founder: "... founder, co-founder, and owner are all helpful for giving an insight: how many of them are self-employed ... Product owner or kind of employee ..." Then: "Approve (Recommended)".
- Seniority: "We need to consider every time by the user, or can we take a call by the master? Based on that title and as per the market standards". Then: "Person confirms once (Recommended)".
- Plan: "Review the plan completely and from your finding for the tool fix from the last test run and my list and ensure everything covered and made a plan for a proper sequence execution without any breakage." Then approved.

**Result:** Read-only analysis of all 30 issues with evidence (code, docs, run files). Fix plan of 15 ordered steps approved; nothing built yet. Rulings recorded in `.handoffs/skill-fixes-after-first-run.md`; decisions D68+ to be written in the docs step.

## P47 - 2026-12-07 - Skill fixes: build starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Go: Step 1 now (Recommended)". Then, while work started:

```text
use skill /skill-creator:skill-creator for any skill updates
```

Popup answers: method "Fit by step type (Recommended)" (code-only steps: snapshot of the old skill + old-vs-new output compare on `samples/` + tests; steps that change SKILL.md (7, 10, 13): full skill-creator loop with test prompts, agent runs and the viewer); workspace "skills/…-workspace, ignored (Recommended)".

Later popup answers in this session: after step 1, "Step 2 now (Recommended)"; after step 2, SKILL.md "Fix 2 lines now (Recommended)" (folder paths only, full SKILL.md rewrite stays in step 13) and "Step 3 now (Recommended)".

Step 3 popup: offer_type labels "Short: Placement / PPO (Recommended)" (P, P&I = Placement; PPO, I+PPO = PPO; no tag = Placement).

## P48 - 2026-12-07 - Skill fixes: step 4 starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Start step 4 (Recommended)".

Step 4 popup answers: placement_id repeats "First bare, repeats -02 (Recommended)"; company_summary column "Rename to company_name (Recommended)"; Title Case "Every coded value (Recommended)" (Yes/No, employer_type, degree_level, recruiter_status incl. One Time, stayed_note).

## P49 - 2026-12-07 - Skill fixes: step 5 starts

```text
Start step 5
```

Step 5 popup answers: stale founder docs "Fix lines now (Recommended)"; next "Step 6 here (Recommended)".

After step 6 popup: "Commit, then hand off (Recommended)". Vivek commits; next thread starts at step 7.

## P50 - 2026-12-07 - Skill fixes: step 7 starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Go: start step 7 (Recommended)".

Step 7 popup answers: remove rows "Blocking items only (Recommended)" (branch, degree, offer tag, year; sector and role get Unknown only); bad alumni batch "Held row each (Recommended)"; blank required field, his words:

```text
If the similar branches have the degree in there anywhere else, can we use the same degree for this branch also? No, but if it's already there, can we set a rule like that one? Did you understand what I meant?
```

Follow-up popup, his words: "Suggest, person confirms  and update to master so next time it will pick automatically right?" -> one question per gap, suggestion borrowed from the same branch (or degree) elsewhere when it pairs with exactly one value; the answer is saved for the institute and filled by the master on later runs.

After step 7 popup: "Review, commit, hand off (Recommended)". Vivek commits; next thread starts at step 8.

## P51 - 2026-12-07 - Skill fixes: step 8 starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Start step 8 (Recommended)". Step 8 (3.0.0): two companies in one cell stay one row; held-row answers keep=a / keep=b / keep=both / removed; a split answer (`||`) is refused (ruling P45, "row 65 one row, not split"); batch_summary + students_with_two_offers.

Step 8 done (3.0.0, 152 tests OK). After step 8 popup: "Step 9 here".

Step 9 popup answers: place words "Seeded place list (Recommended)" (new master/place_words.csv, generic countries and Indian cities); held reach "Same file and sheet (Recommended)". Step 9 (3.1.0): name-inside-name review item, one_company question, grouped held answers, short_form and placement_with_note answers, placeholder company logged.

## P52 - 2026-12-07 - Skill fixes: step 10 starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Start step 10 (Recommended)".

Step 10 popup answers: seniority question "No level today (Recommended)" (only titles the keyword rules leave blank); AI-decided values "Used + confirm list (Recommended)" (in the upload, listed as not verified, non-blocking, until a person approves); `--suggest-from` "Value answers (Recommended)" (sector, role, seniority, degree, branch); suggestion priority "Rule > propose > master (Recommended)".

Mid-step 10, his words:

```text
For that approval of that script, no need to ask, you take that approval.
```

Read as: no stop for his OK on each script change inside step 10; build it through and report. Step 10 done (3.2.0, 167 tests OK).

After step 10 popup: "Commit, then hand off (Recommended)". Vivek commits; next thread starts at step 11.

## P53 - 2026-12-07 - Skill fixes: step 11 starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Start step 11 (Recommended)". Step 11: column-word fallback when exactly one column matches, heading row found when it is all text and the rows under it fit, heading question keyed by layout.

Step 11 done (3.3.0, 174 tests OK). Sample layout questions 8 -> 4.

## P54 - 2026-12-07 - Skill fixes: step 12 starts

After step 11 popup: "Start step 12 here (Recommended)". Step 12: trailing empty rows reported on their own line, apart from blank rows inside the data.

Step 12 done (3.3.1, 177 tests OK). Upload unchanged; run_summary gains a Trailing empty rows line per sheet.

After step 12 popup: "Commit, then hand off (Recommended)". Vivek commits; next thread starts at step 13.

## P55 - 2026-12-07 - Skill fixes: step 13 (docs) starts

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Start step 13 (Recommended)". Step 13: SKILL.md rewrite (through skill-creator), references/answers.md, design.md, decisions D68+, CLAUDE.md lines.

Step 13 done (3.3.2, docs only, 177 tests OK). Also updated: docs/output_structure.md upload sheets (stale since 2.0.0). Skill-creator iteration-1: new 18/18 vs old 14/18.

After step 13 popup: "Commit, then new thread (Recommended)". Vivek commits; next thread starts at step 14 (verify by a fresh agent).

## P56 - 2026-12-07 - Next steps; what the workspace folder is for

```text
what are next steps. Then I want to know what is the purpose of raw data cleanup workspace inside the skill.
```

Workspace popup, his words: "i will decide when need to delete later". The folder stays; nothing is deleted until he says.

## P57 - 2026-12-07 - Commit and push steps 0-13

```text
commit it and push
```

## P58 - 2026-12-07 - Step 14 verify; fix finding 1 and the docs

```text
continue the handoff skill-fixes-after-first-run
```

Popup: "Fresh agent now (Recommended)". A fresh agent verified steps 1-13: 177 tests OK, 12 of 13 steps DONE, step 13 docs PARTIAL; findings ranked (1 medium: pass 1 writes new companies into the git master unseen; 4 low; stale doc lines; a real-looking signer name in the handoff and tests).

Popup: "Fix #1 + docs (Recommended)". Claude read the code: a new company is asked its sector every run and a person's sector answer verifies it, so the gap is only that unseen names enter the master unmarked.

Popup: "A. Label + count (Rec.)". Built as 3.3.3 (D81): note on each pass-1 company, cleared by a person's sector answer; run_summary count; SKILL.md lines. 179 tests OK. Docs: design.md rows 12, 17, 21 and s19.1, output_structure.md review_queue fields and decisions; signer name masked to "Ops Person".

## P59 - 2026-12-07 - Branch names to one standard; why the companies master is empty

```text
what is next?
```

```text
Before that, I have few doubts here. So let's look into the branches master CSV. Here one branch is computer science and engineering, then computer science engineering, then computer science, computer engineering. So this all should be in one computer science engineering, right? Why in that branch column it's showing all are separate?
```

```text
Okay, so you think deep and make it all the similar things like that one. Merge not only computer science, if anything else in that branches, think deeper and validate with that standards and merge. If you need any doubt, ask me and get a clarity. Then update them branches master data.
```

```text
So right now you go with the market Indian standard format. In the raw files, the names will not be perfect, so make it a proper, standard, structured naming. That should be the master file, right? Whatever names are there, they should be structured names.
```

```text
One thing I want to ask you, like, why this company master files are still empty? Why we didn't get it from that output folder? So how when we will get fill that master company files and all? to run a new raw cleaning process, that only it will get it, or what is the what is the step, at what step you will get it?
```

Claude checked the 23 branch rows against AICTE names and proposed merges per pair (D82). Popups: "Keep separate (Rec.)" for the Computer Science alias (a B.Sc course too); "Fill via rerun (Rec.)" for the companies master (D83). Built as 3.3.4, data only.

## P60 - 2026-12-07 - Skill fixer log while running the skill

```text
I am running the skill. While running the skill, for clearing the data of raw data to clear data, I found some issues. I want you to keep a log of all things I need to fix.

Right now, you don't need to fix any skill. You keep a simple document of skill fixer in the name of and inside the Docker. I will tell you: your responsibility is to understand the issue, clarify the reasons, get the final road course, and keep a log.

Once the skill fully and completely runs, and once the ongoing skill list is completed, we will freeze the skills. Understand the scope.
```

Popups: "docs/skill-fixer.md (Recommended)"; "Table + detail (Recommended)"; "Masked + private copy (Recommended)". Created `docs/skill-fixer.md` (masked) and `private/skill-fixer-evidence.md` (real values, ignored). No skill changes.

## P61 - 2026-12-07 - Skill fixer F01: blank year, company, course kept as nil

```text
The 25 alumni rows with batch '#VALUE!' can't be kept with a blank year (year is required; pass 2 stops on a blank). Which way? So in these conditions, like if any batch here are missing or course names are missing, any company names are missing. In these conditions, what I want to do, I want to keep it in nil. I don't want to completely delete that row. So it should be sitting. Should have to ask to user. Uh, there is a null or empty columns are there. What to need to do? So there should be an option for remove, mark as a nil. So such options should be there. Right now, I don't know that options are there or not. So if it's not there, we need to keep us. So for that, what is the change we need to do? Tell me, what did you understand?
```

Logged as F01 in `docs/skill-fixer.md` (CAUSE FOUND). No skill changes.

Popups: nil = "Yes, use Unknown (Recommended)"; scope, his words: "For all the cases, it needs to ask and confirm with that user. It's a part of the setting, so the user will decide what to do with that one. Everywhere, the nil marking option should be there. It should not be only for removal. So, will it make any conflict? Let me know." Follow-up popups: "Yes, blank values only (Recommended)"; "Own 'Unknown year' line (Recommended)". F01 -> FIX AGREED.

## P62 - 2026-12-07 - Skill fixer F02: show source file in every sitting question

```text
Approve all my other branch/degree proposals in the table, B.Tech for the 8 missing-degree branches, and Unknown branch for MBA/BBA/B.Des/M.Des? If they are asking questions like that one, if there are multiple files are inputted, as a user, I'm not able to understand from which file they are getting this conflict. So each question should have to be show that file name from where this doubt is coming. Then only user can easily validate and tell that answer. So that is the important thing. So this need to be fixed. What is the concept?
```

Popup, his words: "File name, sheet name, and, if it's required, row number also, based on the context". Logged as F02 (FIX AGREED). No skill changes.

## P63 - 2026-12-07 - Skill fixer F03: standard degree and branch masters

```text
In the master files, actually each courses and branches and degrees need to standardize. So for example, what all things will coming under the beta, what all things comes coming BCA, all other degrees need to be standardized in the master. So it should not be any guesswork anytime, so I can easily follow up. So if there any new course comes, it we should have to ask to the user like, is it a which degree under which degree it will come. So it will be BTech or others like that one. Need to ask and get a clarity if it's a new thing. Same then. So this structure I want to check, is it properly set up in the masters or not. Otherwise, there is no point of masters. So masters logic is like keep a standardization for everything.
```

Popups: "A. Standard + spellings + link (Recommended)"; "Ask the person (Recommended)". Logged as F03 (FIX AGREED). No skill changes.

## P64 - 2026-12-07 - Skill fixer F03: degree and branch must match

```text
The degrees and branches have to match, actually. Understand beta case: ECE (Electronic and Communication Engineering) is a beta. Computer Science is a BCA course, but computer engineering is a B.Tech course. In this example I shared, similarly, this mapping should have to be there. The master, then, only it will be useful for that everywhere. I'm on the right page or
```

Popup on Computer Science, his words: "This is one example only. I am telling the concept. You need to do deep research and understand what branches and courses are available. Right now, we don't have in-house data, so you need to create proper data for this. Only master will get a proper update, but it's kept as here. Let's do that first runna, then let's see if it's required to do the editing of the skill or not. In such a way, you record in that fix log." Group-source popup skipped. F03 updated: data first, code changes judged after.
Timing popup: "After the run (Recommended)".

## P65 - 2026-12-07 - First shared run of the skill on an institute's real files

```text
@"<input folder>\Task_A_Alumni_Data (2).csv" @"<input folder>\Task_A_Raw_Placement_Data_5_Years (2).xlsx"
/raw-data-cleanup So these are the raw input files from I got it from my institute. So you have to read properly, and if you have any doubt, ask me and get a clarity and structure it properly for get ready for upload.
```

Folder and institute name masked (real ones in `private/jcet_run_paths.md`). Free-text popup answers, his words:
"same name uuid = one alumnus" (UUID column); "Keep Nill" and "the batch Coolum keep "Nill"" (25 alumni rows with batch `#VALUE!`; logged as S-1, same as F01);
"Not clear what you are asking. Show me that." (follow-up items; re-shown one row each);
"I'm not clear what it is, give example to understand" (sector / role / seniority approach; re-shown with real examples).
Other popups: "Don't use it" (earlier private master); EE "Electrical Engineering"; ECE "Electronics & Communication"; MCA rows "Remove the 2 rows";
group companies "Mix (Recommended)"; value items "C. Split (Recommended)"; engineer-type titles "Unknown (Recommended)"; manager-type "Management (Recommended)";
EQ-type sector correction "All, EQ = Software Prod (Rec.)"; all other groups "Approve all"; finish "A. Apply S-1, fresh thread (Rec.)".
Handoff: `.handoffs/first-shared-run-ins0001.md`.

## P66 - 2026-12-07 - Resume first shared run; skill fixer F04

```text
continue the handoff first-shared-run-ins0001
```

Popups: fixer list "Closed + add F04 (Recommended)"; detection "C. Rules + AI review (Recommended)"; renamed firm "Roll up to current name (Recommended)"; repair "Merge answer in tool (Recommended)"; build now "F01 + F04 (Recommended)", with his note: "and to do one more thing: which all companies did you merge? What is the final company name? Give a report also at the end for my review, so I can just validate how you combined the company names in a table format. If anything is wrong, I can correct it. Then these data will be going to that master, right? Tell me that." Logged as F04 (FIX AGREED).
Second popups: report "All combining this run (Recommended)"; final name "Full company name (Recommended)"; "Yes, build now (Recommended)".
Sequence popup: "F01, run, then F04 (Recommended)" (after his question: "we where doing the data cleaning task , did we devated from that task or not?").

## P67 - 2026-12-08 - Why Claude cannot sign held rows; 25 rows answered

```text
] It's not clear for me. Tell me with an example why you have to stop, why you can't run.
```

```text
Done, I ran it
```

He ran `decide.py held ... --decision unknown --by "Vivek"` for the 25 batch rows himself (Claude's command was refused for signing as him). Released rows raised 32 items. Popups: "PGDM Full Time" branch "Unknown (Recommended)"; PGDM no branch "Unknown (Recommended)"; `Adhani Groups` vs Adani group "New company"; `worley india` vs Worley "Same company (Recommended)". 29 one-row sector / role / seniority items signed by Claude, unverified (D85). Pending 0.

## P68 - 2026-12-08 - Resume first shared run; build F04

```text
continue the handoff first-shared-run-ins0001
```

Popups: readback "Go: build F04 (Recommended)"; pair answers "New company_pairs.csv (Recommended)"; report "Ops log sheet + private MD (Recommended)"; AI pairs "New 'pairs' command (Recommended)". Built as raw-data-cleanup 3.5.0 (D88). Next-step popup: "Eval loop first (Recommended)"; eval (skill-creator, step-16 iteration-1): new 10/10, old 7/10 (eval 2 not discriminating). Commit popup: "Commit 3.5.0 (Recommended)".

## P69 - 2026-12-08 - Why rerun; pass 1 with 3.5.0 on run INS0001

```text
why you are not runing what will hapen if its run?
```

Popup answer (typed): "Why are we running this skill again? What is the raw input file? Why do we have to run this skill again now?" Then "Run it now (Recommended)". Pass 1 raised 49 company_pair questions (14 same, 2 unsure, 33 look-alikes by Claude's reading; real names in `private/f04_pairs_ins0001.md`). Popups: "Take my grouping (Recommended)"; "Log S-3 (Recommended)" (look-alike noise, no change now); both unsure pairs "Different (Recommended)". Vivek runs the decide commands himself.

## P70 - 2026-12-08 - Run it yourself; merge rename bug fixed (3.5.1)

```text
done
```

```text
you do this run your self
```

Claude did not sign the pair answers as Vivek (his ruling: only a person signs non sector / role / seniority items). His script run: command 1 saved 9 merges; command 2 (one company kept under its parent's name) refused by a bug, nothing saved. Popup: "A. Fix it, 3.5.1 (Recommended)". Fix: the spelling lookup follows moved spellings during a merge; new test fails on 3.5.0, 192 tests pass.


```text
you run the script
```

Claude ran `private/f04_decide_ins0001.ps1` (commands 2-7, signed Vivek) on his explicit instruction; every answer in it was his popup choice. 38 saved, all 49 pairs answered.

## P71 - 2026-12-08 - Change the signing rule

```text
chnage the rule
```

Popup: "A. Claude runs my answers". D89; SKILL.md 3.5.2 (docs only); CLAUDE.md and handoff ruling updated.

## P72 - 2026-12-08 - Status; dummy company names in the raw data

```text
Before going further, I just want to know what is the current status of this assignment and this tool. I was running a test with my real raw data and converting into that proper structure. So that was the process I started. Now what we are trying to do, like what is the current stage of progress? What all things need to do yet? What all things till I've done and what is the current ongoing process? What is the next steps? Just tell me in simple words to understand.
```

```text
So in this dummy data, there are some sample or dummy company names also there. Some that may not be real companies. So because the data is not completely accurate as because of assignment, so that need to be keep in mind in this particular raw data.
```

Noted in the handoff (Do NOT assume) and memory: research only verifiable real firms.

## P73 - 2026-12-08 - Research real firms; AI pairs answered

```text
Research real firms
```

Claude proposed 37 pairs of real, verifiable firms through `pipeline.py pairs` (made-up names left out; list with real names in `private/f04_ai_pairs_ins0001.md`). Found: the old company check compared a look-alike only with the commonest name, so some same-firm spellings were never compared with each other. Popups: group 1 "Merge all 19 (Recommended)"; group 2 "Roll up all 13 (Recommended)"; group 3 "Roll up all 3 (Recommended)"; [Company R] "Different (Recommended)". Claude ran the answers signed Vivek on his order (D89). The first batch stopped at one rename (the name belonged to a third company not yet merged; nothing saved but [Company R]); rerun with those pairs swapped: 36 saved.

[Company C1] vs [Company C2] (new look-alike after the [Company C2] rename): "Different (Recommended)", run by Claude on his order.

**P74** (2026-12-08)

```text
Run pass 2
```

Claude ran pass 2 on run INS0001-20261207T1904 (on his order): every row balance line OK (placements 4,004 in, 4,002 out, 2 kept out; alumni 2,155 in, 2,154 out, 1 kept out), 1,656 companies, 0 refused. Company combining report: 357 spellings over 1,178 rows (343 decided by Vivek, 14 by the master), copy with real names in `private/company_combining_ins0001.md`. Run suggestion S-2 marked applied (built as F04).

**P75** (2026-12-08)

```text
Keep the parent roll-ups as they are, like [Company A] and [Company B], and log as an assumption that companies are counted at parent level, with a unit-level split left as a future master-rule change. Also log the takeover mappings, like [Company C] into [Company D], as an assumption. Clean every final company name to one Title Case style with no Pvt Ltd or stray punctuation, and fix typos like [misspelt Company E]. Keep [Company F] separate from [Company G], map [Company H] to [Company H] Limited, then commit the master
```

(Company names masked; real ones in the session transcript.) Logged D90 (parent level) and D91 (takeovers) as assumptions; run suggestion S-4 for a future unit-level split. [Company F] was already separate and [Company H] already mapped, so neither needed a change. Claude found real company names in the prompt log and CHANGELOG and masked them in the working tree (two are in commit 9af057b's history). Name cleanup proposed as a list for his check before it is applied: `private/name_cleanup_ins0001.md`.

**P76** (2026-12-08)

Popup: "Apply all 373". Claude applied the renames signed Vivek on his order (D89; master backed up first), reran pass 2 (every balance line OK; placements 4,002, alumni 2,154, companies 1,656) and the tests (192 OK). D92 logged. Left for later: 6 non-company names (section D of the list), one possible duplicate (section E), and one name the style missed (two capital words kept as acronyms).

**P77** (2026-12-08)

Popup: "Leftover 8 items". Four non-employer values were already marked employer type Unknown with no rows in this run (no question). Popups (company names masked): a sentence naming a firm -> "[Company J] (Recommended)" (renamed to the firm inside the text); a sentence with no employer -> "Leave as is"; [Company K] vs [Company L], one letter apart -> "Keep apart" (saved as different); a name in capitals -> "[Company M] in Title Case (Recommended)". Claude ran the answers signed Vivek on his order (D89); pass 2 rerun, every balance line OK; 192 tests OK.

**P78** (2026-12-08)

```text
So we built the skill and we run a first uh, cleanup process also that inside the tool. For example, yesterday we sent it to raw files and you convert into an output file structure. So right now I want to review that files and I want to share my findings and need to clarify my doubts. What is the currently in situation? So the goal here is if there any corrections are required, we need to keep a note and we need to fix in the skill. If anything else is wrong from my side, you have to be correct me and you have to give me the context of that one, why it's working like that one. This is the task. So before getting into this one, you just to check is there any why these handoff files are there still in that repo. We already execute everything, why we need to keep it there? Shall we delete all those things? Then anything any files need to be removed from the repo for a clean startup. uh, are we ready for that review of the skill based on the output? Just tell me this one, don't do any action in that repo. Just understand everything, think deep and read everything and let me know.
```

Claude read the three handoffs, the repo and the run's output folder without changing anything, and reported: ready for review; all three handoffs still said OPEN because none had been put to him for deletion. Popups: handoff files -> "Delete 2, keep run file (Recommended)"; `.agents/` and `AGENTS.md` -> "Update and commit". Claude carried the leftovers of the two older handoffs into `.handoffs/first-shared-run-ins0001.md`, deleted the two files, and rebuilt `AGENTS.md` from today's `CLAUDE.md` (a folder-map line for `.agents/` added to both). Review findings will be logged in `docs/skill-fixer.md` from F05, which reopens the list closed in P60.

**P79** (2026-12-08)

```text
continue the handoff first-shared-run-ins0001
```

Claude read the handoff back. "Next 1" (his output review, P78) had been done in the review thread that wrote F05 to F15 in `docs/skill-fixer.md`. Popup on round 6 (the AI-signed sector, role and seniority values): "F07 closes it (Recommended)". The values stay in the upload, labelled unverified in `run_summary` (F07), and are never called checked. The INS0001 run is complete, which opens the gate for the skill-fixer batches (`.handoffs/skill-fixes-f02-f15.md`). The handoff gave the count two ways (3,026 and 3,061); it was not recounted.

**P80** (2026-12-08)

Popups after P79: run handoff -> "Move, then delete (Recommended)"; commit -> "Commit now (Recommended)" (commit e1c80c4); next step -> "Start F14 here (Recommended)". F14 plan -> "Go ahead (Recommended)"; Q1, the test "master is not prefilled" -> "Point at tests/master (Recommended)"; Q2, the test "skill folder holds everything" -> "Keep, add header check (Recommended)"; Q3, process -> "CHANGELOG line only (Recommended)". Claude copied `step-16/old_skill/master` (the same as the master at commit 1b9dbcd, plus the header-only `company_pairs.csv`; line endings made LF) to `tests/master/` and pointed the three copies in `tests/test_tool.py` at it. `python -m unittest discover -s tests`: 192 tests OK with no harness (before: 8 failures, 1 error); the live master is unchanged. D93 logged; F14 FIXED.

**P81** (2026-12-08)

Popups after F14: "Commit, then batch 2 (Recommended)" (commit 905a1eb). F05, how a second pay gets in -> "Person gives, tool suggests (Recommended)"; F07, the label -> "Build the split (Recommended)"; F06, reading the INS0001 upload's counts -> "Yes, read counts only (Recommended)". Claude read the counts only (no run): of 2,154 alumni rows, 2,067 `Company`, 51 `Education`, 36 `Unknown`, all 36 with no company, so "many Unknown" did not hold. Built through skill-creator as raw-data-cleanup 4.0.0 (snapshot and demo compare in `skills/raw-data-cleanup-workspace/step-17/`): 195 tests OK (3 new); on the demo samples every value in the shared columns is unchanged, the only differences being `pay_lpa_2` added, `employer_type` removed, three new `run_summary` lines and new help text on the two-company held row. D94 logged; F05, F06, F07 FIXED.

**P82** (2026-12-08)

```
continue the handoff skill-fixes-f02-f15
```

Claude read the handoff back; popup -> "Start batch 3 (Recommended)". Claude read the code and the masked issue list (`private/`: INS0001 writes `Computer Engineering` and, in alumni, also `Computer Science and Engineering`). Popups: F10 -> "Drop it (Recommended)"; F11 -> "Ask at its rerun (Recommended)"; F12 confirm -> "new: prefix (Recommended)"; F12 AI -> "No, person only (Recommended)". Built as raw-data-cleanup 4.1.0 (D95).

**P83** (2026-12-08)

Popups after P82: batch 3 -> "Commit, then batch 4 (Recommended)" (commit ea254d8). F02 row numbers -> "<=10 rows per sheet (Recommended)"; F02 ops log -> "Add seen_in column (Recommended)"; F03 program group -> "Degree (Recommended)"; order -> "F02 now, then F03 here (Recommended)". F02 built as raw-data-cleanup 4.2.0 (D96).

**P84** (2026-12-08)

```text
continue the handoff skill-fixes-f02-f15
```

```text
how many steos are there to comoplete?
```

```text
Yes, start F03
```

Claude read the handoff back and counted what is left: F03 (proposal, his review, build, commit), F15, then a fresh-thread verify and the INS0001 rerun. F03 data step: Claude read the UGC Specification of Degrees (2014 notification and amendments, UGC Compendium e-book pages 1088-1109) and AICTE's core and emerging branches (APH 2023-24) and UG course names (APH 2019-20 Appendix 2.3), and wrote `docs/f03-proposal/` (40 degrees, 91 branches, 137 + 193 spellings, 465 degree-branch pairs, README with sources and six open questions). The master is not changed. Every general spelling in today's master is covered (checked by script).
Popups: Q1 BCA and MCA group -> "Arts and Science (Recommended)"; Q2 B.Arch and M.Arch -> "Design (Recommended)"; Q3 Ph.D -> "Other, any branch (Recommended)"; Q4 engineering Diploma -> "Engineering (Recommended)". All four as proposed; the CSVs already carry them.
Popups: Q5 BHMCT -> "Management (Recommended)"; Q6 -> "Rename, keep spelling (Recommended)"; review -> "Approve official, check rest (Recommended)". UGC and AICTE rows in `degrees.csv` and `branches.csv` set `verified=yes`; `common use` rows shown to him for checking.
Popup: common-use rows (3 degrees, 49 branches, their pairs) -> "Approve all (Recommended)". Every row in `docs/f03-proposal/` is now `verified=yes`; the master is still untouched. Next: judge which F03 code steps are still needed.

**P85** (2026-12-08)

```text
continue the handoff skill-fixes-f02-f15
```

```text
How many parts are there in pending to execute? I want to wind up that assignment. So what is the current state where I can stop?
```

```text
You do the submission write-up, you let me know if it's all right, good to go. So then let's to commit and the push. Then I will do a review separately. so let me know if anything will get the break of that extraction of data to get a upload ready file. That's it. I want to know.
```

Claude counted what was left (F03 part c+d, F15, a fresh-thread verify, the INS0001 rerun, plus the submission) and read the brief (`APM_Assignment_Task_Placement_Insights.pdf`). Tests: 201 OK. Pass 1 on the sample files against a scratch copy of the live master ran cleanly; the live master was not touched. Wrote `SUBMISSION.md` (four answers, issues grouped by type, before/after from the made-up demo, auto / flag / refuse table, prompts, demo) and fixed stale lines in `README.md`. F03 part c+d and F15 parked as open work.
Popups: Q1 tool -> "Claude Code + Codex"; Q3 who spotted the parent / subsidiary merge -> "I spotted it"; next -> "Apply, commit, push (Recommended)"; fix handoff -> "Keep OPEN, mark parked (Recommended)".
