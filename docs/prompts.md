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
