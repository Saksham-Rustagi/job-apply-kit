# The guide (Windows): applying to jobs with Hermes

This is the Windows version of [GUIDE.md](GUIDE.md) (the Mac guide). It's the setup I used for my new-grad search:
an AI agent (Hermes) fills job applications in Chrome from a profile you write once, reads every field back, drafts
essays from your real background, and stops at the Submit button. **You review each tab and click Submit
yourself.** It's built for new-grad 2027 software roles in the US, and the folder includes the open postings I found
(`data/`).

What it is good at: Greenhouse, Ashby and Lever forms, which are most startup and mid-size tech postings. It reads
each form's questions from the company's public API before opening anything, so it knows which jobs it can finish
on its own and which need you. Workday and company-specific sites work too, but slower: the agent fills them field
by field with you watching.

What it never does: click Submit, type verification codes or passwords, make up an answer, or send anything.

> **How Windows differs from the Mac version.** On a Mac the bot drives your everyday Chrome. On Windows it drives a
> second Chrome window called **Chrome (Job Apply)**, with its own profile. Chrome doesn't let programs control
> your everyday profile anymore (since Chrome 136), so this is the only way. You sign in to Google in it once and
> then use it for applications only. Everything else works the same.
>
> The Windows version is newer than the Mac one. I tested its Chrome control on real Greenhouse, Ashby and Lever
> forms, but not on a Windows PC yet. If a step fails, paste the exact error to Hermes, and send it to me too.

---

