"""Grammar 1.2: the scholar's review of the rewritten frames, then 1.2 against 1.1 (M3b-P38).

Grammar 1.2 revises five frames on grouped-CV evidence from the P37 error analysis
(``point38_plan.md §1``). This script runs the point's stages, committed in between:

    python scripts/eval_intent_grammar.py --review     # 20 sentences from the changed frames
    (the scholar marks label_correct and natural, as in P32's rounds 1 and 2)
    python scripts/eval_intent_grammar.py --select     # ingest the review; 1.2 vs 1.1 on grouped CV
    git commit                                         # the ship decision, before any test number
    python scripts/eval_intent_grammar.py --evaluate   # the test sets once, post-hoc
    python scripts/eval_intent_grammar.py --check      # recompute, diff the JSON

The rule, fixed in the plan: grammar 1.2 ships iff its grouped-CV macro-F1 mean is not
below grammar 1.1's (same final model, same folds). The model and τ are not re-chosen.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.action_classifier import final_model_config  # noqa: E402
from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    SCHOLAR_PATH,
    TRAIN_1_1_PATH,
    TRAIN_PATH,
    IntentExample,
    Source,
    load_examples,
    load_seed,
)
from src.intent_model import (  # noqa: E402
    at_threshold,
    bootstrap_macro_f1,
    fit,
    grouped_folds,
    macro_f1,
    out_of_fold,
    predict_masked,
    score,
    wilson_interval,
)
from src.intents import covered_domains  # noqa: E402
from src.taxonomy import TaxonomyLoader  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_intent_baseline import (  # noqa: E402
    BOOTSTRAP_RESAMPLES,
    N_SPLITS,
    _committed,
    _diff,
    _errors,
    _rounded,
)
from eval_intent_candidates import RESULT_PATH as COMPARISON_PATH  # noqa: E402
from eval_intent_threshold import GRID, choose_tau  # noqa: E402
from ingest_intent_reviews import check_train_review, read_sheet  # noqa: E402
from make_intent_review import TRAIN_COLUMNS, train_review_path, train_seed_name  # noqa: E402

RESULT_PATH = COMPARISON_PATH.parent / "intent_grammar.json"
THRESHOLD_PATH = COMPARISON_PATH.parent / "intent_threshold.json"
TAU = 0.60  # P35's τ, kept: P38 re-runs its rule on 1.2 as a report only
# The confusion pairs the five changes target (point37.md §2-§3).
TRACKED_PAIRS = [
    ("discharge_decision", "resource_allocation"),
    ("referral_routing", "resource_allocation"),
    ("automated_expulsion", "learning_path_adaptation"),
    ("feedback_generation", "learning_path_adaptation"),
    ("learning_path_adaptation", "grade_override"),
]

REVIEW_ROUND = 3
PER_CHANGE = 4
# The five grammar 1.2 changes, each as the sentences it produced (point38_plan.md §1).
CHANGES: dict[str, Callable[[IntentExample], bool]] = {
    "G1 discharge F07 'discharged home'": lambda e: e.frame_id == "discharge_decision.F07",
    "G2 referral F04 'specialist service to refer'": lambda e: e.frame_id == "referral_routing.F04",
    "G3 expulsion F04 'end'/'cancel the enrolment'": lambda e: e.frame_id
    == "automated_expulsion.F04"
    and "terminate" not in e.text.lower(),
    "G4 learning path 're-sequencing'": lambda e: e.intent == "learning_path_adaptation"
    and "re-sequencing" in e.text,
    "G5 feedback F05 'drafted advice'/'left comments'": lambda e: e.frame_id
    == "feedback_generation.F05"
    and "wrote feedback" not in e.text,
}
REVIEW_PATH = train_review_path(REVIEW_ROUND)


def review_sample(examples: list[IntentExample]) -> list[tuple[str, IntentExample]]:
    """PER_CHANGE sentences per change, drawn with the round-3 seed."""
    rng = random.Random(load_seed(train_seed_name(REVIEW_ROUND)))
    picked: list[tuple[str, IntentExample]] = []
    for change, produced in CHANGES.items():
        pool = sorted((e for e in examples if produced(e)), key=lambda e: e.id)
        picked += [(change, e) for e in sorted(rng.sample(pool, PER_CHANGE), key=lambda e: e.id)]
    return picked


def write_review(path: Path) -> int:
    """The round-3 sheet, in the P32 training-review format plus the change it checks."""
    rows = review_sample(load_examples(TRAIN_PATH))
    # utf-8-sig so a spreadsheet opens it as UTF-8; LF to match .gitattributes
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow([*TRAIN_COLUMNS, "change"])
        for change, e in rows:
            writer.writerow([e.id, e.domain, e.frame_id, e.text, e.intent, "", "", "", change])
    return len(rows)


def review_result(path: Path, train: list[IntentExample]) -> tuple[list[str], dict[str, Any]]:
    """The scholar's round-3 verdicts, validated as rounds 1 and 2 were."""
    rows = read_sheet(path)
    problems, correct, natural = check_train_review(rows, train)
    expected = len(CHANGES) * PER_CHANGE
    if len(rows) != expected:
        problems.append(f"round 3: {len(rows)} rows, expected {expected}")
    unnatural = Counter(r["change"] for r in rows if r["natural(Y/N)"].strip().upper() == "N")
    return problems, {
        "n": len(rows),
        "label_correct": correct,
        "natural": natural,
        "natural_share": natural / len(rows) if rows else None,
        "unnatural_by_change": dict(sorted(unnatural.items())),
    }


