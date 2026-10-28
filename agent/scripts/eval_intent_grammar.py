"""Grammar 1.2: the scholar's review of the rewritten frames, then 1.2 against 1.1 (M3b-P38).

Grammar 1.2 revises five frames on grouped-CV evidence from the P37 error analysis
(``point38_plan.md §1``). This script runs the point's stages, committed in between:

    python scripts/eval_intent_grammar.py --review     # 20 sentences from the changed frames
    (the scholar marks label_correct and natural, as in P32's rounds 1 and 2)
    python scripts/eval_intent_grammar.py --select     # ingest the review; 1.2 vs 1.1 on grouped CV
    git commit                                         # the ship decision, before any test number
    python scripts/eval_intent_grammar.py --evaluate   # the test sets once, post-hoc
    python scripts/eval_intent_grammar.py --check      # recompute, diff the JSON
"""

from __future__ import annotations

import argparse
import csv
import random
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import TRAIN_PATH, IntentExample, load_examples, load_seed  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_intent_review import TRAIN_COLUMNS, train_review_path, train_seed_name  # noqa: E402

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--review", action="store_true")
    args = parser.parse_args(argv)

    if args.review:
        if REVIEW_PATH.exists():
            print(f"{REVIEW_PATH.name} exists; it may hold a review in progress.")
            return 1
        n = write_review(REVIEW_PATH)
        print(f"wrote {n} rows to {REVIEW_PATH.name}")
        return 0
    return 1  # pragma: no cover - argparse requires a stage


if __name__ == "__main__":
    sys.exit(main())
