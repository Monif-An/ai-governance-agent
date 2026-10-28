"""Select and score the baseline action-intent classifier (M3b-P33).

Three stages, run in this order and committed in between:

    python scripts/eval_intent_baseline.py --select     # grouped CV only; held-out untouched
    git commit                                          # target + selection fixed in git
    python scripts/eval_intent_baseline.py --evaluate   # held-out 200 and scholar 40, once
    python scripts/eval_intent_baseline.py --check      # recompute everything, diff the JSON

``--select`` writes the pre-registered target, the protocol, the grouped-CV score
of every grid point and the selected configuration, with ``heldout`` and
``scholar`` left null; it never opens a test file. ``--evaluate`` refuses to run
until that file is committed, fits the selected configuration on the whole
training set and fills only the two test blocks. Results go to
``reproducibility/intent_baseline.json``; the thesis quotes it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections.abc import Sequence
from itertools import product
from pathlib import Path
from typing import Any

from sklearn.pipeline import Pipeline

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    MANIFEST_1_1_PATH,
    SCHOLAR_PATH,
    TRAIN_1_1_PATH,
    IntentExample,
    Source,
    load_examples,
    load_seed,
)
from src.intent_model import (  # noqa: E402
    BaselineConfig,
    bootstrap_macro_f1,
    cross_validate,
    fit,
    grouped_folds,
    macro_f1,
    predict_masked,
    score,
    ungrouped_folds,
    wilson_interval,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

RESULT_PATH = Path(__file__).resolve().parent.parent / "reproducibility" / "intent_baseline.json"

# Pre-registered in point33_plan.md (M-1) and committed before any held-out score existed.
TARGET_MACRO_F1 = 0.80
TARGET_PER_INTENT_F1 = 0.60

N_SPLITS = 5
TOKENIZERS = ("sklearn", "spacy")
NGRAM_MAX = (1, 2)
C_VALUES = (0.3, 1.0, 3.0, 10.0)
# spaCy's tokeniser must earn its extra dependency on the import path (M-4)
SPACY_MARGIN = 0.01
BOOTSTRAP_RESAMPLES = 1000
DIGITS = 4


def _rounded(value: Any) -> Any:
    if isinstance(value, float):
        return round(value, DIGITS)
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_rounded(v) for v in value]
    return value


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _grid() -> list[BaselineConfig]:
    return [
        BaselineConfig(tokenizer=t, ngram_max=n, c=c)
        for t, n, c in product(TOKENIZERS, NGRAM_MAX, C_VALUES)
    ]


def choose(scored: Sequence[tuple[BaselineConfig, float]]) -> BaselineConfig:
    """Highest mean grouped-CV macro-F1; ties go to fewer n-grams, then smaller C.

    spaCy is chosen only if its best beats sklearn's best by ``SPACY_MARGIN``.
    """

    def best(tokenizer: str) -> tuple[BaselineConfig, float]:
        candidates = [(c, s) for c, s in scored if c.tokenizer == tokenizer]
        return min(candidates, key=lambda cs: (-round(cs[1], DIGITS), cs[0].ngram_max, cs[0].c))

    sk, sp = best("sklearn"), best("spacy")
    return sp[0] if sp[1] >= sk[1] + SPACY_MARGIN else sk[0]


def _cv_block(
    train: list[IntentExample], labels: list[str], taxonomy: TaxonomyLoader
) -> dict[str, Any]:
    seed = load_seed("intent_cv")
    folds = grouped_folds(train, N_SPLITS, seed)
    results = {config: cross_validate(train, config, folds, labels, taxonomy) for config in _grid()}
    selected = choose([(c, r.mean) for c, r in results.items()])
    winner = results[selected]

    leaky = cross_validate(
        train, selected, ungrouped_folds(train, N_SPLITS, seed), labels, taxonomy
    )
    domain_of = {spec.intent: spec.domain for spec in taxonomy.all_intents()}
    unmasked_errors = [
        (t, u) for t, u in zip(winner.y_true, winner.y_pred_unmasked, strict=True) if t != u
    ]
    masked_errors = sum(t != p for t, p in zip(winner.y_true, winner.y_pred, strict=True))

    return {
        "grid": [
            {
                **config.model_dump(),
                "cv_macro_f1_mean": result.mean,
                "cv_macro_f1_std": result.std,
                "fold_macro_f1": result.fold_macro_f1,
            }
            for config, result in results.items()
        ],
        "selected": selected.model_dump(),
        "cv": {
            **score(winner.y_true, winner.y_pred, labels),
            "fold_macro_f1": winner.fold_macro_f1,
            "macro_f1_mean": winner.mean,
            "macro_f1_std": winner.std,
            "ungrouped_macro_f1_mean": leaky.mean,
            "mask_ablation": {
                "errors_masked": masked_errors,
                "errors_unmasked": len(unmasked_errors),
                "unmasked_errors_across_domains": sum(
                    domain_of[t] != domain_of[u] for t, u in unmasked_errors
                ),
            },
        },
    }


def select() -> dict[str, Any]:
    """The pre-registered target, the protocol and the grouped-CV selection (no test data)."""
    taxonomy = TaxonomyLoader()
    labels = taxonomy.labels()
    train = load_examples(TRAIN_1_1_PATH, taxonomy)
    manifest = json.loads(MANIFEST_1_1_PATH.read_text(encoding="utf-8"))
    return _rounded(
        {
            "description": (
                "M3b-P33 baseline action-intent classifier: TF-IDF + logistic regression. "
                "Regenerate with scripts/eval_intent_baseline.py; the thesis quotes this file."
            ),
            "target": {
                "heldout_macro_f1_min": TARGET_MACRO_F1,
                "heldout_per_intent_f1_min": TARGET_PER_INTENT_F1,
                "gate": "point estimate on the 200 in-scope held-out, domain-masked model",
                "scholar": "reported separately, no gate",
            },
            "protocol": {
                "cv": "StratifiedGroupKFold, groups = frame_id, strata = intent",
                "n_splits": N_SPLITS,
                "cv_seed": {"name": "intent_cv", "value": load_seed("intent_cv")},
                "bootstrap_seed": {
                    "name": "intent_bootstrap",
                    "value": load_seed("intent_bootstrap"),
                },
                "bootstrap_resamples": BOOTSTRAP_RESAMPLES,
                "selection": (
                    "highest mean grouped-CV macro-F1; ties to fewer n-grams then smaller C; "
                    f"spaCy only if it beats sklearn by {SPACY_MARGIN}"
                ),
                "domain": "predictions masked to the given domain's intents",
                "fixed": {"lowercase": True, "sublinear_tf": True, "solver": "lbfgs"},
            },
            "data": {
                "train_sha256": _sha256(TRAIN_1_1_PATH),
                "grammar_version": manifest["grammar_version"],
                "taxonomy_version": manifest["taxonomy_version"],
                "test_files_sha256": manifest["decontaminated_against"],
            },
            "labels": labels,
            **_cv_block(train, labels, taxonomy),
            "heldout": None,
            "scholar": None,
        }
    )


def _errors(examples: list[IntentExample], predicted: list[str], confidence: Any) -> list[Any]:
    return [
        {"id": e.id, "intent": e.intent, "predicted": p, "confidence": float(c)}
        for e, p, c in zip(examples, predicted, confidence, strict=True)
        if e.intent != p
    ]


def evaluate(selection: dict[str, Any]) -> dict[str, Any]:
    """Score the committed selection once on the held-out 200 and the scholar's 40."""
    taxonomy = TaxonomyLoader()
    config = BaselineConfig(**selection["selected"])
    pipeline = fit(load_examples(TRAIN_1_1_PATH, taxonomy), config)
    return score_test_sets(pipeline, selection["labels"], taxonomy)


