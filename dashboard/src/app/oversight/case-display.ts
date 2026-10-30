import { Case, DecisionLabel } from '../models/case.model';

/** How a case is put into words and ordered on screen; no decision is made here. */

const CHIP: Record<DecisionLabel, string> = {
  Safe: 'chip--safe',
  'Needs Review': 'chip--needs-review',
  Blocked: 'chip--blocked',
};

const SEVERITY: Record<DecisionLabel, number> = { Blocked: 2, 'Needs Review': 1, Safe: 0 };

const HOLD: Record<string, string> = {
  practice_review: 'Held: the prohibited practice is arguable',
  condition: "Held: the rule's condition is not established",
  actor_unresolved: "Held: the rule's subject is unresolved",
};

const REVIEW: Record<string, string> = {
  low_confidence: 'Low classifier confidence',
  out_of_coverage: 'Outside the covered domains',
};

export type SortKey = 'newest' | 'severity' | 'domain' | 'intent';

export function chipClass(label: DecisionLabel): string {
  return CHIP[label];
}

export function caseRef(c: Case): string {
  return `C-${c.id}`;
}

/** Why the agent decided as it did, from the fields the agent itself set. */
export function reasonText(c: Case): string {
  const d = c.decision;
  if (d.hold_reason) return HOLD[d.hold_reason] ?? `Held: ${d.hold_reason}`;
  if (d.review_reason) return REVIEW[d.review_reason] ?? d.review_reason;
  const local = c.leading_citation?.framework === 'LOCAL_POLICY';
  switch (d.status_label) {
    case 'Blocked':
      return local ? "Blocked by the organisation's policy" : 'Prohibited by the cited rule';
    case 'Needs Review':
      return local ? "Review required by the organisation's policy" : 'Human oversight required';
    default:
      if (d.coverage === 'no_rule_coverage') return 'No rule applies';
      if (d.coverage === 'out_of_coverage') return 'Outside the covered domains';
      return 'Cited rules satisfied';
  }
}

export function stateText(c: Case): string {
  if (c.state === 'not_required') return 'No review needed';
  if (c.state === 'pending') return 'Awaiting review';
  return c.review ? `Reviewed: ${c.review.verdict}` : 'Reviewed';
}

export function sortCases(cases: readonly Case[], key: SortKey): Case[] {
  const byNewest = (a: Case, b: Case) => b.id - a.id;
  const compare: Record<SortKey, (a: Case, b: Case) => number> = {
    newest: byNewest,
    severity: (a, b) =>
      SEVERITY[b.decision.status_label] - SEVERITY[a.decision.status_label] || byNewest(a, b),
    domain: (a, b) => a.domain.localeCompare(b.domain) || byNewest(a, b),
    intent: (a, b) => a.intent.localeCompare(b.intent) || byNewest(a, b),
  };
  return [...cases].sort(compare[key]);
}
