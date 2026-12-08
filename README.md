# Placement data clean-up

Institutes send placement and alumni files in their own messy formats. This tool turns them
into one clean file that is ready to upload to the platform, plus a check file that shows
exactly what was changed and why.

You don't need to know coding. An AI app runs the tool for you and asks you only what it
can't decide on its own.

## What you need

- A computer (Windows, Mac or Linux).
- **Python**, version 3.10 or newer. It is free.
- **One AI app** that works on your computer: Claude Code, Codex or Gemini CLI (see
  [Which AI apps work](#which-ai-apps-work)).
- The institute's files: one or more placement files and alumni files (Excel or CSV).

## Set up (once)

1. **Install Python.** Download it from python.org. On Windows, tick **"Add Python to PATH"**
   during the install.
2. **Install your AI app** and sign in. For example, Claude Code from claude.com/claude-code.
3. **Get this project.** On the project's GitHub page, click **Code**, then **Download ZIP**,
   and unzip it. If your team shares answers (see [The master lists](#the-master-lists-the-tools-memory)),
   ask your tech person to set it up with git instead, once.
4. **Open the project in your AI app.** Open a terminal in the project folder and type
   `claude` (or `codex`, or `gemini`).
5. **Check it works.** Type `/raw-data-cleanup` (in Codex: `$raw-data-cleanup`). If it
   asks for your name, you are ready.

## Use it (for each institute)

1. **Put the institute's files in a folder outside this project**, for example
   `Documents/Institutes/ABC College/`. Never put them inside the project.
2. **Start the tool:** open the project in your AI app and type `/raw-data-cleanup`
   (Codex: `$raw-data-cleanup`).
3. **Tell it four things:** your name, the institute's name, where each file is (copy the
   full file path), and which files are placement files and which are alumni files.
4. **It reads the files.** It fixes what is certain on its own: extra spaces, pay written as
   text, the year from the sheet name, company names it already knows.
5. **Answer its questions, one at a time.** For each one it shows the value, where it was
   found and its suggestion. You can:
   - accept the suggestion,
   - give the right value,
   - say **unknown** if no one knows,
   - or **remove** those rows, where it offers that.
6. **Get the upload file.** When nothing is left to answer, it asks whether to make the
   upload file. Say yes.
7. **Check before you upload.** Open the check file (ops log), sheet `row_balance`. Every
   line must say **OK**. Then upload the upload file to the platform.
8. **Save your answers for the team.** If your project is set up with git, it shows at the
   end what it learned and asks to share it with the team. Say yes, so no one is asked the
   same question again. Without git, your answers are still saved on your own computer.

You can stop in the middle and come back later. Start the tool again and give it the same
files: it remembers your answers.

## What you get

Both files appear in a new folder next to your input files:
`output/<Institute Name>/`.

| File | What is inside | Why it matters |
|---|---|---|
| `upload_….xlsx` | Clean placements, clean alumni, one row per company, one row per year | This is what you upload to the platform |
| `ops_log_….xlsx` | Rows in and out, every change before and after, rows held back, every question and answer | Proof that nothing was lost and every change can be checked or undone |
| `work/` folder | The tool's working files for this run | Lets you stop and continue later. You don't need to open it |

## Where your data lives, and why

| What | Where | Why there |
|---|---|---|
| The institute's raw files | Your own folder, outside the project | The tool only reads them and never changes them. Kept outside, they can't be shared by mistake |
| The upload file and ops log | `output/<Institute Name>/`, next to the raw files | Each institute's results stay together, away from the tool |
| The master lists | `skills/raw-data-cleanup/master/`, inside the project | The tool's memory, shared by the whole team |

## The master lists: the tool's memory

Every answer you give is saved in the master lists. The next time the same value comes up,
for any institute and anyone on the team, the tool already knows it.

Example: you tell it once that "INFOSYS LTD" and "Infosys Limited" are the same company.
From then on, it joins them by itself, everywhere.

- They hold companies and their spellings, sectors, branches, degrees, job roles, column
  headings and more: 20 lists.
- So each new institute needs fewer questions than the last.
- **Never edit them by hand.** They change only through your answers, so every entry has a
  name and a date.

## Which AI apps work

Any AI app that can open a folder and run programs on your computer.

| AI app | Works? | Start it with |
|---|---|---|
| Claude Code | Yes, tested | `/raw-data-cleanup` |
| Codex | Should work, not yet tested | `$raw-data-cleanup` |
| Gemini CLI | Should work, not yet tested | Type "run the raw-data-cleanup skill" |
| Grok Build | Likely, not yet tested | its command for skills |
| ChatGPT, Gemini or Grok websites | No | They can't open files or run programs on your computer |

## If something goes wrong

| What you see | What to do |
|---|---|
| "Python not found" | Install Python (set-up step 1). On Windows, tick "Add Python to PATH" |
| It won't make the upload file | Something is still waiting for your answer. Ask it "what is still pending?" |
| You gave a wrong answer | Tell it "undo my answer to …". It takes it back and asks again |
| A file was refused | The ops log says why (`run_summary`). Ask the institute for a readable file |
| A `row_balance` line does not say OK | Don't upload. Tell your tech person |
| The tool itself seems wrong | It notes the problem in the ops log, sheet `suggestions`. The tool's owner decides on a fix. Never change the tool yourself |

---

For the people who maintain the tool: [docs/technical.md](docs/technical.md).
