"""Action-intent classifier: TF-IDF features, then a linear model (M3b-P33 baseline, P34 candidates).

TS §6 chose this model because it is deterministic and every weight can be read
back at a viva. The caller always knows the domain (``classify(text, domain)``),
so a prediction is restricted to that domain's intents: the out-of-domain columns
of ``predict_proba`` are zeroed and the rest renormalised. The renormalised top
probability is the confidence that P35's threshold reads.

Cross-validation is grouped by ``frame_id``. Sentences generated from one frame
differ only in their slot fillers, so a fold that trains and tests on the same
frame scores the model on sentences it has effectively seen (F1 near 0.99).
``StratifiedGroupKFold`` keeps every frame whole and spreads each intent's eleven
frames over the five folds.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Sequence
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from src.intent_data import IntentExample, load_seed
from src.taxonomy import TaxonomyLoader

Fold = tuple[np.ndarray, np.ndarray]

_MAX_ITER = 2000
_CALIBRATION_SPLITS = 5


class BaselineConfig(BaseModel):
    """One point of the P33 hyper-parameter grid."""

    model_config = ConfigDict(frozen=True)

    tokenizer: Literal["sklearn", "spacy"]
    ngram_max: int
    c: float


class ModelConfig(BaseModel):
    """One P34 candidate: word, character or word-and-character features, then LR or a linear SVM.

    Character n-grams (``char_wb``) are read inside word boundaries, so they reach
    word forms the template vocabulary never produced (plurals, abbreviations).
    """

    model_config = ConfigDict(frozen=True)

    features: Literal["word", "char", "union"]
    char_min: int = 2
    char_max: int = 5
    model: Literal["lr", "svm"] = "lr"
    c: float


AnyConfig = BaselineConfig | ModelConfig


class _SpacyTokenizer:
    """spaCy's rule tokeniser (``spacy.blank``: no trained model, so CI needs no download)."""

    def __init__(self) -> None:
        import spacy

        self._nlp = spacy.blank("en")

    def __call__(self, text: str) -> list[str]:
        return [t.text for t in self._nlp(text) if not (t.is_punct or t.is_space)]


def _char_vectorizer(char_min: int, char_max: int) -> TfidfVectorizer:
    return TfidfVectorizer(analyzer="char_wb", ngram_range=(char_min, char_max), sublinear_tf=True)


def _logistic(c: float) -> LogisticRegression:
    return LogisticRegression(C=c, solver="lbfgs", max_iter=_MAX_ITER)


def build_pipeline(config: AnyConfig, calibration_folds: Sequence[Fold] | None = None) -> Pipeline:
    """An unfitted TF-IDF -> classifier pipeline for *config*.

    An SVM has no probabilities of its own, so it is wrapped in sigmoid calibration
    over *calibration_folds* (grouped folds of the data it is about to be fitted on).
    """
    if isinstance(config, BaselineConfig):
        if config.tokenizer == "spacy":
            vectorizer = TfidfVectorizer(
                tokenizer=_SpacyTokenizer(),
                token_pattern=None,
                ngram_range=(1, config.ngram_max),
                sublinear_tf=True,
            )
        else:
            vectorizer = TfidfVectorizer(ngram_range=(1, config.ngram_max), sublinear_tf=True)
        return Pipeline([("tfidf", vectorizer), ("lr", _logistic(config.c))])

    features: Any
    if config.features == "word":
        features = TfidfVectorizer(sublinear_tf=True)
    elif config.features == "char":
        features = _char_vectorizer(config.char_min, config.char_max)
    else:
        features = FeatureUnion(
            [
                ("word", TfidfVectorizer(sublinear_tf=True)),
                ("char", _char_vectorizer(config.char_min, config.char_max)),
            ]
        )
    if config.model == "lr":
        return Pipeline([("tfidf", features), ("lr", _logistic(config.c))])
    if calibration_folds is None:
        raise ValueError("an SVM candidate needs calibration folds")
    svm = LinearSVC(C=config.c, random_state=load_seed("intent_svm"), max_iter=_MAX_ITER)
    calibrated = CalibratedClassifierCV(svm, method="sigmoid", cv=list(calibration_folds))
    return Pipeline([("tfidf", features), ("svm", calibrated)])


def fit(examples: Sequence[IntentExample], config: AnyConfig) -> Pipeline:
    """Fit *config* on labelled *examples* (an SVM is calibrated on grouped folds of them)."""
    folds = None
    if isinstance(config, ModelConfig) and config.model == "svm":
        folds = grouped_folds(examples, _CALIBRATION_SPLITS, load_seed("intent_cv"))
    pipeline = build_pipeline(config, folds)
    pipeline.fit([e.text for e in examples], [e.intent for e in examples])
    return pipeline


