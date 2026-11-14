"""An action outside the covered domains is never approved by default (M3a-P30AG).

No rule could be checked for it, so it is held for a human with
``review_reason = "out_of_coverage"``; the floor only tightens (a block stays a block)
and the covered domains are untouched.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.models import OUT_OF_COVERAGE, Action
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
    "severity": "critical",
    "action_class": "mandate",
    "oversight_required": False,
    "affected_actors": ["provider"],
    "applicable_domains": ["general"],
    "ethical_principle": [],
}


def _engine(tmp_path: Path, rules: list[dict]) -> tuple[DecisionEngine, PolicyLoader]:
    p = tmp_path / "rules.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rules), encoding="utf-8")
    loader = PolicyLoader(rules_path=p)
    return DecisionEngine(RuleEngine(loader)), loader


@pytest.mark.parametrize("actor", ["provider", "deployer", "teacher"])
def test_no_rule_in_an_uncovered_domain_is_held(tmp_path: Path, actor: str) -> None:
    engine, loader = _engine(tmp_path, [_RULE])
    action = Action(intent="admission_screening", actor=actor, target="x", domain="finance")
    decision = engine.classify(action)
    assert str(decision.status) == "escalated"
    assert decision.review_reason == OUT_OF_COVERAGE
    assert decision.cited_rules == []
    assert "'finance' is outside the covered domains (education, healthcare)" in (
        decision.rationale
    )
    assert decision.rationale.count("outside the covered domains") == 1
    assert decision.rationale.endswith("Held for review: out of coverage.")
    explanation = ExplainerModule(loader).explain(decision, action)
    assert explanation.recommended_human_action == decision.recommended_human_action
    assert "'finance' is not covered by the agent" in str(decision.recommended_human_action)


def test_a_block_in_an_uncovered_domain_stays_a_block(tmp_path: Path) -> None:
    engine, _ = _engine(tmp_path, [{**_RULE, "obligation": "prohibited"}])
    decision = engine.classify(
        Action(intent="grade_override", actor="provider", target="x", domain="general")
    )
    assert str(decision.status) == "denied"
    assert decision.review_reason is None
    assert "'general' is outside the covered domains" in decision.rationale


def test_a_review_in_an_uncovered_domain_keeps_its_reason(tmp_path: Path) -> None:
    engine, _ = _engine(tmp_path, [{**_RULE, "severity": "high", "oversight_required": True}])
    decision = engine.classify(
        Action(intent="grade_override", actor="provider", target="x", domain="general")
    )
    assert str(decision.status) == "escalated"
    assert decision.review_reason is None


def test_covered_domains_are_untouched(tmp_path: Path) -> None:
    engine, _ = _engine(tmp_path, [{**_RULE, "applicable_domains": ["healthcare"]}])
    decision = engine.classify(
        Action(intent="grade_override", actor="provider", target="x", domain="education")
    )
    assert str(decision.status) == "approved"
    assert decision.review_reason is None
    assert "outside the covered domains" not in decision.rationale


def test_real_corpus_finance_case_is_held() -> None:
    engine = DecisionEngine(RuleEngine(PolicyLoader()))
    for intent in ("admission_screening", "eligibility_determination"):
        decision = engine.classify(
            Action(intent=intent, actor="deployer", target="applicant", domain="finance")
        )
        assert str(decision.status) == "escalated", intent
        assert decision.review_reason == OUT_OF_COVERAGE
