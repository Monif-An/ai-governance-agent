"""Tests for AgentConfig / PrecedencePolicy (M3a-25B)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.config import AgentConfig, PrecedencePolicy
from src.models import Framework


def test_defaults_match_historical_behaviour():
    c = AgentConfig()
    assert c.active_frameworks is None
    assert c.precedence_policy == PrecedencePolicy.most_restrictive_wins
    assert c.jurisdiction_order[0] == Framework.EU_AI_ACT
    assert len(c.jurisdiction_order) == 6
    # M3b-P35: on by default (FR-GD-6); it acts only on classified intents, so the
    # historical structured behaviour is unchanged
    assert c.confidence_threshold == 0.60


def test_is_frozen():
    c = AgentConfig()
    with pytest.raises(ValidationError):
        c.precedence_policy = PrecedencePolicy.most_permissive  # type: ignore[misc]


def test_confidence_threshold_bounds():
    assert AgentConfig(confidence_threshold=0.6).confidence_threshold == 0.6
    for bad in (-0.1, 1.1):
        with pytest.raises(ValidationError):
            AgentConfig(confidence_threshold=bad)


def test_precedence_policy_values():
    assert {p.value for p in PrecedencePolicy} == {
        "most_restrictive_wins",
        "most_permissive",
        "jurisdiction_priority",
    }


def test_active_frameworks_accepts_subset():
    c = AgentConfig(active_frameworks=frozenset({Framework.EU_AI_ACT}))
    assert c.active_frameworks == frozenset({Framework.EU_AI_ACT})