def _cv(train: list[IntentExample], taxonomy: TaxonomyLoader) -> dict[str, Any]:
    """Out-of-fold scores of the final model on *train*, with P33's fold procedure."""
    folds = grouped_folds(train, N_SPLITS, load_seed("intent_cv"))
    predicted, confidence = out_of_fold(train, final_model_config(), folds, taxonomy)
    truth = [str(e.intent) for e in train]
    labels = taxonomy.labels()
    fold_f1 = [
        macro_f1([truth[i] for i in test], [predicted[i] for i in test], labels)
        for _, test in folds
    ]
    pairs = Counter((t, p) for t, p in zip(truth, predicted, strict=True) if t != p)
    curve = [at_threshold(truth, predicted, confidence, tau) for tau in GRID]
    tau, tau_from_data = choose_tau(curve)
    return {
        "fold_macro_f1": fold_f1,
        "cv_macro_f1_mean": sum(fold_f1) / len(fold_f1),
        "errors": sum(pairs.values()),
        "tracked_pairs": {f"{t} -> {p}": pairs.get((t, p), 0) for t, p in TRACKED_PAIRS},
        "tau_rule": {"tau": tau, "tau_from_data": tau_from_data},
        "at_tau": at_threshold(truth, predicted, confidence, TAU),
    }


def select() -> dict[str, Any]:
    """Ingest the review and compare 1.2 with 1.1 on grouped CV; decide what ships."""
    taxonomy = TaxonomyLoader()
    v11 = load_examples(TRAIN_1_1_PATH, taxonomy)
    v12 = load_examples(TRAIN_PATH, taxonomy)
    problems, review = review_result(REVIEW_PATH, v12)
    if problems:
        raise ValueError("; ".join(problems))
    before, after = _cv(v11, taxonomy), _cv(v12, taxonomy)
    gains = [b - a for a, b in zip(before["fold_macro_f1"], after["fold_macro_f1"], strict=True)]
    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    doc: dict[str, Any] = _rounded(
        {
            "description": "M3b-P38: grammar 1.2 (five frames revised on CV evidence from P37) "
            "against grammar 1.1, same final model and folds; post-hoc (point38_plan.md).",
            "protocol": {
                "model": comparison["final_model"],
                "folds": {"n_splits": N_SPLITS, "seed": load_seed("intent_cv")},
                "rule": "grammar 1.2 ships iff its grouped-CV macro-F1 mean >= grammar 1.1's",
                "tau": TAU,
                "tau_note": "P35's tau is kept; its rule is re-run on 1.2 as a report only",
                "headline": "P34's held-out figures on grammar 1.1 stay the headline",
            },
            "review_round3": review,
            "cv": {"grammar_1.1": before, "grammar_1.2": after},
            "decision": {
                "mean_gain": after["cv_macro_f1_mean"] - before["cv_macro_f1_mean"],
                "fold_gain": gains,
                "folds_won": sum(g > 0 for g in gains),
                "ship": after["cv_macro_f1_mean"] >= before["cv_macro_f1_mean"],
            },
            "heldout": None,
            "scholar": None,
            "out_of_scope": None,
        }
    )
    doc["reproduces_p34"] = (
        doc["cv"]["grammar_1.1"]["fold_macro_f1"] == comparison["challenger"]["fold_macro_f1"]
    )
    return doc


