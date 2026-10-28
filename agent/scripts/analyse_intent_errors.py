"""Sample 50 misclassifications for the scholar to explain, then tally the causes (M3b-P37).

Nothing here changes the model, the grammar or τ. Three stages, committed in between:

    python scripts/analyse_intent_errors.py --sample   # tallies + the 50 + an empty-cause CSV
    git commit                                         # the sample is fixed before any cause
    (the scholar fills primary_cause / secondary_cause / note in the CSV, blind)
    python scripts/analyse_intent_errors.py --ingest   # validate and tally the causes
    python scripts/analyse_intent_errors.py --check    # recompute everything but the causes

The 50 (``point37_plan.md §2``): all 10 held-out and the 1 scholar error, plus 39 of
the grouped-CV out-of-fold errors, sampled with seed ``intent_error_sample`` and
stratified by true intent in proportion to the CV errors. The 14 out-of-scope
sentences in a covered domain that pass τ are listed too, for a note only.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS  # noqa: E402

from src.action_classifier import final_model_config  # noqa: E402
from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    SCHOLAR_PATH,
    TRAIN_1_1_PATH,
    IntentExample,
    load_examples,
    load_seed,
)
from src.intent_model import grouped_folds, out_of_fold  # noqa: E402
from src.intents import covered_domains  # noqa: E402
from src.taxonomy import TaxonomyLoader  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_intent_baseline import N_SPLITS, _diff, _rounded  # noqa: E402
from eval_intent_candidates import RESULT_PATH as COMPARISON_PATH  # noqa: E402

RESULT_PATH = COMPARISON_PATH.parent / "intent_errors.json"
CSV_PATH = COMPARISON_PATH.parent / "intent_errors_review.csv"
THRESHOLD_PATH = COMPARISON_PATH.parent / "intent_threshold.json"

CV_SAMPLE = 39
CAUSES = {
    "C1": "confusable pair",
    "C2": "register/style gap",
    "C3": "vocabulary unseen in training",
    "C4": "genuinely ambiguous",
    "C5": "unnatural training frame",
    "C6": "label questionable",
}
# The frames point32.md §6 #1 lists as still unnatural after round 2, as frame ids.
# The feedback case is a slot combination (a code-review focus on a portfolio),
# not a frame, so it is flagged from the text instead.
UNNATURAL_FRAMES = frozenset(
    {
        "patient_monitoring_alert.F01",
        "patient_monitoring_alert.F02",
        "treatment_recommendation.F07",
        "eligibility_determination.F03",
        "attendance_decision.F02",
        "plagiarism_classification.F04",
        "proctoring_flag.F06",
        "student_risk_prediction.F08",
    }
)
COLUMNS = [
    "row",
    "source",
    "id",
    "domain",
    "text",
    "true_intent",
    "predicted_intent",
    "confidence",
    "register",
    "frame_id",
    "cv_pair_count",
    "unseen_words",
    "unnatural_frame",
    "primary_cause",
    "secondary_cause",
    "note",
]
SCHOLAR_COLUMNS = ["primary_cause", "secondary_cause", "note"]
_WORD = re.compile(r"[a-z]+")


def _words(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


def _content(text: str) -> set[str]:
    return {w for w in _words(text) if w not in ENGLISH_STOP_WORDS and len(w) > 2}


def _unnatural(example: IntentExample) -> bool:
    if example.frame_id in UNNATURAL_FRAMES:
        return True
    return example.intent == "feedback_generation" and "portfolio" in example.text.lower()


def _quotas(counts: Counter[str], total: int) -> dict[str, int]:
    """Largest-remainder apportionment of *total* in proportion to *counts*."""
    n = sum(counts.values())
    exact = {k: total * v / n for k, v in counts.items()}
    quota = {k: int(v) for k, v in exact.items()}
    by_remainder = sorted(exact, key=lambda k: (-(exact[k] - quota[k]), k))
    for k in by_remainder[: total - sum(quota.values())]:
        quota[k] += 1
    return dict(sorted(quota.items()))


def _row(
    source: str,
    e: IntentExample,
    predicted: str,
    confidence: float,
    pairs: Counter[tuple[str, str]],
    vocabulary: set[str],
) -> dict[str, Any]:
    return {
        "source": source,
        "id": e.id,
        "domain": e.domain,
        "text": e.text,
        "true_intent": e.intent or "",
        "predicted_intent": predicted,
        "confidence": round(float(confidence), 4),
        "register": str(e.text_register) if source == "cv" else "hand-written",
        "frame_id": e.frame_id or "",
        "cv_pair_count": pairs.get((e.intent or "", predicted), 0) if e.intent else "",
        "unseen_words": " ".join(sorted(_content(e.text) - vocabulary)),
        "unnatural_frame": "Y" if source == "cv" and _unnatural(e) else "",
    }


def sample() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """The mechanical tallies over every CV error, and the review rows (causes empty)."""
    taxonomy = TaxonomyLoader()
    train = load_examples(TRAIN_1_1_PATH, taxonomy)
    folds = grouped_folds(train, N_SPLITS, load_seed("intent_cv"))
    predicted, confidence = out_of_fold(train, final_model_config(), folds, taxonomy)

    # The words each example's training folds saw (CV) or the whole training set saw.
    fold_vocab: dict[int, set[str]] = {}
    for train_idx, test_idx in folds:
        seen = set().union(*(_words(train[i].text) for i in train_idx))
        fold_vocab.update({i: seen for i in test_idx})
    vocabulary = set().union(*(_words(e.text) for e in train))

    errors = [i for i, e in enumerate(train) if predicted[i] != e.intent]
    error_set = set(errors)
    pairs: Counter[tuple[str, str]] = Counter((str(train[i].intent), predicted[i]) for i in errors)
    by_intent = Counter(str(train[i].intent) for i in errors)
    quotas = _quotas(by_intent, CV_SAMPLE)
    rng = random.Random(load_seed("intent_error_sample"))
    chosen: list[int] = []
    for intent, quota in quotas.items():
        pool = sorted((i for i in errors if train[i].intent == intent), key=lambda i: train[i].id)
        chosen += rng.sample(pool, quota)

    registers: dict[str, dict[str, Any]] = {}
    for i, e in enumerate(train):
        slot = registers.setdefault(str(e.text_register), {"n": 0, "errors": 0})
        slot["n"] += 1
        slot["errors"] += int(i in error_set)
    for slot in registers.values():
        slot["error_rate"] = slot["errors"] / slot["n"]
    flagged = [i for i, e in enumerate(train) if _unnatural(e)]
    flagged_errors = sum(1 for i in flagged if predicted[i] != train[i].intent)

    comparison = json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    heldout = {e.id: e for e in load_examples(HELDOUT_PATH, taxonomy)}
    scholar = {e.id: e for e in load_examples(SCHOLAR_PATH, taxonomy)}
    rows = [
        _row("heldout", heldout[x["id"]], x["predicted"], x["confidence"], pairs, vocabulary)
        for x in comparison["heldout"]["errors"]
    ]
    rows += [
        _row("scholar", scholar[x["id"]], x["predicted"], x["confidence"], pairs, vocabulary)
        for x in comparison["scholar"]["errors"]
    ]
    rows += [
        _row("cv", train[i], predicted[i], confidence[i], pairs, fold_vocab[i])
        for i in sorted(chosen, key=lambda i: train[i].id)
    ]
    threshold = json.loads(THRESHOLD_PATH.read_text(encoding="utf-8"))
    tau = threshold["cv"]["tau"]
    residue = [
        x
        for x in threshold["out_of_scope"]["items"]
        if x["domain"] in covered_domains() and x["confidence"] >= tau
    ]
    rows += [
        _row("out_of_scope", heldout[x["id"]], x["predicted"], x["confidence"], pairs, vocabulary)
        for x in residue
    ]
    for n, row in enumerate(rows, 1):
        row["row"] = n
        row.update(dict.fromkeys(SCHOLAR_COLUMNS, ""))

    doc = {
        "description": "M3b-P37 error analysis: mechanical tallies over every grouped-CV "
        "error, the 50 sampled for the scholar, and (after --ingest) the causes.",
        "protocol": {
            "model": comparison["final_model"],
            "folds": {"n_splits": N_SPLITS, "seed": load_seed("intent_cv")},
            "sample_seed": {
                "name": "intent_error_sample",
                "value": load_seed("intent_error_sample"),
            },
            "cv_sample": CV_SAMPLE,
            "stratified_by": "true intent, largest-remainder quotas over the CV errors",
            "causes": CAUSES,
            "unnatural_frames": sorted(UNNATURAL_FRAMES) + ["feedback_generation: 'portfolio'"],
            "out_of_scope_residue": f"covered domain and confidence >= tau ({tau})",
        },
        "cv": {
            "n": len(train),
            "errors": len(errors),
            "pairs": [
                {"true": t, "predicted": p, "n": n}
                for (t, p), n in sorted(pairs.items(), key=lambda kv: (-kv[1], kv[0]))
            ],
            "by_intent": dict(sorted(by_intent.items())),
            "by_register": dict(sorted(registers.items())),
            "unnatural_frames": {
                "n": len(flagged),
                "errors": flagged_errors,
                "error_rate": flagged_errors / len(flagged),
                "rest_error_rate": (len(errors) - flagged_errors) / (len(train) - len(flagged)),
            },
            "quotas": quotas,
        },
        "sample": {
            "by_source": dict(Counter(r["source"] for r in rows)),
            "ids": [r["id"] for r in rows],
        },
        "causes": None,
    }
    rounded: dict[str, Any] = _rounded(doc)
    return rounded, rows


def _write_csv(rows: list[dict[str, Any]], path: Path) -> None:
    # utf-8-sig so a spreadsheet opens the names and dashes correctly; LF line ends.
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _as_text(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [{k: str(r[k]) for k in COLUMNS if k not in SCHOLAR_COLUMNS} for r in rows]


def _write(doc: dict[str, Any]) -> None:
    RESULT_PATH.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8", newline="\n")


def problems_in(filled: list[dict[str, str]], rows: list[dict[str, Any]]) -> list[str]:
    """Why the scholar's CSV cannot be ingested (empty when it can)."""
    if [{k: r.get(k) for k in COLUMNS if k not in SCHOLAR_COLUMNS} for r in filled] != _as_text(
        rows
    ):
        return ["rows or non-cause columns differ from the committed sample"]
    found: list[str] = []
    for r in filled:
        primary, secondary = r["primary_cause"].strip(), r["secondary_cause"].strip()
        where = f"row {r['row']} ({r['id']})"
        if r["source"] == "out_of_scope":
            if primary or secondary:
                found.append(f"{where}: an out-of-scope row takes a note, not a cause")
            if not r["note"].strip():
                found.append(f"{where}: an out-of-scope row needs a note")
            continue
        if primary not in CAUSES:
            found.append(f"{where}: primary_cause {primary!r} is not one of {sorted(CAUSES)}")
        if secondary and (secondary not in CAUSES or secondary == primary):
            found.append(f"{where}: secondary_cause {secondary!r} must be another code or empty")
    return found


