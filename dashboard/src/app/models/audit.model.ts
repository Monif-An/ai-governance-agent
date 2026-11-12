// Mirrors governance_api/schemas.py AuditEventOut: one stored audit event, joined with
// its case and review. docs/AUDIT_FIELD_MAPPING.md maps every field to its source.

import { DecisionLabel, ReviewVerdict } from './case.model';

export type AuditEventKind = 'case_created' | 'review_recorded' | 'review_refused';

export interface AuditEvent {
  event_id: number;
  timestamp_utc: string;
  event: AuditEventKind;
  case_id: number;
  domain: string;
  intent: string;
  actor: string;
  target: string;
  description: string | null;
  agent_status_label: DecisionLabel;
  coverage: string;
  submitted_autonomy_level: string | null;
  submitted_human_in_the_loop: boolean | null;
  read_autonomy_level: string | null;
  read_human_in_the_loop: boolean | null;
  context_contradiction: boolean;
  case_review_reason: string | null;
  review_reason: string | null;
  hold_reason: string | null;
  declared_control: string | null;
  exception: string | null;
  cited_rules_count: number;
  cited_rule_ids: string[];
  deciding_rule_id: string | null;
  deciding_anchor: string | null;
  deciding_framework: string | null;
  reviewer_id: string | null;
  reviewer_role: string | null;
  verdict: ReviewVerdict | null;
  agrees_with_agent: boolean | null;
  override_policy: string | null;
  override_policy_version: string | null;
  notes: string | null;
  // review_refused only: the status the API answered and its reason.
  refusal_status: number | null;
  refusal_reason: string | null;
  corpus_freeze: string | null;
}
