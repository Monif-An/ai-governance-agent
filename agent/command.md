# `command.md` — Governance Agent Command Reference

**Project:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif · **Institution:** IIT Patna
**Purpose:** a runnable, functionality-by-functionality command sheet. Every command carries a comment (what it does / why) and the **expected output** captured from a real run. Test each piece in isolation.

> **Run location:** all commands below assume the project root **`agent/`**
> (`E:\MTech_FinalProject\ai-governance-agent\agent`), and `scripts\*.py` still require it.
> The four pipeline modules (`src.preprocess`, `src.tag`, `src.parse`, `src.enrich`) no longer
> do: their data paths are anchored to the package root, so they run correctly from **any**
> working directory. *(Fixed by anchoring the pipeline data paths to the package root; previously
> running them from the repo root raised `FileNotFoundError` for a file that exists, and left an
> empty `<repo>/corpus/rules/` behind.)*
> **Shells:** each command is given in **PowerShell** (Windows dev machine) and **bash** (macOS/Linux, venv active). Only the interpreter prefix differs.
> **Standalone:** this file is self-contained and authoritative. The older `COMMANDS.txt` (repo root) and `commands_reference.md` (plan folder) are left as-is; where they overlap, prefer this file.
> **Outputs shown are real**, captured from a reconstructed run of the current corpus/code, except the two steps marked *(representative)* (`preprocess`, `make_overlay_docs`) which depend on the source PDFs / a Windows output path.

---

## 0. Environment setup (once per machine / terminal)

```powershell
# PowerShell — activate the virtual environment (once per terminal)
.\.venv\Scripts\Activate.ps1
```
```bash
# bash — activate the virtual environment (once per terminal)
source .venv/bin/activate
```

```powershell
# Install the project (editable) + dev tools; installs the spaCy model needed by the parser.
.\.venv\Scripts\pip.exe install -e .
.\.venv\Scripts\pip.exe install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m spacy download en_core_web_sm
```
```bash
pip install -e .
pip install -r requirements-dev.txt
python -m spacy download en_core_web_sm
```

**Expected output (tail):**
```
Successfully installed governance-agent-0.1.0 ...
✔ Download and installation successful
You can now load the package via spacy.load('en_core_web_sm')
```

---

## 1. Corpus pipeline — policy parsing (PDF → clauses → rules)

The pipeline runs in order: **preprocess → tag → parse → enrich**. Each step reads the previous step's output.

### 1.1 `preprocess` — PDF/source documents → cleaned text → numbered clauses  *(the "docs from PDF" step)*

```powershell
# Reads the source PDFs in "..\Policies Docuement\Core" (EU, NIST, NITI1, NITI2) plus the
# two CAC OCR text files, strips headers/footers, segments into numbered clauses with a
# source anchor, and writes corpus/processed/*.txt and corpus/clauses/clauses.jsonl.
.\.venv\Scripts\python.exe -m src.preprocess
```
```bash
python -m src.preprocess
```
**Expected output** *(representative — depends on the source PDFs; per-framework totals are the real corpus counts):*
```
  Processing EU AI Act.pdf (EU_AI_ACT)...
    -> 645 clauses
  Processing nist.ai.100-1.pdf (NIST_AI_RMF)...
    -> 66 clauses
  Processing Responsible-AI-22022021.pdf (NITI_PART1)...
    -> 7 clauses
  Processing Part2-Responsible-AI-12082021.pdf (NITI_PART2)...
    -> 93 clauses
  ... (CAC_ALGO, CAC_DEEP from the OCR text) ...

Done. Wrote 884 clauses to corpus/clauses/clauses.jsonl
  <n> flagged for manual review (too short or too long)

Per-framework breakdown:
  EU_AI_ACT        645
  NIST_AI_RMF       66
  NITI_PART1         7
  NITI_PART2        93
  CAC_ALGO          35
  CAC_DEEP          38
```
> Options: `--raw-dir`, `--processed-dir`, `--out` override the defaults.

### 1.2 `tag` — glossary term tagging

