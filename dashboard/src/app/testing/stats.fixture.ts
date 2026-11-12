import { Stats } from '../models/stats.model';

export const COMPLIANCE_DEFINITION =
  'Share of cases for which every human decision the case requires has been taken: ' +
  'Safe cases whose declared context does not contradict itself, plus reviewed cases, over all cases.';

/** Statistics shaped as the API returns them, for specs (15 cases, 3 settled, by default). */
export function makeStats(overrides: Partial<Stats> = {}): Stats {
  return {
    total: 15,
    by_label: { Safe: 3, 'Needs Review': 8, Blocked: 4 },
    by_state: { not_required: 3, pending: 12, reviewed: 0 },
    by_domain: {},
    flagged_share: 12 / 15,
    blocked_share: 4 / 15,
    oversight_compliance: { value: 3 / 15, numerator: 3, denominator: 15, definition: COMPLIANCE_DEFINITION },
    needs_review_by_reason: { oversight_duty: 4, practice_review: 1, condition: 3 },
    reviews: {
      total: 0,
      by_verdict: { approve: 0, reject: 0, override: 0 },
      agreement_rate: null,
      overrides: 0,
      override_policy_rules: {},
      needs_review_decisions: { approve: 0, reject: 0 },
      blocked_decisions: { reject: 0, override: 0 },
      safe_decisions: { approve: 0, reject: 0 },
      refused: { total: 0 },
    },
    ...overrides,
  };
}
