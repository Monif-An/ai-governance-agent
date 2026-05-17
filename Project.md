<!-- project description -->
# Project Context

This file documents project-wide context and coding conventions for the
AI Governance Agent monorepo. It is intended to be read by editors and
contributors at the start of a working session.

---

## Project

**Title:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif ANWAR
**Supervisor:** Md. Khalid Pervez
**Institution:** Indian Institute of Technology Patna, Department of AI & Data Science
**Academic Year:** 2025–26

## Monorepo layout

| Folder | Purpose | Stack |
|---|---|---|
| `agent/` | Policy parser, governance agent core, rule engine, NLP classifier, explainer | Python 3.11 |
| `dashboard/` | Human-oversight dashboard | Angular 19 |
| `policies/` | Source-of-record manifest for the four frameworks | — |
| `docs/` | Thesis, presentation, implementation plan, briefings | — |

Each sub-project has its own README. Each Python sub-project has its own
virtual environment under `.venv/` (gitignored). Each Node sub-project has
its own `node_modules/` (gitignored).

## Working style

- **Plan first.** Propose diffs before writing them; review hunk-by-hunk in
  Source Control before staging.
- Keep commits small and topical. Prefer commit messages that name the
  milestone (for example, `M2a: tighten NIST regex for hyphenated codes`).
- When touching `agent/src/segment.py` or `agent/src/clean.py`, also touch
  `agent/tests/test_segment.py`. Do not let test coverage rot.
- Use `agent/notebooks/` for exploration; freeze decisions into `agent/src/`
  once they are stable.
- For the dashboard, prefer Angular Signals over RxJS Subjects for new code
  unless an existing pattern dictates otherwise.

## Coding conventions

- **Python:** type hints encouraged, `from __future__ import annotations` at
  the top of new modules, formatting target is Black-compatible.
- **TypeScript:** strict mode on, no `any` without a `// FIXME:` justification,
  prefer interfaces over type aliases for object shapes.
- **Source anchors:** the canonical citation format is documented in
  `agent/src/preprocess.py::build_anchor`. Examples:
  `EU-Art14(1)`, `NIST-GOVERN1.5`, `NITI1-P3`, `NITI2-S4.2`, `CAC-ALGO-Art16`.
- **Framework codes:** uppercase with underscores, listed as the keys of
  `agent/src/clean.py::CLEANERS`.

## Inputs and outputs

The pipeline reads from `policies/core/` (PDFs downloaded per
`policies/README.md`) and writes to `agent/corpus/clauses/clauses.jsonl`.
Expected total: 240–320 clauses across the six sources.

The `clauses.jsonl` schema is documented in `agent/README.md`.

## Out-of-scope reminders

The MVP scope, locked in the problem statement, excludes:

- Finance and defence domains.
- Reinforcement learning for adaptive oversight.
- Large-language-model integration for action classification.
- Live AI system API integration.

Each of these is in the future-work list of the thesis (Chapter 8). Do not
introduce them into the MVP code or the schema without explicit scope
adjustment.

## Milestone map

| Milestone | Code path |
|---|---|
| M2a (Policy preprocessing) | `agent/src/preprocess.py`, `agent/src/clean.py`, `agent/src/segment.py` |
| M2b (Schema + overlay) | `agent/src/schema/` (to be added) |
| M3a (Agent core) | `agent/src/engine/` (to be added) |
| M3b (Classifier) | `agent/src/classifier/` (to be added) |
| M4 (Dashboard) | `dashboard/src/app/` |
| M5 (Simulation) | `agent/src/simulation/` (to be added) |
