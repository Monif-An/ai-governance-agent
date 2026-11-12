"""Agent configuration (M3a-25B): active frameworks, precedence policy, and the
confidence threshold placeholder — replaces the hard-coded precedence behaviour so
M5's conflict-resolution sensitivity analysis (52A) is a config switch, not a rewrite.

`AgentConfig()` with no arguments reproduces the historical behaviour exactly
(most-restrictive-wins, all frameworks).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from src.models import Framework

_DEFAULT_JURISDICTION_ORDER: tuple[Framework, ...] = (
    Framework.EU_AI_ACT,
    Framework.NIST_AI_RMF,
    Framework.NITI_PART1,
    Framework.NITI_PART2,
    Framework.CAC_ALGO,
    Framework.CAC_DEEP,
)


# Tier 1 of the domain model (P30D): scope tags an MVP domain inherits.
# Justification, not convenience — EU AI Act Annex III designates education and
# vocational training, and healthcare-adjacent uses, as high-risk areas, so a rule
# scoped to high-risk systems genuinely applies to an action in those domains.
# `general` is deliberately NOT inherited: it makes every education rule a healthcare
# rule too (education becomes a strict subset), which is why P30D chose high-risk only.
_DEFAULT_DOMAIN_INHERITANCE: dict[str, tuple[str, ...]] = {
    "education": ("high_risk_systems",),
    "healthcare": ("high_risk_systems",),
}


class PrecedencePolicy(StrEnum):
    most_restrictive_wins = "most_restrictive_wins"  # default — today's behaviour
    most_permissive = "most_permissive"
    jurisdiction_priority = "jurisdiction_priority"


# M3a-P30AF (AF-4, the supervisor's sheet B2/B12/B24) — what the agent checks against,
# stated with every decision: the Act as adopted, not whether its duties apply yet.
LEGAL_BASIS = (
    "Checked against Regulation (EU) 2024/1689 (the AI Act) as adopted, quoted from the "
    "frozen corpus. The dates from which its duties apply, including those amended by "
    "Regulation (EU) 2026/1744, are not checked: a duty cited here may not yet be "
    "enforceable."
)


class AgentConfig(BaseModel):
    """Immutable agent configuration. A bare `AgentConfig()` == historical defaults."""

    model_config = ConfigDict(frozen=True)

    active_frameworks: frozenset[Framework] | None = None  # None = all frameworks apply
    precedence_policy: PrecedencePolicy = PrecedencePolicy.most_restrictive_wins
    jurisdiction_order: tuple[Framework, ...] = _DEFAULT_JURISDICTION_ORDER
    # M3b-P35 (FR-GD-6): a classified intent below τ is held for review. The default is
    # the τ chosen from grouped-CV confidences (reproducibility/intent_threshold.json;
    # a test pins the two together). It acts only on Action.intent_confidence, so
    # structured intents are unaffected. None switches the threshold off.
    confidence_threshold: float | None = Field(default=0.60, ge=0.0, le=1.0)
    # P30D: {domain: scope tags it also matches}. Config-driven so M5's sensitivity
    # analysis can widen or narrow inheritance without a code change.
    domain_inheritance: dict[str, tuple[str, ...]] = Field(
        default_factory=lambda: dict(_DEFAULT_DOMAIN_INHERITANCE)
    )
    # P30E Part A: max rules an explanation prints (ranked most-restrictive-first).
    # The decision's full cited_rules list is never truncated — only the rendered
    # explanation is capped, with the true count carried in Explanation.total_cited.
    max_citations: int = Field(default=5, ge=1)
    # P30I: path to the tighten-only local-policy overlay (corpus/policy/local_overrides.json).
    # None = overlay OFF — zero behaviour change, the historical default. When set,
    # DecisionEngine loads the enabled overrides and applies them as a final,
    # most-restrictive-wins pass that can only raise strictness, never lower it.
    local_overrides_path: str | None = None

    def domains_for(self, domain: str) -> set[str]:
        """Return *domain* plus every scope tag it inherits."""
        return {domain, *self.domain_inheritance.get(domain, ())}