def score_test_sets(
    pipeline: Pipeline, labels: list[str], taxonomy: TaxonomyLoader
) -> dict[str, Any]:
    """The held-out and scholar blocks for a fitted *pipeline*, judged against the P33 target."""
    heldout = [e for e in load_examples(HELDOUT_PATH, taxonomy) if e.source == Source.heldout]
    predicted, confidence = predict_masked(
        pipeline, [e.text for e in heldout], [e.domain for e in heldout], taxonomy
    )
    truth = [str(e.intent) for e in heldout]
    metrics = score(truth, predicted, labels)
    below = sorted(
        label
        for label, m in metrics["per_intent"].items()
        if round(m["f1"], DIGITS) < TARGET_PER_INTENT_F1
    )
    passed = round(metrics["macro_f1"], DIGITS) >= TARGET_MACRO_F1 and not below
    low, high = bootstrap_macro_f1(
        truth, predicted, labels, BOOTSTRAP_RESAMPLES, load_seed("intent_bootstrap")
    )

    scholar = load_examples(SCHOLAR_PATH, taxonomy)
    s_pred, s_conf = predict_masked(
        pipeline, [e.text for e in scholar], [e.domain for e in scholar], taxonomy
    )
    s_truth = [str(e.intent) for e in scholar]
    correct = sum(t == p for t, p in zip(s_truth, s_pred, strict=True))

    return _rounded(
        {
            "heldout": {
                "n": len(heldout),
                **metrics,
                "macro_f1_ci95": [low, high],
                "intents_below_floor": below,
                "verdict": "PASS" if passed else "FAIL",
                "errors": _errors(heldout, predicted, confidence),
            },
            "scholar": {
                "n": len(scholar),
                "correct": correct,
                "accuracy": correct / len(scholar),
                "accuracy_wilson95": list(wilson_interval(correct, len(scholar))),
                "macro_f1": macro_f1(s_truth, s_pred, labels),
                "macro_f1_note": "2 sentences per intent: indicative only",
                "errors": _errors(scholar, s_pred, s_conf),
            },
        }
    )


