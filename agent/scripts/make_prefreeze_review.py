"""Write the supervisor's pre-freeze review sheets (M3a-P30Y, Phase B, gap G-16).

    python scripts/make_prefreeze_review.py      # from agent/

Three CSV sheets, each with its verdict columns left empty (the supervisor judges
blind to any proposal), plus a short instruction file, in docs/Supervisor Checks/:

A. Re-audit: 20 rules sampled exactly as step 21 was (``random.seed(2026)`` then
   ``random.sample(rules, 20)`` over the corpus in file order), scored on the same
   ten dimensions D1-D10. The corpus changed since step 21 (1,185 -> 1,156 rules), so
   the same seed draws a different sample; that is expected and is stated.
B. Autonomy: 20 of the rules whose autonomy_level is ``unspecified``: is that right?
C. Principles: 20 of the rules with no ethical principle whose clause carries no
   glossary term either: glossary gap, or correctly empty?

B and C draw with ``random.Random(2026)`` over their populations in file order.
"""

from __future__ import annotations

import csv
import json
import random
import re
from pathlib import Path

RULES = Path("corpus/rules/rules_enriched.jsonl")
TAGGED = Path("corpus/clauses/clauses_tagged.jsonl")
OUT_DIR = Path("../docs/Supervisor Checks")
PREFIX = "Point30Y_PreFreeze"
SEED = 2026  # step 21's seed, kept so the method is the same
N = 20
DIMENSIONS = [
    "D1_framework",
    "D2_actor",
    "D3_obligation",
    "D4_action",
    "D5_condition",
    "D6_category",
    "D7_severity",
    "D8_oversight",
    "D9_principles",
    "D10_data_quality",
]


def load_rules() -> list[dict]:
    return [json.loads(line) for line in RULES.read_text(encoding="utf-8").splitlines()]


def sample_a(rules: list[dict]) -> list[dict]:
    """Step 21's method verbatim: the module-level generator, seeded, then sampled."""
    random.seed(SEED)
    return random.sample(rules, N)


def population_b(rules: list[dict]) -> list[dict]:
    return [r for r in rules if r["autonomy_level"] == "unspecified"]


def population_c(rules: list[dict]) -> list[dict]:
    terms = {
        json.loads(line)["clause_id"]: json.loads(line).get("terms", [])
        for line in TAGGED.read_text(encoding="utf-8").splitlines()
    }
    return [r for r in rules if not r["ethical_principle"] and not terms.get(r["clause_id"])]


def sample_from(population: list[dict]) -> list[dict]:
    return random.Random(SEED).sample(population, N)


def _cell(value: object) -> object:
    # a sentence that wraps keeps its line breaks, but not the spaces before them
    # (the trailing-whitespace hook would strip them and the sheet would not regenerate)
    return re.sub(r"[ \t]+\n", "\n", value) if isinstance(value, str) else value


def _write(path: Path, header: list[str], rows: list[list[object]]) -> None:
    # utf-8-sig so a spreadsheet opens it as UTF-8; LF to match .gitattributes
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows([[_cell(v) for v in row] for row in rows])


def _list(values: list[str]) -> str:
    return "; ".join(values)


def main() -> int:
    rules = load_rules()
    a, b_pop, c_pop = sample_a(rules), population_b(rules), population_c(rules)
    b, c = sample_from(b_pop), sample_from(c_pop)

    _write(
        OUT_DIR / f"{PREFIX}_A_reaudit.csv",
        ["#", "rule_id", "framework", "source_anchor", "raw_sentence", "actor", "affected_actors",
         "obligation", "action_class", "action", "condition", "category", "categories",
         "severity", "oversight_required", "ethical_principle", "autonomy_level",
         *DIMENSIONS, "Sup_ACCEPTED(Y/N)", "Sup_note"],
        [
            [i, r["rule_id"], r["framework"], r["source_anchor"], r["raw_sentence"],
             r.get("actor") or "", _list(r["affected_actors"]), r["obligation"],
             r["action_class"], r.get("action") or "", r.get("condition") or "",
             r.get("category") or "", _list(r["categories"]), r["severity"],
             r["oversight_required"], _list(r["ethical_principle"]), r["autonomy_level"],
             *[""] * len(DIMENSIONS), "", ""]
            for i, r in enumerate(a, 1)
        ],
    )  # fmt: skip
    _write(
        OUT_DIR / f"{PREFIX}_B_autonomy.csv",
        ["#", "rule_id", "framework", "source_anchor", "raw_sentence", "obligation",
         "autonomy_level", "Sup_correctly_unspecified(Y/N)", "Sup_level_if_N", "Sup_note"],
        [
            [i, r["rule_id"], r["framework"], r["source_anchor"], r["raw_sentence"],
             r["obligation"], r["autonomy_level"], "", "", ""]
            for i, r in enumerate(b, 1)
        ],
    )  # fmt: skip
    _write(
        OUT_DIR / f"{PREFIX}_C_principles.csv",
        ["#", "rule_id", "framework", "source_anchor", "raw_sentence", "obligation",
         "Sup_correctly_empty(Y/N)", "Sup_principle_if_N", "Sup_note"],
        [
            [i, r["rule_id"], r["framework"], r["source_anchor"], r["raw_sentence"],
             r["obligation"], "", "", ""]
            for i, r in enumerate(c, 1)
        ],
    )  # fmt: skip
    print(f"A: {N} of {len(rules)} rules (seed {SEED}, step-21 method)")
    print(f"B: {N} of {len(b_pop)} rules with autonomy_level unspecified")
    print(f"C: {N} of {len(c_pop)} rules with no principle and no glossary term")
    print(f"written to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
