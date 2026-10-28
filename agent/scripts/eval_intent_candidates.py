"""Compare stronger candidates with the P33 baseline and fix the final model (M3b-P34).

Same three stages as ``eval_intent_baseline.py``, committed in between:

    python scripts/eval_intent_candidates.py --select     # grouped CV only; held-out untouched
    git commit                                            # comparison + decision fixed in git
    python scripts/eval_intent_candidates.py --evaluate   # the best candidate, scored once
    python scripts/eval_intent_candidates.py --check      # recompute everything, diff the JSON

Every candidate is scored on the folds the baseline was selected on. The best
candidate replaces the baseline only if, fold by fold, it gains at least
``ADOPT_GAIN`` macro-F1 on average and wins at least ``ADOPT_WINS`` of the five
folds (``point34_plan.md`` D-34-3, fixed before any candidate was scored). The
decision and ``final_model`` are written by ``--select`` alone; ``--evaluate``
adds the candidate's held-out figures for the comparison and cannot change them.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import TRAIN_1_1_PATH, load_examples, load_seed  # noqa: E402
from src.intent_model import (  # noqa: E402
    BaselineConfig,
    CVResult,
    ModelConfig,
    cross_validate,
    fit,
    grouped_folds,
    score,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_intent_baseline import (  # noqa: E402
    DIGITS,
    N_SPLITS,
    _committed,
    _diff,
    _rounded,
    score_test_sets,
)
from eval_intent_baseline import RESULT_PATH as BASELINE_PATH  # noqa: E402

RESULT_PATH = BASELINE_PATH.parent / "intent_comparison.json"

ADOPT_GAIN = 0.01
ADOPT_WINS = 4

WORD_C = (30.0, 100.0, 300.0)
CHAR_RANGES = ((2, 4), (2, 5), (3, 5))
CHAR_C = (1.0, 10.0, 100.0)
UNION_C = (1.0, 10.0, 100.0)
SVM_C = (0.1, 1.0)

_FEATURE_ORDER = {"word": 0, "char": 1, "union": 2}


def _simplicity(config: ModelConfig) -> tuple[int, int, int, float]:
    span = 0 if config.features == "word" else config.char_max - config.char_min
    return (int(config.model == "svm"), _FEATURE_ORDER[config.features], span, config.c)


def best(scored: Sequence[tuple[ModelConfig, float]]) -> ModelConfig:
    """Highest mean grouped-CV macro-F1; ties go to the simpler candidate."""
    return min(scored, key=lambda cs: (-round(cs[1], DIGITS), *_simplicity(cs[0])))[0]


def decide(baseline: Sequence[float], candidate: Sequence[float]) -> dict[str, Any]:
    """The pre-registered paired rule: mean fold gain >= ADOPT_GAIN and >= ADOPT_WINS fold wins."""
    gains = [round(c, DIGITS) - round(b, DIGITS) for b, c in zip(baseline, candidate, strict=True)]
    mean_gain = float(np.mean(gains))
    wins = sum(g > 0 for g in gains)
    adopt = round(mean_gain, DIGITS) >= ADOPT_GAIN and wins >= ADOPT_WINS
    return {
        "fold_gain": gains,
        "mean_gain": mean_gain,
        "folds_won": wins,
        "adopt": adopt,
        "rule": f"adopt iff mean fold gain >= {ADOPT_GAIN} and folds won >= {ADOPT_WINS} of {N_SPLITS}",
    }


def _grid() -> list[tuple[str, ModelConfig]]:
    return (
        [("A", ModelConfig(features="word", c=c)) for c in WORD_C]
        + [
            ("B", ModelConfig(features="char", char_min=lo, char_max=hi, c=c))
            for (lo, hi), c in product(CHAR_RANGES, CHAR_C)
        ]
        + [("C", ModelConfig(features="union", c=c)) for c in UNION_C]
    )


def _entry(family: str, config: ModelConfig, result: CVResult) -> dict[str, Any]:
    return {
        "family": family,
        "config": config.model_dump(),
        "cv_macro_f1_mean": result.mean,
        "cv_macro_f1_std": result.std,
        "fold_macro_f1": result.fold_macro_f1,
    }


def select() -> dict[str, Any]:
    """Score every candidate on the baseline's folds and apply the adoption rule (no test data)."""
    taxonomy = TaxonomyLoader()
    labels = taxonomy.labels()
    train = load_examples(TRAIN_1_1_PATH, taxonomy)
    baseline_doc = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    folds = grouped_folds(train, N_SPLITS, load_seed("intent_cv"))

    baseline_config = BaselineConfig(**baseline_doc["selected"])
    baseline = cross_validate(train, baseline_config, folds, labels, taxonomy)

    results: dict[ModelConfig, tuple[str, CVResult]] = {}
    for family, config in _grid():
        results[config] = (family, cross_validate(train, config, folds, labels, taxonomy))

    feature_best = best([(c, r.mean) for c, (f, r) in results.items() if f in ("B", "C")])
    for c in SVM_C:
        config = feature_best.model_copy(update={"model": "svm", "c": c})
        results[config] = ("D", cross_validate(train, config, folds, labels, taxonomy))

    challenger = best([(c, r.mean) for c, (_, r) in results.items()])
    family, outcome = results[challenger]
    decision = decide(baseline.fold_macro_f1, outcome.fold_macro_f1)
    final = (
        {"kind": "candidate", "class": "ModelConfig", "config": challenger.model_dump()}
        if decision["adopt"]
        else {"kind": "baseline", "class": "BaselineConfig", "config": baseline_config.model_dump()}
    )

    return _rounded(
        {
            "description": (
                "M3b-P34 comparison of stronger candidates with the P33 baseline on grouped CV, "
                "and the final model. Regenerate with scripts/eval_intent_candidates.py."
            ),
            "protocol": {
                "folds": "the P33 folds: StratifiedGroupKFold by frame_id, strata = intent",
                "n_splits": N_SPLITS,
                "cv_seed": {"name": "intent_cv", "value": load_seed("intent_cv")},
                "svm_seed": {"name": "intent_svm", "value": load_seed("intent_svm")},
                "svm_calibration": "sigmoid, over grouped folds of each training split",
                "selection": "highest mean grouped-CV macro-F1; ties to the simpler candidate",
                "svm_features": "the best character or union feature set",
                "target": "the P33 target in intent_baseline.json",
            },
            "baseline": {
                "config": baseline_config.model_dump(),
                "fold_macro_f1": baseline.fold_macro_f1,
                "cv_macro_f1_mean": baseline.mean,
                "reproduces_p33": [round(s, DIGITS) for s in baseline.fold_macro_f1]
                == baseline_doc["cv"]["fold_macro_f1"],
                "heldout_macro_f1": (baseline_doc.get("heldout") or {}).get("macro_f1"),
            },
            "candidates": [_entry(f, c, r) for c, (f, r) in results.items()],
            "challenger": {
                "family": family,
                "config": challenger.model_dump(),
                **score(outcome.y_true, outcome.y_pred, labels),
                "fold_macro_f1": outcome.fold_macro_f1,
                "cv_macro_f1_mean": outcome.mean,
            },
            "decision": decision,
            "final_model": final,
            "heldout": None,
            "scholar": None,
        }
    )