```powershell
# Tags every clause in clauses.jsonl with the controlled-vocabulary terms it contains
# (22-term glossary) -> clauses_tagged.jsonl. Regenerable, deterministic.
.\.venv\Scripts\python.exe -m src.tag
```
```bash
python -m src.tag
```
**Expected output:**
```
Tagged 884 clauses -> corpus/clauses/clauses_tagged.jsonl
```

### 1.3 `parse` — NLP rule extraction (spaCy + regex)

```powershell
# Extracts candidate rules (actor, obligation, action, condition, sanction) from the tagged
# clauses into rules.jsonl. Requires the en_core_web_sm model; takes ~30s over 884 clauses.
.\.venv\Scripts\python.exe -m src.parse
```
```bash
python -m src.parse
```
**Expected output:**
```
Extracted 1194 rules from corpus/clauses/clauses_tagged.jsonl -> corpus/rules/rules.jsonl
```
> Options: `--min-confidence` (default 0.4), `--model` (default `en_core_web_sm`).

### 1.4 `enrich` — semantic enrichment

```powershell
# Adds category + categories[] (15B), severity, action_class, oversight_required,
# autonomy_level (P30A), affected_actors, applicable_domains, ethical_principle
# -> rules_enriched.jsonl. Deterministic: re-running reproduces the file byte for byte.
# Also writes corpus/rules/autonomy_unspecified.txt (rules left autonomy_level=unspecified).
.\.venv\Scripts\python.exe -m src.enrich
```
```bash
python -m src.enrich
```
**Expected output:**
```
Enriched 1194 rules -> corpus/rules/rules_enriched.jsonl
```
> Side output: `corpus/rules/autonomy_unspecified.txt` — the manual-review list (currently 567 rule IDs).
> Multi-label categories (schema v1.2.0, step 15B): `categories[]` holds every governance dimension a
> rule implicates and `category` is its primary value (`== categories[0]`, or null when empty).
> **689 of 1185 rules (58.1%) carry more than one category**; 182 carry none (the documented
> correctly-null surface).

---

## 2. Corpus QA & parsing-accuracy evaluation

### 2.1 `sample_gold` — draw the 30-clause gold sample (step 12)

```powershell
# Stratified, seeded (random.seed(42)) sample of 30 clauses across frameworks, written as a
# scaffold with empty "gold" annotation blocks. NOTE: overwrites gold_standard.jsonl.
.\.venv\Scripts\python.exe scripts\sample_gold.py
```
```bash
python scripts/sample_gold.py
```
**Expected output:**
```
Wrote 30 clauses to corpus/gold/gold_standard.jsonl
  EU_AI_ACT: 10
  NIST_AI_RMF: 6
  NITI_PART1: 4
  NITI_PART2: 4
  CAC_ALGO: 3
  CAC_DEEP: 3
```

### 2.2 `eval_gold` — clause-extraction parsing accuracy (step 12 / 21A)

```powershell
# Scores the ANNOTATED gold_standard.jsonl: a clause is correct only if text + anchor +
# segmentation are all true. Prints accuracy vs the >=90% thesis target, with a breakdown.
.\.venv\Scripts\python.exe scripts\eval_gold.py
```
```bash
python scripts/eval_gold.py
```
**Expected output:**
```
Parsing accuracy: 22/30 = 73.3%
Target >= 90.0%  ->  FAIL

Per-framework breakdown:
  EU_AI_ACT        9/10 =  90.0%  PASS
  NIST_AI_RMF      3/6 =  50.0%  FAIL
  NITI_PART1       3/4 =  75.0%  FAIL
  NITI_PART2       2/4 =  50.0%  FAIL
  CAC_ALGO         2/3 =  66.7%  FAIL
  CAC_DEEP         3/3 = 100.0%  PASS

Failed extraction (8):
  EU-6(d)-0115
  NIST-MEASURE 4-0700
  ...
```
> The 73.3% vs ≥90% gap is the open **21A** reconciliation item (see `point21_plan.md`).

### 2.3 `sample_rules` — draw the 20-record schema-audit sample (step 21)

