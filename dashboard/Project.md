<!-- dashboard project description -->
# Project Context — dashboard/

This file documents the dashboard sub-project's context, current state, and
what is still to come. Read it at the start of any working session in this folder.

---

## Project

**Title:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif
**Supervisor:** Md. Khalid Pervez
**Institution:** Indian Institute of Technology Patna
**Academic Year:** 2025–26 (M.Tech thesis)

The agent parses four jurisdictions' AI governance instruments, held as six
framework identifiers (`EU_AI_ACT`, `NIST_AI_RMF`, `NITI_PART1`, `NITI_PART2`,
`CAC_ALGO`, `CAC_DEEP`), into one rule corpus, and decides each AI action as
**Safe / Needs Review / Blocked** with a citation-grounded explanation. MVP
domains: Education and Healthcare. This folder is the human-oversight dashboard
(milestone M4) that shows those decisions to a reviewer.

## Architecture

```
agent/governance_api  (FastAPI + SQLite case store)  <--HTTP-->  dashboard/ (Angular 19)
        ^ runs the real pipeline on every submitted action (POST /cases)
```

- **Stack:** Angular 19 standalone components, TypeScript 5.7, signals, `HttpClient`.
- **API address:** `src/environments/environment.ts` (`http://localhost:8000`), injected
  through `API_BASE_URL` (`src/app/api.config.ts`) so tests can replace it.
- **Data:** `services/case.service.ts` reads `GET /cases` (the filtered queue and the
  whole store) into signals, `GET /cases/{id}/explanation` once per case, and posts
  reviews; `services/reviewer.service.ts` reads `GET /reviewers`. `models/case.model.ts` mirrors the API's case
  (`agent/governance_api/schemas.py`). Nothing on the oversight page is invented: every
  case was decided by the agent.

## Current state

| Surface | State |
|---|---|
| `/queue` — oversight page (`oversight/`) | **live.** Alert banner (newest case awaiting review), KPI strip from `GET /stats` (total; Safe, Needs Review and Blocked with their shares; waiting for a human; human decisions complete), Safe card opens the Safe cases, review queue (filters: state, decision, domain, rule id; sorting; reason, deciding provision, free-text confidence and low-confidence badge), and the panel of the selected case, kept in the URL (`/queue?case=<id>`); reloads every 30 s while visible, never while a review is in hand ("Updated hh:mm:ss") |
| Explanation panel (`case-panel/`) | **live.** The action (description, or a warning when none was supplied; a placeholder affected party flagged; free text, confidence, the context as submitted and as the agent read it, with a warning for a contradiction and a note for an inferred value), why ("Intent uncertain" first when below the threshold, reason, deciding provision, summary, rationale, coverage), the deciding provision's verbatim sentence open and the others folded, "and N more" with every cited rule id on demand, recommended action, agent versions. The explanation is the snapshot stored with the case, read once per case |
| Review form (`review-form/`) | **live.** Reviewer from `GET /reviewers` (remembered for the tab only); verdict buttons = the case's `allowed_verdicts`, labelled Approve / Stop the action (Needs Review) and Uphold block / Override (Blocked); notes required for the verdicts in `notes_required_for`; Override shows the policy ground before the click, and is disabled with the reason unless permitted for the chosen reviewer's role; a confirming click; refusals in words ("Not permitted: …"); on success the recorded review appears beside the unchanged decision and the queue reloads |
| `/audit` — audit trail (`audit/audit-trail/`) | **live.** `GET /audit-events`, newest first: time (local, with offset), event (agent decided / review recorded / **review refused**), case (linked to `/queue?case=<id>`), domain and intent, agent's decision, deciding provision and framework, reviewer and role, verdict, agreement, override-policy rule, refusal (status and reason), notes; filters event / domain / reviewer sent to the API; **Export JSON / CSV** links carry the same filters; "What the columns mean" explains each column |
| Oversight compliance (KPI "Human decisions complete") | **live.** The share of cases for which every human decision the agent's verdict requires has been taken: (Safe + reviewed Needs Review and Blocked) / all cases. Shown as "3 of 15" with its share and a plain explanation; computed by the API, never in the browser. Not a measure of correctness against expert labels |

## Review rules the UI must follow (decided 2026-10-30, extended after the walkthrough 2026-11-07)

- Safe cases are not reviewed.
- Needs Review → `approve` (proceeds with human sign-off) or `reject` (shown "Stop the action").
- Blocked → `reject` (shown "Uphold block") or `override`. An override is offered only when
  the case's `override.permitted` is true and a ground names the reviewer's role.
- Notes are required for the verdicts in the case's `notes_required_for`.
- Agreement with the agent is defined only where the agent decided: Blocked, and a Safe case under review (`agrees_with_agent` is null for Needs Review).
- A Safe case whose declared context contradicts itself is pending (`case_review_reason`), takes Approve / Stop the action with notes; its verdict stays Safe.
- What the agent did with a declared human control is shown in the panel and the queue reason, from `decision.declared_control`: **accepted** (an action that only advises: Safe on the declaration, not verified) or **not accepted** (an action that decides about a person: Needs Review, confirm the control). It is also an export column.
- A free-text case read as an action that is not a high-risk system waits for a human ("Free-text reading not confirmed"): the reason names the reading, its confidence and the classifier's nearest alternative. `/stats.needs_review_by_reason` counts Needs Review cases by why they wait. The panel's versions list carries the legal basis (the Act as adopted; application dates not checked).
- On a block whose provision makes an exception (Art. 5(1)(f): medical or safety reasons), the panel names it under the deciding provision, from `decision.exception`: not established by the case record, so the block stands. Also an export column.
- Use the case's `allowed_verdicts` and `override` from the API; never re-derive them.
- A review never changes the agent's decision: show both.

## Commands (from `dashboard/`)

```powershell
npm ci
npx ng serve                                          # http://localhost:4200
npx ng test --watch=false --browsers=ChromeHeadless   # also run in CI
npx ng build
```

Start the API first (`cd ../agent; python -m governance_api.seed; python -m governance_api`).

## Working style

- Thesis code: prefer clarity over cleverness; every non-obvious choice should be
  defensible orally.
- Every label shown is the thesis vocabulary (Safe / Needs Review / Blocked), and a
  colour is always paired with its text.
- When touching a component, also touch its spec.
- No Finance, Defence, or LLM/RL features: those are explicit future work.

## Reference documents

- `../docs/presentation/AI_Governance_Agent_Presentation.pptx`: the project deck.
- `../docs/implementation-plan/AI_Governance_Agent_Implementation_Plan.docx`: the
  milestone plan; this sub-project is milestone **M4** (steps 38–45, 40A, 44A).
