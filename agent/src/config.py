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


class PrecedencePolicy(StrEnum):
    most_restrictive_wins = "most_restrictive_wins"  # default — today's behaviour
    most_permissive = "most_permissive"
    jurisdiction_priority = "jurisdiction_priority"


class AgentConfig(BaseModel):
    """Immutable agent configuration. A bare `AgentConfig()` == historical defaults."""

    model_config = ConfigDict(frozen=True)

    active_frameworks: frozenset[Framework] | None = None  # None = all frameworks apply
    precedence_policy: PrecedencePolicy = PrecedencePolicy.most_restrictive_wins
    jurisdiction_order: tuple[Framework, ...] = _DEFAULT_JURISDICTION_ORDER
    # Consumed at M3b-P35 (below τ → downgrade to Needs Review); carried here for forward-compat.
    confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
