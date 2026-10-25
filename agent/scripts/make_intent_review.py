"""Generate the scholar's review sheet for the held-out set (M3b-P32).

The held-out set was drafted separately from, and committed before, the training
grammar; the scholar reviews every row and may relabel it, rewrite it or drop it.
A row the scholar changes is the scholar's. The sheet carries the proposed label
because this is a review, not a blind annotation: the blind measurement is the
classifier's, made later against the reviewed labels.

    python scripts/make_intent_review.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import HELDOUT_PATH, INTENTS_DIR, load_examples  # noqa: E402

REVIEW = INTENTS_DIR / "heldout_review.csv"
COLUMNS = [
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


def main() -> int:
    if REVIEW.exists():
        print(f"ERROR: {REVIEW} exists; it may hold a review in progress.", file=sys.stderr)
        return 1
    examples = load_examples(HELDOUT_PATH)
    # utf-8-sig so a spreadsheet opens it as UTF-8; LF to match .gitattributes
    with REVIEW.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(COLUMNS)
        for e in examples:
            label = e.intent or "OUT_OF_SCOPE"
            writer.writerow([e.id, e.domain, e.text, label, "", "", "", "", "", ""])
    print(f"Wrote {len(examples)} rows to {REVIEW}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
