import json
import re
from pathlib import Path

CLAUSES_FILE = Path("corpus/clauses/clauses_tagged.jsonl")
RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
OUT_FILE = Path("corpus/clauses/clause_map.jsonl")

DEFINITION_RE = re.compile(
    r"'[^']+'\s+means\b|\"[^\"]+\"\s+means\b"
    r"|\bfor the purpose[s]? of\b|\bis defined as\b|\bshall mean\b",
    re.IGNORECASE,
)

OBLIGATION_RE = re.compile(
    r"\bshall not\b|\bmust not\b|\bnot\s+permitted\b|\bshall\b|\bmust\b"
    r"|\bis required to\b|\bare required to\b|\bshould\b|\bis recommended\b|\bmay\b",
    re.IGNORECASE,
)


def classify_unmapped(raw_text: str) -> tuple[str, str]:
    text = raw_text.strip()
    if len(text) < 60:
        return "structural", "text_too_short"
    if DEFINITION_RE.search(text):
        return "definitional", "definitional_clause"
    if not OBLIGATION_RE.search(text):
        return "no_obligation", "no_modal_verbs"
    return "parse_failed", "modal_verbs_no_rule_extracted"


rules_by_clause: dict[str, list[str]] = {}
with RULES_FILE.open(encoding="utf-8") as f:
    for line in f:
        rule = json.loads(line)
        cid = rule["clause_id"]
        rules_by_clause.setdefault(cid, []).append(rule["rule_id"])

records: list[dict] = []
with CLAUSES_FILE.open(encoding="utf-8") as f:
    for line in f:
        clause = json.loads(line)
        cid = clause["clause_id"]
        rule_ids = rules_by_clause.get(cid, [])
        if rule_ids:
            status = "mapped"
            reason = None
        else:
            status, reason = classify_unmapped(clause.get("raw_text", ""))
        records.append(
            {
                "clause_id": cid,
                "framework": clause["framework"],
                "source_anchor": clause["source_anchor"],
                "rule_count": len(rule_ids),
                "mapping_status": status,
                "flag_reason": reason,
                "rule_ids": rule_ids,
            }
        )

with OUT_FILE.open("w", encoding="utf-8", newline="\n") as f:
    for rec in records:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")

total = len(records)
counts: dict[str, int] = {}
for rec in records:
    counts[rec["mapping_status"]] = counts.get(rec["mapping_status"], 0) + 1

print(f"Clauses  : {CLAUSES_FILE}")
print(f"Rules    : {RULES_FILE}")
print(f"Output   : {OUT_FILE}")
print(f"\nMapping summary ({total} total):")
for status in ["mapped", "no_obligation", "structural", "definitional", "parse_failed"]:
    n = counts.get(status, 0)
    print(f"  {status:<14}: {n:4d}  ({n / total * 100:.1f}%)")
flagged = total - counts.get("mapped", 0)
print(f"\nFlagged (non-mapped): {flagged} — all annotated, zero silent truncation.")
