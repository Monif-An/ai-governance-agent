"""End-to-end preprocessor: source PDF/TXT files -> clauses.jsonl.

This is the M2a step-3 deliverable. It reads each of the six policy sources,
applies the framework-specific cleaner, runs the framework-specific article
segmenter, splits multi-paragraph articles, and writes one clause per line
into ``corpus/clauses/clauses.jsonl``.

Runnable from any working directory:

    python -m src.preprocess
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

try:
    import pdfplumber
except ImportError:
    print(
        "ERROR: pdfplumber not installed.\n" "Run: pip install -r requirements.txt",
        file=sys.stderr,
    )
    sys.exit(1)

from .clause_ids import ClauseIdRegistry
from .clean import CLEANERS, build_lexicon, rejoin_hyphenation
from .columns import (
    consensus_split,
    header_row_bottom,
    straddle_free_split,
)
from .segment import segment, split_paragraphs

_PKG_ROOT = Path(__file__).parent.parent

# Source filenames (in `Policies Docuement/Core/`) → (framework, anchor prefix)
SOURCES: list[tuple[str, str, str]] = [
    ("EU AI Act.pdf", "EU_AI_ACT", "EU"),
    ("nist.ai.100-1.pdf", "NIST_AI_RMF", "NIST"),
    ("Responsible-AI-22022021.pdf", "NITI_PART1", "NITI1"),
    ("Part2-Responsible-AI-12082021.pdf", "NITI_PART2", "NITI2"),
    ("cac_algorithmic_recommendations.ocr.txt", "CAC_ALGO", "CAC-ALGO"),
    ("cac_deep_synthesis.ocr.txt", "CAC_DEEP", "CAC-DEEP"),
]


def extract_text(path: Path, framework: str | None = None) -> str:
    """Extract raw text from a PDF or TXT source file."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        with pdfplumber.open(path) as pdf:
            if framework in _COLUMN_HEADERS:
                return _extract_columnwise(pdf, _COLUMN_HEADERS[framework])
            return "\n\n".join((page.extract_text() or "") for page in pdf.pages)
    if suffix == ".txt":
        return path.read_text(encoding="utf-8")
    raise ValueError(f"Unsupported file extension: {suffix} ({path.name})")


# Frameworks whose source states normative content in a two-column table, keyed to
# the header row that marks a page (or the lower part of one) as tabular.
_COLUMN_HEADERS: dict[str, str] = {"NIST_AI_RMF": "Categories Subcategories"}


def _extract_columnwise(pdf: object, header: str) -> str:
    """Extract a document whose tabular pages must be read column by column.

    Reading such a page line by line splices the two columns together, so each
    tabular page is read as three regions: everything above the header row at full
    width, then the left column, then the right. See ``src/columns.py``.
    """
    pages = list(pdf.pages)  # type: ignore[attr-defined]
    tabular = [p for p in pages if header_row_bottom(p.extract_words(), header) is not None]
    split = consensus_split(straddle_free_split(p.extract_words()) for p in tabular)

    if split is None:
        warnings.warn(
            f"No column boundary could be agreed for the {header!r} table across "
            f"{len(tabular)} candidate page(s); every page read whole, as before",
            UserWarning,
            stacklevel=2,
        )
        return "\n\n".join((page.extract_text() or "") for page in pages)

    out: list[str] = []
    split_count = 0
    for page in pages:
        words = page.extract_words()
        bottom = header_row_bottom(words, header)
        if bottom is None:
            out.append(page.extract_text() or "")
            continue

        split_count += 1
        # +1 so the header row itself is not re-captured by the body crops
        body_top = bottom + 1
        regions = (
            page.crop((0, 0, page.width, bottom)),
            page.crop((0, body_top, split, page.height)),
            page.crop((split, body_top, page.width, page.height)),
        )
        out.append("\n".join(t for t in ((r.extract_text() or "") for r in regions) if t.strip()))

    print(f"    -> column-split {split_count} tabular page(s) at x={split:.0f}")
    return "\n\n".join(out)


def build_anchor(framework: str, prefix: str, section: str, para_suffix: str) -> str:
    """Build a human-readable source anchor.

    Examples: ``EU-Art14(1)``, ``EU-AnnexIII(a)``, ``NIST-GOVERN1.5``, ``NITI1-P3``,
    ``NITI2-S4.2``, ``CAC-ALGO-Art16``.
    """
    # An annex is not an article: "EU-ArtAnnexIII" would be nonsense, and the
    # whole point of segmenting the annexes separately is that they stop being
    # cited as Article 113.
    if section.startswith("Annex"):
        return f"{prefix}-{section}{para_suffix}"
    if framework in ("EU_AI_ACT", "CAC_ALGO", "CAC_DEEP"):
        return f"{prefix}-Art{section}{para_suffix}"
    if framework == "NIST_AI_RMF":
        return f"NIST-{section.replace(' ', '')}{para_suffix}"
    if framework == "NITI_PART1":
        return f"NITI1-P{section}{para_suffix}"
    if framework == "NITI_PART2":
        return f"NITI2-S{section}{para_suffix}"
    return f"{prefix}-{section}{para_suffix}"


