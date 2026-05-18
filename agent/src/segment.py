"""Framework-specific article/section segmenters.

Each pattern returns matches of (section_number, section_body). Sections are
later split into paragraphs by ``split_paragraphs()``, so EU Article 14 with
five numbered paragraphs becomes six clauses (preamble + (1) through (5)).
"""

from __future__ import annotations

import re
from collections.abc import Iterator

PATTERNS = {
    # EU AI Act articles: "Article 14" on its own line, body follows
    "EU_AI_ACT": re.compile(
        r"^\s*Article\s+(\d+)\s*$\s*(.+?)(?=^\s*Article\s+\d+\s*$|\Z)",
        re.MULTILINE | re.DOTALL,
    ),
    # NIST sub-categories: "GOVERN 1.5", "MAP 2.1", "MEASURE 3.2", "MANAGE 4.1"
    "NIST_AI_RMF": re.compile(
        r"^\s*((?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+(?:\.\d+)?)\b\s*[:\-]?\s*(.+?)"
        r"(?=^\s*(?:GOVERN|MAP|MEASURE|MANAGE)\s+\d+|\Z)",
        re.MULTILINE | re.DOTALL,
    ),
    # NITI Part 1: "1. Principle of Safety and Reliability: AI should be..."
    # (numbered list format; colon separates heading from body)
    "NITI_PART1": re.compile(
        r"^\s*(\d+)\.\s+Principle\s+of\s+[^:\n]+:\s*(.+?)(?=^\s*\d+\.\s+Principle\s+of|\Z)",
        re.MULTILINE | re.DOTALL,
    ),
    # NITI Part 2: "1.1. Pursuant to..." (trailing dot after section number)
    # Cap digits to 1-2 per component to avoid matching prose numbers like "128.6"
    "NITI_PART2": re.compile(
        r"^\s*(\d{1,2}(?:\.\d{1,2}){1,2})\.?\s+(.+?)(?=^\s*\d{1,2}(?:\.\d{1,2}){1,2}\.?\s|\Z)",
        re.MULTILINE | re.DOTALL,
    ),
    # CAC algorithmic recommendations: "Article 16: The providers of..."
    "CAC_ALGO": re.compile(
        r"^\s*Article\s+(\d+):\s*(.+?)(?=^\s*Article\s+\d+:|\Z)",
        re.MULTILINE | re.DOTALL,
    ),
    # CAC deep synthesis: same format as above
    "CAC_DEEP": re.compile(
        r"^\s*Article\s+(\d+):\s*(.+?)(?=^\s*Article\s+\d+:|\Z)",
        re.MULTILINE | re.DOTALL,
    ),
}


# Paragraph markers: "(1)", "(2)", "(a)", "(b)", ...
_PARA_PATTERN = re.compile(r"^\s*\((\d+|[a-z])\)\s*", re.MULTILINE)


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
    pattern = PATTERNS[framework]
    for match in pattern.finditer(text):
        yield match.group(1).strip(), match.group(2).strip()
