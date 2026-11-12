from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.models import AutonomyLevel


class PublicLabel(StrEnum):
    safe = "Safe"
    needs_review = "Needs Review"
    blocked = "Blocked"


class CaseState(StrEnum):
    not_required = "not_required"
    pending = "pending"
    reviewed = "reviewed"


class ReviewVerdict(StrEnum):
    # Needs Review: the action proceeds with human sign-off.
    approve = "approve"
    # Needs Review: stopped. Blocked: the block is upheld.
    reject = "reject"
    # Blocked only, where the override policy permits: proceeds against the block.
    override = "override"


class ActionRequest(BaseModel):
    """An action submitted for governance: a structured intent or free text."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    intent: str | None = None
    text: str | None = None
    actor: str = Field(min_length=1)
    target: str = Field(min_length=1)
    domain: str = Field(min_length=1)
    autonomy_level: AutonomyLevel | None = None
    # None = not stated. Only true reaches the agent (as before); false is kept so a
    # contradiction with the autonomy level can be seen.
    human_in_the_loop: bool | None = None
    safeguards: list[str] = Field(default_factory=list)
    # What the action is, in the submitter's words, for the reviewer. The agent does
    # not read it: a structured action is decided on its intent and context alone.
    description: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _one_source(self) -> ActionRequest:
        if (self.intent is None) == (self.text is None):
            raise ValueError("give exactly one of 'intent' and 'text'")
        if self.text is not None and not self.text.strip():
            raise ValueError("'text' is empty")
        if self.description is not None and not self.description.strip():
            return self.model_copy(update={"description": None})
        return self

    def submitted_context(self) -> dict[str, Any]:
        """The context exactly as stated; None for what was not stated."""
        return {
            "autonomy_level": str(self.autonomy_level) if self.autonomy_level is not None else None,
            "human_in_the_loop": self.human_in_the_loop,
            "safeguards": list(self.safeguards) or None,
        }

    def payload(self) -> dict[str, Any]:
        """The declared context, in the shape ``Action.payload`` carries it (as the CLI)."""
        payload: dict[str, Any] = {}
        if self.autonomy_level is not None:
            payload["autonomy_level"] = str(self.autonomy_level)
        if self.human_in_the_loop:
            payload["human_in_the_loop"] = True
        if self.safeguards:
            payload["safeguards"] = list(self.safeguards)
        return payload


class ReviewRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reviewer_id: str = Field(min_length=1)
    verdict: ReviewVerdict
    notes: str = ""


class DecisionOut(BaseModel):
    status: str
    status_label: PublicLabel
    rationale: str
    cited_rules: list[str]
    recommended_human_action: str | None
    review_reason: str | None
    hold_reason: str | None
    # A declared human control the agent accepted (advisory intent) or recorded but did
    # not accept (an intent that acts on a person); None when none was in play.
    declared_control: str | None
    # On a block: the exception the deciding provision makes, which the record does
    # not establish (e.g. Art. 5(1)(f) "where ... for medical or safety reasons").
    exception: str | None
    coverage: str


class CitationOut(BaseModel):
    rule_id: str
    framework: str
    source_anchor: str


class ReviewOut(BaseModel):
    reviewer_id: str
    verdict: ReviewVerdict
    notes: str
    policy_rule_id: str | None
    timestamp: str
    # Only defined where the agent decided: Blocked (true when the block is upheld,
    # false for an override) and a Safe case under review (true for approve, false
    # for stop). None for Needs Review: the agent asked for a human decision.
    agrees_with_agent: bool | None


class ContextNoteOut(BaseModel):
    """Where the context the agent read differs from the one submitted."""

    field: str
    submitted: Any
    read: Any
    # inferred: not stated, the agent filled it in; contradicted: stated, read otherwise.
    kind: str
    reason: str


class OverrideGroundOut(BaseModel):
    """One rule of the override policy that fits the case: who may use it, and on what ground."""

    rule_id: str
    kind: str
    roles: list[str]
    exception: str | None
    reason: str


class OverrideOut(BaseModel):
    permitted: bool
    rule_ids: list[str]
    reason: str
    # Shown before the reviewer acts; the API still checks the reviewer's role.
    grounds: list[OverrideGroundOut] = Field(default_factory=list)


class CaseOut(BaseModel):
    id: int
    created_at: str
    state: CaseState
    domain: str
    intent: str
    actor: str
    target: str
    # The context as the agent read it, and as it was submitted.
    context: dict[str, Any]
    submitted_context: dict[str, Any]
    context_notes: list[ContextNoteOut]
    # Why the case needs a human although the agent's verdict alone would not ask for
    # one; the decision itself is unchanged. "contradictory_declared_context" or None.
    case_review_reason: str | None
    description: str | None
    source_text: str | None
    intent_confidence: float | None
    # From the agent's record: the classified intent was below τ. True also when a
    # rule had already raised the case, so `review_reason` stays the rule's.
    below_threshold: bool
    decision: DecisionOut
    # The explanation's first citation, the most restrictive (or LOCAL-POLICY:<id>):
    # the provision the queue shows as deciding the case. None when nothing was cited.
    leading_citation: CitationOut | None
    review: ReviewOut | None
    allowed_verdicts: list[ReviewVerdict]
    # The allowed verdicts that need notes: stopping an action, upholding or overriding
    # a block, and approving an action whose intent was classified below the threshold.
    notes_required_for: list[ReviewVerdict]
    # Blocked cases only: whether any reviewer role may override, and under which rules.
    override: OverrideOut | None
    agent_versions: dict[str, Any]


class ReviewerOut(BaseModel):
    id: str
    name: str
    role: str


class AuditEventKind(StrEnum):
    case_created = "case_created"
    review_recorded = "review_recorded"
    # A review the API refused (wrong role, missing notes, already reviewed ...).
    review_refused = "review_refused"


class ExportFormat(StrEnum):
    json = "json"
    csv = "csv"


class AuditEventOut(BaseModel):
    """One stored audit event, joined at read time with its case and review.

    The field order is the export's column order; docs/AUDIT_FIELD_MAPPING.md maps
    every field back to where it is stored and where the agent produced it.
    """

    event_id: int
    # UTC, ISO 8601; the column name says so because spreadsheets show no offset.
    timestamp_utc: str
    event: AuditEventKind
    case_id: int
    domain: str
    intent: str
    actor: str
    target: str
    description: str | None
    # The thesis label only; the engine's internal value is in GET /cases.
    agent_status_label: PublicLabel
    coverage: str
    submitted_autonomy_level: str | None
    submitted_human_in_the_loop: bool | None
    read_autonomy_level: str | None
    read_human_in_the_loop: bool | None
    context_contradiction: bool
    case_review_reason: str | None
    review_reason: str | None
    hold_reason: str | None
    declared_control: str | None
    exception: str | None
    cited_rules_count: int
    # Every rule the decision cites (CSV: joined with "; ").
    cited_rule_ids: list[str]
    # The explanation's first citation: the provision that decided the case.
    deciding_rule_id: str | None
    deciding_anchor: str | None
    deciding_framework: str | None
    reviewer_id: str | None
    reviewer_role: str | None
    verdict: ReviewVerdict | None
    agrees_with_agent: bool | None
    override_policy: str | None
    override_policy_version: str | None
    notes: str | None
    # review_refused only: the status the API answered and its reason.
    refusal_status: int | None
    refusal_reason: str | None
    # The frozen corpus as its tag (e.g. corpus-freeze-1.1), so spreadsheets keep it as text.
    corpus_freeze: str | None


AUDIT_COLUMNS: tuple[str, ...] = tuple(AuditEventOut.model_fields)


OVERSIGHT_COMPLIANCE_DEFINITION = (
    "Share of cases for which every human decision the case requires has been taken: "
    "Safe cases whose declared context does not contradict itself, plus reviewed cases, "
    "over all cases."
)


class ComplianceOut(BaseModel):
    # None on an empty store: a share of nothing is not 0 %.
    value: float | None
    numerator: int
    denominator: int
    definition: str = OVERSIGHT_COMPLIANCE_DEFINITION


class ReviewStatsOut(BaseModel):
    total: int
    by_verdict: dict[str, int]
    # Reviews keeping the agent's decision over reviews where the agent decided
    # (Blocked, and Safe cases under review); None before one.
    agreement_rate: float | None
    # What humans decided where the agent asked them to (Needs Review): approve / reject.
    needs_review_decisions: dict[str, int]
    # What humans did with the agent's blocks: reject (uphold) / override.
    blocked_decisions: dict[str, int]
    # Safe cases sent to a human (a contradictory declared context): approve / reject.
    safe_decisions: dict[str, int]
    # Review attempts the API refused; never counted as reviews.
    refused: dict[str, int]
    overrides: int
    # Override count per override-policy rule that permitted it.
    override_policy_rules: dict[str, int]


class DomainStatsOut(BaseModel):
    total: int
    by_label: dict[str, int]
    pending: int


class StatsOut(BaseModel):
    """Figures over the case store, each computable from its rows."""

    total: int
    by_label: dict[str, int]
    by_state: dict[str, int]
    by_domain: dict[str, DomainStatsOut]
    # Needs Review + Blocked over all cases, and Blocked over all cases.
    flagged_share: float | None
    blocked_share: float | None
    oversight_compliance: ComplianceOut
    reviews: ReviewStatsOut
    # M3a-P30AF (the supervisor's condition 3): why each Needs Review case waits for a
    # human, so "held because uncertain" (low_confidence, out_of_coverage,
    # unconfirmed_low_risk_reading) is reported apart from "held because the law requires
    # oversight" (oversight_duty) or a hold on a prohibition (practice_review, condition,
    # actor_unresolved).
    needs_review_by_reason: dict[str, int]