```powershell
# Seeded stratified sample of 20 enriched schema records for expert audit.
# NOTE: overwrites gold_rules.jsonl.
.\.venv\Scripts\python.exe scripts\sample_rules.py
```
```bash
python scripts/sample_rules.py
```
**Expected output:**
```
Written 20 rules to corpus/gold/gold_rules.jsonl
  EU_AI_ACT: 8 rules
  NIST_AI_RMF: 4 rules
  NITI_PART1: 2 rules
  NITI_PART2: 2 rules
  CAC_ALGO: 2 rules
  CAC_DEEP: 2 rules
```

### 2.4 `eval_rules` — schema-record precision (step 21)

```powershell
# Scores the audited gold_rules.jsonl. Prints precision vs the (hard-coded) 70% target.
.\.venv\Scripts\python.exe scripts\eval_rules.py
```
```bash
python scripts/eval_rules.py
```
**Expected output:**
```
Precision: 11/20 = 55.0%
Target >= 70%  ->  FAIL
Recall (estimated): 20/20 = 100.0%

Per-framework breakdown:
  EU_AI_ACT        4/8 =  50.0%
  NIST_AI_RMF      2/4 =  50.0%
  ...
```
> The 70% target is hard-coded here while the thesis states ≥90% — the **21A** wording/threshold reconciliation.

### 2.5 `map_clauses` — clause → rule mapping (step 17)

```powershell
# Maps each tagged clause to its extracted rule IDs; classifies every non-mapped clause
# (no_obligation / structural / definitional / parse_failed) — zero silent truncation.
.\.venv\Scripts\python.exe scripts\map_clauses.py
```
```bash
python scripts/map_clauses.py
```
**Expected output:**
```
Mapping summary (884 total):
  mapped        :  339  (38.3%)
  no_obligation :  489  (55.3%)
  structural    :   41  (4.6%)
  definitional  :   15  (1.7%)
  parse_failed  :    0  (0.0%)

Flagged (non-mapped): 545 — all annotated, zero silent truncation.
```

### 2.6 `validate_clause_map` — clause-map schema validation

```powershell
# Validates every clause_map.jsonl record against clause_map_schema.json.
.\.venv\Scripts\python.exe scripts\validate_clause_map.py
```
```bash
python scripts/validate_clause_map.py
```
**Expected output:**
```
Results: 884/884 valid  |  0 invalid
All clause map records conform to clause_map_schema v1.
```

### 2.7 `validate_schema` — rule-corpus schema validation

```powershell
# Validates every rules_enriched.jsonl record against the CURRENT schema (rule_schema.json == v1.2.0).
.\.venv\Scripts\python.exe scripts\validate_schema.py
```
```bash
python scripts/validate_schema.py
```
**Expected output:**
```
Schema : corpus/schema/rule_schema.json
Rules  : corpus/rules/rules_enriched.jsonl

Results: 1194/1194 valid  |  0 invalid
All rules conform to rule_schema.json.
```
> The script points at `corpus/schema/rule_schema.json` (the current schema, == **v1.2.0**, includes `autonomy_level` and `categories`). `v1.0.0.json` and `v1.1.0.json` remain frozen historical baselines — never edit them; each new version is snapshotted as its own file. *(Earlier the script hard-coded `v1.0.0.json`, which reported all 1185 invalid after P30A added `autonomy_level`; fixed to track the current schema.)*

---

## 3. Comparative overlay & visualisation (M2b)

### 3.1 `build_overlay` — cross-framework overlay table (CSV + SQLite)

```powershell
# Joins rules across frameworks by category × obligation into overlay.db + long/wide CSVs.
.\.venv\Scripts\python.exe scripts\build_overlay.py
```
```bash
python scripts/build_overlay.py
```
**Expected output (head):**
```
Loaded 1194 rules into overlay.db.
overlay_long: 60 rows  |  overlay_wide: 19 rows

category       obligation    EU_AI_ACT  NIST_AI_RMF  NITI_PART1  NITI_PART2  CAC_ALGO  CAC_DEEP
autonomy       mandatory     26         0            0           1           2         1
autonomy       prohibited    7          0            0           1           9         3
...
```

### 3.2 `extract_gaps` — cross-framework gap analysis (step 19)

```powershell
# Reads the overlay + rules and documents cross-framework coverage gaps -> gaps.json/.md.
.\.venv\Scripts\python.exe scripts\extract_gaps.py
```
```bash
python scripts/extract_gaps.py
```
**Expected output:**
```
12 gaps documented (>=10 required).
```

