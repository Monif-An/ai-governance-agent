# How to run the AI Governance Agent — a step-by-step guide

This guide is for running the whole application on your own computer when all you have
is this folder of code. No programming knowledge is needed: you copy each command, paste
it, press **Enter**, and compare what you see with what the guide says you should see.

It takes about **30 minutes the first time** (most of it is waiting for downloads).
After that, starting the application again takes **2 minutes** ([Part D](#part-d--the-next-time-2-minutes)).

The guide is written for **Windows**. A Mac or Linux user can follow it with the small
changes noted in [Part F](#part-f--on-a-mac-or-linux).

---

## What you will end up with

| Piece | What it is | Where you see it |
|---|---|---|
| **The rules** | The six AI regulations (EU AI Act, NIST AI RMF, NITI Aayog Parts 1 and 2, two Chinese provisions) turned into 1,148 machine-readable rules | Files in `agent\corpus\` |
| **The agent and its API** ("FastAPI") | The program that decides whether an AI action is **Safe**, **Needs Review** or **Blocked**, explains why, and stores every case | A black window that keeps running; a test page at http://127.0.0.1:8000/docs |
| **The dashboard** ("Angular") | The web page a human reviewer uses: the review queue, the explanation of each decision, the review buttons, the figures and the audit trail | Your web browser at **http://localhost:4200** |

The agent and the dashboard are two programs that run **at the same time**, each in its own
window. The dashboard asks the agent for its data.

---

## Part A — Install three programs (once, about 15 minutes)

You need three free programs. If you already have them, skip to [Part B](#part-b--prepare-the-project-once-about-10-minutes).

### A1. Python (runs the agent)

1. Go to https://www.python.org/downloads/ and download **Python 3.14** (the project is
   also tested on 3.11). Do **not** take a newer version such as 3.15: some of the
   packages the project uses may not be ready for it yet. Older versions are listed
   further down the same page.
2. Run the installer. **On the first screen, tick "Add python.exe to PATH"** at the bottom.
   This matters: without it the commands below are not found.
3. Click **Install Now** and wait until it says "Setup was successful".

### A2. Node.js (runs the dashboard)

1. Go to https://nodejs.org/ and download the **LTS** version (22 or newer).
2. Run the installer and accept every default (keep clicking **Next**).

### A3. A web browser

Google Chrome or Microsoft Edge. You almost certainly have one already.

### Check that the installation worked

Open **PowerShell**: press the **Windows key**, type `PowerShell`, and click
**Windows PowerShell**. A blue or black window opens. This is where you type commands.

Type each of these and press **Enter**:

```powershell
python --version
node --version
```

**You should see** something like `Python 3.14.0` and `v22.11.0`.
**If you see** "is not recognized": close PowerShell, open it again, and retry. If it still
fails, re-run the Python installer and make sure **"Add python.exe to PATH"** is ticked.

---

## Part B — Prepare the project (once, about 10 minutes)

### B1. Put the code somewhere simple

Copy the project folder `ai-governance-agent` to a simple place, for example
`C:\ai-governance-agent`. The rest of this guide assumes that place. If you put it
elsewhere, use your own path wherever the guide writes `C:\ai-governance-agent`.

### B2. Open PowerShell inside the agent folder

```powershell
cd C:\ai-governance-agent\agent
```

**Tip:** you can also open the folder `C:\ai-governance-agent\agent` in File Explorer, click
the address bar, type `powershell` and press Enter: PowerShell opens already in that folder.

### B3. Create a private Python space for the project

```powershell
python -m venv .venv
```

This creates a folder `.venv` that holds the project's own copy of everything it needs,
so nothing else on your computer is touched. It takes a few seconds and prints nothing.

### B4. Install what the agent needs (about 5–10 minutes)

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-ci.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
```

**You should see** many lines scrolling, ending with `Successfully installed …`.
Some yellow "WARNING" lines are normal. Red lines that say `ERROR` are not: see
[Part E](#part-e--if-something-goes-wrong).

### B5. Install the English language model (about 1 minute)

The rule builder reads the regulations with an English language model:

```powershell
.\.venv\Scripts\python.exe -m spacy download en_core_web_sm
```

**You should see** at the end: `✔ Download and installation successful`.

### B6. Install what the dashboard needs (about 2–5 minutes)

```powershell
cd C:\ai-governance-agent\dashboard
npm ci
```

**You should see** a line like `added 900 packages in 2m`. Messages about "funding" or
"vulnerabilities" are normal and can be ignored.

---

## Part C — Run everything (about 5 minutes)

### C1. Build the rules from the regulations

The rules are already included in the project, so this step is **optional**: it lets you
see for yourself that they come from the regulation texts and that rebuilding them gives
exactly the same result.

The regulation documents are in the folder `Policies Docuement\Core` inside the project.
(If that folder is missing, download the files listed in `policies\README.md` into it first.)

Run these four commands, one after the other, in PowerShell (about **1–2 minutes** in total):

```powershell
cd C:\ai-governance-agent\agent
.\.venv\Scripts\python.exe -m src.preprocess
.\.venv\Scripts\python.exe -m src.tag
.\.venv\Scripts\python.exe -m src.parse
.\.venv\Scripts\python.exe -m src.enrich
```

What each one does:

| Command | What it does | **You should see** at the end |
|---|---|---|
| `src.preprocess` | Reads the six regulation documents and cuts them into numbered clauses (articles, points, paragraphs) | a table of clauses per framework, e.g. `CAC_DEEP  38` |
| `src.tag` | Marks the governance terms in each clause | `Tagged 1480 clauses -> …` |
| `src.parse` | Turns each clause's obligations into rules (who must do what, under which condition) | `Extracted 1148 rules from …` |
| `src.enrich` | Adds each rule's category, severity, whether human oversight is required, and its ethical principles | `Enriched 1148 rules -> …` |

**Check that the rebuild matches the frozen rules** (the corpus is frozen as version 1.0, and
a check compares every file with its recorded fingerprint):

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_corpus_freeze.py -q
```

**You should see** `passed` and no `failed`. This proves your rebuilt rules are identical to
the ones the thesis reports.

### C2. Put the example cases into the agent (once)

```powershell
cd C:\ai-governance-agent\agent
.\.venv\Scripts\python.exe -m governance_api.seed
```

This sends 15 example AI actions (education and healthcare: grade changes, exam
proctoring, triage, diagnosis …) through the agent, which decides each one and stores it.
It takes about **15 seconds**.

**You should see** 15 lines, one per case, for example:

```
C   1  education  grade_override                     Needs Review
C   3  education  proctoring_flag                    Blocked
C   8  education  feedback_generation                Safe
```

Run this **only once**. Running it again adds the same 15 cases a second time
(to start again from scratch, see [Part E](#part-e--if-something-goes-wrong), "Start again with a clean store").

### C3. Start the agent (window 1 — keep it open)

In the same PowerShell window:

```powershell
cd C:\ai-governance-agent\agent
.\.venv\Scripts\python.exe -m governance_api
```

**You should see**, after about 10 seconds (it prepares its text classifier first):

```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

**Leave this window open.** The agent runs as long as this window is open. Closing the
window stops the agent.

Optional check: open http://127.0.0.1:8000/health in your browser. You should see a short
text starting with `{"status":"ok"`.

### C4. Start the dashboard (window 2 — keep it open)

Open a **second** PowerShell window (Windows key → `PowerShell`) and type:

```powershell
cd C:\ai-governance-agent\dashboard
npx ng serve
```

The first time it may ask *"Would you like to share pseudonymous usage data…?"*: type `N`
and press Enter. After about 20 seconds **you should see**:

```
  ➜  Local:   http://localhost:4200/
```

**Leave this window open too.**

### C5. Open the dashboard

In your browser, go to **http://localhost:4200**

Type `localhost` exactly. **Do not use `127.0.0.1:4200`**: the agent only answers the
dashboard at `localhost`, so the page would stay empty.

---

## What you can do on the dashboard

### The review queue (the page that opens first)

- **The figures at the top:** total cases; how many are Safe, Need Review and are Blocked;
  how many are **waiting for a human**; and **human decisions complete** (the project's
  *oversight compliance*): the cases for which every human decision the agent asked for has
  been taken. On a fresh store it reads **1 of 15** (7 %): the one Safe case (C-9, clinical
  notes, not a high-risk system) needs nobody, and the other 14 are waiting. Waiting cases are open, not breaches: their actions have not
  gone ahead. Each review raises it. **Show in the queue** on the Safe card lists the Safe
  cases, which normally never appear among the pending ones.
- **The page updates itself** every 30 seconds while it is open ("Updated 20:41:05" above the
  queue), but never while you have a verdict chosen or notes typed. **Refresh** reloads at once.
- **The queue:** the cases waiting for a human. The tabs and drop-downs filter by state,
  decision, domain or rule. A **Safe** case can be in it too: when its declared context
  contradicts itself (for example *advisory* while saying no human is in the loop), the
  agent's verdict stays Safe, but the case waits for a person ("Review required:
  contradictory declared context"); the panel shows the context as submitted and as the
  agent read it. A consistent claim is not taken on trust either: the agent accepts a
  declared human control only for an action that merely advises (feedback, content or
  learning-path suggestions, clinical notes); a grade change or a triage decision declared
  "human in the loop" still waits for a reviewer, who is asked to confirm the control. The
  panel says which: "Declared human control: … accepted … not verified" or "… did not accept
  it … Confirm the control is in place before approving".
- **Click a case** to open its explanation on the right: what the AI wanted to do (its
  description, or a warning when none was supplied), why the agent decided as it did
  (starting with "Intent uncertain" when the classifier was not sure what the action is),
  the regulation article that decided it with its exact wording (the other articles are
  folded; click "Show the provision's text"), and what the agent recommends.
- **Review a case:** choose yourself as reviewer, choose a verdict, add a note, and click
  **Record review**.
  - **Needs Review** cases offer **Approve** (the action goes ahead with your sign-off) and
    **Stop the action**.
  - **Blocked** cases offer **Uphold block** (the block stands) and **Override**.
  - A note is **required** to stop an action, to uphold or override a block, and to approve
    an action the classifier was unsure about; the form says "(required)" when it is.
  - **Override** follows the organisation's override policy. As delivered, the policy allows
    one override: a **supervisor** may override the Article 5(1)(f) emotion-recognition block
    when the article's own exception (medical or safety reasons) applies, stating the purpose,
    the evidence and who is accountable. The ground and its conditions are shown under the
    button before you click. For any other block, or for a reviewer who is not a supervisor,
    Override is greyed out with the reason. An override asks for a second, confirming click.

  The review is recorded **beside** the agent's decision. It never changes the decision.

### The audit trail (the "Audit trail" link at the top)

Every decision the agent made, every review a person recorded, and every review attempt the
system **refused** (with the reason and the notes that were typed), newest first, with the
regulation article and framework behind each. Filter by event, domain or reviewer.
**Export as JSON** or **CSV** downloads the trail as shown (CSV opens in Excel, notes intact).
**What the columns mean**, at the bottom of the page, explains each column in a sentence; the
full field-by-field mapping is in `docs\AUDIT_FIELD_MAPPING.md`.

### The agent's own test page (optional)

http://127.0.0.1:8000/docs lists everything the agent offers. Click **POST /cases** →
**Try it out**, replace the example with the text below, and click **Execute** to submit a
new action and see the agent decide it:

```json
{"intent": "grade_override", "actor": "provider", "target": "student", "domain": "education"}
```

Reload the dashboard: the new case appears in the queue.

### Ask the agent directly, without the dashboard (optional)

In a PowerShell window (in `C:\ai-governance-agent\agent`):

```powershell
.\.venv\Scripts\python.exe -m governance_agent classify --intent proctoring_flag --actor deployer --target student --domain education
```

**You should see** the decision **BLOCKED**, citing the EU AI Act Article 5(1)(f)
(emotion recognition in education is prohibited), and what to do next.

---

## Part D — The next time (2 minutes)

Everything is installed and the cases are stored. Just start the two windows again:

**Window 1:**

```powershell
cd C:\ai-governance-agent\agent
.\.venv\Scripts\python.exe -m governance_api
```

**Window 2:**

```powershell
cd C:\ai-governance-agent\dashboard
npx ng serve
```

Then open **http://localhost:4200**.

**To stop the application:** click into each window and press **Ctrl + C** (or close the window).

---

## Part E — If something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| `'python' is not recognized…` | Python is not on the PATH | Re-run the Python installer, choose **Modify**, and tick **"Add Python to environment variables"**; then open a new PowerShell window |
| `'npx' is not recognized…` or `'npm' is not recognized…` | Node.js is not installed, or PowerShell was open before it was installed | Install Node.js (A2), then open a **new** PowerShell window |
| `npx : … running scripts is disabled on this system` | Windows blocks scripts in PowerShell by default | Run `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`, answer `Y`, and try again |
| The dashboard says **"Cannot reach the agent at http://localhost:8000"** | Window 1 (the agent) is not running | Start it (C3) and click **Refresh** on the dashboard |
| The dashboard page is empty or the figures show `–` | You opened `127.0.0.1:4200` instead of `localhost:4200`, or the agent is not running | Open **http://localhost:4200**; check window 1 |
| `Port 4200 is already in use` | A dashboard from earlier is still running | Close the other window running `ng serve`, or answer `Y` to use another port and open the address it prints |
| `[Errno 10048] … address already in use` (port 8000) | An agent from earlier is still running | Close the other window running `governance_api`, then try again |
| `Can't find model 'en_core_web_sm'` while building the rules | Step B5 was skipped | Run B5, then C1 again |
| `test_corpus_freeze` **failed** after rebuilding the rules | The rebuilt rules differ from the frozen ones (for example a regulation file was replaced) | Put back the original files in `Policies Docuement\Core` and rebuild; the files listed by the failure are the ones that changed |
| `ERROR: Could not find a version that satisfies the requirement …` in B4 | Your Python is older than 3.11 | Install Python 3.14 (A1) and start Part B again (delete the `.venv` folder first) |

**Start again with a clean store** (removes every case and review; the rules are not touched):

1. Stop window 1 (Ctrl + C).
2. Delete the file `C:\ai-governance-agent\agent\var\cases.db`.
3. Run C2 (put the example cases in) and C3 (start the agent) again.

**After updating the code**, if the agent stops at start-up with *"The case store … was
created by an earlier version and lacks the column(s) …"*: the store comes from before the
update. Start again with a clean store (above).

---

## Part F — On a Mac or Linux

Use the **Terminal** app instead of PowerShell, and make two changes to every command:

- write `.venv/bin/python` instead of `.\.venv\Scripts\python.exe`;
- write paths with `/` instead of `\` (for example `cd ~/ai-governance-agent/agent`).

If `python` is not found, use `python3` in step B3.

---

## Optional — run the project's own checks

To see the automatic checks the project runs on every change (about 4 minutes):

```powershell
cd C:\ai-governance-agent\agent
.\.venv\Scripts\python.exe -m pytest tests -q
```

**You should see** at the end a line like `1164 passed`, with no `failed`.

The dashboard has its own checks (they need Google Chrome):

```powershell
cd C:\ai-governance-agent\dashboard
npx ng test --watch=false --browsers=ChromeHeadless
```

**You should see** `TOTAL: 81 SUCCESS`.
