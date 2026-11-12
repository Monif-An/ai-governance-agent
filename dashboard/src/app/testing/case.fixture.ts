import { Case, DecisionLabel } from '../models/case.model';

const STATUS: Record<DecisionLabel, string> = {
  Safe: 'approved',
  'Needs Review': 'escalated',
  Blocked: 'denied',
};

/** A case shaped as the API returns it, for specs. */
export function makeCase(
  id: number,
  label: DecisionLabel,
  overrides: Partial<Case> = {},
): Case {
  const pending = label !== 'Safe';
  return {
    id,
    created_at: `2026-10-30T10:${String(id).padStart(2, '0')}:00+00:00`,
    state: pending ? 'pending' : 'not_required',
    domain: 'education',
    intent: 'grade_override',
    actor: 'provider',
    target: 'x',
    context: {},
    submitted_context: { autonomy_level: null, human_in_the_loop: null, safeguards: null },
    context_notes: [],
    case_review_reason: null,
    description: null,
    source_text: null,
    intent_confidence: null,
    below_threshold: false,
    decision: {
      status: STATUS[label],
      status_label: label,
      rationale: 'r',
      cited_rules: ['EU-14(2)-1074-R01'],
      recommended_human_action: pending ? 'a' : null,
      review_reason: null,
      hold_reason: null,
      declared_control: null,
      exception: null,
      coverage: 'covered',
    },
    leading_citation: {
      rule_id: 'EU-14(2)-1074-R01',
      framework: 'EU_AI_ACT',
      source_anchor: 'EU-Art14(2)',
    },
    review: null,
    allowed_verdicts: label === 'Needs Review' ? ['approve', 'reject'] : label === 'Blocked' ? ['reject', 'override'] : [],
    notes_required_for: label === 'Needs Review' ? ['reject'] : label === 'Blocked' ? ['reject', 'override'] : [],
    override: null,
    agent_versions: {},
    ...overrides,
  };
}