def predict_masked(
    pipeline: Pipeline,
    texts: Sequence[str],
    domains: Sequence[str],
    taxonomy: TaxonomyLoader | None = None,
) -> tuple[list[str], np.ndarray]:
    """Labels and confidences, each prediction restricted to its domain's intents.

    A domain the taxonomy does not know (``other``) is left unmasked.
    """
    classes, proba = _masked_proba(pipeline, texts, domains, taxonomy)
    top = proba.argmax(axis=1)
    return [classes[i] for i in top], proba[np.arange(len(top)), top]


def predict_masked_runner_up(
    pipeline: Pipeline,
    texts: Sequence[str],
    domains: Sequence[str],
    taxonomy: TaxonomyLoader | None = None,
) -> list[tuple[str, float] | None]:
    """The second-best intent within the domain and its probability (M3a-P30AF, AF-7).

    ``None`` when the domain has a single intent. Shown to a reviewer who must
    confirm a reading, so the alternative is concrete.
    """
    classes, proba = _masked_proba(pipeline, texts, domains, taxonomy)
    ranked = np.argsort(-proba, axis=1, kind="stable")
    out: list[tuple[str, float] | None] = []
    for row, order in enumerate(ranked):
        second = order[1] if len(order) > 1 else None
        if second is None or proba[row, second] <= 0.0:
            out.append(None)
        else:
            out.append((classes[second], float(proba[row, second])))
    return out


def _masked_proba(
    pipeline: Pipeline,
    texts: Sequence[str],
    domains: Sequence[str],
    taxonomy: TaxonomyLoader | None,
) -> tuple[list[str], np.ndarray]:
    tax = taxonomy or TaxonomyLoader()
    classes = [str(c) for c in pipeline.classes_]
    domain_of = {spec.intent: spec.domain for spec in tax.all_intents()}
    proba = np.asarray(pipeline.predict_proba(list(texts)), dtype=float)
    for domain in set(domains):
        column = np.array([domain_of.get(c) == domain for c in classes])
        if not column.any():
            continue
        rows = np.array([d == domain for d in domains])
        proba[np.ix_(rows, ~column)] = 0.0
    proba /= proba.sum(axis=1, keepdims=True)
    return classes, proba


def predict_unmasked(pipeline: Pipeline, texts: Sequence[str]) -> list[str]:
    """Labels over all intents, ignoring the domain (the mask ablation)."""
    return [str(label) for label in pipeline.predict(list(texts))]


def grouped_folds(examples: Sequence[IntentExample], n_splits: int, seed: int) -> list[Fold]:
    """Stratified-by-intent folds that never split a ``frame_id``."""
    y = [str(e.intent) for e in examples]
    groups = [e.frame_id for e in examples]
    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    folds = list(splitter.split(np.zeros(len(y)), y, groups))
    intents = set(y)
    for n, (_, test) in enumerate(folds):
        missing = intents - {y[i] for i in test}
        if missing:
            warnings.warn(f"fold {n} tests no {sorted(missing)}", UserWarning, stacklevel=2)
    return folds


def ungrouped_folds(examples: Sequence[IntentExample], n_splits: int, seed: int) -> list[Fold]:
    """Plain stratified folds: frames leak across folds. Kept only to show why grouping matters."""
    y = [e.intent for e in examples]
    splitter = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    return list(splitter.split(np.zeros(len(y)), y))


class CVResult(BaseModel):
    """Out-of-fold predictions and the macro-F1 of each fold."""

    model_config = ConfigDict(frozen=True)

    fold_macro_f1: list[float]
    y_true: list[str]
    y_pred: list[str]
    y_pred_unmasked: list[str]

    @property
    def mean(self) -> float:
        """Mean macro-F1 over the folds (the selection metric)."""
        return float(np.mean(self.fold_macro_f1))

    @property
    def std(self) -> float:
        """Standard deviation of the fold macro-F1."""
        return float(np.std(self.fold_macro_f1))


def cross_validate(
    examples: Sequence[IntentExample],
    config: AnyConfig,
    folds: Sequence[Fold],
    labels: Sequence[str],
    taxonomy: TaxonomyLoader | None = None,
) -> CVResult:
    """Fit and score *config* on each fold; predictions are domain-masked."""
    tax = taxonomy or TaxonomyLoader()
    y_true: list[str] = [""] * len(examples)
    y_pred: list[str] = [""] * len(examples)
    y_unmasked: list[str] = [""] * len(examples)
    scores: list[float] = []
    for train, test in folds:
        pipeline = fit([examples[i] for i in train], config)
        held = [examples[i] for i in test]
        predicted, _ = predict_masked(
            pipeline, [e.text for e in held], [e.domain for e in held], tax
        )
        unmasked = predict_unmasked(pipeline, [e.text for e in held])
        truth = [str(e.intent) for e in held]
        scores.append(macro_f1(truth, predicted, labels))
        for i, p, u, t in zip(test, predicted, unmasked, truth, strict=True):
            y_true[i], y_pred[i], y_unmasked[i] = t, p, u
    return CVResult(fold_macro_f1=scores, y_true=y_true, y_pred=y_pred, y_pred_unmasked=y_unmasked)


