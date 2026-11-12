"""Free-text action classifier: text and domain to an intent and its confidence (M3b-P36).

FR-GD-1 accepts free text plus optional structured fields. ``ActionClassifier``
predicts the intent from the text, restricted to the domain's intents (P33 mask),
and builds the ``Action`` the decision engine reads: ``intent_confidence`` feeds
the τ check (P35) and the out-of-coverage check (P36), ``source_text`` the audit log.

The default model is the one P34 fixed in ``reproducibility/intent_comparison.json``,
fitted on ``SHIPPED_TRAIN_PATH`` when the classifier is constructed (about 7 s;
one prediction about 14 ms). No model file is kept: a pickle is tied to the sklearn
version and cannot be rebuilt byte-for-byte, while the fit is deterministic.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict
from sklearn.pipeline import Pipeline

from src.intent_data import TRAIN_PATH, IntentExample, load_examples
from src.intent_model import (
    AnyConfig,
    BaselineConfig,
    ModelConfig,
    fit,
    predict_masked,
    predict_masked_runner_up,
)
from src.intents import covered_domains
from src.models import Action
from src.taxonomy import TaxonomyLoader

_PKG_ROOT = Path(__file__).parent.parent
COMPARISON_PATH = _PKG_ROOT / "reproducibility" / "intent_comparison.json"
# M3b-P38: the training set the product is fitted on. Grammar 1.2 was adopted by the
# P38 rule (grouped-CV macro-F1 0.9711 -> 0.9846, reproducibility/intent_grammar.json);
# P33-P37's results stay on the archived grammar 1.1 copy.
SHIPPED_TRAIN_PATH = TRAIN_PATH


def config_from_final(final: dict[str, Any]) -> AnyConfig:
    """The model config a ``final_model`` block of ``intent_comparison.json`` names."""
    cls = ModelConfig if final["class"] == "ModelConfig" else BaselineConfig
    return cls(**final["config"])


def final_model_config(path: Path | None = None) -> AnyConfig:
    """The model P34 fixed (``intent_comparison.json`` → ``final_model``)."""
    comparison = json.loads((path or COMPARISON_PATH).read_text(encoding="utf-8"))
    return config_from_final(comparison["final_model"])


class IntentPrediction(BaseModel):
    """The classifier's reading of one text."""

    model_config = ConfigDict(frozen=True)

    intent: str
    # The renormalised top probability over the domain's intents (P33 mask).
    confidence: float
    # False when the taxonomy has no intents for the domain: the label is then
    # unmasked over all intents and cannot be right (P36 out-of-coverage review).
    domain_covered: bool
    # M3a-P30AF (AF-7): the second-best intent within the domain, shown to a reviewer
    # who must confirm a not-high-risk reading; None when the domain has one intent.
    runner_up: str | None = None


class ActionClassifier:
    """Classify free text into an action intent and build the ``Action`` from it."""

    def __init__(
        self,
        config: AnyConfig | None = None,
        examples: Sequence[IntentExample] | None = None,
        taxonomy: TaxonomyLoader | None = None,
    ) -> None:
        self._taxonomy = taxonomy or TaxonomyLoader()
        training = (
            examples if examples is not None else load_examples(SHIPPED_TRAIN_PATH, self._taxonomy)
        )
        self._pipeline: Pipeline = fit(training, config or final_model_config())

    def classify(self, text: str, domain: str) -> IntentPrediction:
        """Predict the intent of *text* among *domain*'s intents."""
        if not text.strip():
            raise ValueError("text to classify is empty")
        labels, confidences = predict_masked(self._pipeline, [text], [domain], self._taxonomy)
        (second,) = predict_masked_runner_up(self._pipeline, [text], [domain], self._taxonomy)
        return IntentPrediction(
            intent=labels[0],
            confidence=float(confidences[0]),
            domain_covered=domain in covered_domains(),
            runner_up=second[0] if second else None,
        )

    def to_action(
        self,
        text: str,
        domain: str,
        actor: str,
        target: str,
        payload: dict[str, Any] | None = None,
    ) -> Action:
        """The ``Action`` for *text*: the classified intent, its confidence and the text."""
        prediction = self.classify(text, domain)
        return Action(
            intent=prediction.intent,
            actor=actor,
            target=target,
            domain=domain,
            payload=dict(payload or {}),
            intent_confidence=prediction.confidence,
            source_text=text,
            intent_runner_up=prediction.runner_up,
        )