def _committed(path: Path) -> bool:
    root = path.parent
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", path.name], cwd=root, capture_output=True
    )
    clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", path.name], cwd=root)
    return tracked.returncode == 0 and clean.returncode == 0


def _write(doc: dict[str, Any]) -> None:
    RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULT_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def _diff(expected: Any, actual: Any, path: str = "") -> list[str]:
    if isinstance(expected, dict) and isinstance(actual, dict):
        out: list[str] = []
        for key in sorted(set(expected) | set(actual)):
            out += _diff(expected.get(key), actual.get(key), f"{path}.{key}")
        return out
    return (
        [] if expected == actual else [f"{path}: committed {expected!r} != recomputed {actual!r}"]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--select", action="store_true")
    stage.add_argument("--evaluate", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    if args.select:
        doc = select()
        _write(doc)
        print(f"selected {doc['selected']}  grouped-CV macro-F1 {doc['cv']['macro_f1_mean']}")
        print(f"wrote {RESULT_PATH.name}; commit it before --evaluate")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    if args.evaluate:
        if committed.get("heldout") is not None:
            print("held-out already scored: it is scored once. Use --check.")
            return 1
        if not _committed(RESULT_PATH):
            print(f"{RESULT_PATH.name} has uncommitted changes: commit the selection first.")
            return 1
        doc = {**committed, **evaluate(committed)}
        _write(doc)
        h, s = doc["heldout"], doc["scholar"]
        print(f"held-out macro-F1 {h['macro_f1']} {h['macro_f1_ci95']}  -> {h['verdict']}")
        print(f"scholar accuracy {s['correct']}/{s['n']} {s['accuracy_wilson95']}")
        return 0

    recomputed = select()
    if committed.get("heldout") is not None:
        recomputed = {**recomputed, **evaluate(recomputed)}
    problems = _diff(committed, recomputed)
    for problem in problems:
        print(problem)
    print("OK" if not problems else f"DRIFT: {len(problems)} value(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
