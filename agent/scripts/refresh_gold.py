import json
import sys
from pathlib import Path

# Re-point the 30-clause gold standard at today's corpus, ready for a blind
# second round of annotation (M3a-P30S).
#
# eval_gold.py scores the gold file and nothing else, and each gold record carries
# its own raw_text snapshot taken at P12 together with the verdicts made against
# that snapshot. So the figure describes the corpus as it was in P12 however much
# the corpus has since changed -- which is why P30Q and P30R could not move
# 22/30 = 73.3%. This script refreshes the snapshot, clears the verdicts, and
# preserves the P12 round as its own file so both rounds remain reportable.
#
# Run once, from agent/:  python scripts/refresh_gold.py

GOLD = Path("corpus/gold/gold_standard.jsonl")
ROUND1 = Path("corpus/gold/gold_standard_round1.jsonl")
CLAUSES = Path("corpus/clauses/clauses.jsonl")

# Clauses retired by P30Q, mapped to the clause that now carries byte-identically
# the same sampled sentences. Both were Article 113 mis-anchors -- Article 113 had
# swallowed all thirteen annexes -- and both had been annotated anchor_correct,
# so the P12 figure over-credited the corpus. Substituting rather than dropping
# keeps round 1 and round 2 annotating the same 30 passages, which is what makes
# the two figures comparable. Verified exact: same text, same token count.
SUBSTITUTIONS = {
    "EU-113(b)-0559": "EU-AnnexIII(b)-0889",
    "EU-113(b)-0605": "EU-AnnexVII(b)-0939",
}
SUBSTITUTION_REASON = (
    "Retired by M3a-P30Q: the clause was Article-113-anchored text that in fact "
    "belonged to an annex. The replacement carries the identical sampled sentences "
    "under the correct anchor."
)

ANNOTATION_ROUND = 2


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> int:
    if not GOLD.exists() or not CLAUSES.exists():
        print(f"ERROR: run from agent/ -- {GOLD} or {CLAUSES} not found", file=sys.stderr)
        return 1

    gold = load_jsonl(GOLD)
    live = {c["clause_id"]: c for c in load_jsonl(CLAUSES)}

    if any(record.get("annotation_round") == ANNOTATION_ROUND for record in gold):
        print(
            f"ERROR: {GOLD} is already at round {ANNOTATION_ROUND}. Refusing to clear "
            "verdicts a second time -- that would discard the round in progress.",
            file=sys.stderr,
        )
        return 1

    # Resolve every record before writing anything, so a missing clause cannot
    # leave a half-refreshed gold set behind.
    resolved: list[tuple[dict, str, dict]] = []
    unresolved: list[str] = []
    for record in gold:
        clause_id = record["clause_id"]
        target = SUBSTITUTIONS.get(clause_id, clause_id)
        clause = live.get(target)
        if clause is None:
            unresolved.append(f"{clause_id} -> {target}")
            continue
        resolved.append((record, target, clause))

    if unresolved:
        print(
            "ERROR: these gold clauses are neither in the corpus nor substitutable:",
            file=sys.stderr,
        )
        for item in unresolved:
            print(f"  {item}", file=sys.stderr)
        return 1

    if not ROUND1.exists():
        # Copied line by line rather than byte for byte: .gitattributes declares
        # LF, and the P12 file predates that, so a straight copy carries CRLF
        # into a new file and trips the mixed-line-ending hook.
        with ROUND1.open("w", encoding="utf-8", newline="\n") as f:
            for line in GOLD.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    f.write(line + "\n")
        print(f"Preserved the P12 annotations -> {ROUND1}")
    else:
        print(f"{ROUND1} already exists, left untouched")

    out: list[dict] = []
    substituted = 0
    refreshed = 0
    for record, target, clause in resolved:
        fresh = {
            "clause_id": clause["clause_id"],
            "framework": clause["framework"],
            "source_anchor": clause["source_anchor"],
            "raw_text": clause["raw_text"],
            "manual_review_required": clause["manual_review_required"],
            "terms": record.get("terms", []),
            "annotation_round": ANNOTATION_ROUND,
            "gold": {
                "text_correct": None,
                "anchor_correct": None,
                "segmentation_correct": None,
                "reason": "",
            },
        }
        if target != record["clause_id"]:
            fresh["substituted_for"] = {
                "clause_id": record["clause_id"],
                "source_anchor": record["source_anchor"],
                "reason": SUBSTITUTION_REASON,
            }
            substituted += 1
        if fresh["raw_text"] != record["raw_text"]:
            refreshed += 1
        out.append(fresh)

    with GOLD.open("w", encoding="utf-8", newline="\n") as f:
        for record in out:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"\nWrote {len(out)} clauses to {GOLD} at annotation round {ANNOTATION_ROUND}")
    print(f"  substituted : {substituted}")
    print(f"  text refreshed: {refreshed}")
    print(f"  verdicts cleared: {len(out)} (all three fields, every clause)")
    print("\nNext: python scripts/make_gold_worksheet.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
