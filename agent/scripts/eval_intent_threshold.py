"""Choose the confidence threshold τ from grouped CV, then report it on the test sets (M3b-P35).

Same three stages as the P33/P34 scripts, committed in between:

    python scripts/eval_intent_threshold.py --select     # out-of-fold CV confidences only
    git commit                                           # τ fixed in git
    python scripts/eval_intent_threshold.py --evaluate   # held-out, scholar, out-of-scope, once
    python scripts/eval_intent_threshold.py --check      # recompute everything, diff the JSON

The rule (``point35_plan.md`` D-35-5, fixed before any number): τ is the smallest
grid value at which the final model's out-of-fold *selective accuracy* (accuracy of
the predictions it would accept without a human) is at least ``SELECTIVE_TARGET``,
and never below the specification's default ``SPEC_DEFAULT``. ``--evaluate`` only
reports what that τ does on text the model was not built from.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    SCHOLAR_PATH,
    TRAIN_PATH,
    IntentExample,
    Source,
    load_examples,
    load_seed,
)
from src.intent_model import (  # noqa: E402
    AnyConfig,
    BaselineConfig,
    ModelConfig,
    at_threshold,
    fit,
    grouped_folds,
    macro_f1,
    out_of_fold,
    predict_masked,
    reliability,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_intent_baseline import DIGITS, N_SPLITS, _committed, _diff, _rounded  # noqa: E402
from eval_intent_candidates import RESULT_PATH as COMPARISON_PATH  # noqa: E402

RESULT_PATH = COMPARISON_PATH.parent / "intent_threshold.json"

SPEC_DEFAULT = 0.60
SELECTIVE_TARGET = 0.99
GRID = [round(0.30 + 0.05 * i, 2) for i in range(14)]  # 0.30 ... 0.95
FALLBACK = GRID[-1]


def final_config(comparison: dict[str, Any]) -> AnyConfig:
    """The model P34 fixed in ``intent_comparison.json``."""
    final = comparison["final_model"]
    cls = ModelConfig if final["class"] == "ModelConfig" else BaselineConfig
    return cls(**final["config"])


def choose_tau(curve: list[dict[str, Any]]) -> tuple[float, float | None]:
    """τ by the pre-registered rule, and the data-driven value before the floor (None if none met)."""
    met = [
        p["tau"]
        for p in curve
        if p["selective_accuracy"] is not None
        and round(p["selective_accuracy"], DIGITS) >= SELECTIVE_TARGET
    ]
    data = min(met) if met else None
    return max(SPEC_DEFAULT, data if data is not None else FALLBACK), data


def select() -> dict[str, Any]:
    """Out-of-fold confidences of the final model on the P33 folds, the curve, and τ (no test data)."""
    taxonomy = TaxonomyLoader()
    labels = taxonomy.labels()
    train = load_examples(TRAIN_PATH, taxonomy)
    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    config = final_config(comparison)
    folds = grouped_folds(train, N_SPLITS, load_seed("intent_cv"))

    predicted, confidence = out_of_fold(train, config, folds, taxonomy)
    truth = [str(e.intent) for e in train]
    fold_f1 = [
        round(macro_f1([truth[i] for i in test], [predicted[i] for i in test], labels), DIGITS)
        for _, test in folds
    ]
    final_folds = (
        comparison["challenger"]["fold_macro_f1"]
        if comparison["final_model"]["kind"] == "candidate"
        else comparison["baseline"]["fold_macro_f1"]
    )
    curve = [at_threshold(truth, predicted, confidence, tau) for tau in GRID]
    tau, data_tau = choose_tau(curve)

    return _rounded(
        {
            "description": (
                "M3b-P35 confidence threshold for the final intent model, chosen from grouped-CV "
                "confidences. Regenerate with scripts/eval_intent_threshold.py."
            ),
            "rule": {
                "selective_target": SELECTIVE_TARGET,
                "spec_default_floor": SPEC_DEFAULT,
                "grid": GRID,
                "fallback": FALLBACK,
                "text": (
                    f"tau = max({SPEC_DEFAULT}, smallest grid tau with out-of-fold selective "
                    f"accuracy >= {SELECTIVE_TARGET}); {FALLBACK} if no grid point meets it"
                ),
            },
            "final_model": comparison["final_model"],
            "protocol": {
                "folds": "the P33 folds: StratifiedGroupKFold by frame_id, strata = intent",
                "n_splits": N_SPLITS,
                "cv_seed": {"name": "intent_cv", "value": load_seed("intent_cv")},
                "confidence": "renormalised domain-masked top probability (predict_masked)",
            },
            "reproduces_p34": fold_f1 == final_folds,
            "cv": {
                "n": len(train),
                "accuracy": at_threshold(truth, predicted, confidence, 0.0)["selective_accuracy"],
                "curve": curve,
                "reliability": reliability(truth, predicted, confidence),
                "tau_from_data": data_tau,
                "tau": tau,
                "at_tau": at_threshold(truth, predicted, confidence, tau),
                "at_spec_default": at_threshold(truth, predicted, confidence, SPEC_DEFAULT),
            },
            "heldout": None,
            "scholar": None,
            "out_of_scope": None,
        }
    )


def _report(
    examples: list[IntentExample], predicted: list[str], confidence: Any, tau: float
) -> dict[str, Any]:
    truth = [str(e.intent) for e in examples]
    return {
        "n": len(examples),
        "at_tau": at_threshold(truth, predicted, confidence, tau),
        "at_spec_default": at_threshold(truth, predicted, confidence, SPEC_DEFAULT),
        "reliability": reliability(truth, predicted, confidence),
    }


def evaluate(doc: dict[str, Any]) -> dict[str, Any]:
    """What the committed τ does on the held-out 200, the scholar's 40 and the 40 out of scope."""
    taxonomy = TaxonomyLoader()
    tau = doc["cv"]["tau"]
    pipeline = fit(load_examples(TRAIN_PATH, taxonomy), final_config(doc))

    def predict(examples: list[IntentExample]) -> tuple[list[str], Any]:
        return predict_masked(
            pipeline, [e.text for e in examples], [e.domain for e in examples], taxonomy
        )

    heldout_all = load_examples(HELDOUT_PATH, taxonomy)
    heldout = [e for e in heldout_all if e.source == Source.heldout]
    scholar = load_examples(SCHOLAR_PATH, taxonomy)
    oos = [e for e in heldout_all if e.source == Source.out_of_scope]
    h_pred, h_conf = predict(heldout)
    s_pred, s_conf = predict(scholar)
    o_pred, o_conf = predict(oos)

    by_domain: dict[str, dict[str, int]] = {}
    for e, c in zip(oos, o_conf, strict=True):
        slot = by_domain.setdefault(e.domain, {"n": 0, "below_tau": 0})
        slot["n"] += 1
        slot["below_tau"] += int(c < tau)
    below = sum(int(c < tau) for c in o_conf)
    return _rounded(
        {
            "heldout": _report(heldout, h_pred, h_conf, tau),
            "scholar": _report(scholar, s_pred, s_conf, tau),
            "out_of_scope": {
                "n": len(oos),
                "below_tau": below,
                "below_tau_share": below / len(oos),
                "below_spec_default": sum(int(c < SPEC_DEFAULT) for c in o_conf),
                "by_domain": by_domain,
                "items": [
                    {"id": e.id, "domain": e.domain, "predicted": p, "confidence": float(c)}
                    for e, p, c in zip(oos, o_pred, o_conf, strict=True)
                ],
            },
        }
    )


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
        if not doc["reproduces_p34"]:
            print("the final model's out-of-fold scores do not reproduce P34's folds")
            return 1
        _write(doc)
        cv = doc["cv"]
        print(f"tau from data {cv['tau_from_data']} -> tau {cv['tau']}")
        print(f"CV at tau: {cv['at_tau']}")
        print(f"wrote {RESULT_PATH.name}; commit it before --evaluate")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    if args.evaluate:
        if committed.get("heldout") is not None:
            print("held-out already scored: it is scored once. Use --check.")
            return 1
        if not _committed(RESULT_PATH):
            print(f"{RESULT_PATH.name} has uncommitted changes: commit tau first.")
            return 1
        doc = {**committed, **evaluate(committed)}
        _write(doc)
        print(f"held-out at tau {doc['cv']['tau']}: {doc['heldout']['at_tau']}")
        print(
            f"out of scope below tau: {doc['out_of_scope']['below_tau']}/{doc['out_of_scope']['n']}"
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