def tally(filled: list[dict[str, str]]) -> dict[str, Any]:
    """The scholar's causes, counted by source and by confusion pair."""
    errors = [r for r in filled if r["source"] != "out_of_scope"]

    def count(selected: list[dict[str, str]], column: str) -> dict[str, int]:
        found = Counter(r[column].strip() for r in selected if r[column].strip())
        return {code: found.get(code, 0) for code in CAUSES}

    groups = {
        "all": errors,
        "test": [r for r in errors if r["source"] in ("heldout", "scholar")],
        "cv": [r for r in errors if r["source"] == "cv"],
    }
    pairs: dict[str, Counter[str]] = {}
    for r in errors:
        pairs.setdefault(f"{r['true_intent']} -> {r['predicted_intent']}", Counter())[
            r["primary_cause"].strip()
        ] += 1
    return {
        "assigned_by": "the scholar, blind (no cause proposed; point37_plan.md §4 option A)",
        "n": len(errors),
        "primary": {name: count(rows, "primary_cause") for name, rows in groups.items()},
        "secondary": {name: count(rows, "secondary_cause") for name, rows in groups.items()},
        "by_pair": {
            pair: dict(sorted(c.items()))
            for pair, c in sorted(pairs.items(), key=lambda kv: (-sum(kv[1].values()), kv[0]))
        },
        "label_questionable": [
            r["id"] for r in errors if "C6" in (r["primary_cause"], r["secondary_cause"])
        ],
        "out_of_scope_notes": sum(1 for r in filled if r["source"] == "out_of_scope"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--sample", action="store_true")
    stage.add_argument("--ingest", action="store_true")
    stage.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    if args.ingest:
        doc, rows = sample()
        filled = _read_csv(CSV_PATH)
        found = problems_in(filled, rows)
        for problem in found:
            print(problem)
        if found:
            print(f"not ingested: {len(found)} problem(s)")
            return 1
        doc["causes"] = tally(filled)
        _write(doc)
        print(f"primary causes: {doc['causes']['primary']}")
        print(f"wrote {RESULT_PATH.name}")
        return 0

    if args.sample:
        if CSV_PATH.exists() and any(r[c] for r in _read_csv(CSV_PATH) for c in SCHOLAR_COLUMNS):
            print(f"{CSV_PATH.name} already carries causes: it is sampled once. Use --check.")
            return 1
        doc, rows = sample()
        _write(doc)
        _write_csv(rows, CSV_PATH)
        print(f"CV errors {doc['cv']['errors']}/{doc['cv']['n']}; review rows {doc['sample']}")
        print(f"wrote {RESULT_PATH.name} and {CSV_PATH.name}; commit both before any cause")
        return 0

    committed = json.loads(RESULT_PATH.read_text(encoding="utf-8"))
    doc, rows = sample()
    filled = _read_csv(CSV_PATH)
    if committed.get("causes") is not None:
        doc["causes"] = tally(filled)
    problems = _diff(committed, doc)
    if _as_text(rows) != [{k: r[k] for k in r if k not in SCHOLAR_COLUMNS} for r in filled]:
        problems.append(f"{CSV_PATH.name}: a non-cause column differs from the recomputed sample")
    for problem in problems:
        print(problem)
    print("OK" if not problems else f"DRIFT: {len(problems)} value(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