def out_of_fold(
    examples: Sequence[IntentExample],
    config: AnyConfig,
    folds: Sequence[Fold],
    taxonomy: TaxonomyLoader | None = None,
) -> tuple[list[str], np.ndarray]:
    """Domain-masked predictions and confidences for every example, each from the fold that held it out."""
    tax = taxonomy or TaxonomyLoader()
    predicted: list[str] = [""] * len(examples)
    confidence = np.zeros(len(examples))
    for train, test in folds:
        pipeline = fit([examples[i] for i in train], config)
        held = [examples[i] for i in test]
        labels, conf = predict_masked(
            pipeline, [e.text for e in held], [e.domain for e in held], tax
        )
        for i, label, c in zip(test, labels, conf, strict=True):
            predicted[i], confidence[i] = label, c
    return predicted, confidence


def macro_f1(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> float:
    """Macro-F1 over the *labels* present in *y_true*."""
    present = [label for label in labels if label in set(y_true)]
    return float(f1_score(y_true, y_pred, labels=present, average="macro", zero_division=0))


def score(y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str]) -> dict[str, Any]:
    """Per-intent P/R/F1, macro-F1, accuracy and the confusion matrix (rows = truth, in *labels* order)."""
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=list(labels), zero_division=0
    )
    return {
        "per_intent": {
            label: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, label in enumerate(labels)
        },
        "macro_f1": macro_f1(y_true, y_pred, labels),
        "accuracy": float(np.mean([t == p for t, p in zip(y_true, y_pred, strict=True)])),
        "confusion": confusion_matrix(y_true, y_pred, labels=list(labels)).tolist(),
    }


def bootstrap_macro_f1(
    y_true: Sequence[str], y_pred: Sequence[str], labels: Sequence[str], n: int, seed: int
) -> tuple[float, float]:
    """Percentile 95 % interval of macro-F1 over *n* resamples of the cases."""
    rng = np.random.default_rng(seed)
    truth, pred = np.asarray(y_true), np.asarray(y_pred)
    stats = []
    for _ in range(n):
        idx = rng.integers(0, len(truth), len(truth))
        stats.append(macro_f1(list(truth[idx]), list(pred[idx]), labels))
    low, high = np.percentile(stats, [2.5, 97.5])
    return float(low), float(high)


def at_threshold(
    y_true: Sequence[str], y_pred: Sequence[str], confidence: Sequence[float], tau: float
) -> dict[str, Any]:
    """What a threshold *tau* does: how much it accepts, how right that is, which errors it holds.

    ``selective_accuracy`` is the accuracy of the accepted predictions (confidence
    >= tau; None if none is accepted); ``errors_caught`` is the share of all
    errors that fall below tau and so go to a human.
    """
    conf = np.asarray(confidence, dtype=float)
    correct = np.array([t == p for t, p in zip(y_true, y_pred, strict=True)])
    accepted = conf >= tau
    errors = ~correct
    return {
        "tau": tau,
        "accepted": int(accepted.sum()),
        "coverage": float(accepted.mean()) if len(conf) else 0.0,
        "selective_accuracy": float(correct[accepted].mean()) if accepted.any() else None,
        "errors": int(errors.sum()),
        "errors_caught": int((errors & ~accepted).sum()),
        "errors_caught_share": (
            float((errors & ~accepted).sum() / errors.sum()) if errors.any() else None
        ),
    }


def reliability(
    y_true: Sequence[str], y_pred: Sequence[str], confidence: Sequence[float], bins: int = 10
) -> list[dict[str, Any]]:
    """Confidence binned into *bins* equal-width bins, with the accuracy in each (a reliability diagram)."""
    conf = np.asarray(confidence, dtype=float)
    correct = np.array([t == p for t, p in zip(y_true, y_pred, strict=True)])
    index = np.minimum((conf * bins).astype(int), bins - 1)
    out = []
    for b in range(bins):
        members = index == b
        out.append(
            {
                "low": b / bins,
                "high": (b + 1) / bins,
                "n": int(members.sum()),
                "mean_confidence": float(conf[members].mean()) if members.any() else None,
                "accuracy": float(correct[members].mean()) if members.any() else None,
            }
        )
    return out


def wilson_interval(successes: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """Wilson 95 % interval for a proportion (small samples: the scholar's 40)."""
    if n == 0:
        return 0.0, 1.0
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)
