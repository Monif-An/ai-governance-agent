import csv
import json
import sys
from pathlib import Path

# Generate the blind annotation worksheet for the 30-clause gold standard (M3a-P30S,
# generalised to any round in M3a-P30T).
#
# Blindness is a property of this instrument, not of self-restraint: the worksheet
# carries the clause text, its anchor, its length and the manual-review flag, and
# carries NO verdict and NO note from an earlier round. There is nothing in it to be
# influenced by. The criteria are reproduced verbatim from Point12.md so every round
# judges the same question. It lists only the clauses awaiting a verdict: from round
# 3 on, a clause whose text and anchor did not change keeps its earlier verdict.
#
# Run from agent/:  python scripts/make_gold_worksheet.py

GOLD = Path("corpus/gold/gold_standard.jsonl")
OUT_DIR = Path("corpus/gold")


def csv_out(round_no: int) -> Path:
    return OUT_DIR / f"gold_round{round_no}_worksheet.csv"


def md_out(round_no: int) -> Path:
    return OUT_DIR / f"gold_round{round_no}_clauses.md"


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

{precedent}## How to fill this in

1. Work in `{worksheet}`. One row per clause, in the same order as the
   sections below.
2. For each clause: open the source document for its framework, navigate to the anchor,
   read the source, then put `TRUE` or `FALSE` in each of the three verdict columns.
3. **Write a `reason` for every clause** -- one short line saying why, whichever way the
   verdict went. This is required, not optional: it is what the supervisor spot-check
   reads, and a verdict without a reason cannot be audited.
4. Save as you go. Nothing validates until you run the ingest, which refuses a partial
   file rather than writing a half-annotated gold set.
5. When every row is filled: `python scripts/ingest_gold.py`

## Source documents

All under `Policies Docuement/Core/`:

"""

# The reading of `anchor_correct` that round 2 applied and the supervisor endorsed.
# It is not a new criterion -- the wording above is unchanged -- but a later round
# must apply the same reading, or a change in the figure could be a change in how
# the criterion was read rather than in the corpus.
ANCHOR_PRECEDENT = """## The anchor reading carried from round 2

Round 2 read `anchor_correct` strictly, and the supervisor endorsed that reading on
every clause it decided: **an anchor is correct only if it resolves to exactly one
provision.** An anchor that omits a level (the paragraph of `Art10(a)`, the point of
`AnnexIII(b)`) is correct only when the omitted level is still unambiguous. Apply the
same reading here, so this round and round 2 measure the same thing.

"""


def criteria(round_no: int) -> str:
    return CRITERIA.format(
        precedent=ANCHOR_PRECEDENT if round_no >= 3 else "",
        worksheet=csv_out(round_no).name,
    )


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main() -> int:
    if not GOLD.exists():
        print(f"ERROR: run from agent/ -- {GOLD} not found", file=sys.stderr)
        return 1

    everything = load_jsonl(GOLD)
    round_no = max(r.get("annotation_round", 1) for r in everything)
    # Only the clauses awaiting a verdict. A carried-forward verdict is neither
    # shown nor offered for editing: it describes text this round did not change.
    gold = [r for r in everything if r["gold"]["text_correct"] is None]
    if not gold:
        print(
            f"ERROR: every record in {GOLD} already carries a verdict. Open the next "
            "round first (python scripts/refresh_gold.py); a worksheet now would leak "
            "verdicts into a round meant to be blind.",
            file=sys.stderr,
        )
        return 1

    order = {fw: i for i, fw in enumerate(FRAMEWORK_ORDER)}
    gold.sort(key=lambda r: (order.get(r["framework"], 99), r["clause_id"]))

    with csv_out(round_no).open("w", encoding="utf-8", newline="") as f:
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
        f"# Gold standard, round {round_no} -- the {len(gold)} clauses to annotate",
        "",
        "> Generated by `scripts/make_gold_worksheet.py`. **This file carries no verdicts**",
        "> from an earlier round, by design: every round is annotated blind.",
        f"> Put your verdicts in `{csv_out(round_no).name}`.",
        "",
        criteria(round_no).rstrip(),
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

    md_out(round_no).write_text("\n".join(lines), encoding="utf-8", newline="\n")

    print(f"Wrote {len(gold)} rows to {csv_out(round_no)}")
    print(f"Wrote the clause texts to {md_out(round_no)}")
    print("\nNo verdicts and no earlier-round notes are present in either file.")
    print("Fill the CSV, then: python scripts/ingest_gold.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
