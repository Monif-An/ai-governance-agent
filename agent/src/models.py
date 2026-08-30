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


class DecisionStatus(StrEnum):
    approved = "approved"
    denied = "denied"
    escalated = "escalated"
    deferred = "deferred"


class Action(BaseModel):
    model_config = ConfigDict(frozen=True)

    intent: str
    actor: str
    target: str
    domain: str
    payload: dict[str, Any] = Field(default_factory=dict)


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


class Decision(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: DecisionStatus
    rationale: str
    cited_rules: list[str] = Field(default_factory=list)
    recommended_human_action: str | None = None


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
