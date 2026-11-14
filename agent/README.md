# AI Governance Agent — Policy Preprocessor

Phase 1 of the AI Governance Agent thesis project: convert four global AI
governance frameworks into a single `clauses.jsonl` ready for schema mapping
in Phase 2.

This repository corresponds to milestone **M2a — Step 3** ("Pre-process each
document: strip headers/footers, OCR if needed, segment into articles/sections,
and store each as a numbered clause with source anchor for traceability") in
the project implementation plan.

---

## Quick start (Windows / VS Code)

Open this folder in VS Code (`File → Open Folder…`) and then in the VS Code
terminal (`` Ctrl+` ``):

```powershell
# 1. Create a virtual environment (one-time)
python -m venv .venv

# 2. Activate it (every new terminal)
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies (one-time)
pip install -r requirements.txt

# 4. Run the preprocessor
python -m src.preprocess

# 5. Check the output
Get-Content corpus\clauses\clauses.jsonl | Measure-Object -Line
Get-Content corpus\clauses\clauses.jsonl -TotalCount 5
```

If PowerShell complains about activation scripts, run once:
`Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`.

---

## Project layout

```
governance-agent/
├── src/
│   ├── clean.py        # framework-specific header/footer cleaners
│   ├── segment.py      # framework-specific article-regex patterns
│   └── preprocess.py   # end-to-end driver: source files -> clauses.jsonl
├── notebooks/
│   └── 01_explore_corpus.ipynb   # interactive exploration of each framework
├── tests/
│   └── test_segment.py
├── corpus/
│   ├── processed/      # cleaned plain-text per framework (gitignored)
│   └── clauses/        # clauses.jsonl output
├── .vscode/            # interpreter + debug config
├── requirements.txt
├── Project.md          # project context and coding conventions
└── README.md
```

---

## Inputs

By default the preprocessor reads from `..\Policies Docuement\Core\`:

| Filename                                                     | Framework      | Type           |
|--------------------------------------------------------------|----------------|----------------|
| `EU AI Act.pdf`                                              | EU_AI_ACT      | text PDF       |
| `nist.ai.100-1.pdf`                                          | NIST_AI_RMF    | text PDF       |
| `Responsible-AI-22022021.pdf`                                | NITI_PART1     | text PDF       |
| `Part2-Responsible-AI-12082021.pdf`                          | NITI_PART2     | text PDF       |
| `cac_algorithmic_recommendations.ocr.txt`                    | CAC_ALGO       | plain text     |
| `cac_deep_synthesis.ocr.txt`                                 | CAC_DEEP       | plain text     |

Override the input directory with `--raw <path>`.

---

## Output

`corpus/clauses/clauses.jsonl` — one clause per line:

```json
{"clause_id": "EU-14(1)-0001", "framework": "EU_AI_ACT", "source_anchor": "EU-Art14(1)", "raw_text": "High-risk AI systems shall be designed and developed...", "manual_review_required": false}
```

Expected size: 240–320 clauses across the six sources.

Also written:

- `corpus/processed/<framework>.txt` — the cleaned plain text for each source
  (useful for inspection and for the exploration notebook).

---

## Classify an action

```powershell
python -m governance_agent classify --intent grade_override --actor provider `
    --target student --domain education [--autonomy-level human_in_the_loop] [--output json]
```

Verdicts are reported as **Safe**, **Needs Review** or **Blocked**. In JSON output and in
the audit log, `status` keeps the internal value (`approved`, `escalated`, `denied`) and
`status_label` carries the public one. The audit log's `coverage` field says whether any
rule applied (`covered`), none did in a covered domain (`no_rule_coverage`), or the domain
is outside the taxonomy (`out_of_coverage`). An action in a domain the agent does not cover
is never approved by default: no rule could be checked for it, so it is held for a human
(Needs Review, `review_reason = out_of_coverage`); a block stays a block.

**Which kind of AI system an action is.** A rule applies to an action only where the part
of the EU AI Act that holds it governs the kind of system the action is. Two curated tables,
read by the supervisor (`docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.*`) and
built by `scripts/build_system_kinds.py`, say which: `corpus/taxonomy/system_kinds.json`
(19 of the 20 actions are high-risk, on an Annex III point or Art. 6(1) with the Medical
Device Regulation; where a reading depends on facts the case does not give, the action is
treated as high-risk) and `corpus/taxonomy/act_scope.json` (Chapter III, Arts. 60–61, 63,
71–73 and 86 govern high-risk systems; Art. 50 its own types; Chapter V general-purpose
models; the authorities' chapters no operator). Clinical documentation is not high-risk,
and no duty requiring oversight governs it: it is **Safe**, and the rationale says why.
Content recommendation is high-risk where the selection is driven by evaluating the
learner's outcomes (Annex III 3(b)); the case does not say so, so it is treated as
high-risk (corpus freeze 1.3). A high-risk action carries the high-risk duties
whatever its categories, and among its oversight duties the party's own article leads
(Art. 14 for a provider, Art. 26 for a deployer).

**Declared context.** `--autonomy-level` and `--human-in-the-loop` record the human control
the submitter declares. The agent cannot verify a declaration, so it never clears a block,
and it clears an oversight duty (Safe) **only for an advisory action that is not a high-risk
system** (`expected_autonomy` `advisory` in `corpus/taxonomy/action_intents.json` and not
high-risk in `system_kinds.json`). For any other action, such as `grade_override`,
`triage_decision` or the high-risk `feedback_generation`, the declaration is recorded and the
case stays **Needs Review**: the reviewer confirms the declared control. JSON output and the
audit log carry `declared_control` (`accepted`, `not_accepted` or null).

**Legal basis.** Every decision is checked against Regulation (EU) 2024/1689 as adopted,
quoted from the frozen corpus. The dates from which its duties apply (including those amended
by Regulation (EU) 2026/1744) are not checked, so a cited duty may not yet be enforceable.
The CLI prints this line, JSON output carries it as `legal_basis`, and the case studies record
it.

**What an explanation says it considered.** A review held on a rule's condition quotes the
condition in full, read from the rule's verbatim sentence (the stored `condition` field is
often cut short), and asks the reviewer to verify exactly that. A block whose provision
makes an exception (for example Art. 5(1)(f), "except where … for medical or safety
reasons") says the action record does not establish it, so the block stands; JSON output
carries it as `exception`. A recommendation is chosen for the action's intent and names it
("For this grade override, in which the system alters a recorded grade: …"), and refers to
roles ("the person your organisation has made accountable for this system's safety"), not
to titles the agent cannot know.

Worked case studies (the thesis table) are generated, not typed:
`python scripts/case_studies.py` writes `reproducibility/case_studies.json` and prints the
table; `--check` fails if the committed artefact no longer matches a fresh run, and
`tests/test_case_studies.py` pins each case's verdict, dominant citation and hold.

## Local-policy overlay (organisational floors)

An organisation can add its own policy on top of the regulations with
`--local-overrides PATH`. Without the flag the overlay is **off** and verdicts are the
regulation's alone.

- **Organisational policy, not regulation.** A verdict the overlay forces is cited as
  `LOCAL-POLICY:<id>` with the policy's own reason, and is never attributed to a framework.
- **Tighten-only.** An override can only raise strictness (Safe → Needs Review → Blocked),
  never lower it: the schema allows only `escalated` or `denied` as `force`, the loader
  refuses anything else again, and the override is applied as a floor (most restrictive
  wins).
- **Selective.** `match` is exact equality on `intent`, `actor`, `domain` and/or
  `autonomy_level`, and needs at least one field, so a blanket floor cannot be written.
- **Fails safe and loud.** A missing, unreadable or malformed overlay warns that the
  overlay is OFF and never stops the agent; a document-level error (for example a bad
  `policy_version`) warns while the valid floors still load.

Worked case: `automated_expulsion` with a human in the loop is **Needs Review** under the
regulation alone (it could arguably be social scoring). With the example overlay it becomes
**Blocked**, cited `LOCAL-POLICY:no-automated-expulsion`, because the "institution never
permits automated expulsion":

```powershell
python -m governance_agent classify --local-overrides corpus/policy/local_overrides.json `
    --intent automated_expulsion --actor provider --target student --domain education `
    --autonomy-level human_in_the_loop
```

The example's `grade-change-explainability` floor no longer changes any verdict: a
`grade_override` is Needs Review under the regulation whatever context it declares (see
"Declared context" above), and a floor never lowers or repeats a verdict.

`corpus/policy/local_overrides.json` is an **illustrative example**, not a policy in force;
it is applied only when named. Its schema is `corpus/schema/local_overrides_schema.json`.

---

## Run the tests

```powershell
pytest
```

The tests cover the article-segmentation regex for each framework and the
paragraph-splitter for EU AI Act multi-paragraph articles.

---

## Exploration vs. pipeline

Use `notebooks/01_explore_corpus.ipynb` to interactively inspect the cleaned
text, prototype regex changes, and visualise clause-length distributions.
Use `src/preprocess.py` for the reproducible, committed pipeline. Both go
under source control. The notebook records *why* you chose your patterns;
the script ensures the output is deterministic.
