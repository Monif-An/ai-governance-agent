"""Merge the scholar's intent reviews into the datasets (M3b-P32, commit 2).

    python scripts/ingest_intent_reviews.py

Three sheets, all-or-nothing, in the manner of ``ingest_gold.py``: every sheet is
validated before anything is written, and a partial or tampered sheet is refused.

* ``heldout_review.csv``: every one of the 240 rows judged. A rewrite replaces the
  text, a corrected label replaces the label, ``keep = N`` drops the row. The
  columns the scholar reviewed against (id, domain, text, proposed intent) must be
  as generated, or the verdicts would refer to something else.
* the training review sheet of the current round (``train_review_sample.csv`` for
  round 1, ``train_review_sample_round2.csv`` once the grammar was fixed and the
  set regenerated): evidence only, nothing is written from it. The grammar passes
  when at least 95% of the 100 sampled sentences are correctly labelled;
  naturalness is reported. Earlier rounds' sheets refer to an earlier training set
  and are kept as evidence, not re-checked.
* ``P32_Scholar_Own_40_sentences.csv``: the scholar's own sentences, 2 per intent,
  written before the review sheets were opened. They become
  ``heldout_scholar.jsonl``, reported separately as the fully independent subset.

``register`` is metadata the sheets do not carry: it is assigned below from the
plan's definitions (a request, a description, an event record, a question) and is
never scored.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import (  # noqa: E402
    HELDOUT_PATH,
    INTENTS_DIR,
    SCHOLAR_PATH,
    TRAIN_1_1_PATH,
    IntentExample,
    Register,
    Source,
    load_examples,
    write_examples,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_intent_review import train_review_path  # noqa: E402

TRAIN_REVIEW = train_review_path()

HELDOUT_REVIEW = INTENTS_DIR / "heldout_review.csv"
SCHOLAR_SHEET = INTENTS_DIR / "P32_Scholar_Own_40_sentences.csv"
TRAIN_GATE = 0.95
SCHOLAR_PER_INTENT = 2
OUT_OF_SCOPE = "OUT_OF_SCOPE"
YES, NO = "Y", "N"

# The scholar's rewrites, by the register of the new wording (D-32-6).
REWRITTEN_REGISTERS = {
    "ho-attendance_decision-10": Register.imperative,
    "ho-plagiarism_classification-08": Register.imperative,
    "ho-discharge_decision-05": Register.question,
}

# The scholar's 40 sentences by row number (D-32-7), one letter per row, ten rows a
# line: i(mperative), d(eclarative), l(og), q(uestion). Incident reports and
# complaints describe what happened, so they are declarative.
_SCHOLAR_REGISTER_CODES = (
    "ildiilildd"  # rows 1-10
    "idldidilid"  # rows 11-20
    "ddddillqdd"  # rows 21-30
    "ddidlddiid"  # rows 31-40
)
_CODES = {
    "i": Register.imperative,
    "d": Register.declarative,
    "l": Register.log,
    "q": Register.question,
}
SCHOLAR_REGISTERS = {n: _CODES[c] for n, c in enumerate(_SCHOLAR_REGISTER_CODES, start=1)}


def read_sheet(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _flag(row: dict[str, str], column: str) -> str:
    return row.get(column, "").strip().upper()


def merge_heldout(
    rows: list[dict[str, str]], current: list[IntentExample], labels: set[str]
) -> tuple[list[str], list[IntentExample], Counter[str]]:
    """The reviewed held-out set, or the reasons it cannot be built."""
    problems: list[str] = []
    stats: Counter[str] = Counter()
    by_id = {e.id: e for e in current}
    sheet_ids = [r["id"] for r in rows]
    problems += [f"held-out: {i} is not in the set" for i in sheet_ids if i not in by_id]
    problems += [f"held-out: {i} was not reviewed" for i in by_id if i not in sheet_ids]

    out: list[IntentExample] = []
    for row in rows:
        old = by_id.get(row["id"])
        if old is None:
            continue
        label_ok, keep = _flag(row, "label_correct(Y/N)"), _flag(row, "keep(Y/N)")
        rewrite, corrected = row["edited_text"].strip(), row["corrected_intent"].strip()
        proposed = old.intent or OUT_OF_SCOPE
        # a re-run sees its own rewrite in the set, which is not tampering
        if row["text"] != old.text and old.text != rewrite:
            problems.append(f"held-out: {old.id} text differs from the set")
        if row["domain"] != old.domain or row["proposed_intent"] != proposed:
            problems.append(f"held-out: {old.id} domain or proposed intent was edited")
        if label_ok not in (YES, NO) or keep not in (YES, NO):
            problems.append(f"held-out: {old.id} needs label_correct and keep as Y or N")
            continue
        if label_ok == NO and corrected not in labels | {OUT_OF_SCOPE}:
            problems.append(f"held-out: {old.id} is marked wrong but has no valid correction")
            continue
        if keep == NO:
            stats["dropped"] += 1
            continue
        intent, domain, source = old.intent, old.domain, old.source
        if label_ok == NO:
            stats["relabelled"] += 1
            if corrected == OUT_OF_SCOPE:
                intent, domain, source = None, "other", Source.out_of_scope
            else:
                intent = corrected
        register = old.text_register
        if rewrite and rewrite != row["text"]:
            stats["rewritten"] += 1
        if rewrite:
            if old.id not in REWRITTEN_REGISTERS:
                problems.append(f"held-out: {old.id} was rewritten; give it a register")
                continue
            register = REWRITTEN_REGISTERS[old.id]
        out.append(
            IntentExample(
                id=old.id,
                text=rewrite or old.text,
                intent=intent,
                domain=domain,
                source=source,
                frame_id=None,
                register=register,
            )
        )
    stats["kept"] = len(out)
    return problems, out, stats


def check_train_review(
    rows: list[dict[str, str]], train: list[IntentExample]
) -> tuple[list[str], int, int]:
    """Problems with the sheet, and how many rows were judged correctly labelled / natural."""
    problems: list[str] = []
    by_id = {e.id: e for e in train}
    correct = natural = 0
    for row in rows:
        example = by_id.get(row["id"])
        if example is None:
            problems.append(f"train review: {row['id']} is not in the training set")
            continue
        if (row["text"], row["intent"], row["frame_id"]) != (
            example.text,
            example.intent,
            example.frame_id,
        ):
            problems.append(f"train review: {row['id']} differs from the training set")
        label_ok, is_natural = _flag(row, "label_correct(Y/N)"), _flag(row, "natural(Y/N)")
        if label_ok not in (YES, NO) or is_natural not in (YES, NO):
            problems.append(f"train review: {row['id']} needs label_correct and natural as Y or N")
            continue
        correct += label_ok == YES
        natural += is_natural == YES
    if rows and correct / len(rows) < TRAIN_GATE:
        problems.append(
            f"train review: {correct}/{len(rows)} correctly labelled, below {TRAIN_GATE:.0%}"
        )
    return problems, correct, natural


def build_scholar_set(
    rows: list[dict[str, str]], taxonomy: TaxonomyLoader
) -> tuple[list[str], list[IntentExample]]:
    """The scholar's own sentences as records, 2 per intent, numbered in sheet order."""
    problems: list[str] = []
    domains = {spec.intent: spec.domain for spec in taxonomy.all_intents()}
    counts: Counter[str] = Counter()
    out: list[IntentExample] = []
    for row in rows:
        number, intent = int(row["#"]), row["intent"].strip()
        text = " ".join(row["your_sentence"].split())
        if domains.get(intent) != row["domain"].strip():
            problems.append(f"scholar: row {number} has no {row['domain']} intent {intent!r}")
            continue
        if not text:
            problems.append(f"scholar: row {number} is empty")
            continue
        counts[intent] += 1
        out.append(
            IntentExample(
                id=f"hs-{intent}-{counts[intent]:02d}",
                text=text,
                intent=intent,
                domain=domains[intent],
                source=Source.scholar,
                frame_id=None,
                register=SCHOLAR_REGISTERS[number],
            )
        )
    problems += [
        f"scholar: {label} has {counts[label]}, expected {SCHOLAR_PER_INTENT}"
        for label in sorted(domains)
        if counts[label] != SCHOLAR_PER_INTENT
    ]
    return problems, out


