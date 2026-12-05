# Prompt log

Every prompt Vivek gave, word for word (typos included), in order. Each entry ends with a
one-line result. Popup answers are logged as prompts too, because they are decisions.

---

## P01 - 2026-12-05 - Project setup brief

```text
@"C:\Users\vivek\Downloads\Task_A_Raw_Placement_Data_5_Years.xlsx" @"C:\Users\vivek\Downloads\Task_A_Alumni_Data.csv"
I'm doing Univariety's APM take-home assignment "Placement Data -> Insights". You are my build partner. We'll work part by part; after each step, stop and wait for my OK. /mattpocock-skills:grill-me  if you have nay doubts ask me get clarity and and only procced.

GOAL
Institutes upload messy placement files. The platform must turn them into clean, trustworthy insights: top recruiters, roles, sectors, salary bands, and untapped companies where alumni work. The ops team will run this clean-up across 40+ institutes, mostly unsupervised.

FILES (in data/raw, never commit them)
- Placement xlsx: 5 sheets (2019-20 to 2023-24), one row per offer, B.Tech only.
- Alumni csv: UUID, Program Name, Batch, Current Company, Current Designation.

CONFIRMED BY UNIVARIETY
- Alumni Batch = graduation year.
- Placement sheet "2022-23" = graduating year 2023 (the later year).
- There is no shared student ID: never match people across files, only at company / branch / year level.
- Alumni scope: keep all programs, add program_group (Engineering / Other).

TASK NOW
- Create:
  - CLAUDE.md with the context above
  - README.md
  - .gitignore (data/raw, output/)
  - folders: docs/, schema/, src/, skill/, dashboard/, output/
  - docs/prompts.md, and log every prompt I give you there
- Do not read or change the data yet.
- Show me the structure and stop.
```

**Result:** Claude asked four setup questions before touching anything.

## P02 - 2026-12-05 - Setup answers (popup)

```text
Raw files are in Downloads but the brief says data/raw. How should they get there? -> Copy (Recommended)
The folder is not a git repo yet. What should happen with git in this step? -> Init, no commit (Recommended)
How should docs/prompts.md record your prompts? -> Verbatim, all (Recommended)
How complete should README.md be at this stage, before any data is read? -> Skeleton (Recommended)
```

**Result:** Setup plan written. Vivek did not approve it; he replaced it with a sharper brief (P03).

## P03 - 2026-12-05 - Part 1 brief: know what is wrong before trusting any number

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

## P05 - 2026-12-05 - Vivek's own 12 issues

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

## P06 - 2026-12-05 - Four rulings on things the data cannot prove (popup)

```text
'B.Tech EE' appears only in the 2019-20 sheet (91 rows) and in no later year. What does EE mean? -> Electrical Engineering
Only the 2019-20 sheet says 'Pay Package in LPA'. Should all five sheets be treated as LPA (lakhs per year)? -> Yes, all LPA (Recommended)
2,827 of 4,004 placement rows have an identical twin (same branch, company, pay). With no student ID they cannot be told apart from real multiple hires. How should the issue list treat them? -> Keep all (Recommended)
Is one UUID equal to one alumnus? The data cannot prove it; the IDs look like masked values. -> Yes, confirmed
```

**Result:** Recorded as assumptions in `schema/audit_config.json`. Plan for Part 1 approved;
scaffold, audit script and issue list built.

## P07 - 2026-12-05 - Upload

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
