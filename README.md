<!-- project readme -->
# AI Governance Agent

**Ensuring Human Oversight in Autonomous Systems**

An M.Tech research project that explores how structured human oversight can be embedded into autonomous AI workflows. The work unifies four global AI governance frameworks — the European Union AI Act, the United States NIST AI Risk Management Framework, India's NITI Aayog Responsible AI principles, and China's Cyberspace Administration provisions — into a single machine-readable schema and uses that schema to mediate between AI systems and human reviewers at runtime. Every decision the agent makes is paired with a human-readable explanation that cites the framework, the article, and the rule category that drove it.

| | |
|---|---|
| **Scholar** | Monif |
| **Supervisor** | Md. Khalid Pervez |
| **Institution** | Indian Institute of Technology Patna |
| **Department** | Artificial Intelligence and Data Science |
| **Academic Year** | 2025–26 |
| **Status** | MVP complete (M1–M6); thesis in final submission (M7) |
| **License** | MIT |

---

## Repository layout

The repository is a monorepo containing three sub-projects and a documentation tree.

| Folder | Description | Stack |
|---|---|---|
| [`agent/`](./agent) | Policy parser, governance agent core, rule engine, NLP classifier, explainer | Python 3.11 |
| [`dashboard/`](./dashboard) | Human-oversight dashboard with explainability panel and audit log | Angular 19 |
| [`Policies Docuement/`](./Policies%20Docuement) | The source policy PDFs the pipeline reads (`Core/`), and the domain documents | — |
| [`policies/`](./policies) | Source-of-record manifest: citations, URLs and checksums ([`policies/README.md`](./policies/README.md)) | — |
| [`docs/`](./docs) | Schema, labelling guide, supervisor check records, thesis numbers registry and bibliography | — |

---

## The four global governance frameworks studied

1. **European Union AI Act** — Regulation (EU) 2024/1689, Official Journal L series, 13 June 2024.
2. **United States NIST AI Risk Management Framework 1.0** — publication NIST AI 100-1, January 2023.
3. **India — NITI Aayog Responsible AI Principles** — Approach Document for India, Part 1 (Principles, February 2021) and Part 2 (Operationalizing, August 2021).
4. **China — Cyberspace Administration of China Provisions** — Algorithmic Recommendations (Order No. 9, effective March 2022) and Deep Synthesis (Order No. 12, effective January 2023).

The corpus treats each document as its own framework, so the four regimes become **six framework identifiers**: `EU_AI_ACT`, `NIST_AI_RMF`, `NITI_PART1`, `NITI_PART2`, `CAC_ALGO` and `CAC_DEEP`.

**A note on naming.** The problem statement calls the Indian framework *India's "AI Sutras"*. This project operationalises it as the **NITI Aayog Responsible AI** approach documents, split into `NITI_PART1` (the principles) and `NITI_PART2` (their operationalisation). It is the same framework under two names; "AI Sutras" appears nowhere in the corpus or the code.

Authoritative citations, version metadata, and download URLs are listed in [`policies/README.md`](./policies/README.md). The source PDFs are committed in `Policies Docuement/Core/`, where the pipeline reads them, so it can be run end to end; they are publicly available from their issuing authorities and remain their property.

---

## Quick start

**New to the project, or not a programmer?** [`commandToExecute.md`](./commandToExecute.md)
walks through everything step by step: installing Python and Node.js, building the rules
from the regulations, starting the agent's API and the dashboard, and using them.

```powershell
git clone https://github.com/Monif-An/ai-governance-agent.git
cd ai-governance-agent
```

Then follow the per-sub-project README:

- Agent (Python preprocessor and governance agent core) — [`agent/README.md`](./agent/README.md)
- Dashboard (Angular human-oversight UI) — [`dashboard/README.md`](./dashboard/README.md)

### Run the oversight dashboard against the agent

