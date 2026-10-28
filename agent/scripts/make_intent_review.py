"""Generate the scholar's review sheets for the intent datasets (M3b-P32).

    python scripts/make_intent_review.py            # the held-out set, every row
    python scripts/make_intent_review.py --train    # 5 generated sentences per intent

A training sample is drawn per review round. Round 1 checked grammar 1.0.0; after
its defects were fixed the set was regenerated and round 2 draws a fresh sample
with its own seed, written beside round 1's sheet, which stays as evidence.

The held-out set was drafted separately from, and committed before, the training
grammar; the scholar reviews every row and may relabel it, rewrite it or drop it.
A row the scholar changes is the scholar's. The training sample checks the grammar:
at least 95% of it must be judged correctly labelled. Both sheets show the label,
because these are reviews, not blind annotations: the blind measurement is the
classifier's, made later against the reviewed labels.
"""

from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    INTENTS_DIR,
    TRAIN_1_1_PATH,
    IntentExample,
    load_examples,
    load_seed,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

HELDOUT_REVIEW = INTENTS_DIR / "heldout_review.csv"
TRAIN_REVIEW = INTENTS_DIR / "train_review_sample.csv"
TRAIN_ROUND = 2  # the review round the current training set is checked in
SAMPLE_PER_INTENT = 5

HELDOUT_COLUMNS = [
    "id",
    "domain",
    "text",
    "proposed_intent",
    "label_correct(Y/N)",
    "corrected_intent",
    "natural(Y/N)",
    "keep(Y/N)",
    "edited_text",
    "note",
]
TRAIN_COLUMNS = [
    "id",
    "domain",
    "frame_id",
    "text",
    "intent",
    "label_correct(Y/N)",
    "natural(Y/N)",
    "note",
]


def train_review_path(round_no: int = TRAIN_ROUND) -> Path:
    """Round 1's sheet keeps its original name; later rounds are numbered."""
    if round_no == 1:
        return TRAIN_REVIEW
    return TRAIN_REVIEW.with_name(f"train_review_sample_round{round_no}.csv")


def train_seed_name(round_no: int = TRAIN_ROUND) -> str:
    return "intent_review_sample" + ("" if round_no == 1 else f"_round{round_no}")


def train_sample(examples: list[IntentExample], seed: int) -> list[IntentExample]:
    """A fixed number of generated (not seed) sentences per intent, drawn reproducibly."""
    rng = random.Random(seed)
    picked: list[IntentExample] = []
    for label in TaxonomyLoader().labels():
        pool = [e for e in examples if e.intent == label and e.source.value == "template"]
        picked += sorted(rng.sample(pool, SAMPLE_PER_INTENT), key=lambda e: e.id)
    return picked


def main() -> int:
    train = "--train" in sys.argv[1:]
    out = train_review_path() if train else HELDOUT_REVIEW
    if out.exists():
        print(f"ERROR: {out} exists; it may hold a review in progress.", file=sys.stderr)
        return 1

    # utf-8-sig so a spreadsheet opens it as UTF-8; LF to match .gitattributes
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        if train:
            rows = train_sample(load_examples(TRAIN_1_1_PATH), load_seed(train_seed_name()))
            writer.writerow(TRAIN_COLUMNS)
            for e in rows:
                writer.writerow([e.id, e.domain, e.frame_id, e.text, e.intent, "", "", ""])
        else:
            rows = load_examples(HELDOUT_PATH)
            writer.writerow(HELDOUT_COLUMNS)
            for e in rows:
                writer.writerow([e.id, e.domain, e.text, e.intent or "OUT_OF_SCOPE"] + [""] * 6)
    print(f"Wrote {len(rows)} rows to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
