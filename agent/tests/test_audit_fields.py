"""The audit-log records carry what M4's audit mapping (44A) reads (M3a-P30Z)."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.models import Action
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


class _Capture(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def audit() -> Iterator[_Capture]:
    """Capture the engine's and explainer's audit records (they do not propagate)."""
    capture = _Capture()
    loggers = [logging.getLogger(n) for n in ("src.decision_engine", "src.explainer")]
    levels = [lg.level for lg in loggers]
    for lg in loggers:
        lg.addHandler(capture)
        lg.setLevel(logging.INFO)
    yield capture
    for lg, level in zip(loggers, levels, strict=True):
        lg.removeHandler(capture)
        lg.setLevel(level)


def _loader(tmp_path: Path, rules: list[dict]) -> PolicyLoader:
    p = tmp_path / "rules.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rules), encoding="utf-8")
    return PolicyLoader(rules_path=p)


def _record(audit: _Capture, message: str) -> logging.LogRecord:
    return next(r for r in audit.records if r.getMessage() == message)


def test_both_records_carry_the_public_label(tmp_path: Path, audit: _Capture) -> None:
    loader = _loader(tmp_path, [_RULE])
    decision = DecisionEngine(RuleEngine(loader)).classify(
        Action(intent="grade_override", actor="provider", target="student", domain="general")
    )
    ExplainerModule(loader).explain(decision)
    assert _record(audit, "governance_decision").status == "denied"
    assert _record(audit, "governance_decision").status_label == "Blocked"
    assert _record(audit, "governance_explanation").status_label == "Blocked"


# P30Z (G-08, FR-GD-7): the three `coverage` values
@pytest.mark.parametrize(
    ("rule_domains", "domain", "expected"),
    [
        (["education"], "education", "covered"),
        (["healthcare"], "education", "no_rule_coverage"),
        (["general"], "finance", "out_of_coverage"),
    ],
)
def test_coverage_says_why_a_decision_has_or_lacks_rules(
    tmp_path: Path, audit: _Capture, rule_domains: list[str], domain: str, expected: str
) -> None:
    loader = _loader(tmp_path, [{**_RULE, "applicable_domains": rule_domains}])
    DecisionEngine(RuleEngine(loader)).classify(
        Action(intent="grade_override", actor="provider", target="student", domain=domain)
    )
    assert _record(audit, "governance_decision").coverage == expected


def test_an_uncovered_domain_is_held_and_says_so(tmp_path: Path) -> None:
    # FR-GD-7 as amended in M3a-P30AG: no rule could be checked, so the action is never
    # approved by default; it goes to a human (it was Safe with a note before).
    loader = _loader(tmp_path, [_RULE])
    decision = DecisionEngine(RuleEngine(loader)).classify(
        Action(intent="grade_override", actor="provider", target="x", domain="finance")
    )
    assert str(decision.status) == "escalated"
    assert decision.review_reason == "out_of_coverage"
    assert "'finance' is outside the covered domains (education, healthcare)" in (
        decision.rationale
    )


def test_a_classified_uncovered_action_names_its_domain_once(
    tmp_path: Path, audit: _Capture
) -> None:
    # P36's floor explains a classified action's domain; G-08's note is for structured ones
    loader = _loader(tmp_path, [_RULE])
    decision = DecisionEngine(RuleEngine(loader)).classify(
        Action(
            intent="grade_override",
            actor="provider",
            target="x",
            domain="finance",
            intent_confidence=0.9,
        )
    )
    assert decision.rationale.count("'finance' is outside") == 1
    assert _record(audit, "governance_decision").coverage == "out_of_coverage"
