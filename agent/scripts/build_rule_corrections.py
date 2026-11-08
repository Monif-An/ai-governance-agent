"""Build the curated rule corrections from the supervisor's pre-freeze memo (M3a-P30AD).

    python scripts/build_rule_corrections.py            # write the corrections file
    python scripts/build_rule_corrections.py --check    # fail if it is not a fresh build

Reads ``docs/Supervisor Checks/Point30Y_PreFreeze_Memo_rules.csv`` (one row per rule the
supervisor judged) and writes ``corpus/taxonomy/rule_corrections.json``, which
enrichment applies:

- ``obligated_party``: the party the rule binds, read by the supervisor (canonical
  form, ``src.parties``), for every row that names one;
- ``rule_kind = exception``: a carve-out ("shall not apply ...") that is context of
  another rule, never a duty on its own (memo D-1);
- ``obligation``: a corrected obligation where the memo's differs from the stored one;
- ``retire``: a sentence the memo reads as no rule at all.

The CSV is the source; the JSON is never edited by hand. A row the scholar does not
apply is listed in ``NOT_APPLIED`` with the reason, and recorded in the output.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.parties import canonical_party  # noqa: E402

MEMO_CSV = Path("../docs/Supervisor Checks/Point30Y_PreFreeze_Memo_rules.csv")
OUT = Path("corpus/taxonomy/rule_corrections.json")
EXTRACTED = Path("corpus/rules/rules.jsonl")
VERSION = "1.0.0"
OBLIGATIONS = ("mandatory", "prohibited", "recommended", "permitted")
NOT_A_RULE = "not a rule"
FINDING = "Sup_finding(CONFIRMED/REJECTED/PARTLY)"

# Rows of the memo that are not applied, with the reason (kept in the output).
NOT_APPLIED: dict[str, str] = {
    "EU-5(d)-0101-R01": (
        "The sentence is the Art. 5(1)(d) prohibition itself (predictive policing based "
        "solely on profiling), with its carve-out after the semicolon; marking it an "
        "exception would remove a prohibited practice. Kept as stored, for the "
        "supervisor's signed review."
    ),
}


def build(memo_csv: Path = MEMO_CSV) -> dict:
    """The corrections document built from the memo CSV and the current corpus."""
    # The extractor's output, before any correction: the corrections apply to it.
    with EXTRACTED.open(encoding="utf-8") as fh:
        stored = {r["rule_id"]: r for r in map(json.loads, fh)}
    corrections = []
    skipped = []
    with memo_csv.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            rule_id = row["rule_id"].strip()
            if not rule_id or row[FINDING].strip() == "REJECTED":
                continue
            if rule_id in NOT_APPLIED:
                skipped.append(
                    {"rule_id": rule_id, "memo_row": int(row["#"]), "reason": NOT_APPLIED[rule_id]}
                )
                continue
            rule = stored[rule_id]
            entry: dict = {
                "rule_id": rule_id,
                "memo_row": int(row["#"]),
                "memo_class": row["Sup_class"].strip(),
            }
            obligation = row["Sup_correct_obligation"].strip()
            if obligation == NOT_A_RULE and entry["memo_class"] != "CARVE_OUT":
                entry["retire"] = True
            else:
                if entry["memo_class"] == "CARVE_OUT":
                    entry["rule_kind"] = "exception"
                party_text = row["Sup_obligated_party"].strip()
                party = canonical_party(party_text)
                if party is not None:
                    entry["obligated_party"] = party
                    entry["obligated_party_text"] = party_text
                if obligation in OBLIGATIONS and obligation != rule["obligation"]:
                    entry["obligation"] = obligation
            entry["note"] = " ".join(row["Sup_note"].split())
            corrections.append(entry)
    corrections.sort(key=lambda e: e["memo_row"])
    return {
        "corrections_version": VERSION,
        "source": "docs/Supervisor Checks/Point30Y_PreFreeze_Memo_rules.csv",
        "description": (
            "Curated corrections from the supervisor's pre-freeze memo, applied at "
            "enrichment: the party a rule binds, carve-outs marked as exceptions, "
            "corrected obligations, and sentences that are not rules. Built by "
            "scripts/build_rule_corrections.py; never edited by hand."
        ),
        "corrections": corrections,
        "not_applied": skipped,
    }


def render(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if not a fresh build")
    args = parser.parse_args()
    text = render(build())
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != text:
            print(f"STALE: {OUT} differs from a fresh build")
            return 1
        print("OK")
        return 0
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"{len(json.loads(text)['corrections'])} corrections -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