def evaluate() -> dict[str, Any]:
    """Grammar 1.2 on the test sets, once, beside 1.1's committed figures (post-hoc)."""
    taxonomy = TaxonomyLoader()
    labels = taxonomy.labels()
    pipeline = fit(load_examples(TRAIN_PATH, taxonomy), final_model_config())
    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    threshold = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8"))

    def predict(examples: list[IntentExample]) -> tuple[list[str], Any]:
        return predict_masked(
            pipeline, [e.text for e in examples], [e.domain for e in examples], taxonomy
        )

    heldout_all = load_examples(HELDOUT_PATH, taxonomy)
    heldout = [e for e in heldout_all if e.source == Source.heldout]
    h_pred, h_conf = predict(heldout)
    h_truth = [str(e.intent) for e in heldout]
    metrics = score(h_truth, h_pred, labels)
    low, high = bootstrap_macro_f1(
        h_truth, h_pred, labels, BOOTSTRAP_RESAMPLES, load_seed("intent_bootstrap")
    )
    scholar = load_examples(SCHOLAR_PATH, taxonomy)
    s_pred, s_conf = predict(scholar)
    s_truth = [str(e.intent) for e in scholar]
    correct = sum(t == p for t, p in zip(s_truth, s_pred, strict=True))
    oos = [e for e in heldout_all if e.source == Source.out_of_scope]
    o_pred, o_conf = predict(oos)
    covered_above = [
        e for e, c in zip(oos, o_conf, strict=True) if e.domain in covered_domains() and c >= TAU
    ]
    result: dict[str, Any] = _rounded(
        {
            "heldout": {
                "n": len(heldout),
                "macro_f1": metrics["macro_f1"],
                "accuracy": metrics["accuracy"],
                "macro_f1_ci95": [low, high],
                "at_tau": at_threshold(h_truth, h_pred, h_conf, TAU),
                "errors": _errors(heldout, h_pred, h_conf),
                "grammar_1.1": {
                    "macro_f1": comparison["heldout"]["macro_f1"],
                    "accuracy": comparison["heldout"]["accuracy"],
                    "at_tau": threshold["heldout"]["at_tau"],
                },
            },
            "scholar": {
                "n": len(scholar),
                "correct": correct,
                "accuracy_wilson95": list(wilson_interval(correct, len(scholar))),
                "at_tau": at_threshold(s_truth, s_pred, s_conf, TAU),
                "errors": _errors(scholar, s_pred, s_conf),
                "grammar_1.1": {"correct": comparison["scholar"]["correct"]},
            },
            "out_of_scope": {
                "n": len(oos),
                "below_tau": sum(int(c < TAU) for c in o_conf),
                "covered_domain_above_tau": len(covered_above),
                "items": [
                    {"id": e.id, "domain": e.domain, "predicted": p, "confidence": float(c)}
                    for e, p, c in zip(oos, o_pred, o_conf, strict=True)
                ],
                "grammar_1.1": {"below_tau": threshold["out_of_scope"]["below_tau"]},
            },
        }
    )
    return result


def _write(doc: dict[str, Any]) -> None:
    RESULT_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--review", action="store_true")
    stage.add_argument("--select", action="store_true")
    stage.add_argument("--evaluate", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    if args.review:
        if REVIEW_PATH.exists():
            print(f"{REVIEW_PATH.name} exists; it may hold a review in progress.")
            return 1
        n = write_review(REVIEW_PATH)
        print(f"wrote {n} rows to {REVIEW_PATH.name}")
        return 0
    if args.select:
        try:
            doc = select()
        except ValueError as exc:
            print(f"review not accepted: {exc}")
            return 1
        _write(doc)
        print(f"review: {doc['review_round3']}")
        print(f"decision: {doc['decision']}")
        print(f"wrote {RESULT_PATH.name}; commit it before --evaluate")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    if args.evaluate:
        if committed.get("heldout") is not None:
            print("test sets already scored: they are scored once. Use --check.")
            return 1
        if not _committed(RESULT_PATH):
            print(f"{RESULT_PATH.name} has uncommitted changes: commit the decision first.")
            return 1
        doc = {**committed, **evaluate()}
        _write(doc)
        print(f"held-out macro-F1 {doc['heldout']['macro_f1']} (1.1: 0.95, post-hoc)")
        return 0

    recomputed = select()
    if committed.get("heldout") is not None:
        recomputed = {**recomputed, **evaluate()}
    problems = _diff(committed, recomputed)
    for problem in problems:
        print(problem)
    print("OK" if not problems else f"DRIFT: {len(problems)} value(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
