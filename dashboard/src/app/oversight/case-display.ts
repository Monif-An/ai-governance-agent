import { Case, ContextNote, DecisionLabel, ReviewVerdict } from '../models/case.model';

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
  unconfirmed_low_risk_reading: 'Free-text reading not confirmed (not high-risk)',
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
  // A Safe case the API sent to a human: the reason is the case's, not the rules'.
  if (c.case_review_reason === 'contradictory_declared_context' && d.status_label === 'Safe') {
    return 'Review required: contradictory declared context';
  }
  if (d.hold_reason) return HOLD[d.hold_reason] ?? `Held: ${d.hold_reason}`;
  if (d.review_reason) return REVIEW[d.review_reason] ?? d.review_reason;
  // Weaker reasons than the ones above, so they come after them.
  if (d.declared_control === 'not_accepted' && d.status_label === 'Needs Review') {
    return 'Declared human control not accepted: confirm it';
  }
  if (d.declared_control === 'accepted' && d.status_label === 'Safe') {
    return 'Safe on a declared human control (not verified)';
  }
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
  return c.review ? `Reviewed: ${verdictText(c.review.verdict, c.decision.status_label)}` : 'Reviewed';
}

const COVERAGE: Record<string, string> = {
  covered: 'Covered: rules of the corpus apply to this action',
  no_rule_coverage: 'No rule of the corpus applies to this action',
  out_of_coverage: 'Outside the domains the agent covers',
};

const ROLE: Record<string, string> = {
  supervisor: 'a supervisor',
  domain_reviewer: 'a domain reviewer',
};

export function coverageText(coverage: string): string {
  return COVERAGE[coverage] ?? coverage;
}

/** The action's declared context, one line per field, in words. */
export function contextLines(context: Record<string, unknown>): string[] {
  return Object.entries(context).map(([key, value]) => {
    const name = key.replace(/_/g, ' ');
    if (value === null || value === undefined) return `${name}: not stated`;
    if (typeof value === 'boolean') return `${name}: ${value ? 'yes' : 'no'}`;
    if (Array.isArray(value)) return `${name}: ${value.length ? value.join(', ') : 'none'}`;
    return `${name}: ${String(value).replace(/_/g, ' ')}`;
  });
}

function yesNo(value: unknown): string {
  if (value === true) return 'yes';
  if (value === false) return 'no';
  return value === null || value === undefined ? 'not stated' : String(value).replace(/_/g, ' ');
}

/** One context difference in words: what was submitted, what the agent read, and why. */
export function contextNoteText(n: ContextNote): string {
  const field = n.field.replace(/_/g, ' ');
  if (n.kind === 'contradicted') {
    return `The submission said ${field}: ${yesNo(n.submitted)}; the agent read ${yesNo(n.read)}, because ${n.reason}.`;
  }
  return `${field} was not stated; the agent read ${yesNo(n.read)}, because ${n.reason}.`;
}

/** What the agent did with a declared human control, in words; null when none was in play. */
export function declaredControlText(c: Case): string | null {
  switch (c.decision.declared_control) {
    case 'accepted':
      return 'The agent accepted the declared human control because this action only advises; it has not verified it.';
    case 'not_accepted':
      return 'The agent recorded the declared human control but did not accept it: this action decides about a person. Confirm the control is in place before approving.';
    default:
      return null;
  }
}

export function confidenceText(c: Case): string | null {
  if (c.intent_confidence === null) return null;
  const value = c.intent_confidence.toFixed(2);
  return c.below_threshold
    ? `Classifier confidence ${value}, below the threshold`
    : `Classifier confidence ${value}`;
}

/** True when the affected party is not really named ("x", one letter, or nothing). */
export function isPlaceholderTarget(target: string): boolean {
  const t = target.trim();
  return t.length <= 1;
}

/**
 * The lead line when the classified intent is below the threshold: the case may not be
 * the action it seems, whatever the rules then say. Null when the intent is not uncertain.
 */
export function uncertainIntentText(c: Case): string | null {
  if (!c.below_threshold || c.intent_confidence === null) return null;
  const tau = c.agent_versions['confidence_threshold'];
  const threshold = typeof tau === 'number' ? `, below the threshold ${tau.toFixed(2)}` : ', below the threshold';
  return `Intent uncertain: classifier confidence ${c.intent_confidence.toFixed(2)}${threshold}`;
}

/** The verdict as the reviewer reads it; the API's `reject` reads by what it does. */
export function verdictText(verdict: ReviewVerdict, label: DecisionLabel): string {
  if (verdict === 'approve') return 'Approve';
  if (verdict === 'override') return 'Override';
  return label === 'Blocked' ? 'Uphold block' : 'Stop the action';
}

/** "a supervisor", "a supervisor or a domain reviewer" … */
export function rolesText(roles: readonly string[]): string {
  return roles.map((r) => ROLE[r] ?? r.replace(/_/g, ' ')).join(' or ');
}

/** What a verdict means for this case's action, by the agent's label. */
export function verdictMeaning(verdict: ReviewVerdict, label: DecisionLabel): string {
  if (verdict === 'approve') return 'The action proceeds with your sign-off.';
  if (verdict === 'override') return 'The action proceeds against the block.';
  return label === 'Blocked' ? 'The block is upheld.' : 'The action is stopped.';
}

/**
 * How the human's decision relates to the agent's, as the API records it: null where the
 * agent asked for a human decision (Needs Review) and so made none to agree with.
 */
export function agreementLine(agrees: boolean | null, label: DecisionLabel): string {
  if (agrees === null) return `The agent asked for this human decision (${label}, unchanged)`;
  return agrees
    ? `Upholds the agent's decision (${label}, unchanged)`
    : `Departs from the agent's decision (${label}, unchanged)`;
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
