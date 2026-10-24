import csv
import json
import sys
from pathlib import Path

# Merge a filled worksheet into the gold standard (M3a-P30S, any round since M3a-P30T).
#
# Validates before it writes anything: every clause awaiting a verdict present, no
# invented ids, no clause whose verdict was carried forward, every verdict parses as
# a boolean, and every clause carries a reason. A partial worksheet is refused rather
# than written, because a half-annotated gold set scores as if the missing clauses
# did not exist.
#
# Run from agent/:  python scripts/ingest_gold.py

GOLD = Path("corpus/gold/gold_standard.jsonl")


def worksheet_for(round_no: int) -> Path:
    return GOLD.with_name(f"gold_round{round_no}_worksheet.csv")


TRUTHY = {"true", "t", "yes", "y", "1", "pass"}
FALSY = {"false", "f", "no", "n", "0", "fail"}
VERDICTS = ("text_correct", "anchor_correct", "segmentation_correct")


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def parse_verdict(raw: str) -> bool | None:
    value = raw.strip().lower()
    if value in TRUTHY:
        return True
    if value in FALSY:
        return False
    return None


def main() -> int:
    if not GOLD.exists():
        print(f"ERROR: run from agent/ -- {GOLD} not found", file=sys.stderr)
        return 1

    gold = load_jsonl(GOLD)
    round_no = max(record.get("annotation_round", 1) for record in gold)
    worksheet = worksheet_for(round_no)
    if not worksheet.exists():
        print(f"ERROR: {worksheet} not found", file=sys.stderr)
        return 1
    expected = {record["clause_id"] for record in gold if record["gold"]["text_correct"] is None}
    carried = {record["clause_id"] for record in gold} - expected

    with worksheet.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    problems: list[str] = []
    filled: dict[str, dict] = {}

    for i, row in enumerate(rows, start=2):  # row 1 is the header
        clause_id = (row.get("clause_id") or "").strip()
        if not clause_id:
            problems.append(f"row {i}: no clause_id")
            continue
        if clause_id in carried:
            problems.append(
                f"row {i}: {clause_id} keeps its round-{round_no - 1} verdict "
                "(text and anchor unchanged) and is not open for re-annotation"
            )
            continue
        if clause_id not in expected:
            problems.append(f"row {i}: {clause_id!r} is not one of the 30 gold clauses")
            continue
        if clause_id in filled:
            problems.append(f"row {i}: {clause_id} appears twice")
            continue

        parsed: dict[str, bool] = {}
        for field in VERDICTS:
            verdict = parse_verdict(row.get(field) or "")
            if verdict is None:
                problems.append(
                    f"row {i} ({clause_id}): {field} is {row.get(field)!r} -- "
                    "expected TRUE or FALSE"
                )
            else:
                parsed[field] = verdict

        reason = (row.get("reason") or "").strip()
        if not reason:
            problems.append(f"row {i} ({clause_id}): no reason given")

        if len(parsed) == len(VERDICTS) and reason:
            filled[clause_id] = {**parsed, "reason": reason}

    for clause_id in sorted(expected - set(filled)):
        if not any(clause_id in problem for problem in problems):
            problems.append(f"{clause_id}: no row in the worksheet")

    if problems:
        print(f"ERROR: the worksheet is not ready ({len(problems)} problem(s)):", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        print(f"\nNothing written. {GOLD} is unchanged.", file=sys.stderr)
        return 1

    for record in gold:
        if record["clause_id"] in filled:
            record["gold"].update(filled[record["clause_id"]])
            record["verdict_round"] = round_no

    with GOLD.open("w", encoding="utf-8", newline="\n") as f:
        for record in gold:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    passes = sum(1 for r in gold if all(r["gold"][field] for field in VERDICTS))
    print(f"Merged {len(filled)} annotations into {GOLD}")
    print(f"  all three criteria true: {passes}/{len(gold)}")
    print("\nNext: python scripts/eval_gold.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
