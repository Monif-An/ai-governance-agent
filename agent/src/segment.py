"""Framework-specific article/section segmenters.

Each pattern returns matches of (section_number, section_body). Sections are
later split into paragraphs by ``split_paragraphs()``, so EU Article 14 with
five numbered paragraphs becomes six clauses (preamble + (1) through (5)).

A section body runs until the next marker of the same kind. On its own that is
not enough, because the *last* section of a document has no next marker and so
ran to end of file: NITI Principle 7 absorbed Appendices 1-3 (2,749 tokens),
NIST MANAGE 4.2 absorbed Appendices A-D, and EU Article 113 — the
entry-into-force provision — absorbed all thirteen ANNEXes, which is why rules
about notified bodies carried an ``EU-Art113`` anchor. ``TERMINATORS`` gives each
framework the document-structural boundaries that also end a section, and the
EU annexes get a pass of their own rather than being discarded with them
(M3a-P30Q).
"""

from __future__ import annotations

import json
import re
import warnings
from collections.abc import Callable, Iterator
from functools import lru_cache
from pathlib import Path

_PKG_ROOT = Path(__file__).parent.parent
_HEADINGS_PATH = _PKG_ROOT / "corpus" / "taxonomy" / "section_headings.json"

# (body pattern up to the trailing lookahead, the next-marker alternative)
_SECTION_PATTERNS: dict[str, tuple[str, str]] = {
    # EU AI Act articles: "Article 14" on its own line, body follows
    "EU_AI_ACT": (
        r"^\s*Article\s+(\d+)\s*$\s*(.+?)",
        r"^\s*Article\s+\d+\s*$",
    ),
    # EU AI Act annexes: "ANNEX III" and its body. Annex III is the high-risk
    # use-case list the MVP domain inheritance is built on, so the annexes are
    # segmented in their own right instead of being swallowed by Article 113.
    "EU_ANNEX": (
        r"^\s*ANNEX\s+([IVXLC]+)\b\s*(.+?)",
        r"^\s*ANNEX\s+[IVXLC]+\b",
    ),
    # NIST sub-categories: "GOVERN 1.5", "MAP 2.1", "MEASURE 3.2", "MANAGE 4.1"
    "NIST_AI_RMF": (
        r"^\s*((?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+(?:\.\d+)?)\b\s*[:\-]?\s*(.+?)",
        r"^\s*(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+",
    ),
    # NITI Part 1: "1. Principle of Safety and Reliability: AI should be..."
    # (numbered list format; colon separates heading from body)
    "NITI_PART1": (
        r"^\s*(\d+)\.\s+Principle\s+of\s+[^:\n]+:\s*(.+?)",
        r"^\s*\d+\.\s+Principle\s+of",
    ),
    # NITI Part 2: "1.1. Pursuant to..." (trailing dot after section number)
    # Cap digits to 1-2 per component to avoid matching prose numbers like "128.6"
    "NITI_PART2": (
        r"^\s*(\d{1,2}(?:\.\d{1,2}){1,2})\.?\s+(.+?)",
        r"^\s*\d{1,2}(?:\.\d{1,2}){1,2}\.?\s",
    ),
    # CAC algorithmic recommendations: "Article 16: The providers of..."
    "CAC_ALGO": (
        r"^\s*Article\s+(\d+):\s*(.+?)",
        r"^\s*Article\s+\d+:",
    ),
    # CAC deep synthesis: same format as above
    "CAC_DEEP": (
        r"^\s*Article\s+(\d+):\s*(.+?)",
        r"^\s*Article\s+\d+:",
    ),
}

# Document-structural boundaries that end a section even though they are not a
# marker of the same kind. Without these the last section of a document runs to
# end of file and absorbs whatever follows it.
TERMINATORS: dict[str, tuple[str, ...]] = {
    "EU_AI_ACT": (r"^\s*ANNEX\s+[IVXLC]+\b",),
    "EU_ANNEX": (),
    # M3a-P30R: once the table's columns are read separately, a category cell is
    # no longer followed by its own subcategories, so a trailing cell could run on
    # into the next prose section ("5.4 Manage"). That heading is a boundary too.
    "NIST_AI_RMF": (r"^\s*Appendix\s*[A-Z]\s*:", r"^\s*\d+\.\d+\s+[A-Z]"),
    "NITI_PART1": (r"^\s*Appendix\b",),
    "NITI_PART2": (r"^\s*Appendix\b",),
    "CAC_ALGO": (r"^\s*Chapter\s+[IVXLC]+\s*:",),
    "CAC_DEEP": (r"^\s*Chapter\s+[IVXLC]+\s*:",),
}