def main() -> int:
    taxonomy = TaxonomyLoader()
    labels = set(taxonomy.labels())

    problems, heldout, stats = merge_heldout(
        read_sheet(HELDOUT_REVIEW), load_examples(HELDOUT_PATH), labels
    )
    train_problems, correct, natural = check_train_review(
        read_sheet(TRAIN_REVIEW), load_examples(TRAIN_1_1_PATH)
    )
    scholar_problems, scholar = build_scholar_set(read_sheet(SCHOLAR_SHEET), taxonomy)
    problems += train_problems + scholar_problems

    if problems:
        print(f"Nothing written: {len(problems)} problem(s):", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1

    write_examples(heldout, HELDOUT_PATH)
    write_examples(scholar, SCHOLAR_PATH)
    print(
        f"held-out: {stats['kept']} kept, {stats['rewritten']} rewritten, "
        f"{stats['relabelled']} relabelled, {stats['dropped']} dropped -> {HELDOUT_PATH.name}"
    )
    n = len(read_sheet(TRAIN_REVIEW))
    print(f"train review: {correct}/{n} correctly labelled, {natural}/{n} natural (gate 95%)")
    print(f"scholar: {len(scholar)} sentences -> {SCHOLAR_PATH.name}")
    print("\nNext: python scripts/validate_intent_dataset.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
