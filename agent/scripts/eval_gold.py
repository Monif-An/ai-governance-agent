import json
import sys
from collections import defaultdict
from pathlib import Path

# Policy Parsing Accuracy over the 30-clause gold standard: the FS §7 acceptance
# criterion that answers RQ1. Target >= 90%.
#
# The gold file carries its own snapshot of each clause, so this script used to be
# able to report a figure describing a corpus that no longer existed -- which is
# exactly what happened between P12 and M3a-P30R, and why 22/30 = 73.3% could not
# move however much the extraction improved. Since M3a-P30S the snapshot is checked
# against the live corpus first and a mismatch is fatal, not cosmetic: a stale
# figure must not be obtainable quietly.

GOLD = Path("corpus/gold/gold_standard.jsonl")
CLAUSES = Path("corpus/clauses/clauses.jsonl")

TARGET_ACCURACY = 90.0
VERDICTS = ("text_correct", "anchor_correct", "segmentation_correct")
FRAMEWORKS = ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def passed(record: dict) -> bool:
    return all(record["gold"][field] for field in VERDICTS)


def check_drift(gold: list[dict], clauses: dict[str, dict]) -> list[str]:
    """Every gold record must still describe the clause it claims to describe."""
    drift: list[str] = []
    for record in gold:
        clause_id = record["clause_id"]
        clause = clauses.get(clause_id)
        if clause is None:
            drift.append(f"{clause_id}: no longer in the corpus")
            continue
        if clause["raw_text"] != record["raw_text"]:
            drift.append(
                f"{clause_id}: raw_text differs from the corpus "
                f"({len(record['raw_text'].split())} tokens annotated, "
                f"{len(clause['raw_text'].split())} now)"
            )
        if clause["source_anchor"] != record["source_anchor"]:
            drift.append(
                f"{clause_id}: source_anchor differs -- annotated "
                f"{record['source_anchor']!r}, corpus says {clause['source_anchor']!r}"
            )
    return drift


def main() -> int:
    gold = load_jsonl(GOLD)
    clauses = {c["clause_id"]: c for c in load_jsonl(CLAUSES)}

    drift = check_drift(gold, clauses)
    if drift:
        print(f"STALE: {len(drift)} gold clause(s) no longer match the corpus.", file=sys.stderr)
        for item in drift:
            print(f"  {item}", file=sys.stderr)
        print(
            "\nThe annotations describe text that is no longer in the corpus, so any "
            "figure computed from them would be meaningless. Re-point the gold set at "
            "the corpus and re-annotate:\n"
            "  python scripts/refresh_gold.py\n"
            "  python scripts/make_gold_worksheet.py",
            file=sys.stderr,
        )
        return 1

    total = correct = 0
    errors: list[str] = []
    skipped: list[str] = []
    by_fw: dict[str, list[bool]] = defaultdict(list)

    for record in gold:
        if record["gold"]["text_correct"] is None:
            skipped.append(record["clause_id"])
            continue
        total += 1
        ok = passed(record)
        by_fw[record["framework"]].append(ok)
        if ok:
            correct += 1
        else:
            errors.append(record["clause_id"])

    if skipped:
        print(f"WARNING: {len(skipped)} clause(s) not yet annotated - skipped:")
        for clause_id in skipped:
            print(f"  {clause_id}")

    if total == 0:
        print("No annotated clauses found.")
        return 0

    acc = correct / total * 100
    round_label = max(record.get("annotation_round", 1) for record in gold)
    print(
        f"\nParsing accuracy (annotation round {round_label}): " f"{correct}/{total} = {acc:.1f}%"
    )
    if skipped:
        # Once verdicts are carried forward, a partial round can look complete: in
        # P30T round 3 opened at 21/22 with only the eight re-segmented clauses
        # missing. A subset is not the acceptance figure, so no verdict is given.
        print(
            f"Target >= {TARGET_ACCURACY}%  ->  NOT JUDGED: round incomplete, "
            f"{len(skipped)} of {len(gold)} clause(s) unannotated. Do not report this figure."
        )
    else:
        print(f"Target >= {TARGET_ACCURACY}%  ->  {'PASS' if acc >= TARGET_ACCURACY else 'FAIL'}")

    print("\nPer-framework breakdown:")
    for framework in FRAMEWORKS:
        results = by_fw.get(framework, [])
        if results:
            fw_correct = sum(results)
            fw_acc = fw_correct / len(results) * 100
            status = "PASS" if fw_acc >= TARGET_ACCURACY else "FAIL"
            print(f"  {framework:<16} {fw_correct}/{len(results)} = {fw_acc:5.1f}%  {status}")

    if errors:
        print(f"\nFailed extraction ({len(errors)}):")
        for clause_id in errors:
            print(f"  {clause_id}")

    carried = [r["clause_id"] for r in gold if r.get("verdict_round", round_label) < round_label]
    if carried:
        print(
            f"\n{len(carried)} verdict(s) carried forward unchanged: text and anchor are "
            "byte-identical to what an earlier round annotated."
        )

    rounds = frozen_rounds(round_label)
    for number, records in rounds:
        label = "P12, frozen" if number == 1 else "frozen"
        prior_pass = sum(1 for r in records if passed(r))
        print(
            f"\nRound {number} ({label}): {prior_pass}/{len(records)} = "
            f"{prior_pass / len(records) * 100:.1f}%"
        )
    if rounds:
        report_delta(gold, *rounds[-1])

    return 0


def frozen_rounds(current: int) -> list[tuple[int, list[dict]]]:
    """Every earlier round that was frozen to a file of its own, oldest first."""
    found: list[tuple[int, list[dict]]] = []
    for number in range(1, current):
        path = GOLD.with_name(f"gold_standard_round{number}.jsonl")
        if path.exists():
            found.append((number, load_jsonl(path)))
    return found


def report_delta(gold: list[dict], number: int, previous: list[dict]) -> None:
    """Name every verdict that changed since the previous round.

    The supervisor spot-check reads this list: a verdict that moved is the one
    that needs a second pair of eyes, and the reason beside it is what makes the
    change auditable rather than asserted.
    """
    before = {r["clause_id"]: r for r in previous}
    changed: list[tuple[str, str, str, str]] = []
    for record in gold:
        if record["gold"]["text_correct"] is None:
            continue
        old = before.get(record["clause_id"])
        if old is None:
            sub = record.get("substituted_for", {})
            changed.append(
                (
                    record["clause_id"],
                    f"substituted for {sub.get('clause_id', '?')}",
                    "PASS" if passed(record) else "FAIL",
                    record["gold"].get("reason", ""),
                )
            )
            continue
        was = "PASS" if passed(old) else "FAIL"
        now = "PASS" if passed(record) else "FAIL"
        if was != now:
            changed.append((record["clause_id"], was, now, record["gold"].get("reason", "")))

    if not changed:
        print(f"\nNo verdict changed since round {number}.")
        return

    print(
        f"\nVerdicts that changed since round {number} ({len(changed)}) "
        "-- for the supervisor spot-check:"
    )
    for clause_id, was, now, reason in changed:
        print(f"  {clause_id:<24} {was} -> {now}")
        if reason:
            print(f"      reason: {reason}")


if __name__ == "__main__":
    sys.exit(main())