# Which pattern passes make up a framework's clause set, in document order.
PASSES: dict[str, tuple[str, ...]] = {
    "EU_AI_ACT": ("EU_AI_ACT", "EU_ANNEX"),
    "NIST_AI_RMF": ("NIST_AI_RMF",),
    "NITI_PART1": ("NITI_PART1",),
    "NITI_PART2": ("NITI_PART2",),
    "CAC_ALGO": ("CAC_ALGO",),
    "CAC_DEEP": ("CAC_DEEP",),
}

# A pass may rename its captured section label; the annexes become "AnnexIII"
# rather than a bare roman numeral so the anchor reads EU-AnnexIII.
_SECTION_LABEL: dict[str, Callable[[str], str]] = {"EU_ANNEX": lambda n: f"Annex{n}"}

# The EU source is two documents in one file: the articles, then thirteen annexes.
# A terminator stops an article body from running *into* the annexes, but it cannot
# stop a match from *starting* there — and Annex VIII contains a line reading only
# "Article 49", so the article pass began a match inside it and produced a second,
# EU-Art49-anchored copy of Annex VIII alongside the annex pass's correct one. Each
# pass therefore sees only its own region of the file.
_REGION_BOUNDARY: dict[str, re.Pattern[str]] = {
    "EU_AI_ACT": re.compile(r"^\s*ANNEX\s+[IVXLC]+\b", re.MULTILINE),
}
_PASS_REGION: dict[str, str] = {"EU_AI_ACT": "head", "EU_ANNEX": "tail"}


def _region(framework: str, key: str, text: str) -> str:
    """Return the slice of the source that this pass is allowed to match in."""
    boundary = _REGION_BOUNDARY.get(framework)
    side = _PASS_REGION.get(key)
    if boundary is None or side is None:
        return text

    match = boundary.search(text)
    if match is None:  # no annexes in this text (a unit-test fixture, say)
        return text if side == "head" else ""
    return text[: match.start()] if side == "head" else text[match.start() :]


def _build(key: str) -> re.Pattern[str]:
    body, next_marker = _SECTION_PATTERNS[key]
    boundaries = "|".join((next_marker, *TERMINATORS.get(key, ())))
    return re.compile(body + f"(?={boundaries}|\\Z)", re.MULTILINE | re.DOTALL)


PATTERNS: dict[str, re.Pattern[str]] = {key: _build(key) for key in _SECTION_PATTERNS}


# Paragraph markers: "(1)", "(2)", "(a)", "(b)", ...
_PARA_PATTERN = re.compile(r"^\s*\((\d+|[a-z])\)\s*", re.MULTILINE)


@lru_cache(maxsize=1)
def _trailing_headings() -> dict[str, frozenset[str]]:
    """Per framework, the exact trailing lines that are headings, not clause text."""
    try:
        doc = json.loads(_HEADINGS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        warnings.warn(
            f"Section-heading authority unreadable ({exc}); trailing headings will be kept",
            UserWarning,
            stacklevel=2,
        )
        return {}

    out: dict[str, frozenset[str]] = {}
    for framework, entries in (doc.get("headings") or {}).items():
        out[framework] = frozenset(
            e["text"] for e in entries if isinstance(e, dict) and e.get("trim") and e.get("text")
        )
    return out


def trim_trailing_heading(framework: str, body: str) -> str:
    """Drop a trailing line that belongs to the next section, not to this body.

    Exact matches against a curated, hand-audited authority rather than a shape
    heuristic: on this corpus a "short line with no terminal punctuation" rule is
    right 60 times out of 61 and wrong about the wrapped fragment
    "Kingdom and Singapore", which it would delete from a clause.
    """
    headings = _trailing_headings().get(framework)
    if not headings:
        return body

    lines = body.splitlines()
    while len(lines) > 1 and lines[-1].strip() in headings:
        lines.pop()
    return "\n".join(lines).strip()


def split_paragraphs(article_body: str) -> Iterator[tuple[str, str]]:
    """Split an article body on numbered/lettered paragraph markers.

    Yields ``(anchor_suffix, paragraph_text)`` pairs where ``anchor_suffix``
    is ``""`` for the preamble and ``"(1)"``, ``"(2)"`` etc. for paragraphs.
    """
    parts = _PARA_PATTERN.split(article_body)
    # parts[0] is preamble (may be empty); thereafter (marker, text) pairs
    if parts[0].strip():
        yield "", parts[0].strip()
    for i in range(1, len(parts), 2):
        if i + 1 < len(parts):
            text = parts[i + 1].strip()
            if text:
                yield f"({parts[i]})", text


def segment(framework: str, text: str) -> Iterator[tuple[str, str]]:
    """Yield ``(section_number, section_body)`` tuples for the given framework."""
    for key in PASSES[framework]:
        label = _SECTION_LABEL.get(key)
        for match in PATTERNS[key].finditer(_region(framework, key, text)):
            section = match.group(1).strip()
            body = trim_trailing_heading(framework, match.group(2).strip())
            if body:
                yield (label(section) if label else section), body
