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
