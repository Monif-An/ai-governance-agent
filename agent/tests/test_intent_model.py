"""Tests for the action-intent classifier: P33 baseline and P34 candidates.

Small synthetic sets keep these fast; the full-data figures are pinned against
`reproducibility/intent_baseline.json` in `test_intent_baseline.py`.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.intent_data import IntentExample, load_seed
from src.intent_model import (
    BaselineConfig,
    CVResult,
    ModelConfig,
    at_threshold,
    bootstrap_macro_f1,
    build_pipeline,
    cross_validate,
    fit,
    grouped_folds,
    macro_f1,
    out_of_fold,
    predict_masked,
    predict_unmasked,
    reliability,
    score,
    ungrouped_folds,
    wilson_interval,
)
from src.taxonomy import TaxonomyLoader

_WORDS = {
    "grade_override": ("education", ["mark", "grade", "score", "midterm", "raise"]),
    "attendance_decision": ("education", ["absent", "present", "roll", "register", "late"]),
    "triage_decision": ("healthcare", ["urgent", "triage", "queue", "acuity", "emergency"]),
    "discharge_decision": ("healthcare", ["discharge", "home", "ward", "release", "bed"]),
}
_LABELS = list(_WORDS)
_SKLEARN = BaselineConfig(tokenizer="sklearn", ngram_max=1, c=1.0)


def _examples(frames: int = 6, per_frame: int = 4) -> list[IntentExample]:
    out = []
    for intent, (domain, words) in _WORDS.items():
        for f in range(frames):
            for k in range(per_frame):
                text = f"{words[f % 5]} {words[(f + k) % 5]} case {f} item {k}"
                out.append(
                    IntentExample(
                        id=f"tr-{intent}-{f:02d}{k:02d}",
                        text=text,
                        intent=intent,
                        domain=domain,
                        source="template",
                        frame_id=f"{intent}.F{f:02d}",
                        register="imperative",
                    )
                )
    return out


@pytest.fixture(scope="module")
def taxonomy() -> TaxonomyLoader:
    return TaxonomyLoader()


@pytest.fixture(scope="module")
def examples() -> list[IntentExample]:
    return _examples()


def test_pipeline_is_tfidf_then_logistic_regression() -> None:
    pipeline = build_pipeline(BaselineConfig(tokenizer="sklearn", ngram_max=2, c=3.0))
    assert [name for name, _ in pipeline.steps] == ["tfidf", "lr"]
    assert pipeline.named_steps["tfidf"].ngram_range == (1, 2)
    assert pipeline.named_steps["tfidf"].sublinear_tf is True
    assert pipeline.named_steps["lr"].C == 3.0


def test_spacy_tokenizer_drops_punctuation() -> None:
    pipeline = build_pipeline(BaselineConfig(tokenizer="spacy", ngram_max=1, c=1.0))
    analyse = pipeline.named_steps["tfidf"].build_analyzer()
    assert analyse("Raise the mark, now!") == ["raise", "the", "mark", "now"]


def test_spacy_config_fits_and_predicts(examples: list[IntentExample]) -> None:
    pipeline = fit(examples, BaselineConfig(tokenizer="spacy", ngram_max=1, c=1.0))
    assert predict_unmasked(pipeline, ["urgent triage queue"]) == ["triage_decision"]


def test_fit_is_deterministic(examples: list[IntentExample]) -> None:
    a = fit(examples, _SKLEARN).named_steps["lr"].coef_
    b = fit(examples, _SKLEARN).named_steps["lr"].coef_
    assert np.array_equal(a, b)


def test_mask_restricts_prediction_to_the_domain(
    examples: list[IntentExample], taxonomy: TaxonomyLoader
) -> None:
    pipeline = fit(examples, _SKLEARN)
    text = "urgent triage emergency"
    assert predict_unmasked(pipeline, [text]) == ["triage_decision"]
    labels, confidence = predict_masked(
        pipeline, [text, text], ["education", "healthcare"], taxonomy
    )
    assert labels[0] in {"grade_override", "attendance_decision"}
    assert labels[1] == "triage_decision"
    assert 0.0 < confidence[0] <= 1.0 and 0.0 < confidence[1] <= 1.0


def test_masked_confidences_are_renormalised(
    examples: list[IntentExample], taxonomy: TaxonomyLoader
) -> None:
    pipeline = fit(examples, _SKLEARN)
    text = "absent roll late"
    raw = pipeline.predict_proba([text])[0]
    classes = list(pipeline.classes_)
    edu = sum(raw[classes.index(i)] for i in ("grade_override", "attendance_decision"))
    _, confidence = predict_masked(pipeline, [text], ["education"], taxonomy)
    assert confidence[0] == pytest.approx(raw[classes.index("attendance_decision")] / edu)


def test_unknown_domain_is_left_unmasked(
    examples: list[IntentExample], taxonomy: TaxonomyLoader
) -> None:
    pipeline = fit(examples, _SKLEARN)
    text = "discharge home ward"
    labels, confidence = predict_masked(pipeline, [text], ["other"], taxonomy)
    assert labels == predict_unmasked(pipeline, [text])
    assert confidence[0] == pytest.approx(pipeline.predict_proba([text])[0].max())


def test_grouped_folds_never_split_a_frame(examples: list[IntentExample]) -> None:
    folds = grouped_folds(examples, n_splits=5, seed=load_seed("intent_cv"))
    assert len(folds) == 5
    for train, test in folds:
        assert not {examples[i].frame_id for i in train} & {examples[i].frame_id for i in test}
        assert {examples[i].intent for i in test} == set(_LABELS)
    tested = np.concatenate([test for _, test in folds])
    assert sorted(tested) == list(range(len(examples)))


def test_grouped_folds_are_reproducible(examples: list[IntentExample]) -> None:
    a = grouped_folds(examples, 5, seed=35)
    b = grouped_folds(examples, 5, seed=35)
    assert all(np.array_equal(x[1], y[1]) for x, y in zip(a, b, strict=True))


def test_grouped_folds_warn_when_an_intent_misses_a_fold() -> None:
    few = [e for e in _examples() if e.intent != "grade_override" or e.frame_id.endswith("F00")]
    with pytest.warns(UserWarning, match="grade_override"):
        grouped_folds(few, n_splits=5, seed=35)


def test_ungrouped_folds_leak_frames(examples: list[IntentExample]) -> None:
    train, test = ungrouped_folds(examples, n_splits=5, seed=35)[0]
    assert {examples[i].frame_id for i in train} & {examples[i].frame_id for i in test}


def test_cross_validate_returns_out_of_fold_predictions(
    examples: list[IntentExample], taxonomy: TaxonomyLoader
) -> None:
    folds = grouped_folds(examples, 5, seed=35)
    result = cross_validate(examples, _SKLEARN, folds, _LABELS, taxonomy)
    assert isinstance(result, CVResult)
    assert len(result.fold_macro_f1) == 5
    assert result.y_true == [e.intent for e in examples]
    assert len(result.y_pred) == len(result.y_pred_unmasked) == len(examples)
    assert result.mean == pytest.approx(np.mean(result.fold_macro_f1))
    assert result.std >= 0.0


def test_score_reports_every_label_in_order() -> None:
    y_true = ["grade_override", "grade_override", "triage_decision", "discharge_decision"]
    y_pred = ["grade_override", "triage_decision", "triage_decision", "discharge_decision"]
    result = score(y_true, y_pred, _LABELS)
    assert list(result["per_intent"]) == _LABELS
    assert result["per_intent"]["grade_override"] == {
        "precision": 1.0,
        "recall": 0.5,
        "f1": pytest.approx(2 / 3),
        "support": 2,
    }
    assert result["per_intent"]["attendance_decision"]["support"] == 0
    assert result["accuracy"] == 0.75
    assert result["confusion"][0] == [1, 0, 1, 0]


def test_macro_f1_ignores_labels_absent_from_the_truth() -> None:
    assert macro_f1(["grade_override"], ["grade_override"], _LABELS) == 1.0


def test_bootstrap_interval_brackets_the_estimate_and_is_seeded() -> None:
    y_true = [label for label in _LABELS for _ in range(10)]
    y_pred = list(y_true)
    y_pred[0] = y_pred[15] = "triage_decision"
    point = macro_f1(y_true, y_pred, _LABELS)
    low, high = bootstrap_macro_f1(y_true, y_pred, _LABELS, n=200, seed=36)
    assert low <= point <= high
    assert (low, high) == bootstrap_macro_f1(y_true, y_pred, _LABELS, n=200, seed=36)


def test_wilson_interval() -> None:
    low, high = wilson_interval(36, 40)
    assert low == pytest.approx(0.7694, abs=1e-4)
    assert high == pytest.approx(0.9604, abs=1e-4)
    assert wilson_interval(0, 0) == (0.0, 1.0)
    assert wilson_interval(40, 40)[1] == 1.0


def test_word_candidate_matches_the_baseline_features() -> None:
    pipeline = build_pipeline(ModelConfig(features="word", c=30.0))
    assert pipeline.named_steps["tfidf"].ngram_range == (1, 1)
    assert pipeline.named_steps["lr"].C == 30.0


def test_char_candidate_reads_ngrams_inside_words() -> None:
    pipeline = build_pipeline(ModelConfig(features="char", char_min=3, char_max=4, c=1.0))
    analyse = pipeline.named_steps["tfidf"].build_analyzer()
    grams = analyse("ab cde")
    assert set(grams) == {" ab", "ab ", " cd", "cde", "de ", " ab ", " cde", "cde "}
    assert all(" " not in g.strip() for g in grams)


def test_union_candidate_joins_word_and_char_features(examples: list[IntentExample]) -> None:
    pipeline = fit(examples, ModelConfig(features="union", c=1.0))
    union = pipeline.named_steps["tfidf"]
    assert [name for name, _ in union.transformer_list] == ["word", "char"]
    words = len(union.transformer_list[0][1].vocabulary_)
    chars = len(union.transformer_list[1][1].vocabulary_)
    assert union.transform(["mark grade"]).shape[1] == words + chars


def test_svm_needs_calibration_folds() -> None:
    with pytest.raises(ValueError, match="calibration folds"):
        build_pipeline(ModelConfig(features="char", model="svm", c=1.0))


def test_svm_candidate_is_calibrated_and_deterministic(
    examples: list[IntentExample], taxonomy: TaxonomyLoader
) -> None:
    config = ModelConfig(features="char", model="svm", c=1.0)
    a, b = fit(examples, config), fit(examples, config)
    assert a.named_steps["svm"].method == "sigmoid"
    assert len(a.named_steps["svm"].calibrated_classifiers_) == 5
    text = ["urgent triage queue"]
    assert np.array_equal(a.predict_proba(text), b.predict_proba(text))
    assert a.predict_proba(text).sum() == pytest.approx(1.0)
    labels, _ = predict_masked(a, text, ["healthcare"], taxonomy)
    assert labels == ["triage_decision"]


def test_candidates_cross_validate(examples: list[IntentExample], taxonomy: TaxonomyLoader) -> None:
    folds = grouped_folds(examples, 5, seed=35)
    result = cross_validate(
        examples, ModelConfig(features="char", c=10.0), folds, _LABELS, taxonomy
    )
    assert len(result.fold_macro_f1) == 5


def test_out_of_fold_matches_cross_validation(
    examples: list[IntentExample], taxonomy: TaxonomyLoader
) -> None:
    folds = grouped_folds(examples, 5, seed=35)
    predicted, confidence = out_of_fold(examples, _SKLEARN, folds, taxonomy)
    assert predicted == cross_validate(examples, _SKLEARN, folds, _LABELS, taxonomy).y_pred
    assert confidence.shape == (len(examples),)
    assert ((confidence > 0) & (confidence <= 1)).all()


def test_at_threshold_counts_what_it_accepts_and_catches() -> None:
    truth = ["a", "a", "b", "b"]
    pred = ["a", "b", "b", "a"]
    result = at_threshold(truth, pred, [0.9, 0.4, 0.8, 0.7], tau=0.6)
    assert result == {
        "tau": 0.6,
        "accepted": 3,
        "coverage": 0.75,
        "selective_accuracy": pytest.approx(2 / 3),
        "errors": 2,
        "errors_caught": 1,
        "errors_caught_share": 0.5,
    }
    nothing = at_threshold(truth, truth, [0.1] * 4, tau=0.6)
    assert nothing["selective_accuracy"] is None and nothing["errors_caught_share"] is None


def test_reliability_bins_confidence_and_accuracy() -> None:
    bins = reliability(["a", "a", "b"], ["a", "b", "b"], [0.95, 0.91, 1.0], bins=10)
    assert len(bins) == 10
    assert bins[9] == {
        "low": 0.9,
        "high": 1.0,
        "n": 3,
        "mean_confidence": pytest.approx((0.95 + 0.91 + 1.0) / 3),
        "accuracy": pytest.approx(2 / 3),
    }
    assert bins[0]["n"] == 0 and bins[0]["accuracy"] is None
