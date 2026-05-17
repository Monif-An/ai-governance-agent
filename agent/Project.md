<!-- agent project description -->
# Project Context — agent/

This file documents the agent sub-project's context and conventions. It is
intended to be read at the start of any working session in this folder.

---

## Project

**Title:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif ANWAR
**Supervisor:** Md. Khalid Pervez
**Institution:** Indian Institute of Technology Patna
**Academic Year:** 2025–26 (M.Tech thesis)

## This sub-project

`agent/` implements **Phase 1 / Milestone M2a — Step 3** of the project
implementation plan: converting four global AI governance frameworks
(EU AI Act, NIST AI RMF, India NITI Aayog parts 1 and 2, China CAC
algorithmic-recommendation and deep-synthesis provisions) into a structured
intermediate file `clauses.jsonl` ready for schema mapping in Phase 2 (M2b).

It is a Python 3.11 project with two execution surfaces:

1. **`src/` modules + tests** — the reproducible, committed pipeline.
2. **`notebooks/`** — exploration notebooks for understanding each framework
   and prototyping regex changes before committing them to `src/`.

## Inputs

The pipeline reads from `../policies/core/`. That folder contains the two
small text files committed to the repo plus four PDFs that must be
downloaded separately (see `../policies/README.md`):

- `EU AI Act.pdf` — Regulation (EU) 2024/1689, Official Journal version, 144 pages.
- `nist.ai.100-1.pdf` — NIST AI Risk Management Framework 1.0, January 2023.
- `Responsible-AI-22022021.pdf` — NITI Aayog Responsible AI Part 1 (Principles), February 2021.
- `Part2-Responsible-AI-12082021.pdf` — NITI Aayog Responsible AI Part 2 (Operationalizing), August 2021.
- `cac_algorithmic_recommendations.ocr.txt` — CAC Order No. 9, English translation from China Law Translate.
- `cac_deep_synthesis.ocr.txt` — CAC Order No. 12, English translation from China Law Translate.

## Output contract — `clauses.jsonl`

One JSON object per line. Fields:

| field                    | type    | description |
|--------------------------|---------|-------------|
| `clause_id`              | string  | stable identifier, e.g. `EU-14(1)-0001` |
| `framework`              | enum    | one of `EU_AI_ACT`, `NIST_AI_RMF`, `NITI_PART1`, `NITI_PART2`, `CAC_ALGO`, `CAC_DEEP` |
| `source_anchor`          | string  | human-readable citation, e.g. `EU-Art14(1)`, `NIST-GOVERN1.5` |
| `raw_text`               | string  | the clause text |
| `manual_review_required` | boolean | true if too short (<10 tokens) or too long (>200 tokens) |

Expected total: 240–320 clauses across the six sources.

## Working style

- **Plan first.** Propose diffs before writing them; review hunk-by-hunk in
  Source Control before staging.
- Keep commits small and topical (e.g. "Tighten NIST regex to handle
  hyphenated category names").
- When touching `src/segment.py` or `src/clean.py`, also touch
  `tests/test_segment.py` — don't let test coverage rot.
- Use the exploration notebook for iteration; freeze decisions into `src/`
  once they're stable.

## Conventions

- Python 3.11+, type hints encouraged.
- Source anchors use the format `<PREFIX>-Art<num>(<para>)` for EU and CAC,
  `NIST-<CODE>` for NIST, `NITI1-P<num>` for NITI Part 1, `NITI2-S<num>` for
  NITI Part 2. See `src/preprocess.py::build_anchor`.
- Framework codes are uppercase with underscores. See `src/clean.py::CLEANERS`
  keys for the canonical list.

## Out of scope for this sub-project

The schema mapping (M2b), the rule engine and classifier (M3), and the
dashboard (M4) live in separate sub-projects or in subsequent extensions of
this one. Do not introduce them into `src/preprocess.py`. The output here is
a flat list of clauses; the next phase consumes it.
