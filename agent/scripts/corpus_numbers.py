"""The corpus numbers the thesis quotes, counted from the frozen corpus (M6-P54/P55).

    python scripts/corpus_numbers.py --write   # agent/reproducibility/thesis/corpus_numbers.json
    python scripts/corpus_numbers.py --check   # rebuild and compare byte for byte

The thesis numbers registry (``docs/thesis/numbers.json``) points into this file, so every
corpus count the thesis states is computed from the corpus, never typed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

AGENT = Path(__file__).resolve().parent.parent
CORPUS = AGENT / "corpus"
OUT = AGENT / "reproducibility" / "thesis" / "corpus_numbers.json"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def _counts(values: list[Any]) -> dict[str, int]:
    c = Counter("unknown" if v is None else str(v) for v in values)
    return dict(sorted(c.items(), key=lambda kv: (-kv[1], kv[0])))


def numbers() -> dict[str, Any]:
    freeze = json.loads((CORPUS / "corpus_freeze.json").read_text(encoding="utf-8"))
    clauses = _jsonl(CORPUS / "clauses" / "clauses.jsonl")
    rules = _jsonl(CORPUS / "rules" / "rules_enriched.jsonl")
    intents = json.loads((CORPUS / "taxonomy" / "action_intents.json").read_text(encoding="utf-8"))[
        "intents"
    ]
    kinds = json.loads((CORPUS / "taxonomy" / "system_kinds.json").read_text(encoding="utf-8"))[
        "intents"
    ]
    frameworks = sorted({r["framework"] for r in rules})
    principles = sorted({p for r in rules for p in (r.get("ethical_principle") or [])})
    overlay = {
        # Rules carrying each ethical principle (multi-label), per framework, and each
        # framework's share: the EU contributes most rules, so shares compare frameworks.
        "principle_by_framework": {
            p: {
                fw: sum(
                    r["framework"] == fw and p in (r.get("ethical_principle") or []) for r in rules
                )
                for fw in frameworks
            }
            for p in principles
        },
        "principle_share_by_framework": {
            p: {
                fw: round(
                    sum(
                        r["framework"] == fw and p in (r.get("ethical_principle") or [])
                        for r in rules
                    )
                    / sum(r["framework"] == fw for r in rules),
                    4,
                )
                for fw in frameworks
            }
            for p in principles
        },
        # As corpus/overlay/overlay_long.csv: primary category x obligation x framework.
        "category_obligation_framework": {
            f"{r_cat}|{obl}|{fw}": n
            for (r_cat, obl, fw), n in sorted(
                Counter(
                    (r.get("category") or "null", r.get("obligation"), r["framework"])
                    for r in rules
                ).items()
            )
        },
        "oversight_principle_tag": sum(
            "human_oversight" in (r.get("ethical_principle") or []) for r in rules
        ),
        "oversight_category_primary": sum(r.get("category") == "oversight" for r in rules),
    }
    return {
        "description": "Counts over the frozen corpus, for the thesis (scripts/corpus_numbers.py). Source documents are the corpus's frameworks: the EU AI Act, NIST AI RMF, NITI Aayog parts 1 and 2, and the two CAC regulations.",
        "overlay": overlay,
        "freeze": {"version": freeze["version"], "date": freeze["date"]},
        "source_documents": len({c["framework"] for c in clauses}),
        "clauses": {
            "total": len(clauses),
            "by_framework": _counts([c["framework"] for c in clauses]),
            "manual_review_required": sum(bool(c.get("manual_review_required")) for c in clauses),
        },
        "rules": {
            "total": len(rules),
            "by_framework": _counts([r["framework"] for r in rules]),
            "by_kind": _counts([r.get("rule_kind") for r in rules]),
            "by_obligated_party": _counts([r.get("obligated_party") for r in rules]),
            "by_obligation": _counts([r.get("obligation") for r in rules]),
            "by_severity": _counts([r.get("severity") for r in rules]),
            "by_autonomy_level": {
                level: sum(r.get("autonomy_level") == level for r in rules)
                for level in (
                    "unspecified",
                    "advisory",
                    "human_in_the_loop",
                    "human_on_the_loop",
                    "fully_autonomous",
                )
            },
            "by_principle_source": _counts([r.get("principle_source") for r in rules]),
            "oversight_required": sum(bool(r.get("oversight_required")) for r in rules),
            "manual_review_required": sum(bool(r.get("manual_review_required")) for r in rules),
            "prohibited_and_critical": sum(
                r.get("obligation") == "prohibited" and r.get("severity") == "critical"
                for r in rules
            ),
        },
        # EU AI Act rules by article or annex (from the source anchor): which provisions
        # the parser drew most rules from (thesis 2.2.1, C-05).
        "eu_rules_by_provision": _counts(
            [
                (
                    re.match(r"EU-(Art\d+|Annex[IVX]+)", r["source_anchor"])
                    or [None, r["source_anchor"]]
                )[1]
                for r in rules
                if r["framework"] == "EU_AI_ACT"
            ]
        ),
        "clause_map": {
            "by_mapping_status": _counts(
                [m.get("mapping_status") for m in _jsonl(CORPUS / "clauses" / "clause_map.jsonl")]
            ),
        },
        "intents": {"total": len(intents), "by_domain": _counts([i["domain"] for i in intents])},
        "kinds_of_system": {
            "high_risk": sum(bool(k["high_risk"]) for k in kinds),
            "conditional": sum(bool(k.get("conditional")) for k in kinds),
            "not_high_risk": sum(not k["high_risk"] for k in kinds),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    data = (json.dumps(numbers(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(data)
        print(f"wrote {OUT.relative_to(AGENT)}")
        return 0
    ok = OUT.exists() and OUT.read_bytes() == data
    print("OK" if ok else "DRIFT: corpus_numbers.json differs from the corpus")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