## Contents
1. [Install Python and Git](#1-install-python-and-git)
2. [Install Hermes](#2-install-hermes)
3. [Pick a model](#3-pick-a-model)
4. [Get the kit and the Job Apply Chrome](#4-get-the-kit-and-the-job-apply-chrome)
5. [Write your profile](#5-write-your-profile)
6. [The daily workflow](#6-the-daily-workflow)
7. [Essays and short answers](#7-essays-and-short-answers)
8. [The job list](#8-the-job-list)
9. [Gotchas by ATS](#9-gotchas-by-ats)
10. [Troubleshooting](#10-troubleshooting)
11. [Privacy and staying safe](#11-privacy-and-staying-safe)

---

## 1. Install Python and Git

The kit's scripts need Python 3.9 or newer, which Windows doesn't include. (Hermes brings its own Python, but that
one is only for Hermes.) Git downloads the kit and keeps it updated. Install both **before Hermes**, so Hermes sees
them when it starts. Open **PowerShell** (Start menu, type PowerShell) and paste:

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Git.Git
```

No winget? Get Git from https://git-scm.com/download/win. For Python, https://www.python.org/downloads/ now gives
you the **Python install manager**: install it, open a new PowerShell window, and run `py install 3.12`.

Then **open a new PowerShell window** and check:

```powershell
py --version        # Python 3.12.x
git --version
```

**On Windows the command is `py`, not `python3`.** Every command in this guide uses `py`. Typing `python3` usually
opens a Microsoft Store page or prints "Python was not found". That's a Windows placeholder, not real Python.

If you install Python after Hermes is already running, quit Hermes fully (desktop app: right-click its tray icon >
Quit) and open it again, or it won't find `py`.

## 2. Install Hermes

Hermes is an open-source AI agent from Nous Research. It runs natively on Windows 10 and 11 (no WSL needed).
Docs: https://hermes-agent.nousresearch.com/docs/user-guide/windows-native

Pick one:

- **Desktop app (Windows 11 22H2 or newer):** get it from the Microsoft Store, or download the installer from the
  Hermes website. It includes the command-line `hermes` too.
- **Command line (any Windows 10/11):** in PowerShell, paste:

  ```powershell
  iex (irm https://hermes-agent.nousresearch.com/install.ps1)
  ```

  No admin rights needed. When it finishes, **close PowerShell and open a new window** (the installer adds
  `hermes` to your PATH, and old windows don't see it), then:

  ```powershell
  hermes --version
  ```

  You can add the desktop app later with `hermes desktop`.

Hermes runs the agent's commands through Git Bash (from the Git you installed, or its own copy). That's normal: when you see
`/c/Users/you/...` paths in the agent's output, that's your `C:\Users\you\...` folder.

**Use native Windows Hermes, not Hermes inside WSL.** The kit drives a Chrome window on your PC, and a WSL Hermes
can't reach it easily. **Keep Hermes's commands running on your PC, not in a sandbox.** That's the default. Check it:

```powershell
hermes config get terminal.backend      # should say local (or nothing)
# if it says docker or anything else:
hermes config set terminal.backend local
```

## 3. Pick a model

Hermes needs an AI model to think with. Run:

```powershell
hermes setup
```

It asks one question, "How do you want to power Hermes?". Two good answers for this:

| Option | What it is | Good if |
|---|---|---|
| **Anthropic API key** | Pay per use for Claude models. Make a key at https://console.anthropic.com (add a payment method and some credit first), then pick "Use my own API key" in `hermes setup` and choose Anthropic. | You want the strongest model and only pay for what you use. Filling forms and drafting essays is a lot of reading, so usage adds up over a long session; set a monthly spend limit in the Anthropic console. |
| **Nous Portal subscription** | One subscription with many models plus web search and other tools built in. Pick "Sign in to Nous Portal" (or run `hermes setup --portal`). | You want one flat bill and no API-key management. On Windows this also saves you setting up separate keys for Hermes's other tools. |

Use a strong model (a recent Claude Opus or Sonnet, or a comparable frontier model). Small or free models make more
mistakes reading forms, and mistakes on applications are what you're trying to avoid.

Test it: run `hermes`, say hi, make sure it answers. `hermes doctor` checks the install if something is off.

## 4. Get the kit and the Job Apply Chrome

The repo is public: https://github.com/Saksham-Rustagi/job-apply-kit. In PowerShell:

```powershell
cd $HOME
git clone https://github.com/Saksham-Rustagi/job-apply-kit.git
cd job-apply-kit
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

(No git? On the GitHub page click **Code > Download ZIP**, extract it, and rename the folder so the kit ends up at
`C:\Users\<you>\job-apply-kit`. Windows often extracts to `job-apply-kit-main\job-apply-kit-main`, so check that
`install.ps1` is directly inside. Then `cd $HOME\job-apply-kit` and run the `install.ps1` line above. You'll miss
`git pull` updates, so re-download now and then.)

The `-ExecutionPolicy Bypass` part is needed because Windows blocks scripts by default. It applies to this one run
only.

`install.ps1`:
- finds Python and prints the command that works on your PC
- creates your private profile files
- runs the self-tests
- links the skill into Hermes and checks that Hermes runs commands on your PC
- finds Chrome and puts a **Chrome (Job Apply)** shortcut on your desktop

Re-run it any time; it's safe.

### The Job Apply Chrome (one-time setup)

1. Double-click **Chrome (Job Apply)** on your desktop. A fresh Chrome window opens with its own profile (stored at
   `%LOCALAPPDATA%\job-apply-kit\chrome-profile`). Your everyday Chrome, bookmarks and logins are untouched.
2. **Sign in to Google in it** (the profile icon at the top right). Browse normally in it for a minute. The bot
   checks on application sites trust a signed-in browser with some history more than a blank one.
3. Check that the kit can reach it:

   ```powershell
   cd $HOME\job-apply-kit
   py applyq/chrome.py check
   ```

   You want `"ok": true`. If it says the Job Apply Chrome is not running, open the shortcut (or run
   `py applyq/chrome.py launch`, which opens it for you).

**Before each session, open Chrome (Job Apply).** Hermes can also start it with `chrome.py launch` if you forget.
Only that window gets filled: the bot can't see or touch your everyday Chrome.

Updating later: `cd $HOME\job-apply-kit; git pull`. Your profile and tracker are git-ignored, so pulling never
touches them.

## 5. Write your profile

Everything the bot types comes from two files that only live on your PC:

- `profile\profile.jsonc`: facts and standing answers (name, school, work authorization, relocation, EEO, salary
  rule, consents, resume path). Template with comments: `profile\profile.example.jsonc`.
- `profile\reference.txt`: your background in your own words (jobs, projects, awards), used for essays. Template:
  `profile\reference.example.txt`.

Easiest way: start Hermes (`hermes`, or the desktop app) and say

> Load the job-apply-kit skill and help me set up my profile. My resume is at C:\Users\me\Documents\resume.pdf

It reads your resume, fills what it can, then asks the rest **in one batch**: work authorization and sponsorship,
relocation and on-site, start date, salary fallback, EEO answers (each can be "decline"), consents. Answer honestly:
these answers decide whether applications get screened out, and the bot will never guess them.

Or edit the file yourself (Notepad is fine), then check it:

```powershell
cd $HOME\job-apply-kit
py applyq/candidate.py        # prints "profile OK" or exactly what's wrong
```

Things worth knowing about the profile:
- **Windows paths use forward slashes** in the profile: `"resume": "C:/Users/me/Documents/resume.pdf"`. A single
  backslash (`C:\Users\...`) is invalid JSON, and `candidate.py` will tell you so.
- **Blank means "ask me."** Anything left `""` turns into a question for you instead of a guess.
- **Salary**: if a posting publishes a range, forms get that range. If not, and a form forces a number, it uses
  `salary_default` (or the lowest dropdown band containing it). Set `0` to be asked every time.
- **Relocation and on-site**: if the job is in your own city it picks "Yes, I live locally"; otherwise
  "Yes, I'd relocate" (when you said you would). It never picks "Yes, I live within commuting distance" for a city
  you don't live in.
- **Sponsorship** questions are answered from `needs_sponsorship_now` / `needs_sponsorship_future`, reading whether
  the question says "now", "currently" or "in the future".
- **EEO** answers are voluntary. "decline" picks the "I don't wish to answer" option.
- `esign_ok: true` lets it type your name into "type your name to sign" attestation boxes. Arbitration agreements are
  always left for you.

## 6. The daily workflow

This is how I ran it. Open **Chrome (Job Apply)**, start Hermes, and talk to it in plain English; it runs the
commands. The commands are listed so you know what's happening (and can run them yourself in PowerShell from the kit
folder).

### Step 1: build the queue
> Build my application queue.

```powershell
py applyq/applyq.py build
py applyq/applyq.py summary --links
```

For every Greenhouse / Ashby / Lever job in `data/jobs.json` you haven't applied to, it downloads the form's
questions from the company's public API (no browser, about a second per job) and answers each from your profile.
Each job gets a label:

| Label | Meaning |
|---|---|
| `ready` | Every required question has an answer from your profile or your approved answers |
| `needs-ok` | Only "inferred" answers left: reasonable guesses that need your one-time OK |
| `essay` | Needs essay drafts |
| `needs-you` | A required question nothing answers yet |
| `dead` | The posting closed |

`py applyq/applyq.py plan <job id>` shows every answer for one job and where it came from
(`profile`, `bank`, `default`, `inferred`, `essay`, `you`).

### Step 2: answer the blockers once
> What questions are blocking the most jobs?

```powershell
py applyq/applyq.py missing
```

This ranks unanswered questions by how many jobs each would unlock ("12 jobs ask about your high school"). Hermes
asks you the top ones together. Answers either go into your profile (facts) or into the answers bank
(`profile\answers_bank.json`) for one-off questions:

```powershell
py applyq/applyq.py bank "have you previously applied to amazon or any amazon subsidiary?" "No"
```

Then it rebuilds, and more jobs turn `ready`. After a few rounds most new jobs come out `ready` on their own.

### Step 3: the rolling fill (the part that saves hours)
> Start filling my ready jobs in Chrome, one at a time. I'll submit each tab.

For each job, Hermes:
1. Re-checks the posting is still open (they close mid-day).
2. Opens it in a new tab in the **Job Apply Chrome** (`chrome.py open`) and fills it from the plan
   (`chrome.py fill`), including the resume upload, phone country, location autocomplete, EEO and education.
3. Reads every field back (`chrome.py state`) and fixes anything wrong. On Greenhouse it also checks that the form's
   hidden store matches what's displayed (`chrome.py sync --check`), because Greenhouse dropdowns can look filled
   and still fail on Submit.
4. Scrolls to Submit and posts one line: **"Affirm - Software Engineer I is ready"**, plus anything non-obvious
   (the salary it typed, how it answered sponsorship).
5. Moves on to the next job without waiting for you.

You glance over the tab, fix anything you want, and click **Submit**. Hermes notices the confirmation page, logs the
application to `tracker\applications.csv`, and closes the tab. You never have to tell it "done".

Why a real Chrome window: application sites run bot checks. Hermes's own built-in browser gets flagged, and
Greenhouse answers Submit with "we emailed you a security code". A normal, visible, signed-in Chrome is scored as a
person. The Job Apply Chrome starts with a blank profile, so for the first few days you may see more of those code
emails than I did on my Mac. If a code email shows up ("Security code for your application to X"), type it in
yourself; the bot never touches codes. It also happens more after many Greenhouse submits in one evening, so space
those out a few minutes.

### Step 4: everything else
`data/jobs.json` also has Workday, iCIMS and company-site postings. For those:
> Fill the Capital One application in Chrome. I'll watch.

It fills field by field from your profile and stops at Submit, same rules. Workday needs an account per company;
you type the password. Log those with:

```powershell
py applyq/log_applied.py --manual "Capital One" "Software Engineer" "<link>" "confirmation email"
```

### Useful things to say
- "What's ready?" / "What's next?" (`applyq.py next`)
- "Skip this one, it's MS-only." (`applyq.py hide <id> "MS/PhD only"`)
- "Show me the plan for the Stripe job before you fill it."
- "Did my last three submissions go through?" (it reads the tabs and your confirmation pages)
- "Show my tracker." (`log_applied.py --list`)

## 7. Essays and short answers

When a form has a free-response question ("Why us?", "Describe your most complex project"), Hermes:
1. Reads your `reference.txt` and resume, the job description, and your GitHub.
2. Drafts **one answer at a time** in chat: the question, the draft, and short notes on where each claim came from
   and anything it inferred that you should check.
3. Types it into the form only after you say OK.

House style (built in, because generic AI prose reads badly to recruiters): plain sentences, no em dashes, no
"delve" or "passionate about leveraging", about 150-220 words unless the form says otherwise, one concrete detail per
paragraph, and **only numbers you can prove** (test counts, users, contest ranks with their scope). It won't invent
a motivation or experience; if a question assumes something you haven't done, the draft says so and uses your closest
real work.

The better your `reference.txt`, the better the drafts. Paste old essays you liked into its last section and it will
reuse their phrasing.

## 8. The job list

`data\` holds the open postings I'd collected, re-checked as of the date at the top of `data/JOBS.md`:

| File | What |
|---|---|
| `data/JOBS.md` | Readable on GitHub: every posting, newest first, with pay, sponsorship and apply link |
| `data/jobs.xlsx` / `data/jobs.csv` | The same, for Excel / Google Sheets (filter and sort) |
| `data/jobs.json` | The same, in the format the queue reads |

Columns worth knowing:
- **Pay**: the employer's published range. Blank means they didn't publish one (most Workday postings don't); it is
  never an estimate.
- **Sponsorship**: read from each posting's own text: `Yes - posting says it sponsors`, `Not stated`, `Unclear`,
  `No - posting says no sponsorship`, `No - US citizen / green card / clearance only`. If you need sponsorship, skip
  or deprioritize the `No` rows.
- **Verified open**: when the link was last checked and how. Postings close every day, so the queue re-checks
  Greenhouse/Ashby/Lever jobs when it builds; for others, the page itself is the truth.

Want more jobs? Add rows to `data/jobs.json` in the same format (the `id` must be `greenhouse-<job id>`,
`ashby-<uuid>` or `lever-<uuid>` for the queue to fill it), or ask Hermes to add a posting you found.

## 9. Gotchas by ATS

- **Greenhouse**: dropdowns can display an answer the form won't submit (the sync check catches this). If Submit
  shows red "This field is required" after a fix, click Submit again: the old messages stick until the next try.
  Security-code emails are yours to type.
- **Ashby**: the location box needs a suggestion picked from its dropdown; if the bot couldn't, it tells you to pick
  it. Success shows on the same page ("Application Success"), sometimes with no email.
- **Lever**: may show an hCaptcha on Submit (you solve it). Its resume parser fills fields on its own; the bot
  re-checks them.
- **Workday**: one account per company. "Errors Found... Page Error" means your session expired: sign in again and
  restart the application; nothing typed after the expiry was saved. Never press Enter in Workday's multi-select
  boxes (it selects everything).
- **Job boards** (Handshake, LinkedIn): "Apply externally" buttons mark the job "applied" on the board when clicked.
  Apply on the company's own site instead. The Job Apply Chrome has its own logins, so sign in to those sites there
  the first time.
- **Application caps**: some companies limit how many roles you can apply to (Google about 3 per 30 days, TikTok 2,
  Amazon about 10). Pick your favorites first.

## 10. Troubleshooting

| Symptom | Fix |
|---|---|
| `Python was not found; run without arguments to install from the Microsoft Store` | You hit the Windows placeholder. Use `py`, not `python3`. If `py` is missing too, do step 1, open a new PowerShell window, and restart Hermes |
| `running scripts is disabled on this system` | Run the installer as `powershell -ExecutionPolicy Bypass -File .\install.ps1`. (Still blocked on a work/school PC? Its policy overrides this; use a personal PC) |
| Google says "This browser or app may not be secure" when you sign in to the Job Apply Chrome | Close that window and open the same profile once without the remote-control setting: `& "C:\Program Files\Google\Chrome\Application\chrome.exe" --user-data-dir="$env:LOCALAPPDATA\job-apply-kit\chrome-profile"`. Sign in, close it, then go back to the shortcut. Signing in is optional anyway |
| `port 9339 is answered by a browser that is not the Job Apply Chrome` | Another program (a developer tool or another debug browser) uses that port. Close it, or pick another port: `setx JAK_CDP_PORT 9340`, open a new PowerShell window, re-run `install.ps1` (it rebuilds the shortcut), and restart Hermes |
| `hermes : The term 'hermes' is not recognized` | Open a new PowerShell window. Or run `& "$env:LOCALAPPDATA\hermes\bin\hermes.exe"` |
| `the Job Apply Chrome is not running` | Open **Chrome (Job Apply)** from your desktop, or `py applyq/chrome.py launch` |
| `port 9339 never answered`, or the shortcut opens Chrome but `check` still fails | Close every Job Apply Chrome window, then open the shortcut again. Still stuck? Restart the PC (ending `chrome.exe` in Task Manager would also close your everyday Chrome). If it fails every time, open `chrome://policy` in that window: a work or school PC can block this with a policy, and then the kit can't drive Chrome there. If you pinned it to the taskbar, pin the desktop shortcut itself: a pinned plain Chrome loses the settings |
| Chrome asks "Allow remote debugging?" | That's your everyday Chrome, not the Job Apply one. Click Don't allow and use the Job Apply window |
| Hermes opens its own browser instead of the Job Apply Chrome | Say "use the job-apply-kit skill and chrome.py". Its built-in browser gets flagged by bot checks |
| `profile.jsonc is not valid JSON ... Invalid \escape` | A Windows path with backslashes: write `C:/Users/me/...` |
| `profile.jsonc is not valid JSON (line N)` (other) | Usually a missing comma, a comma before `}`, or a `//` comment after a value on the same line |
| Hermes doesn't know the skill | Re-run `install.ps1`; or say "load the job-apply-kit skill"; check `hermes skills list` |
| Hermes's commands run in Linux / can't find `py` | `hermes config set terminal.backend local`, restart Hermes. If you installed Python after starting Hermes, quit Hermes fully and reopen it. (If you installed Hermes inside WSL, install the native Windows one: step 2) |
| A job is `needs-you` for a question you think is obvious | `py applyq/applyq.py plan <id>` shows the exact label; answer it once with `applyq.py bank` |
| The bot picked a wrong option | Fix it in the tab, then tell Hermes: it fixes the rule in `applyq.py` and adds a test (`py applyq/test_rules.py`) |
| Accents or dashes look garbled when you open the tracker in Excel | Open `tracker\applications.csv` with Data > From Text/CSV and pick UTF-8 (new trackers already open correctly) |

## 11. Privacy and staying safe

- Your profile, answers, essays and tracker are in `.gitignore`: they stay on your PC. Don't `git add -f` them, and
  don't push changes back to the shared repo unless you mean to share code.
- Hermes can read your files and use the Job Apply Chrome. Only point it at application sites and your own documents.
- **While the Job Apply Chrome is open, any program on your PC can control it** through its debugging port (the port
  only listens on your own computer, never the network). Use that window for applications only, not for banking or
  email, and close it when you're done applying.
- Every answer on an application is a statement you're making. Review the tab before you click Submit, especially
  work authorization, sponsorship, and anything labelled "inferred".
- The bot never clicks Submit, never types codes or passwords, and never sends email. If it ever looks like it's
  about to, stop it (Ctrl+C in PowerShell, or the stop button in the app).
