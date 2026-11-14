"""A free-text action read as a non-high-risk intent waits for a human (M3a-P30AF, AF-7).

The supervisor's conditions: only free text (a structured case keeps its reading); a
specific reason with the classifier's confidence and its nearest alternative; a review
reason of its own; the prohibitions first (a block stays a block).
"""

from __future__ import annotations

import numpy as np
import pytest

from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.intent_model import predict_masked_runner_up
from src.models import UNCONFIRMED_LOW_RISK_READING, Action, DecisionStatus
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine


@pytest.fixture(scope="module")
def engine() -> DecisionEngine:
    return DecisionEngine(RuleEngine(PolicyLoader()))


def _free_text(intent: str, domain: str, confidence: float, runner_up: str | None) -> Action:
    return Action(
        intent=intent,
        actor="deployer",
        target="x",
        domain=domain,
        intent_confidence=confidence,
        source_text="some free text",
        intent_runner_up=runner_up,
    )


@pytest.mark.parametrize(
    "intent, domain, runner_up",
    [
        # Since freeze 1.3 (M3a-P30AH) clinical documentation is the only action that is
        # not high-risk; content recommendation fails closed on its condition.
        ("clinical_documentation", "healthcare", "diagnostic_suggestion"),
        ("clinical_documentation", "healthcare", "treatment_recommendation"),
    ],
)
def test_a_free_text_low_risk_reading_is_held_with_a_specific_reason(
    engine: DecisionEngine, intent: str, domain: str, runner_up: str
) -> None:
    action = _free_text(intent, domain, 0.82, runner_up)
    d = engine.classify(action)
    assert d.status == DecisionStatus.escalated
    assert d.review_reason == UNCONFIRMED_LOW_RISK_READING
    assert d.recommended_human_action == (
        f"Read from free text as {intent} (not high-risk), confidence 0.82. Confirm it is "
        f"not a high-risk use. Nearest alternative reading: {runner_up}. Then approve or reject."
    )
    assert f"Read from free text as {intent} (not high-risk), confidence 0.82." in d.rationale
    # the explanation shows the same, concrete recommendation
    explanation = ExplainerModule(PolicyLoader()).explain(d, action)
    assert explanation.recommended_human_action == d.recommended_human_action


def test_without_a_runner_up_the_reason_omits_it(engine: DecisionEngine) -> None:
    d = engine.classify(_free_text("clinical_documentation", "healthcare", 0.9, None))
    assert d.review_reason == UNCONFIRMED_LOW_RISK_READING
    assert "Nearest alternative" not in (d.recommended_human_action or "")


def test_a_structured_case_keeps_its_reading(engine: DecisionEngine) -> None:
    for intent, domain in (("clinical_documentation", "healthcare"),):
        d = engine.classify(Action(intent=intent, actor="deployer", target="x", domain=domain))
        assert d.status == DecisionStatus.approved
        assert d.review_reason is None


def test_a_high_risk_reading_is_not_this_hold(engine: DecisionEngine) -> None:
    d = engine.classify(_free_text("grade_override", "education", 0.9, "attendance_decision"))
    assert d.status == DecisionStatus.escalated
    assert d.review_reason is None  # held because the law requires oversight


def test_a_prohibition_still_blocks(engine: DecisionEngine) -> None:
    d = engine.classify(
        _free_text("proctoring_flag", "education", 0.95, "plagiarism_classification")
    )
    assert d.status == DecisionStatus.denied
    assert d.review_reason is None


def test_below_the_threshold_the_low_confidence_reason_wins(engine: DecisionEngine) -> None:
    d = engine.classify(_free_text("clinical_documentation", "healthcare", 0.1, None))
    assert d.status == DecisionStatus.escalated
    assert d.review_reason == "low_confidence"


class _Pipeline:
    classes_ = np.array(["a", "b", "c"])

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        return np.array([[0.2, 0.7, 0.1]] * len(texts))


def test_the_runner_up_is_the_second_best_intent_in_the_domain() -> None:
    class _Tax:
        def all_intents(self) -> list:
            from types import SimpleNamespace

            return [SimpleNamespace(intent=c, domain="d") for c in ("a", "b", "c")]

    (second,) = predict_masked_runner_up(_Pipeline(), ["t"], ["d"], _Tax())  # type: ignore[arg-type]
    assert second is not None
    assert second[0] == "a" and second[1] == pytest.approx(0.2)
