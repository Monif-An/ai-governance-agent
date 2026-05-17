<!-- dashboard readme -->
# AI Governance Agent — Human-Oversight Dashboard

**Milestone M4** of the M.Tech thesis project: *AI Governance Agent — Ensuring Human Oversight in Autonomous Systems*.

| | |
|---|---|
| **Scholar** | Monif ANWAR |
| **Supervisor** | Md. Khalid Pervez |
| **Institution** | Indian Institute of Technology Patna |
| **Stack** | Angular 19 · TypeScript 5.7 |

---

## What this sub-project does

This is the front-end human-oversight dashboard. It surfaces AI agent decisions to a human reviewer, showing flagged incidents, compliance status across the four governance frameworks, an explainability panel, an intervention log, and a full audit trail.

The dashboard currently runs on hardcoded mock data (`DashboardService`). The live HTTP layer connecting it to the agent backend will be wired in Milestone M5.

---

## Quick start

```powershell
# Install dependencies (one-time)
npm install

# Start the development server
npm start
```

Open `http://localhost:4200/` in a browser. The application reloads automatically on file save.

---

## Build

```powershell
npm run build
```

Production artefacts are written to `dist/governance-dashboard/`.

---

## Run unit tests

```powershell
npm test
```

Tests use Karma + Jasmine (Angular default).

---

## Project layout

```
dashboard/
├── src/
│   ├── app/
│   │   ├── governance-dashboard/   ← main dashboard + KPI strip
│   │   ├── healthcare/             ← healthcare domain components
│   │   │   ├── flagged-incidents-table/
│   │   │   ├── health-alert-box/
│   │   │   ├── health-compliance-status/
│   │   │   ├── health-explanation-panel/
│   │   │   ├── health-incident-review/
│   │   │   └── health-intervention-log/
│   │   ├── education/              ← education domain components (scaffold)
│   │   ├── audit/                  ← audit log
│   │   ├── models/                 ← TypeScript interfaces
│   │   ├── services/               ← DashboardService + stubs
│   │   ├── app.component.*
│   │   ├── app.config.ts
│   │   └── app.routes.ts
│   ├── index.html
│   ├── main.ts
│   └── styles.css
├── Project.md      ← sub-project context, known gaps, working style
├── package.json
└── angular.json
```

---

## Known gaps (before M4 can be declared complete)

See [Project.md](./Project.md) for the prioritised gap list. Key items:

1. No Safe / Needs Review / Blocked decision model wired through the UI.
2. No real explainability panel — currently a hard-coded string.
3. Education domain components are empty Angular CLI stubs.
4. Action buttons (Approve, Override, Dismiss) have no click handlers.
5. Router (`app.routes.ts`) is empty — needs `/dashboard` and `/audit` routes.

---

## Relation to other sub-projects

| Sub-project | Role |
|---|---|
| [`../agent/`](../agent) | Python policy parser, rule engine, NLP classifier — produces `clauses.jsonl` and, in later milestones, the live decision API |
| [`../policies/`](../policies) | Source-of-record manifest for the four governance frameworks |
| [`../docs/`](../docs) | Thesis manuscript, presentation, implementation plan |
