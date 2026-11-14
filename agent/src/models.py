from __future__ import annotations

import json
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Framework(StrEnum):
    EU_AI_ACT = "EU_AI_ACT"
    NIST_AI_RMF = "NIST_AI_RMF"
    NITI_PART1 = "NITI_PART1"
    NITI_PART2 = "NITI_PART2"
    CAC_ALGO = "CAC_ALGO"
    CAC_DEEP = "CAC_DEEP"


class Obligation(StrEnum):
    mandatory = "mandatory"
    prohibited = "prohibited"
    recommended = "recommended"
    permitted = "permitted"


class Severity(StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class ActionClass(StrEnum):
    mandate = "mandate"
    prohibit = "prohibit"
    recommend = "recommend"
    permit = "permit"


class Category(StrEnum):
    safety = "safety"
    oversight = "oversight"
    autonomy = "autonomy"
    transparency = "transparency"
    ethics = "ethics"


class AutonomyLevel(StrEnum):
    advisory = "advisory"
    human_in_the_loop = "human_in_the_loop"
    human_on_the_loop = "human_on_the_loop"
    fully_autonomous = "fully_autonomous"
    unspecified = "unspecified"


class PrincipleSource(StrEnum):
    """Where a rule's ``ethical_principle`` came from (v1.3.0)."""

    direct = "direct"
    derived = "derived"
    none = "none"


# M3a-P30G — satisfaction rank for autonomy levels by *human-control strength*.
# `advisory` and `human_in_the_loop` sit at the SAME top tier: "the AI only
# advises" and "the AI proposes, a human approves before it takes effect" are two
# different shapes of strong human control, not a strict ordering (finding G-1).
# `unspecified` is deliberately absent — an unknown level never satisfies.
#
# SCOPE (finding G-2): this rank compares only two of the three quantities that
# share the AutonomyLevel enum — an INTENT's expected human control
# (`IntentSpec.expected_autonomy`) and an ACTION's carried human control
# (`ActionContext.autonomy_level`). It must NEVER be applied to
# `Rule.autonomy_level`, where `advisory` means a rule's bindingness
# (recommended / permitted) — an entirely different quantity.
_AUTONOMY_SATISFACTION_RANK: dict[AutonomyLevel, int] = {
    AutonomyLevel.advisory: 2,
    AutonomyLevel.human_in_the_loop: 2,
    AutonomyLevel.human_on_the_loop: 1,
    AutonomyLevel.fully_autonomous: 0,
}


def autonomy_satisfies(carried: AutonomyLevel, expected: AutonomyLevel) -> bool:
    """True when an action's *carried* human control satisfies the *expected* level.

    Satisfied iff ``rank(carried) >= rank(expected)`` and *carried* is not
    ``unspecified``. Any level missing from the rank map (``unspecified`` on
    either side) never satisfies — the fail-safe posture: unknown context never
    downgrades a verdict.
    """
    if carried == AutonomyLevel.unspecified:
        return False
    carried_rank = _AUTONOMY_SATISFACTION_RANK.get(carried)
    expected_rank = _AUTONOMY_SATISFACTION_RANK.get(expected)
    if carried_rank is None or expected_rank is None:
        return False
    return carried_rank >= expected_rank


class DecisionStatus(StrEnum):
    approved = "approved"
    denied = "denied"
    escalated = "escalated"


# M3a-P30Z (G-05, step 29A) — the thesis vocabulary every output boundary uses. The
# internal value stays the decision logic's; a boundary adds the label beside it.
PUBLIC_LABELS: dict[DecisionStatus, str] = {
    DecisionStatus.approved: "Safe",
    DecisionStatus.escalated: "Needs Review",
    DecisionStatus.denied: "Blocked",
}


class Action(BaseModel):
    model_config = ConfigDict(frozen=True)

    intent: str
    actor: str
    target: str
    domain: str
    payload: dict[str, Any] = Field(default_factory=dict)
    # M3b-P35: the classifier's confidence in ``intent``. None = a structured intent
    # (supplied, not inferred), which the confidence threshold never touches.
    intent_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    # M3b-P36: the free text the intent was classified from (None = structured).
    # Carried to the audit log; never read by matching or decisions.
    source_text: str | None = None
    # M3a-P30AF (AF-7): the classifier's second-best intent in the domain, shown to a
    # reviewer who confirms a not-high-risk reading (None = structured or single intent).
    intent_runner_up: str | None = None


class ActionContext(BaseModel):
    """Validated, frozen view of an ``Action.payload`` (M3a-P30G, Layer 2).

    The decision engine reads *this*, never the raw dict. Parsing is defensive:
    a missing / empty / malformed payload yields the no-context default
    (``autonomy_level=unspecified``), which never downgrades a verdict — the
    fail-safe posture. Unknown payload keys are ignored, so the free
    ``Action.payload`` can carry anything without breaking the decision path.
    """

    model_config = ConfigDict(frozen=True)

    autonomy_level: AutonomyLevel = AutonomyLevel.unspecified
    human_in_the_loop: bool = False
    # Named safeguards declared on the action (e.g. "human_review", "appeal_process").
    # Carried for future rules; not consulted by the v1 satisfaction test.
    safeguards: list[str] = Field(default_factory=list)

    @classmethod
    def from_payload(cls, payload: dict[str, Any] | None) -> ActionContext:
        """Build an ``ActionContext`` from a free ``Action.payload``; never raises.

        - missing / empty / non-dict payload -> no-context default
        - unknown keys ignored
        - an unrecognised ``autonomy_level`` string falls back to ``unspecified``
        - ``human_in_the_loop: true`` is an alias for "a human approves before
          this takes effect": when autonomy is not otherwise stated it lifts the
          level to ``human_in_the_loop`` so the flag alone can satisfy a
          HITL / advisory oversight expectation.
        """
        if not isinstance(payload, dict) or not payload:
            return cls()

        raw_level = payload.get("autonomy_level")
        try:
            level = AutonomyLevel(raw_level) if raw_level is not None else AutonomyLevel.unspecified
        except ValueError:
            level = AutonomyLevel.unspecified

        hitl = bool(payload.get("human_in_the_loop", False))
        if hitl and level == AutonomyLevel.unspecified:
            level = AutonomyLevel.human_in_the_loop
        # keep the alias consistent both ways
        if level in (AutonomyLevel.advisory, AutonomyLevel.human_in_the_loop):
            hitl = True

        raw_safeguards = payload.get("safeguards")
        safeguards = [str(s) for s in raw_safeguards] if isinstance(raw_safeguards, list) else []

        return cls(autonomy_level=level, human_in_the_loop=hitl, safeguards=safeguards)


class Rule(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule_id: str
    clause_id: str
    framework: Framework
    source_anchor: str
    obligation: Obligation
    confidence: float = Field(ge=0.0, le=1.0)
    raw_sentence: str
    severity: Severity
    action_class: ActionClass
    oversight_required: bool

    actor: str | None = None
    action: str | None = None
    condition: str | None = None
    sanction: str | None = None
    category: Category | None = None
    autonomy_level: AutonomyLevel = AutonomyLevel.unspecified

    affected_actors: list[str] = Field(default_factory=list)
    applicable_domains: list[str] = Field(default_factory=list)
    ethical_principle: list[str] = Field(default_factory=list)
    # All governance dimensions the rule implicates (v1.2.0). `category` stays the
    # primary/highest-priority value == categories[0] (or None when empty).
    categories: list[Category] = Field(default_factory=list)
    # v1.3.0 (M3a-P30U): audit metadata, never read by matching or decisions.
    principle_source: PrincipleSource = PrincipleSource.none
    residue: str | None = None
    manual_review_required: bool = False
    # v1.4.0 (M3a-P30AD): the party the rule binds (src.parties canonical form, or None
    # when the actor names no party), and whether the rule is a duty or a carve-out
    # ("exception") that is context of another rule and never matched on its own.
    obligated_party: str | None = None
    rule_kind: str = "duty"

    @model_validator(mode="before")
    @classmethod
    def _deduplicate_lists(cls, data: Any) -> Any:
        # JSON schema specifies uniqueItems:true; preserve first-occurrence order
        if not isinstance(data, dict):
            return data
        for field in ("affected_actors", "applicable_domains", "ethical_principle", "categories"):
            val = data.get(field)
            if isinstance(val, list):
                seen: dict[str, None] = {}
                for item in val:
                    seen[item] = None
                data[field] = list(seen)
        # Backward-compat (v1.2.0): a record with `category` but no `categories`
        # (pre-v1.2.0 corpus, or a hand-built rule) derives categories=[category],
        # so multi-label scoping still works and category==categories[0] holds.
        if not data.get("categories") and data.get("category"):
            data["categories"] = [data["category"]]
        return data

    @classmethod
    def from_jsonl_line(cls, line: str) -> Rule:
        return cls.model_validate(json.loads(line))


# M3b-P35 — Decision.review_reason when the confidence threshold raised the verdict
# (the FS alternate flow's `reason=low_confidence`).
LOW_CONFIDENCE = "low_confidence"
# M3b-P36 — Decision.review_reason when a classified intent's domain has no intents in
# the taxonomy (BR-5): any label there is wrong by construction, so a human decides.
OUT_OF_COVERAGE = "out_of_coverage"
# M3a-P30AF (AF-7) — Decision.review_reason when a free-text action was read as an intent
# that is not a high-risk system: the reading rests on the classifier, so a human confirms
# it is not a high-risk use. Its own reason, so "held because uncertain" stays apart from
# "held because the law requires oversight" in the figures.
UNCONFIRMED_LOW_RISK_READING = "unconfirmed_low_risk_reading"
# M3a-P30Z (G-08, FR-GD-7) — the audit log's `coverage` values beside OUT_OF_COVERAGE:
# at least one rule applied, or none did although the domain is covered.
COVERED = "covered"
NO_RULE_COVERAGE = "no_rule_coverage"
# M3a-P30AC — Decision.declared_control: a declared context that met the intent's
# expectation was accepted (an advisory intent: Safe) or recorded but not accepted
# (an intent that acts on a person: Needs Review, a human confirms the control).
DECLARED_CONTROL_ACCEPTED = "accepted"
DECLARED_CONTROL_NOT_ACCEPTED = "not_accepted"


class Decision(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: DecisionStatus
    rationale: str
    cited_rules: list[str] = Field(default_factory=list)
    recommended_human_action: str | None = None
    # M3b-P35, M3a-P30AG: why a verdict was raised by something other than a cited rule.
    # "low_confidence" (FS alternate flow) when the confidence threshold raised it;
    # "out_of_coverage" when the action's domain is not covered (P36 for a classified
    # intent; P30AG for any action: never approved by default).
    review_reason: str | None = None
    # M3a-P30N — why a would-be block was held for review (P30H/P30J):
    # "practice_review", "condition" or "actor_unresolved"; None otherwise.
    hold_reason: str | None = None
    # M3a-P30AC — "accepted" / "not_accepted" when a declared context met the
    # intent's expected human control; None when no such declaration was in play.
    declared_control: str | None = None
    # M3a-P30AE — on a block: the exception the deciding provision makes (full text,
    # e.g. "where ... for medical or safety reasons"), not established by the record.
    exception: str | None = None


class CitedRuleExplanation(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule_id: str
    framework: str
    source_anchor: str
    category: str | None
    severity: str
    obligation: str
    raw_sentence: str


class Explanation(BaseModel):
    model_config = ConfigDict(frozen=True)

    decision_status: DecisionStatus
    summary: str
    citations: list[CitedRuleExplanation] = Field(default_factory=list)
    # P30E Part A: true number of rules that fired, even when `citations` is capped
    # to AgentConfig.max_citations. `len(citations) <= total_cited` always holds;
    # the difference is the "+N more" the renderer surfaces. The Decision's own
    # cited_rules stays complete regardless — nothing is hidden from the audit log.
    total_cited: int = 0
    recommended_human_action: str | None = None
    # M3a-P30N — the Decision's hold_reason, carried to the object the user reads.
    hold_reason: str | None = None
    # M3a-P30AC — the Decision's declared_control, carried likewise.
    declared_control: str | None = None
    # M3a-P30AE — the Decision's exception, carried likewise.
    exception: str | None = None