def evaluate(comparison: dict[str, Any]) -> dict[str, Any]:
    """The challenger's held-out and scholar blocks, scored once; nothing else."""
    taxonomy = TaxonomyLoader()
    config = ModelConfig(**comparison["challenger"]["config"])
    pipeline = fit(load_examples(TRAIN_1_1_PATH, taxonomy), config)
    return score_test_sets(pipeline, taxonomy.labels(), taxonomy)


def _write(doc: dict[str, Any]) -> None:
    RESULT_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--select", action="store_true")
    stage.add_argument("--evaluate", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    if args.select:
        doc = select()
        if not doc["baseline"]["reproduces_p33"]:
            print("the baseline's folds do not reproduce P33's: the comparison is not paired")
            return 1
        _write(doc)
        ch, d = doc["challenger"], doc["decision"]
        print(f"baseline grouped-CV {doc['baseline']['cv_macro_f1_mean']}")
        print(f"challenger {ch['config']} grouped-CV {ch['cv_macro_f1_mean']}")
        print(f"gain {d['mean_gain']}, folds won {d['folds_won']} -> adopt {d['adopt']}")
        print(f"wrote {RESULT_PATH.name}; commit it before --evaluate")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    if args.evaluate:
        if committed.get("heldout") is not None:
            print("held-out already scored: it is scored once. Use --check.")
            return 1
        if not _committed(RESULT_PATH):
            print(f"{RESULT_PATH.name} has uncommitted changes: commit the comparison first.")
            return 1
        doc = {**committed, **evaluate(committed)}
        _write(doc)
        h, s = doc["heldout"], doc["scholar"]
        print(
            f"challenger held-out macro-F1 {h['macro_f1']} {h['macro_f1_ci95']} -> {h['verdict']}"
        )
        print(f"baseline held-out macro-F1 {doc['baseline']['heldout_macro_f1']} (P33)")
        print(
            f"scholar {s['correct']}/{s['n']}; final model unchanged: {doc['final_model']['kind']}"
        )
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