```powershell
cd agent
python -m governance_api.seed     # once: submit the seed cases through the agent
python -m governance_api          # API on http://localhost:8000 (fits the classifier, ~7 s)

cd ..\dashboard
npm ci
npx ng serve                      # dashboard on http://localhost:4200
```

The dashboard reads the API address from `dashboard/src/environments/environment.ts`
(`http://localhost:8000`); the API accepts requests from `http://localhost:4200`.

The pipeline reads the policy source files from `Policies Docuement/Core/`. See [`policies/README.md`](./policies/README.md) for the URL of each file and the SHA-256 checksum used to verify it.

### Clause identifiers are stable across regenerations

Every clause identifier ends in a four-digit ordinal — `NITI1-7-0718`, `EU-5(d)-0108` — and rule identifiers inherit it. Those ordinals are **assigned once and preserved**, in `agent/corpus/clauses/clause_id_registry.json`.

This matters because the ordinal used to be a running counter over the whole corpus: adding or removing a single clause in the EU AI Act, the first source processed, renumbered every clause after it in all five other frameworks. Identifiers are cited in the thesis, in the supervisor audit records, in the curated rule authorities under `agent/corpus/taxonomy/`, and in the test suite, so a renumbering would silently invalidate all of them at once.

A clause keeps its ordinal while its text is unchanged; it keeps it when its text changes but its position is unambiguous — so correcting a clause boundary does not rename the clause; and a genuinely new clause takes a fresh ordinal above every ordinal ever issued. Retired keys stay in the registry, so an ordinal is never reissued for different text.

**Commit the registry whenever the corpus is regenerated.** It is the authority for which ordinal belongs to which clause:

```bash
cd agent
python -m src.preprocess                      # reads and rewrites the registry
python scripts/seed_clause_registry.py        # one-off: rebuild it from clauses.jsonl
```

---

## Milestones and status

The project is structured into seven milestones spanning the academic year. The detailed milestone-by-milestone work breakdown is in [`docs/implementation-plan/`](./docs/implementation-plan).

| Milestone | Description | Status |
|---|---|---|
| M1 | Literature review and problem scoping | Completed |
| M2a | Policy collection and corpus preprocessing into `clauses.jsonl` | Completed |
| M2b | Unified JSON schema and comparative overlay | Completed |
| M3a | Governance agent core: rule engine, decision logic, explainer | Completed; corpus frozen, now at `corpus-freeze-1.3` ([`docs/CORPUS_FREEZE.md`](./docs/CORPUS_FREEZE.md)) |
| M3b | NLP classification module | Completed (branch `NLPClassification`) |
| M4 | Oversight dashboard | Completed: API, case store, review queue, explanation panel, review form, statistics, audit trail with JSON/CSV export ([`docs/AUDIT_FIELD_MAPPING.md`](./docs/AUDIT_FIELD_MAPPING.md)); supervisor walkthrough held (branch `OversightDashboard`) |
| M5 | Domain simulation (Education and Healthcare) | Completed: 1,000 designed cases plus adversarial, oversight and free-text sets, with expert gold labels (branch `DomainSimulation`) |
| M6 | Evaluation, analysis, and write-up | Completed: final metrics, error analysis, thesis drafted, approved by the supervisor and proofread; bibliography in [`docs/thesis/references.bib`](./docs/thesis/references.bib) (branch `WriteEvalAnalysis`) |
| M7 | Thesis submission and oral defence | In progress |

---

## Research questions

The project is guided by five research questions, treated in full in the thesis introduction:

1. Can global AI governance documents be parsed into a single, machine-readable JSON schema without losing framework-specific obligations?
2. Where do the four frameworks agree, conflict, or leave gaps in oversight requirements, and can these be surfaced via a schema-level comparative overlay?
3. Can rule-based NLP, driven by the unified schema, reliably classify AI actions into Safe, Needs Review, or Blocked in a constrained domain?
4. What dashboard structure and level of explanation enable human reviewers to act on agent flags efficiently without rubber-stamping decisions?
5. By how much does embedding the governance agent reduce unsafe AI actions in a simulated MVP domain, compared with an ungoverned baseline?

