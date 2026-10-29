<!-- dashboard project description -->
# Project Context — dashboard/

This file documents the dashboard sub-project's context, current state, and
known gaps. It is intended to be read at the start of any working session
in this folder.

---

## Project

**Title:** AI Governance Agent — Ensuring Human Oversight in Autonomous Systems
**Scholar:** Monif ANWAR
**Supervisor:** Md. Khalid Pervez
**Institution:** Indian Institute of Technology Patna
**Academic Year:** 2025–26 (M.Tech thesis)

## Problem statement (one-paragraph summary)

AI systems in critical domains (healthcare, education, governance, finance,
defence) operate as opaque black boxes, eroding human oversight and
accountability. This project builds an **AI Governance Agent** that acts as a
mediator between autonomous AI and human reviewers — parsing four global
governance regimes (EU AI Act, NIST AI RMF, India's NITI Aayog Responsible AI —
the problem statement's "AI Sutras" — and China's CAC provisions), held as six
framework identifiers (`EU_AI_ACT`, `NIST_AI_RMF`, `NITI_PART1`, `NITI_PART2`,
`CAC_ALGO`, `CAC_DEEP`), into a single machine-readable JSON schema, classifying
AI actions as **Safe / Needs Review / Blocked**, and surfacing decisions to a
human via this dashboard. MVP scope is one or two domains (Education
and/or Healthcare).

The problem-statement-specified evaluation metrics are: **policy parsing
accuracy, oversight frequency, unsafe action reduction**.

## This sub-project

`dashboard/` is the human-oversight dashboard (Objective 4 in the problem
statement, milestone M4 in the implementation plan). It is the front-end of
the system; the agent core, NLP classifier, and policy parser live in the
sibling `agent/` sub-project.

**Stack:** Angular 19 (standalone components), TypeScript 5.7, no backend
yet. `DashboardService` currently returns hardcoded mock data — to be
replaced with HTTP calls to the agent backend in M5.

**Status as of last review:** MVP scaffold is in place; gaps below.

## Known gaps — fix these before claiming M4 complete

Order roughly matches priority.

1. **No Safe / Needs Review / Blocked decision model.** The problem-statement-
   mandated three classifications are not represented in code. `Incident.risk`
   is severity, not governance decision. Add a `decision: 'Safe' |
   'NeedsReview' | 'Blocked'` field to `Incident` and surface it as a
   coloured chip everywhere.

2. **No explainability.** The problem statement literally requires
   *"explainable, human-readable summaries of AI decisions."* Currently
   `health-incident-review.component.html` hard-codes `"Policy Violation:
   NIST RMF Non-Compliance"` as a string. Build an `Explanation` model:

   ```ts
   interface Explanation {
     framework: 'EU_AI_ACT' | 'NIST_AI_RMF' | 'NITI_PART1' | 'NITI_PART2'
              | 'CAC_ALGO' | 'CAC_DEEP' | 'LOCAL_POLICY'; // the agent's identifiers
     articleAnchor: string;     // e.g. "Article 14"
     ruleCategory: string;      // e.g. "Human Oversight"
     rationale: string;         // why the agent flagged this
     recommendedAction: string; // what the human should do
   }
   ```

   and render it in an Explainability Panel.

3. **`education/` components are empty Angular CLI defaults.** Decide:
   either delete the folder (Healthcare-only MVP) or implement the four
   `edu-*` components to mirror the healthcare ones. Keep the deck and code
   consistent.

4. **Three empty service stubs.** `AuditService`, `ComplianceService`,
   `IncidentService` all have only `constructor() { }`. Either delete them or
   properly split responsibilities away from the monolithic
   `DashboardService`.

5. **Action buttons are decorative.** `Approve`, `Override`, `Review`,
   `Dismiss`, `Reject` have no `(click)` handlers. Wire them to update case
   state and append to the intervention log via `AuditService`.

6. **No KPI strip / PS metrics on the dashboard.** Add the four-card summary
   (Total Cases / Needs Review / Blocked / Compliance %) above the existing
   layout. Drive from `DashboardService.getMetrics()`.

7. **No router setup.** `app.routes.ts` is empty. Add at least `/dashboard`
   and `/audit` routes.

8. **`find(...)!` will crash.** `health-incident-review.component.ts` line 18
   uses a non-null assertion on a `find()` result. Guard properly.

9. **Hard-coded mock data mixes domains.** Incident list has `ED-102`,
   `HC-210`, `FIN-305` — Finance is out of MVP scope per the problem
   statement.

10. **Compliance Status only lists 2 of 4 frameworks** — should list all
    four.

11. **No HTTP layer.** Set up `provideHttpClient()` in `app.config.ts`,
    create `src/environments/environment.ts` with `apiBaseUrl`, and define
    API interfaces so the mock-to-live swap is mechanical.

12. **No reactive state.** Convert `DashboardService` methods to return
    `Observable` or Angular Signals so the UI refreshes after supervisor
    actions.

13. **Tests are all CLI defaults.** Add real unit tests for services and the
    `Incident → Decision` mapping.

## Nice-to-have polish

- Move repeated `card` CSS into a single `.card` class in `styles.css`.
- Define colour CSS variables (`--color-block`, `--color-review`,
  `--color-safe`).
- Replace emoji icons (🚨, ✅) with `lucide-angular`.
- Add `aria-label`s and `<main>` / `<nav>` landmarks; pair colour with text
  labels for accessibility.
- Add loading skeletons and empty states for when the live API is wired up.
- Replace the default Angular README with project-specific content.
- Change `<title>GovernanceDashboard</title>` in `index.html` to
  `"AI Governance Agent Dashboard — IIT Patna"`.

## Working style

- This is thesis code — prefer clarity over cleverness; every non-obvious
  choice should be defensible orally in the defence.
- **Plan first.** Propose diffs before writing them; review hunk-by-hunk in
  Source Control before staging.
- Keep commits small and topical (e.g., *"Add Decision model and decision
  chip"*).
- When touching a component, also touch its `.spec.ts` — don't let the test
  count rot.
- Don't add Finance, Defence, or LLM/RL features — those are explicit Future
  Work in the thesis.

## Reference documents

The following two documents in the monorepo `docs/` tree are the source of
truth for project scope and milestones:

- `../docs/presentation/AI_Governance_Agent_Presentation_MonifKhan_2026_revised.pptx`
  — current deck with the corrected Slide 11 Evaluation Plan and the new
  Research Questions, Literature Review, and Expected Impact slides.
- `../docs/implementation-plan/AI_Governance_Agent_Implementation_Plan.docx`
  — milestone-by-milestone plan with 7–9 concrete steps per phase. This
  dashboard sub-project corresponds to milestone **M4** (Oversight Dashboard
  Development).
