"""Tests for the M3b-P36 out-of-coverage review (BR-5).

A classified intent (intent_confidence set) whose domain has no intents in the
taxonomy is held for review: approved becomes escalated with review_reason
"out_of_coverage"; escalated and denied keep their status. Since M3a-P30AG a
structured intent in the same domain is held too, with its own note; τ only adds its
note, and the local-policy overlay stays the last word.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from src.config import AgentConfig
from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.intents import covered_domains
from src.models import OUT_OF_COVERAGE, Action, DecisionStatus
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
    "applicable_domains": ["general"],
    "ethical_principle": ["human_oversight"],
}

# One rule per verdict the engine reaches for domain `general` with no confidence.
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


def _action(confidence: float | None, domain: str = "general") -> Action:
    return Action(
        intent="test_action",
        actor="provider",
        target="system",
        domain=domain,
        intent_confidence=confidence,
    )


def test_covered_domains_are_the_taxonomy_domains() -> None:
    assert covered_domains() == ("education", "healthcare")


@pytest.mark.parametrize("verdict", list(_VERDICT_RULES))
@pytest.mark.parametrize("confidence", [0.3, 0.98, None])
def test_out_of_coverage_never_loosens(
    tmp_path: Path, verdict: DecisionStatus, confidence: float | None
) -> None:
    decision = _engine(tmp_path, verdict).classify(_action(confidence))
    assert strictness(decision.status) >= strictness(verdict)
    # M3a-P30AG: structured or classified, an uncovered domain is never approved.
    expected = DecisionStatus.escalated if verdict == DecisionStatus.approved else verdict
    assert decision.status == expected


def test_a_confident_classification_with_no_rules_is_held(tmp_path: Path) -> None:
    # The P35 probe: domain `other`, nothing matches, confidence 0.98 -> was approved.
    decision = _engine(tmp_path, DecisionStatus.approved).classify(_action(0.98, "other"))
    assert decision.status == DecisionStatus.escalated
    assert decision.review_reason == OUT_OF_COVERAGE
    assert decision.cited_rules == []
    assert "'other'" in decision.rationale
    assert decision.recommended_human_action is not None
    assert "'other'" in decision.recommended_human_action


def test_a_structured_action_outside_coverage_is_held_too(tmp_path: Path) -> None:
    # M3a-P30AG: it was approved (FR-GD-7 as decided in P30AA); no rule could be checked.
    decision = _engine(tmp_path, DecisionStatus.approved).classify(_action(None, "other"))
    assert decision.status == DecisionStatus.escalated
    assert decision.review_reason == OUT_OF_COVERAGE
    assert "'other' is outside the covered domains" in decision.rationale
    assert "intent classifier" not in decision.rationale


@pytest.mark.parametrize("domain", ["education", "healthcare"])
def test_a_covered_domain_is_not_held(tmp_path: Path, domain: str) -> None:
    decision = _engine(tmp_path, DecisionStatus.approved).classify(_action(0.98, domain))
    assert decision.review_reason is None


@pytest.mark.parametrize("verdict", [DecisionStatus.escalated, DecisionStatus.denied])
def test_held_or_blocked_keep_status_and_gain_a_note(
    tmp_path: Path, verdict: DecisionStatus
) -> None:
    baseline = _engine(tmp_path, verdict).classify(_action(None))
    decision = _engine(tmp_path, verdict).classify(_action(0.98))
    assert decision.status == verdict
    assert decision.review_reason is None
    # The structured baseline carries the agent's own coverage note (M3a-P30AG).
    rules_only = baseline.rationale.split(" The domain 'general' is outside")[0]
    assert decision.rationale.startswith(rules_only)
    assert "outside the domains the intent classifier covers" in decision.rationale
    assert decision.recommended_human_action == baseline.recommended_human_action


def test_below_tau_keeps_the_out_of_coverage_reason(tmp_path: Path) -> None:
    decision = _engine(tmp_path, DecisionStatus.approved).classify(_action(0.3))
    assert decision.status == DecisionStatus.escalated
    assert decision.review_reason == OUT_OF_COVERAGE
    assert "outside the domains" in decision.rationale
    assert "below the threshold" in decision.rationale


def test_overlay_still_has_the_last_word(tmp_path: Path) -> None:
    path = tmp_path / "ov.json"
    path.write_text(
        json.dumps(
            {
                "policy_version": "1.0.0",
                "overrides": [
                    {
                        "id": "org-1",
                        "match": {"intent": "test_action"},
                        "force": "denied",
                        "reason": "r",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    engine = _engine(tmp_path, DecisionStatus.approved, local_overrides_path=str(path))
    decision = engine.classify(_action(0.98))
    assert decision.status == DecisionStatus.denied
    assert decision.cited_rules[-1] == "LOCAL-POLICY:org-1"


def test_explanation_names_the_coverage_not_the_rules(tmp_path: Path) -> None:
    loader = _loader(tmp_path, DecisionStatus.approved)
    engine = DecisionEngine(RuleEngine(loader), AgentConfig())
    explanation = ExplainerModule(loader).explain(engine.classify(_action(0.98)))
    assert explanation.summary.startswith("NEEDS REVIEW — the action's domain is outside")
    assert "education, healthcare" in explanation.summary
    assert explanation.recommended_human_action is not None
    assert "'general'" in explanation.recommended_human_action


class _Records(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def test_audit_log_records_the_coverage_check(tmp_path: Path) -> None:
    handler = _Records()
    logger = logging.getLogger("src.decision_engine")
    level = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        classified = _action(0.98).model_copy(update={"source_text": "book a table"})
        _engine(tmp_path, DecisionStatus.approved).classify(classified)
        _engine(tmp_path, DecisionStatus.approved).classify(_action(None))
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    held, structured = [r for r in handler.records if r.getMessage() == "governance_decision"]
    assert held.out_of_coverage is True and held.review_reason == OUT_OF_COVERAGE
    assert held.source_text == "book a table"
    assert structured.out_of_coverage is True and structured.source_text is None
    assert structured.review_reason == OUT_OF_COVERAGE
