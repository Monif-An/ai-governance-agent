import json
import sys
from pathlib import Path

# Re-point the 30-clause gold standard at today's corpus and open the next round
# of annotation (M3a-P30S, generalised in M3a-P30T).
#
# eval_gold.py scores the gold file and nothing else, and each gold record carries
# its own raw_text snapshot together with the verdicts made against it. So once the
# corpus changes, the figure describes a corpus that no longer exists -- which is
# why P30Q and P30R could not move 22/30 = 73.3%. This script freezes the finished
# round as a file of its own, refreshes every snapshot from the corpus, and opens
# the next round.
#
# Round 1 -> 2 cleared every verdict: the P12 verdicts were frozen against text
# that had since changed, and three of its passes rested on OCR artefacts that no
# longer existed. From round 2 on, a record whose text AND anchor are byte-identical
# to what was annotated keeps its verdict -- it still describes the same thing --
# and records the round that made it; any other record is cleared for blind
# re-annotation. The drift guard in eval_gold.py decides which is which, not a list.
#
# Run from agent/, once per round:  python scripts/refresh_gold.py

GOLD = Path("corpus/gold/gold_standard.jsonl")
CLAUSES = Path("corpus/clauses/clauses.jsonl")

# Clauses retired by P30Q, mapped to the clause that now carries byte-identically
# the same sampled sentences. Both were Article 113 mis-anchors -- Article 113 had
# swallowed all thirteen annexes -- and both had been annotated anchor_correct,
# so the P12 figure over-credited the corpus. Substituting rather than dropping
# keeps every round annotating the same 30 passages, which is what makes the
# figures comparable. Verified exact: same text, same token count.
SUBSTITUTIONS = {
    "EU-113(b)-0559": "EU-AnnexIII(b)-0889",
    "EU-113(b)-0605": "EU-AnnexVII(b)-0939",
}
SUBSTITUTION_REASON = (
    "Retired by M3a-P30Q: the clause was Article-113-anchored text that in fact "
    "belonged to an annex. The replacement carries the identical sampled sentences "
    "under the correct anchor."
)

VERDICTS = ("text_correct", "anchor_correct", "segmentation_correct")


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def frozen_path(round_no: int) -> Path:
    return GOLD.with_name(f"gold_standard_round{round_no}.jsonl")


def current_round(gold: list[dict]) -> int:
    return max(record.get("annotation_round", 1) for record in gold)


def next_round(gold: list[dict], live: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """Return the gold set for the next round, or the clauses that block it.

    Refuses while any record is unannotated: opening a new round then would
    discard the round in progress.
    """
    round_no = current_round(gold)
    pending = [r["clause_id"] for r in gold if r["gold"]["text_correct"] is None]
    if pending:
        return [], [f"{cid}: round {round_no} is not finished" for cid in pending]

    out: list[dict] = []
    unresolved: list[str] = []
    for record in gold:
        target = SUBSTITUTIONS.get(record["clause_id"], record["clause_id"])
        clause = live.get(target)
        if clause is None:
            unresolved.append(f"{record['clause_id']} -> {target}: not in the corpus")
            continue

        unchanged = (
            target == record["clause_id"]
            and clause["raw_text"] == record["raw_text"]
            and clause["source_anchor"] == record["source_anchor"]
            and round_no > 1
        )
        fresh = {
            "clause_id": clause["clause_id"],
            "framework": clause["framework"],
            "source_anchor": clause["source_anchor"],
            "raw_text": clause["raw_text"],
            "manual_review_required": clause["manual_review_required"],
            "terms": record.get("terms", []),
            "annotation_round": round_no + 1,
            "gold": (
                dict(record["gold"])
                if unchanged
                else {field: None for field in VERDICTS} | {"reason": ""}
            ),
        }
        if unchanged:
            fresh["verdict_round"] = record.get("verdict_round", round_no)
        if "substituted_for" in record:
            fresh["substituted_for"] = record["substituted_for"]
        elif target != record["clause_id"]:
            fresh["substituted_for"] = {
                "clause_id": record["clause_id"],
                "source_anchor": record["source_anchor"],
                "reason": SUBSTITUTION_REASON,
            }
        out.append(fresh)
    return (out, []) if not unresolved else ([], unresolved)


def main() -> int:
    if not GOLD.exists() or not CLAUSES.exists():
        print(f"ERROR: run from agent/ -- {GOLD} or {CLAUSES} not found", file=sys.stderr)
        return 1

    gold = load_jsonl(GOLD)
    live = {c["clause_id"]: c for c in load_jsonl(CLAUSES)}
    round_no = current_round(gold)

    # Resolve every record before writing anything, so a missing clause cannot
    # leave a half-refreshed gold set behind.
    out, problems = next_round(gold, live)
    if problems:
        print(f"ERROR: cannot open round {round_no + 1}:", file=sys.stderr)
        for item in problems:
            print(f"  {item}", file=sys.stderr)
        return 1

    frozen = frozen_path(round_no)
    if not frozen.exists():
        # Line by line rather than byte for byte: .gitattributes declares LF, and
        # the P12 file predates that.
        with frozen.open("w", encoding="utf-8", newline="\n") as f:
            for line in GOLD.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    f.write(line + "\n")
        print(f"Froze round {round_no} -> {frozen}")
    else:
        print(f"{frozen} already exists, left untouched")

    with GOLD.open("w", encoding="utf-8", newline="\n") as f:
        for record in out:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    carried = [r for r in out if r["gold"]["text_correct"] is not None]
    print(f"\nWrote {len(out)} clauses to {GOLD} at annotation round {round_no + 1}")
    print(f"  carried forward (text and anchor unchanged): {len(carried)}")
    print(f"  cleared for blind re-annotation: {len(out) - len(carried)}")
    for record in out:
        if record["gold"]["text_correct"] is None:
            print(f"    {record['clause_id']:24s} {record['source_anchor']}")
    print("\nNext: python scripts/make_gold_worksheet.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
