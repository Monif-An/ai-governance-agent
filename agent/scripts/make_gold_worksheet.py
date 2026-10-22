import csv
import json
import sys
from pathlib import Path

# Generate the blind annotation worksheet for the 30-clause gold standard (M3a-P30S).
#
# Blindness is a property of this instrument, not of self-restraint: the worksheet
# carries the clause text, its anchor, its length and the manual-review flag, and
# carries NO verdict and NO note from the P12 round. There is nothing in it to be
# influenced by. The criteria are reproduced verbatim from Point12.md so the two
# rounds judge the same question.
#
# Run from agent/:  python scripts/make_gold_worksheet.py

GOLD = Path("corpus/gold/gold_standard.jsonl")
OUT_DIR = Path("corpus/gold")
CSV_OUT = OUT_DIR / "gold_round2_worksheet.csv"
MD_OUT = OUT_DIR / "gold_round2_clauses.md"

SOURCES = {
    "EU_AI_ACT": "EU AI Act.pdf -- Official Journal, 13 June 2024",
    "NIST_AI_RMF": "nist.ai.100-1.pdf -- NIST publication, Jan 2023",
    "NITI_PART1": "Responsible-AI-22022021.pdf -- NITI Aayog, Feb 2021",
    "NITI_PART2": "Part2-Responsible-AI-12082021.pdf -- NITI Aayog, Aug 2021",
    "CAC_ALGO": "cac_algorithmic_recommendations.ocr.txt -- China Law Translate",
    "CAC_DEEP": "cac_deep_synthesis.ocr.txt -- China Law Translate",
}

FRAMEWORK_ORDER = [
    "EU_AI_ACT",
    "NIST_AI_RMF",
    "NITI_PART1",
    "NITI_PART2",
    "CAC_ALGO",
    "CAC_DEEP",
]

CRITERIA = """## The criteria

Carried verbatim from `Point12.md` §2 and §4. They are **unchanged** from the first
round on purpose: re-wording them while re-annotating would confound a change in the
criteria with a change in the corpus.

| Field | `true` when | `false` when |
|---|---|---|
| `text_correct` | `raw_text` exactly matches, or is a faithful extraction of, the corresponding passage in the source. Minor whitespace normalisation is acceptable; OCR artefacts that do not change meaning are acceptable | the text is garbled, belongs to a different article, or is substantially truncated |
| `anchor_correct` | the anchor correctly identifies the article, section or sub-category cited | the article / section number is wrong |
| `segmentation_correct` | the clause starts and ends at a natural boundary (paragraph, numbered sub-point or bullet) and does not bleed into the next clause | a sentence is cut mid-way, or two distinct obligations are merged into one clause |

A clause counts as **correctly extracted only when all three are `true`**.

## How to fill this in

1. Work in `gold_round2_worksheet.csv`. One row per clause, in the same order as the
   sections below.
2. For each clause: open the source document for its framework, navigate to the anchor,
   read the source, then put `TRUE` or `FALSE` in each of the three verdict columns.
3. **Write a `reason` for every clause** -- one short line saying why, whichever way the
   verdict went. This is required, not optional: it is what the supervisor spot-check
   reads, and a verdict without a reason cannot be audited.
4. Save as you go. Nothing validates until you run the ingest, which refuses a partial
   file rather than writing a half-annotated gold set.
5. When all 30 rows are filled: `python scripts/ingest_gold.py`

## Source documents

All under `Policies Docuement/Core/`:

"""


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> int:
    if not GOLD.exists():
        print(f"ERROR: run from agent/ -- {GOLD} not found", file=sys.stderr)
        return 1

    gold = load_jsonl(GOLD)
    annotated = [r for r in gold if r["gold"]["text_correct"] is not None]
    if annotated:
        print(
            f"ERROR: {len(annotated)} record(s) in {GOLD} already carry verdicts. "
            "Generating a worksheet now would either discard them or leak them into "
            "a round meant to be blind.",
            file=sys.stderr,
        )
        return 1

    order = {fw: i for i, fw in enumerate(FRAMEWORK_ORDER)}
    gold.sort(key=lambda r: (order.get(r["framework"], 99), r["clause_id"]))

    with CSV_OUT.open("w", encoding="utf-8", newline="") as f:
        # .gitattributes declares LF; csv.writer defaults to \r\n, which trips the
        # mixed-line-ending hook on Windows.
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "clause_id",
                "framework",
                "source_anchor",
                "tokens",
                "manual_review_flagged",
                "text_correct",
                "anchor_correct",
                "segmentation_correct",
                "reason",
            ]
        )
        for record in gold:
            writer.writerow(
                [
                    record["clause_id"],
                    record["framework"],
                    record["source_anchor"],
                    len(record["raw_text"].split()),
                    "yes" if record["manual_review_required"] else "no",
                    "",
                    "",
                    "",
                    "",
                ]
            )

    lines: list[str] = [
        "# Gold standard, round 2 -- the 30 clauses to annotate",
        "",
        "> Generated by `scripts/make_gold_worksheet.py`. **This file carries no verdicts**",
        "> from the first round, by design: the second round is annotated blind.",
        "> Put your verdicts in `gold_round2_worksheet.csv`.",
        "",
        CRITERIA.rstrip(),
        "",
    ]
    for framework in FRAMEWORK_ORDER:
        lines.append(f"- **{framework}** -- `{SOURCES[framework]}`")
    lines += ["", "---", ""]

    for i, record in enumerate(gold, 1):
        flag = " · ⚠️ flagged for manual review" if record["manual_review_required"] else ""
        lines += [
            f"## {i}. `{record['clause_id']}`",
            "",
            f"**Framework:** {record['framework']}  ",
            f"**Anchor:** `{record['source_anchor']}`  ",
            f"**Length:** {len(record['raw_text'].split())} tokens{flag}  ",
            f"**Source:** `{SOURCES[record['framework']]}`",
        ]
        if "substituted_for" in record:
            sub = record["substituted_for"]
            lines += [
                "",
                f"> **Substituted** for `{sub['clause_id']}` (anchor `{sub['source_anchor']}`), "
                "which no longer exists in the corpus. The sampled sentences are identical; "
                "annotate this clause as you find it.",
            ]
        lines += [
            "",
            "```text",
            record["raw_text"],
            "```",
            "",
            "---",
            "",
        ]

    MD_OUT.write_text("\n".join(lines), encoding="utf-8", newline="\n")

    print(f"Wrote {len(gold)} rows to {CSV_OUT}")
    print(f"Wrote the clause texts to {MD_OUT}")
    print("\nNo verdicts and no first-round notes are present in either file.")
    print("Fill the CSV, then: python scripts/ingest_gold.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
