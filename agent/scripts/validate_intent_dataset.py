"""Validate the action-intent datasets (M3b-P32 acceptance gates).

Held-out set: every record loads, 10 per intent for all 20 intents, 40 out of
scope, no duplicates. Training set (once it exists): every record loads, 200-500
per intent, every record has a frame, no frame spans two intents, no duplicates.
Across the two: no held-out sentence equals or nearly equals a training sentence,
because a test set that shares sentences with training measures nothing.

    python scripts/validate_intent_dataset.py
"""

from __future__ import annotations

import sys
import warnings
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    TRAIN_PATH,
    IntentExample,
    Source,
    load_examples,
    near_duplicates,
    normalise,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

HELDOUT_PER_INTENT = 10
OUT_OF_SCOPE = 40
TRAIN_MIN, TRAIN_MAX = 200, 500


def _load(path: Path, problems: list[str]) -> list[IntentExample]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        examples = load_examples(path)
    problems += [str(w.message) for w in caught]
    return examples


def _duplicates(examples: list[IntentExample], label: str) -> list[str]:
    seen: dict[str, str] = {}
    out: list[str] = []
    for example in examples:
        key = normalise(example.text)
        if key in seen:
            out.append(f"{label}: {example.id} duplicates {seen[key]}")
        seen.setdefault(key, example.id)
    return out


def check_heldout(examples: list[IntentExample], labels: list[str]) -> list[str]:
    problems: list[str] = []
    counts = Counter(e.intent for e in examples if e.source == Source.heldout)
    for label in labels:
        if counts[label] != HELDOUT_PER_INTENT:
            problems.append(f"held-out: {label} has {counts[label]}, expected {HELDOUT_PER_INTENT}")
    oos = sum(1 for e in examples if e.source == Source.out_of_scope)
    if oos != OUT_OF_SCOPE:
        problems.append(f"held-out: {oos} out-of-scope records, expected {OUT_OF_SCOPE}")
    wrong = [e.id for e in examples if e.source not in (Source.heldout, Source.out_of_scope)]
    if wrong:
        problems.append(f"held-out: generated records in the held-out file: {wrong[:5]}")
    return problems + _duplicates(examples, "held-out")


def check_train(examples: list[IntentExample], labels: list[str]) -> list[str]:
    problems: list[str] = []
    counts = Counter(e.intent for e in examples)
    for label in labels:
        if not TRAIN_MIN <= counts[label] <= TRAIN_MAX:
            problems.append(f"train: {label} has {counts[label]}, expected {TRAIN_MIN}-{TRAIN_MAX}")
    frames: dict[str, set[str | None]] = defaultdict(set)
    for e in examples:
        if e.frame_id is None:
            problems.append(f"train: {e.id} has no frame_id")
        else:
            frames[e.frame_id].add(e.intent)
    problems += [
        f"train: frame {f} spans {sorted(map(str, i))}" for f, i in frames.items() if len(i) > 1
    ]
    return problems + _duplicates(examples, "train")


def main() -> int:
    labels = TaxonomyLoader().labels()
    problems: list[str] = []

    heldout = _load(HELDOUT_PATH, problems)
    problems += check_heldout(heldout, labels)
    print(f"held-out: {len(heldout)} records")

    if TRAIN_PATH.exists():
        train = _load(TRAIN_PATH, problems)
        problems += check_train(train, labels)
        overlap = near_duplicates(heldout, train)
        problems += [f"held-out {a} ~ train {b} (jaccard {s})" for a, b, s in overlap]
        print(f"train: {len(train)} records; held-out/train near-duplicates: {len(overlap)}")
    else:
        print("train: not built yet")

    if problems:
        print(f"\nFAIL: {len(problems)} problem(s):", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1
    print("\nOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
