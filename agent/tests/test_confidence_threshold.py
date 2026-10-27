"""Tests for the M3b-P35 confidence threshold (FR-GD-6, BR-5).

A classified intent below τ is held for review: approved becomes escalated with
review_reason "low_confidence"; escalated and denied keep their status. A
structured intent (intent_confidence None) and a threshold of None are no-ops,
and the local-policy overlay stays the last word.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from src.config import AgentConfig
from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.models import LOW_CONFIDENCE, Action, DecisionStatus
from src.overrides import strictness
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine

_RULE: dict = {
    "rule_id": "EU-14(1)-0045-R01",
    "clause_id": "EU-14(1)-0045",
    "framework": "EU_AI_ACT",
    "source_anchor": "EU-Art14(1)",
    "actor": "provider",
    "obligation": "mandatory",
    "action": "ensure human oversight",
    "condition": None,
    "sanction": None,
    "confidence": 1.0,
    "raw_sentence": "The provider shall ensure human oversight.",
    "category": "oversight",
    "severity": "high",
    "action_class": "mandate",
    "oversight_required": True,
    "affected_actors": ["provider"],
    "applicable_domains": ["general", "high_risk_systems"],
    "ethical_principle": ["human_oversight"],
}

# One rule per verdict the engine reaches with no confidence involved.
_VERDICT_RULES: dict[DecisionStatus, dict] = {
    DecisionStatus.approved: {
        "severity": "medium",
        "obligation": "recommended",
        "oversight_required": False,
    },
    DecisionStatus.escalated: {"severity": "high", "oversight_required": True},
    DecisionStatus.denied: {
        "severity": "critical",
        "obligation": "prohibited",
        "oversight_required": False,
    },
}


def _loader(tmp_path: Path, verdict: DecisionStatus) -> PolicyLoader:
    path = tmp_path / "rules.jsonl"
    path.write_text(json.dumps({**_RULE, **_VERDICT_RULES[verdict]}), encoding="utf-8")
    return PolicyLoader(rules_path=path)


def _engine(tmp_path: Path, verdict: DecisionStatus, **config: object) -> DecisionEngine:
    return DecisionEngine(RuleEngine(_loader(tmp_path, verdict)), AgentConfig(**config))


def _action(confidence: float | None) -> Action:
    return Action(
        intent="test_action",
        actor="provider",
        target="system",
        # A covered domain (P36 holds classified actions outside one); the rule's
        # `high_risk_systems` scope reaches education through domain inheritance.
        domain="education",
        intent_confidence=confidence,
    )


@pytest.mark.parametrize("verdict", list(_VERDICT_RULES))
@pytest.mark.parametrize("confidence", [0.2, 0.69, 0.7, 0.95, None])
def test_threshold_never_loosens(
    tmp_path: Path, verdict: DecisionStatus, confidence: float | None
) -> None:
    decision = _engine(tmp_path, verdict, confidence_threshold=0.7).classify(_action(confidence))
    assert strictness(decision.status) >= strictness(verdict)
    below = confidence is not None and confidence < 0.7
    expected = DecisionStatus.escalated if below and verdict == DecisionStatus.approved else verdict
    assert decision.status == expected


def test_below_threshold_safe_becomes_needs_review(tmp_path: Path) -> None:
    decision = _engine(tmp_path, DecisionStatus.approved, confidence_threshold=0.7).classify(
        _action(0.42)
    )
    assert decision.status == DecisionStatus.escalated
    assert decision.review_reason == LOW_CONFIDENCE
    assert "0.42" in decision.rationale and "0.70" in decision.rationale
    assert decision.recommended_human_action is not None
    assert "0.42" in decision.recommended_human_action
    assert decision.cited_rules == ["EU-14(1)-0045-R01"]


@pytest.mark.parametrize("verdict", [DecisionStatus.escalated, DecisionStatus.denied])
def test_held_or_blocked_keep_status_and_gain_a_note(
    tmp_path: Path, verdict: DecisionStatus
) -> None:
    baseline = _engine(tmp_path, verdict).classify(_action(None))
    decision = _engine(tmp_path, verdict, confidence_threshold=0.7).classify(_action(0.3))
    assert decision.status == verdict
    assert decision.review_reason is None
    assert decision.rationale.startswith(baseline.rationale)
    assert "below the threshold" in decision.rationale
    assert decision.recommended_human_action == baseline.recommended_human_action


@pytest.mark.parametrize("verdict", list(_VERDICT_RULES))
def test_structured_intent_and_unset_threshold_are_no_ops(
    tmp_path: Path, verdict: DecisionStatus
) -> None:
    reference = _engine(tmp_path, verdict, confidence_threshold=None).classify(_action(None))
    assert _engine(tmp_path, verdict, confidence_threshold=0.7).classify(_action(None)) == reference
    assert _engine(tmp_path, verdict).classify(_action(None)) == reference
    assert _engine(tmp_path, verdict, confidence_threshold=None).classify(_action(0.1)) == reference


def test_default_config_holds_a_low_confidence_classification(tmp_path: Path) -> None:
    assert _engine(tmp_path, DecisionStatus.approved).classify(_action(0.59)).review_reason == (
        LOW_CONFIDENCE
    )


def test_at_threshold_is_not_below(tmp_path: Path) -> None:
    decision = _engine(tmp_path, DecisionStatus.approved, confidence_threshold=0.7).classify(
        _action(0.7)
    )
    assert decision.status == DecisionStatus.approved
    assert decision.review_reason is None


def _overlay(tmp_path: Path, force: str) -> str:
    path = tmp_path / "ov.json"
    path.write_text(
        json.dumps(
            {
                "policy_version": "1.0.0",
                "overrides": [
                    {
                        "id": "school-1",
                        "match": {"intent": "test_action"},
                        "force": force,
                        "reason": "r",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return str(path)


def test_overlay_still_has_the_last_word(tmp_path: Path) -> None:
    engine = _engine(
        tmp_path,
        DecisionStatus.approved,
        confidence_threshold=0.7,
        local_overrides_path=_overlay(tmp_path, "denied"),
    )
    decision = engine.classify(_action(0.3))
    assert decision.status == DecisionStatus.denied
    assert decision.review_reason is None
    assert decision.cited_rules[-1] == "LOCAL-POLICY:school-1"


def test_overlay_at_the_same_level_keeps_the_low_confidence_reason(tmp_path: Path) -> None:
    engine = _engine(
        tmp_path,
        DecisionStatus.approved,
        confidence_threshold=0.7,
        local_overrides_path=_overlay(tmp_path, "escalated"),
    )
    decision = engine.classify(_action(0.3))
    assert decision.status == DecisionStatus.escalated
    assert decision.review_reason == LOW_CONFIDENCE


def test_explanation_names_low_confidence_not_the_rules(tmp_path: Path) -> None:
    loader = _loader(tmp_path, DecisionStatus.approved)
    engine = DecisionEngine(RuleEngine(loader), AgentConfig(confidence_threshold=0.7))
    explanation = ExplainerModule(loader).explain(engine.classify(_action(0.42)))
    assert explanation.summary.startswith("NEEDS REVIEW — the action's intent was classified")
    assert "mandate human oversight" not in explanation.summary
    assert explanation.recommended_human_action is not None
    assert "0.42" in explanation.recommended_human_action
    assert explanation.total_cited == 1


def test_rule_driven_review_keeps_its_explanation(tmp_path: Path) -> None:
    loader = _loader(tmp_path, DecisionStatus.escalated)
    engine = DecisionEngine(RuleEngine(loader), AgentConfig(confidence_threshold=0.7))
    explanation = ExplainerModule(loader).explain(engine.classify(_action(0.42)))
    assert "mandate human oversight" in explanation.summary


class _Records(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def test_audit_log_records_confidence_and_threshold(tmp_path: Path) -> None:
    handler = _Records()
    logger = logging.getLogger("src.decision_engine")
    level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        _engine(tmp_path, DecisionStatus.approved, confidence_threshold=0.7).classify(_action(0.42))
        _engine(tmp_path, DecisionStatus.approved, confidence_threshold=0.7).classify(_action(None))
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    low, structured = [r for r in handler.records if r.getMessage() == "governance_decision"]
    assert (low.intent_confidence, low.confidence_threshold) == (0.42, 0.7)
    assert low.below_threshold is True and low.review_reason == LOW_CONFIDENCE
    assert structured.intent_confidence is None and structured.below_threshold is False


def test_confidence_must_be_a_probability() -> None:
    with pytest.raises(ValueError):
        _action(1.2)