def needs_manual_review(text: str) -> bool:
    """Flag clauses that are unusually short or long for human spot-check."""
    tokens = text.split()
    return len(tokens) < 10 or len(tokens) > 200


def preprocess(raw_dir: Path, processed_dir: Path, out_file: Path, registry_file: Path) -> int:
    """Run the full pipeline. Returns the number of clauses written."""
    if not raw_dir.exists():
        print(f"ERROR: source directory not found: {raw_dir}", file=sys.stderr)
        sys.exit(1)

    processed_dir.mkdir(parents=True, exist_ok=True)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    registry = ClauseIdRegistry.load(registry_file)
    lexicon: frozenset[str] = frozenset()
    total_clauses = 0
    total_flagged = 0
    per_framework_counts = {}

    with out_file.open("w", encoding="utf-8", newline="\n") as out:
        for filename, framework, prefix in SOURCES:
            source_path = raw_dir / filename
            if not source_path.exists():
                print(f"  WARN: missing source file: {source_path}", file=sys.stderr)
                continue

            print(f"  Processing {filename} ({framework})...")
            raw_text = extract_text(source_path, framework)
            cleaned_text = CLEANERS[framework](raw_text)

            # The hyphen-break repair needs a lexicon from a cleanly extracted
            # source, so it is built from the first one processed (the EU AI Act,
            # 90k words, one hyphen break) and reused for every framework after.
            if not lexicon:
                lexicon = build_lexicon(cleaned_text)
            cleaned_text = rejoin_hyphenation(cleaned_text, lexicon)

            # Persist cleaned text for inspection in the notebook
            cleaned_path = processed_dir / f"{prefix.lower()}.txt"
            cleaned_path.write_text(cleaned_text, encoding="utf-8")

            framework_count = 0
            for section, body in segment(framework, cleaned_text):
                for para_suffix, para_text in split_paragraphs(body):
                    if not para_text:
                        continue
                    total_clauses += 1
                    framework_count += 1
                    anchor = build_anchor(framework, prefix, section, para_suffix)
                    flag = needs_manual_review(para_text)
                    if flag:
                        total_flagged += 1

                    stem = f"{prefix}-{section}{para_suffix}"
                    ordinal = registry.assign(framework, stem, para_text)

                    out.write(
                        json.dumps(
                            {
                                "clause_id": f"{stem}-{ordinal:04d}",
                                "framework": framework,
                                "source_anchor": anchor,
                                "raw_text": para_text,
                                "manual_review_required": flag,
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )

            per_framework_counts[framework] = framework_count
            print(f"    -> {framework_count} clauses")

    registry.save(registry_file)

    print()
    print(f"Done. Wrote {total_clauses} clauses to {out_file}")
    print(f"  {total_flagged} flagged for manual review (too short or too long)")
    print(f"  ordinals: {registry.preserved} preserved, {registry.minted} newly minted")
    print()
    print("Per-framework breakdown:")
    for framework, count in per_framework_counts.items():
        print(f"  {framework:14s}  {count:4d}")
    return total_clauses


def main() -> None:
    parser = argparse.ArgumentParser(description="Preprocess governance corpus into clauses.jsonl")
    parser.add_argument(
        "--raw",
        type=Path,
        default=_PKG_ROOT.parent / "Policies Docuement" / "Core",
        help="Directory containing source PDF and TXT files "
        "(default: <repo>/Policies Docuement/Core)",
    )
    parser.add_argument(
        "--processed",
        type=Path,
        default=_PKG_ROOT / "corpus" / "processed",
        help="Output directory for cleaned plain-text per framework",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=_PKG_ROOT / "corpus" / "clauses" / "clauses.jsonl",
        help="Output JSONL file path",
    )
    parser.add_argument(
        "--registry",
        type=Path,
        default=_PKG_ROOT / "corpus" / "clauses" / "clause_id_registry.json",
        help="Clause id registry; ordinals are read from and written back to this file",
    )
    args = parser.parse_args()
    preprocess(args.raw, args.processed, args.out, args.registry)


if __name__ == "__main__":
    main()
