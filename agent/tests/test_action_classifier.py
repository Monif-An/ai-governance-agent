"""Tests for the free-text ActionClassifier (M3b-P36).

Most tests fit a small logistic-regression baseline on part of the training set,
so they cost well under a second. One module-scoped fit of the committed final
model checks that the classifier reproduces P35's recorded predictions.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.action_classifier import (
    COMPARISON_PATH,
    ActionClassifier,
    IntentPrediction,
    config_from_final,
    final_model_config,
)
from src.intent_data import HELDOUT_PATH, TRAIN_PATH, load_examples
from src.intent_model import BaselineConfig, ModelConfig
from src.taxonomy import TaxonomyLoader

_THRESHOLD_PATH = COMPARISON_PATH.parent / "intent_threshold.json"
# M3b-P38: the shipped classifier is fitted on grammar 1.2; its test-set figures live here.
_GRAMMAR_PATH = COMPARISON_PATH.parent / "intent_grammar.json"


@pytest.fixture(scope="module")
def taxonomy() -> TaxonomyLoader:
    return TaxonomyLoader()


@pytest.fixture(scope="module")
def small(taxonomy: TaxonomyLoader) -> ActionClassifier:
    examples = load_examples(TRAIN_PATH, taxonomy)[::5]
    return ActionClassifier(BaselineConfig(tokenizer="sklearn", ngram_max=1, c=10.0), examples)


@pytest.fixture(scope="module")
def final() -> ActionClassifier:
    return ActionClassifier()


def test_final_model_config_is_the_committed_choice() -> None:
    config = final_model_config()
    assert isinstance(config, ModelConfig)
    committed = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))["final_model"]
    assert config.model_dump() == {**config.model_dump(), **committed["config"]}


def test_config_from_final_reads_a_baseline() -> None:
    block = {"class": "BaselineConfig", "config": {"tokenizer": "sklearn", "ngram_max": 1, "c": 1}}
    assert config_from_final(block) == BaselineConfig(tokenizer="sklearn", ngram_max=1, c=1)


def test_classify_returns_a_masked_prediction(final: ActionClassifier) -> None:
    prediction = final.classify("override the final mark on assignment 3", "education")
    assert isinstance(prediction, IntentPrediction)
    assert prediction.intent == "grade_override"
    assert 0.0 < prediction.confidence <= 1.0
    assert prediction.domain_covered is True


@pytest.mark.parametrize("domain", ["education", "healthcare"])
def test_predictions_stay_in_the_domain(
    small: ActionClassifier, taxonomy: TaxonomyLoader, domain: str
) -> None:
    allowed = {spec.intent for spec in taxonomy.by_domain(domain)}
    for text in ["flag this patient record", "change the student's grade", "send a reminder"]:
        assert small.classify(text, domain).intent in allowed


def test_an_uncovered_domain_is_flagged(small: ActionClassifier) -> None:
    assert small.classify("book a table for two tonight", "other").domain_covered is False


@pytest.mark.parametrize("text", ["", "   \n"])
def test_empty_text_is_refused(small: ActionClassifier, text: str) -> None:
    with pytest.raises(ValueError, match="empty"):
        small.classify(text, "education")


def test_to_action_carries_the_classification(small: ActionClassifier) -> None:
    text = "override the final mark on assignment 3"
    action = small.to_action(
        text, "education", "teacher", "student", {"autonomy_level": "advisory"}
    )
    prediction = small.classify(text, "education")
    assert (action.intent, action.intent_confidence) == (prediction.intent, prediction.confidence)
    assert (action.actor, action.target, action.domain) == ("teacher", "student", "education")
    assert action.source_text == text
    assert action.payload == {"autonomy_level": "advisory"}


def test_to_action_without_payload(small: ActionClassifier) -> None:
    assert small.to_action("change the grade", "education", "teacher", "student").payload == {}


def test_final_classifier_reproduces_the_recorded_out_of_scope_predictions(
    final: ActionClassifier,
) -> None:
    committed = json.loads(_GRAMMAR_PATH.read_text(encoding="utf-8"))["out_of_scope"]["items"]
    texts = {e.id: e for e in load_examples(HELDOUT_PATH) if e.intent is None}
    assert len(committed) == len(texts) == 40
    for item in committed:
        example = texts[item["id"]]
        prediction = final.classify(example.text, example.domain)
        assert prediction.intent == item["predicted"]
        assert round(prediction.confidence, 4) == item["confidence"]


def test_final_classifier_reproduces_the_held_out_accuracy(final: ActionClassifier) -> None:
    examples = [e for e in load_examples(HELDOUT_PATH) if e.intent is not None]
    correct = sum(final.classify(e.text, e.domain).intent == e.intent for e in examples)
    heldout = json.loads(_GRAMMAR_PATH.read_text(encoding="utf-8"))["heldout"]
    assert (
        (correct, len(examples)) == (round(heldout["accuracy"] * heldout["n"]), 200) == (190, 200)
    )


def test_default_paths_exist() -> None:
    assert Path(COMPARISON_PATH).is_file() and _THRESHOLD_PATH.is_file() and _GRAMMAR_PATH.is_file()