---

## Evaluation

The agent is evaluated along the three metrics specified in the project's problem statement, with target thresholds set conservatively for the MVP:

| Metric | Definition | Target |
|---|---|---|
| Policy parsing accuracy | Fraction of policy rules correctly extracted into the unified schema, measured against an expert-coded gold set | ≥ 90 per cent |
| Oversight frequency | Fraction of agent decisions correctly escalated to a human reviewer | ≥ 25 per cent on the synthetic case mix |
| Unsafe action reduction | Drop in unsafe actions when the agent is interposed, against a no-governance baseline | ≥ 70 per cent |

Policy parsing accuracy (RQ1) is measured: **30/30 = 100 %** on the 30-clause gold set (annotation round 4; earlier rounds 73.3 %, 80.0 %, 93.3 %), run by `agent/scripts/eval_gold.py`. A separate supervisor re-audit of 20 parsed rules accepted **15/20 = 75 %** ([`docs/Supervisor Checks/Point21_Parsing_Accuracy_Audit_v2.md`](./docs/Supervisor%20Checks/Point21_Parsing_Accuracy_Audit_v2.md)).

On the domain simulation, against expert gold labels from two independent labellers (Cohen's κ **0.960**), the agent reduced unsafe actions by **0.988** (83/84) relative to a no-governance baseline, with an escalation precision of **0.865** (83/96); the 95th-percentile latency is **2.1 ms** for a structured action. Every number the thesis reports is traced to its committed source in [`docs/thesis/numbers.json`](./docs/thesis/numbers.json) and re-checked by `python scripts/thesis_numbers.py --check`.

Simulation design and threats to validity are documented in the thesis Chapter 7.

---

## Repository structure

```
ai-governance-agent/
├── agent/                ← Python preprocessor + governance agent core
│   ├── src/
│   ├── notebooks/
│   ├── tests/
│   ├── corpus/clauses/   ← committed JSONL output of the preprocessor
│   └── README.md
├── dashboard/            ← Angular human-oversight dashboard
│   ├── src/
│   ├── public/
│   └── README.md
├── Policies Docuement/   ← Source policy PDFs (Core/ is what the pipeline reads)
├── policies/             ← Source-of-record manifest: citations, URLs, checksums
│   ├── core/
│   │   ├── cac_algorithmic_recommendations.ocr.txt
│   │   └── cac_deep_synthesis.ocr.txt
│   └── README.md
├── docs/
│   ├── thesis/
│   ├── presentation/
│   ├── implementation-plan/
│   └── briefings/
├── README.md             ← this file
├── LICENSE               ← MIT
└── .gitignore
```

---

## Citation

If you use this work in academic publications, please cite:

```bibtex
@mastersthesis{khan2026governance,
  title  = {AI Governance Agent: Ensuring Human Oversight in Autonomous Systems},
  author = {Monif},
  school = {Indian Institute of Technology Patna},
  year   = {2026},
  type   = {M.Tech. Thesis},
  note   = {Department of Artificial Intelligence and Data Science}
}
```

---

## Acknowledgements

This work is carried out at the Department of Artificial Intelligence and Data Science, Indian Institute of Technology Patna, during the academic year 2025–26, under the supervision of Md. Khalid Pervez, a senior manager and infrastructure, security and compliance professional. The four governance frameworks studied in this work are publicly available from their respective issuing authorities; full citations and URLs are recorded in [`policies/README.md`](./policies/README.md).

---

## License

This project is released under the [MIT License](./LICENSE).

The source policy documents are not original to this work and remain the property of their respective publishers. They are included in `Policies Docuement/` only so the results can be reproduced. The `policies/` folder holds a manifest of those documents and the English text files released by China Law Translate under their own attribution terms.
