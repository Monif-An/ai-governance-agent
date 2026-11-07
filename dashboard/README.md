<!-- dashboard readme -->
# AI Governance Agent — Human-Oversight Dashboard

**Milestone M4** of the M.Tech thesis project: *AI Governance Agent — Ensuring Human Oversight in Autonomous Systems*.

| | |
|---|---|
| **Scholar** | Monif |
| **Supervisor** | Md. Khalid Pervez |
| **Institution** | Indian Institute of Technology Patna |
| **Stack** | Angular 19 · TypeScript 5.7 |

---

## What this sub-project does

This is the human-oversight dashboard. It shows a reviewer the cases the governance agent
has decided (Safe / Needs Review / Blocked), explains each decision from the cited
provisions, and records the reviewer's verdict beside the agent's decision through the
oversight API in [`../agent/governance_api/`](../agent/governance_api). Nothing on the
oversight page is invented: every case was decided by the agent.

| Surface | What it shows |
|---|---|
| `/queue` | alert banner (newest case awaiting review), KPI strip from `GET /stats` (Safe, Needs Review, Blocked, waiting for a human, human decisions complete), review queue with filters (state, decision, domain, rule id) and sorting, and the panel for the selected case (`/queue?case=<id>` opens one directly) |
| Explanation panel | the action (free text and classifier confidence when it came as text), why the agent decided (reason, deciding provision, summary, rationale, coverage), each cited provision with its verbatim sentence, the recommended action, the agent's versions |
| Review form | the verdicts the API allows for the case: Approve / Stop the action for Needs Review, Uphold block / Override for Blocked; notes where the API requires them. Override only where the organisation's override policy permits it for the reviewer's role, with the ground shown first, notes and a confirming click. The review is recorded beside the decision and never changes it |
| `/audit` | the append-only audit trail (`GET /audit-events`): every agent decision, human review and refused review attempt, filtered by event, domain and reviewer, exportable as JSON or CSV. Each column is mapped back to its source in [`../docs/AUDIT_FIELD_MAPPING.md`](../docs/AUDIT_FIELD_MAPPING.md) |

---

## Quick start

Start the API first (from `../agent`: `python -m governance_api.seed` once, then
`python -m governance_api`), then:

```powershell
npm ci
npm start          # ng serve, http://localhost:4200
```

The API address is set in `src/environments/environment.ts` (`http://localhost:8000`).

---

## Build

```powershell
npm run build
```

Production artefacts are written to `dist/governance-dashboard/`.

---

## Run unit tests

```powershell
npx ng test --watch=false --browsers=ChromeHeadless
```

Tests use Karma + Jasmine; the API is replaced by `HttpTestingController`. CI runs them
and the build in the `dashboard` job.

---

## Project layout

```
dashboard/
├── src/
│   ├── app/
│   │   ├── oversight/              ← the /queue page
│   │   │   ├── oversight-page/     ← banner, KPIs, queue and panel together
│   │   │   ├── alert-banner/
│   │   │   ├── kpi-strip/
│   │   │   ├── case-queue/
│   │   │   ├── case-panel/         ← explanation panel
│   │   │   ├── review-form/        ← the reviewer's verdict
│   │   │   └── case-display.ts     ← how a case is put into words (decides nothing)
│   │   ├── audit/audit-trail/      ← the live audit trail with export
│   │   ├── models/                 ← mirrors of the API's shapes
│   │   ├── services/               ← CaseService (cases, explanations, reviews, stats), ReviewerService, AuditTrailService, API error text
│   │   ├── testing/                ← spec fixtures
│   │   ├── api.config.ts           ← API_BASE_URL token
│   │   ├── app.config.ts
│   │   └── app.routes.ts
│   ├── environments/
│   ├── index.html
│   ├── main.ts
│   └── styles.css
├── Project.md      ← sub-project context, review rules, working style
├── package.json
└── angular.json
```

---

## Still to come

See [Project.md](./Project.md). The supervisor walkthrough and the fixes it asks for.

---

## Relation to other sub-projects

| Sub-project | Role |
|---|---|
| [`../agent/`](../agent) | Python policy parser, rule engine, NLP classifier — produces `clauses.jsonl` and, in later milestones, the live decision API |
| [`../policies/`](../policies) | Source-of-record manifest for the four governance frameworks |
| [`../docs/`](../docs) | Thesis manuscript, presentation, implementation plan |
