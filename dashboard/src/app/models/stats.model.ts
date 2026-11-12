// Mirrors governance_api/schemas.py StatsOut. Shares are fractions (0..1), null when
// there is nothing to divide by.

export interface OversightCompliance {
  value: number | null;
  numerator: number;
  denominator: number;
  definition: string;
}

export interface ReviewStats {
  total: number;
  by_verdict: Record<string, number>;
  agreement_rate: number | null;
  overrides: number;
  override_policy_rules: Record<string, number>;
  needs_review_decisions: Record<string, number>;
  blocked_decisions: Record<string, number>;
  safe_decisions: Record<string, number>;
  // Review attempts the API refused, by status; never counted as reviews.
  refused: Record<string, number>;
}

export interface DomainStats {
  total: number;
  by_label: Record<string, number>;
  pending: number;
}

export interface Stats {
  total: number;
  by_label: Record<string, number>;
  by_state: Record<string, number>;
  by_domain: Record<string, DomainStats>;
  flagged_share: number | null;
  blocked_share: number | null;
  oversight_compliance: OversightCompliance;
  reviews: ReviewStats;
  // Why each Needs Review case waits: oversight_duty, a hold reason, or a review reason
  // (low_confidence, out_of_coverage, unconfirmed_low_risk_reading).
  needs_review_by_reason: Record<string, number>;
}