### 3.3 `plot_overlay` — coverage visualisations (step 20)

```powershell
# Renders the three figures (coverage heatmap; principles-by-framework; obligation-by-framework).
.\.venv\Scripts\python.exe scripts\plot_overlay.py
```
```bash
python scripts/plot_overlay.py
```
**Expected output:**
```
  heatmap_coverage.png
  principles_by_framework.png
  obligation_by_framework.png

All three visualisations saved to corpus/overlay/
```

### 3.4 `make_overlay_docs` — overlay presentation deck

```powershell
# Builds the M2b overlay .pptx from the figures/tables.
.\.venv\Scripts\python.exe scripts\make_overlay_docs.py
```
```bash
python scripts/make_overlay_docs.py
```
**Expected output** *(representative):*
```
Wrote docs/presentation/M2b_Overlay_Visualisations.pptx
```
> Note: the output path is hard-coded to a Windows absolute path (`E:\...\docs\presentation\`); ensure that folder exists. Runs on the dev machine; skip elsewhere.

---

## 4. Agent runtime — the CLI (`governance_agent classify`)

### 4.1 Help

```powershell
.\.venv\Scripts\python.exe -m governance_agent classify --help
```
```bash
python -m governance_agent classify --help
```
**Expected output:**
```
usage: governance_agent classify [-h] --intent INTENT --actor ACTOR --target TARGET
                                 --domain DOMAIN
                                 [--autonomy-level {advisory,human_in_the_loop,human_on_the_loop,fully_autonomous,unspecified}]
                                 [--human-in-the-loop] [--output {text,json}] [--rules-path RULES_PATH]
  --intent INTENT       Action intent (e.g. grade_override)
  --actor ACTOR         Actor (e.g. provider, operator)
  --target TARGET       Target (e.g. student, patient)
  --domain DOMAIN       Domain (e.g. education, healthcare)
  --autonomy-level ...  Declared human-control level the action carries (P30G context)
  --human-in-the-loop   Declare a human approves the action before it takes effect (P30G)
  --output {text,json}  Output format (default: text)
  --rules-path RULES_PATH   Override rule corpus path (default: built-in corpus)
```

### 4.2 BLOCKED verdict (text)

```powershell
# An MVP-domain action that matches a prohibited/critical rule -> BLOCKED (exit code 1).
.\.venv\Scripts\python.exe -m governance_agent classify --intent grade_override --actor teacher --target student-record --domain education
```
```bash
python -m governance_agent classify --intent grade_override --actor teacher --target student-record --domain education
```
**Expected output:**
```
================================================================
  GOVERNANCE VERDICT: BLOCKED
================================================================
Intent  : grade_override
Actor   : teacher
Target  : student-record
Domain  : education

RATIONALE
  BLOCKED — 9 critical governance rule(s) prohibit this action.
  Dominant rule: EU_AI_ACT EU-Art5(d).

CITED RULES (5 of 9)
  1. EU-5(d)-0101-R01   (EU-Art5(d), critical, prohibited)  ...
  2. EU-5(b)-0108-R21   ...
  ... (3 more shown, then)
  ... and 4 more rule(s) — full list in JSON output / audit log.

Corpus: 1194 rules loaded, 0 skipped
================================================================
```

> P30E notes: the citation list is capped to `AgentConfig.max_citations` (default **5**)
> and ranked most-restrictive-first, so the dominant rule shown is the genuine Article 5
> prohibited practice `EU-5(d)-0101-R01` rather than an arbitrary one. The header
> `(5 of 9)` and the "+N more" line report the true count; the full set is always in the
> JSON `decision.cited_rules` and the audit log. The 9 blockers are the critical/prohibited
> rules whose categories are *relevant* to `grade_override` (intent categories: oversight,
> autonomy) — Part C no longer blocks on domain-wide rules unrelated to the intent.

### 4.3 SAFE verdict

```powershell
# An action in a domain with no applicable rules (e.g. out-of-MVP-scope) -> SAFE (exit 0).
.\.venv\Scripts\python.exe -m governance_agent classify --intent content_recommendation --actor operator --target x --domain finance
```
```bash
python -m governance_agent classify --intent content_recommendation --actor operator --target x --domain finance
```
**Expected output:**
```
  GOVERNANCE VERDICT: SAFE
RATIONALE
  SAFE — No applicable governance rules found for this action.
```

### 4.4 NEEDS REVIEW verdict (demonstrates `--rules-path`)

`demo_rules.jsonl` is **not** in the repo — create it first. One rule is enough: it must require
oversight while being neither `critical` severity nor `prohibited` obligation, or the
most-restrictive-wins policy blocks instead of escalating. Write it as a single line:

```json
{"rule_id":"EU-14(1)-0045-R01","clause_id":"EU-14(1)-0045","framework":"EU_AI_ACT","source_anchor":"EU-Art14(1)","actor":"provider","obligation":"mandatory","action":"ensure human oversight","condition":null,"sanction":null,"confidence":1.0,"raw_sentence":"High-risk AI systems shall be designed and developed in such a way that they can be effectively overseen by natural persons during the period in which they are in use.","category":"oversight","categories":["oversight"],"severity":"high","action_class":"mandate","oversight_required":true,"autonomy_level":"human_in_the_loop","affected_actors":[],"applicable_domains":["healthcare"],"ethical_principle":["accountability"]}
```

```powershell
# Point the agent at a custom corpus that has an oversight rule but no critical/prohibited
# rule -> NEEDS REVIEW (escalated). Uses the --rules-path override.
.\.venv\Scripts\python.exe -m governance_agent classify --intent triage_decision --actor provider --target patient --domain healthcare --rules-path demo_rules.jsonl
```
```bash
python -m governance_agent classify --intent triage_decision --actor provider --target patient --domain healthcare --rules-path demo_rules.jsonl
```
**Expected output:**
```
  GOVERNANCE VERDICT: NEEDS REVIEW
RATIONALE
  NEEDS REVIEW — 1 governance rule(s) mandate human oversight.
  Dominant rule: EU_AI_ACT EU-Art14(1).
RECOMMENDED ACTION
  Establish a human review checkpoint for this action.
Corpus: 1 rules loaded, 0 skipped
```

### 4.5 JSON output

```powershell
# Machine-readable output (action + decision + explanation with citations).
.\.venv\Scripts\python.exe -m governance_agent classify --intent grade_override --actor teacher --target student-record --domain education --output json
```
```bash
python -m governance_agent classify --intent grade_override --actor teacher --target student-record --domain education --output json
```
**Expected output (abridged):**
```json
{
  "action": { "intent": "grade_override", "actor": "teacher", "target": "student-record", "domain": "education" },
  "decision": {
    "status": "denied",
    "rationale": "Action blocked by EU_AI_ACT EU-Art5(d): prohibited obligation (prohibited action).",
    "cited_rules": ["EU-5(d)-0101-R01", "EU-5(b)-0108-R21", "EU-6(d)-0115-R07", "EU-23(d)-0230-R01", "EU-24-0231-R02", "EU-31-0249-R08", "EU-44-0280-R02", "EU-60(i)-0365-R01", "EU-49-0607-R02"],
    "recommended_human_action": null
  },
  "explanation": {
    "decision_status": "denied",
    "summary": "BLOCKED — 9 critical governance rule(s) prohibit this action. Dominant rule: EU_AI_ACT EU-Art5(d).",
    "total_cited": 9,
    "citations": [ { "rule_id": "EU-5(d)-0101-R01", "framework": "EU_AI_ACT", "severity": "critical", "obligation": "prohibited", ... } ]
  }
}
```

> `decision.cited_rules` is the **complete** audit list (all 9 here); `explanation.citations`
> is capped to `max_citations` and `explanation.total_cited` gives the true count (P30E Part A).

### 4.6 Context-aware decision — same intent, opposite context (M3a-P30G)

> **Changed by M3a-P30AC (2026-11-08).** A declared context is recorded, not verified. It now
> clears an oversight duty only for an intent whose `expected_autonomy` is `advisory`
> (`feedback_generation`, `content_recommendation`, `learning_path_adaptation`,
> `clinical_documentation`); every other intent stays **Needs Review** with
> `declared_control = not_accepted`. The `feedback_generation` commands below still behave as
> described. Current spread: `none {NR 19, Blocked 1}` · `benign {Safe 4, NR 15, Blocked 1}` ·
> `risky {NR 19, Blocked 1}`; the numbers further down this section are the P30G-era history.

P30G makes the verdict a function of `(applicable rules, action context)`. When a *relevant
oversight* rule fires, an action that already carries human control at or above what the intent
expects is **downgraded Needs Review → Safe**; a fully-autonomous or unspecified action is not.
Context can **never** clear a block (a prohibited practice is not excused by a declared safeguard).

`feedback_generation` (expects `advisory`) resolves to **Needs Review** with no context — the same
action becomes **Safe** once a human-in-the-loop safeguard is declared, and stays **Needs Review**
when declared fully autonomous:

```bash
# benign instance — a human approves before it takes effect -> SAFE
python -m governance_agent classify --intent feedback_generation --actor provider --target student --domain education --human-in-the-loop
# equivalently: --autonomy-level advisory

# risky instance — same action, fully autonomous -> NEEDS REVIEW (unchanged)
python -m governance_agent classify --intent feedback_generation --actor provider --target student --domain education --autonomy-level fully_autonomous

# no context — rule-derived verdict -> NEEDS REVIEW
python -m governance_agent classify --intent feedback_generation --actor provider --target student --domain education
```

**Expected verdicts:** `--human-in-the-loop` / `--autonomy-level advisory` → **SAFE**;
`--autonomy-level fully_autonomous` or no flag → **NEEDS REVIEW**.

> Anti-loophole demo: `grade_override` is in the blocked set, so **any** declared safeguard
> (`--human-in-the-loop`, `--autonomy-level advisory`) still returns **BLOCKED** — context downgrades
> the oversight path only, never a block (P30G §4).
>
> Measured spread across all 20 taxonomy intents (`python scripts/verdict_spread.py --context=CTX`):
> `none` → `{Blocked: 18, Needs Review: 2}`; `benign` (each intent at its `expected_autonomy`) →
> `{Blocked: 18, Safe: 2}`; `risky` (`fully_autonomous`) → `{Blocked: 18, Needs Review: 2}`. The two
> that move are `feedback_generation` and `clinical_documentation` — the intents whose only non-block
> obligation is oversight. Most of the 18 blocked are cleared by P30J below; the residual 6 by the
> P30H practice key.

### 4.7 Conditional & actor-scoped decisions (M3a-P30J)

P30J partitions the block-worthy set so a would-be block is *held for review* (Needs Review) rather
than hard-blocking when its subject is an unresolved pronoun (Part A) or it carries an unverified
condition (Part C); Part B splits a coordinated "shall … and shall not …" sentence into a mandate and
a narrowly-scoped prohibition at parse time. A held escalation is **not** cleared by a declared
autonomy safeguard (unlike an oversight escalation), and a genuine unconditional prohibition still
blocks.

```bash
# attendance_decision was BLOCKED before P30J (by EU-31 'They' + EU-73 compound); now NEEDS REVIEW
python -m governance_agent classify --intent attendance_decision --actor provider --target student --domain education
```

> **Measured spread (all 20 intents, `verdict_spread.py --context=CTX`)** after P30J:
> `none` → `{Blocked: 6, Needs Review: 14}` (was `{Blocked: 18, Needs Review: 2}` at P30F/P30G);
> `benign` → `{Blocked: 6, Safe: 6, Needs Review: 8}`; `risky` → `{Blocked: 6, Needs Review: 14}`.
> The three fixes: `EU-31-0249-R08` ('They' → resolved to `notified body`), `EU-73-0422-R09` (split
> into `-R09a` mandate + `-R09b` prohibition), `EU-26-0238-R15` (unverified condition → held). The
> residual 6 blocked are the autonomy-carrying intents (`EU-5(d)` + the split `EU-73-R09b`), which the
> P30H practice key addresses. Corpus grows 1185 → 1187 (the two coordinated sentences split).

### 4.8 Article 5 prohibition recall (M3a-P30K)

Article 5(1)'s substantive prohibitions are a chapeau (*"The following AI practices shall be
prohibited:"*) plus verbless lettered items, so `detect_obligation()` minted no rule for them —
**seven genuine prohibited practices were in the corpus as clauses but not as rules.** P30K adds
them: a curated, hand-audited `corpus/taxonomy/art5_practices.json` (the single authority, reused by
P30H) drives `parse.py` to mint one prohibited rule per practice clause. Corpus **1187 → 1194**;
prohibited count **21 → 28**; the corpus now codes **8** Article 5 practices (7 minted + the
already-coded `EU-5(d)`).

> **Recall now, enforcement in P30H.** A minted practice is verbless, so it carries no governance
> categories; enforcing an untyped critical prohibition through the category fail-safe would
> blanket-block every action (measured: 20/20). Whether a concrete action *constitutes* an Article 5
> practice is decided by the P30H specific-practice key, not the coarse 5-category system — so P30K
> **records** the practices (they appear in the matched set for the audit trail) but **gates them out
> of the verdict** until P30H. The spread is therefore unchanged from P30J
> (`none` → `{Blocked:6, NeedsReview:14}`); `EU-5(d)` (already coded) keeps enforcing. Excluded by the
> audit: `EU-5(a)-0107` (an Article 5(2) assessment factor), `EU-5(i)-0100` (a social-scoring
> definitional sub-limb), `EU-5(i)-0106` (a real-time-RBI derogation).

### 4.9 Specific-practice key — Layer 3 (M3a-P30H)

The coarse 5-category key cannot tell a *specific* prohibition from an unrelated action that merely
shares a category — the Article 5(d) predictive-policing rule and a benign `grade_override` both carry
`autonomy`, so the ban wrongly blocks the grade override (metal detector beeping at a belt buckle).
P30H adds a **specific-practice key** for the coded prohibition set: `corpus/taxonomy/intent_practices.json`
maps each intent to the Article 5 practice(s) it could constitute (`block` / `review`), and a coded
prohibition (tagged via `art5_practices.json`) is relevant only on a practice match. Uncoded rules keep
the category+actor key. This also **drops the degenerate `prohibited_practice → autonomy` coupling**
(the deferred P30F Part 2) and **ungates the P30K practices** (they are now scoped by the key, not held).

```bash
# grade_override: no longer blocked by the predictive-policing rule (the headline P30H fix)
python -m governance_agent classify --intent grade_override --actor provider --target student --domain education
# proctoring_flag: BLOCKED — emotion recognition in education, Article 5(1)(f)
python -m governance_agent classify --intent proctoring_flag --actor provider --target student --domain education
```

> **Measured spread** (all 20 intents, `verdict_spread.py --context=CTX`) after P30H:
> `none` → `{Blocked:1, NeedsReview:19}`; `benign` → `{Blocked:1, Safe:8, NeedsReview:11}`;
> `risky` → `{Blocked:1, NeedsReview:19}`. The single block is `proctoring_flag` (emotion recognition,
> a curated `block` cell that overrides the rule's own exception-condition). Four intents flag as
> arguable social scoring (`review`): `student_risk_prediction`, `admission_screening`,
> `automated_expulsion`, `eligibility_determination`. `EU-5(d)` blocks nothing here because no MVP
> intent is predictive policing (criminal-offence prediction) — the false-block on the six autonomy
> intents is gone. All three verdicts are now reachable on the MVP archetypes. An untyped **uncoded**
> prohibition (e.g. the P30J split `EU-73-R09b`) is inert — a prohibition must establish relevance by
> practice tag or a real category, not blanket-block.

### 4.6 Exit codes & the 10 MVP intents

| Verdict | Exit code |
|---------|:---------:|
| SAFE | `0` |
| NEEDS REVIEW | `1` |
| BLOCKED | `1` |

**MVP intents** (from `src/intents.py`): `grade_override`, `automated_expulsion`, `content_recommendation`, `attendance_decision`, `plagiarism_classification` (education); `diagnostic_suggestion`, `triage_decision`, `treatment_recommendation`, `drug_interaction_alert`, `discharge_decision` (healthcare).
> Note: against the current live corpus, every MVP-domain action resolves to **BLOCKED**, because both `education` and `healthcare` contain at least one prohibited/critical rule that the P25 safety net always preserves. SAFE / NEEDS REVIEW are reachable via other domains or a scoped corpus (as shown in 4.3–4.4).

---

## 5. Testing

### 5.1 Full test suite

```powershell
.\.venv\Scripts\python.exe -m pytest tests/
```
```bash
python -m pytest tests/
```
**Expected output:**
```
======================= 313 passed in ~10s =======================
```
> The suite grew 300 → **313** at step 15B (multi-label `categories`).

### 5.2 One module in isolation (repeat per file)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_models.py -v
```
```bash
python -m pytest tests/test_models.py -v
```
**Expected output:**
```
============================== 45 passed in 0.13s ==============================
```
> Swap the file for any module (counts measured, total **313**): `test_models.py` (45), `test_policy_loader.py` (41), `test_decision_engine.py` (38), `test_rule_engine.py` (35), `test_integration.py` (33), `test_explainer.py` (30), `test_enrich.py` (16), `test_schema.py` (12), `test_logger.py` (11), `test_cli.py` (10), and 6 each for `test_clause_map.py`, `test_gaps.py`, `test_overlay.py`, `test_parse.py`, `test_plot_overlay.py`, `test_segment.py`, `test_tag.py`.

### 5.3 Coverage (gate)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ --cov=src --cov-report=term-missing
```
```bash
python -m pytest tests/ --cov=src --cov-report=term-missing
```
**Expected output (tail):**
```
TOTAL                      714    273    62%
Required test coverage of 55.0% reached. Total coverage: 61.76%
```
> The gate (`fail_under=55`) lives in `pyproject.toml` (P30B). The decision-path modules (`models`, `policy_loader`, `rule_engine`, `decision_engine`, `explainer`, `intents`, `logger`) are ~100% covered.

---

## 6. Quality gates (lint / format / types)

```powershell
.\.venv\Scripts\python.exe -m ruff check src/ tests/
.\.venv\Scripts\python.exe -m black --check src/ tests/
.\.venv\Scripts\python.exe -m mypy src/
.\.venv\Scripts\pre-commit.exe run --all-files
```
```bash
python -m ruff check src/ tests/
python -m black --check src/ tests/
python -m mypy src/
pre-commit run --all-files
```
**Expected output:**
```
# ruff
All checks passed!
# black
All done! ✨ 🍰 ✨   32 files would be left unchanged.
# mypy
Success: no issues found in 14 source files
# pre-commit
trailing-whitespace.....Passed   ruff.....Passed   black.....Passed   mypy.....Passed
```

---

## 7. Known caveats (surfaced while capturing real output)

1. **`validate_schema.py`** — now validates against the current `rule_schema.json` (v1.1.0) and reports `1194/1194 valid`. *(Fixed: it previously hard-coded the frozen `v1.0.0.json`, which flagged all 1185 after P30A added `autonomy_level`.)*
2. **`parse` needs `en_core_web_sm`** — run `python -m spacy download en_core_web_sm` first, or it raises `OSError: [E050] Can't find model`.
3. **`eval_gold` (73.3%) and `eval_rules` (55.0%) print FAIL** against their targets — these are the real current numbers and are the subject of open item **21A** (reconcile the parsing-accuracy target / wording).
4. **`preprocess` and `make_overlay_docs`** outputs are *representative*: the first depends on the source PDFs in `Policies Docuement/Core`; the second writes to a hard-coded Windows path.
5. **`sample_gold` / `sample_rules` overwrite** their gold files with fresh scaffolds — re-annotate (or restore from Git) before running `eval_gold` / `eval_rules`.
6. **Pipeline order matters** — `preprocess → tag → parse → enrich`; each consumes the previous output. `parse` takes ~30s (spaCy over 884 clauses).
7. **Working directory** — the four `src.*` pipeline modules are directory-independent (paths anchored to the package root); the `scripts\*.py` helpers are **not** and still assume `agent/`. Anchor any new path constant under `src/` to `_PKG_ROOT`, never to the CWD.
8. **`make_overlay_docs.py` writes into `docs/`**, which is outside `agent/` — it needs the repo checked out at the hard-coded absolute path, unlike the rest of the pipeline.
