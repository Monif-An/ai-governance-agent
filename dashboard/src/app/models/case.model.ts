// Mirrors governance_api/schemas.py (CaseOut and its parts). The labels are the thesis
// vocabulary exactly as the API sends them; the internal `status` rides beside them.

export type DecisionLabel = 'Safe' | 'Needs Review' | 'Blocked';
export type CaseState = 'pending' | 'reviewed' | 'not_required';
export type ReviewVerdict = 'approve' | 'reject' | 'override';

export type DeclaredControl = 'accepted' | 'not_accepted';

export const DECISION_LABELS: readonly DecisionLabel[] = ['Safe', 'Needs Review', 'Blocked'];

export interface Decision {
  status: string;
  status_label: DecisionLabel;
  rationale: string;
  cited_rules: string[];
  recommended_human_action: string | null;
  review_reason: string | null;
  hold_reason: string | null;
  // A declared human control the agent accepted (an advisory action) or recorded but
  // did not accept (an action that decides about a person); null when none was in play.
  declared_control: DeclaredControl | null;
  // On a block: the exception the deciding provision makes, not established by the record.
  exception: string | null;
  coverage: string;
}

export interface Citation {
  rule_id: string;
  framework: string;
  source_anchor: string;
}

export interface Review {
  reviewer_id: string;
  verdict: ReviewVerdict;
  notes: string;
  policy_rule_id: string | null;
  timestamp: string;
  // Defined only where the agent decided (Blocked); null for Needs Review.
  agrees_with_agent: boolean | null;
}

/** One override-policy rule that fits the case: who may use it, and on what ground. */
export interface OverrideGround {
  rule_id: string;
  kind: string;
  roles: string[];
  exception: string | null;
  reason: string;
}

export interface OverrideStatus {
  permitted: boolean;
  rule_ids: string[];
  reason: string;
  grounds: OverrideGround[];
}

export interface ExplanationCitation extends Citation {
  category: string | null;
  severity: string;
  obligation: string;
  raw_sentence: string;
}

/** The explanation as it was shown when the case was created (GET /cases/{id}/explanation). */
export interface Explanation {
  decision_status: string;
  status_label: DecisionLabel;
  summary: string;
  citations: ExplanationCitation[];
  total_cited: number;
  recommended_human_action: string | null;
  hold_reason: string | null;
  declared_control: DeclaredControl | null;
  exception: string | null;
}

export interface Reviewer {
  id: string;
  name: string;
  role: string;
}

export interface ReviewRequest {
  reviewer_id: string;
  verdict: ReviewVerdict;
  notes: string;
}

/** Where the context the agent read differs from the one submitted. */
export interface ContextNote {
  field: string;
  submitted: unknown;
  read: unknown;
  kind: 'inferred' | 'contradicted';
  reason: string;
}

export interface Case {
  id: number;
  created_at: string;
  state: CaseState;
  domain: string;
  intent: string;
  actor: string;
  target: string;
  // The context as the agent read it, and as it was submitted (null = not stated).
  context: Record<string, unknown>;
  submitted_context: Record<string, unknown>;
  context_notes: ContextNote[];
  // Why a human must decide although the agent's verdict alone would not ask for one.
  case_review_reason: string | null;
  // The submitter's own words about a structured action; the agent does not read it.
  description: string | null;
  source_text: string | null;
  intent_confidence: number | null;
  below_threshold: boolean;
  decision: Decision;
  leading_citation: Citation | null;
  review: Review | null;
  allowed_verdicts: ReviewVerdict[];
  // The allowed verdicts that need notes, as the API decides.
  notes_required_for: ReviewVerdict[];
  override: OverrideStatus | null;
  agent_versions: Record<string, unknown>;
}
