"""Two-column table geometry for PDF extraction.

Pure geometry over word boxes: no PDF library is imported here, so every rule
below is unit-testable without a PDF, and ``preprocess.py`` keeps sole
responsibility for talking to pdfplumber.

The problem this solves (M3a-P30R). The NIST AI RMF states its categories and
subcategories in a two-column table. ``extract_text()`` reads a page line by
line across both columns, so a row comes out interleaved::

    Processesarein to collect, consider, prioritize, and integrate feedback
    placeforrobust external to the team that developed or deployed the system

which is two unrelated sentences spliced together, and the segmenter then
matched the left column's ``GOVERN 5`` and attached the right column's
``GOVERN 5.1`` body to it.

Finding the boundary. A naive widest-gap scan returns the page margin, because
the page header and the table caption span the full width and fill the gap. A
boundary is instead the x that **no word crosses**: a column gap contains no
glyphs by definition, while a spanning caption word crosses any x inside it. A
few straddlers are tolerated because long merged caption words cross the gap on
some pages.

Applying it. One table has one geometry, so the boundary is agreed across the
pages that yield a confident answer and that single x is used everywhere,
rather than re-deciding per page. A page is treated as tabular only when it
carries the column header row, and only the region **below** that header is
split -- a page can open with prose and end with the table, and splitting its
prose would cut words in half.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from statistics import median
from typing import Protocol


class Word(Protocol):
    """The subset of a pdfplumber word dict this module relies on."""

    def __getitem__(self, key: str) -> float | str: ...


def _f(word: Word, key: str) -> float:
    return float(word[key])  # type: ignore[arg-type]


def straddle_free_split(
    words: Sequence[Word],
    *,
    max_straddle: int = 2,
    min_words: int = 60,
    min_side: int = 12,
    lo_frac: float = 0.15,
    hi_frac: float = 0.55,
) -> float | None:
    """Return an x that essentially no word crosses, or ``None``.

    Among the candidates, the most balanced one wins: a column gap splits the
    page's words into two substantial groups, whereas an accidental sliver of
    whitespace leaves almost everything on one side.
    """
    boxes = [w for w in words if _f(w, "x1") > _f(w, "x0")]
    if len(boxes) < min_words:
        return None

    left = min(_f(w, "x0") for w in boxes)
    right = max(_f(w, "x1") for w in boxes)
    span = right - left
    if span <= 0:
        return None

    best: tuple[float, int] | None = None
    for step in range(int(left + span * lo_frac), int(left + span * hi_frac), 2):
        if sum(1 for w in boxes if _f(w, "x0") < step < _f(w, "x1")) > max_straddle:
            continue
        on_left = sum(1 for w in boxes if _f(w, "x1") <= step)
        on_right = sum(1 for w in boxes if _f(w, "x0") >= step)
        if on_left < min_side or on_right < min_side:
            continue
        balance = min(on_left, on_right)
        if best is None or balance > best[1]:
            best = (float(step), balance)
    return best[0] if best else None


def consensus_split(candidates: Iterable[float | None], *, min_agreeing: int = 3) -> float | None:
    """Agree one boundary across pages, or ``None`` if too few pages answered.

    Returning ``None`` is the safe outcome: the caller then extracts every page
    whole, exactly as it did before this module existed, instead of guessing a
    boundary and cutting words in half.
    """
    found = [c for c in candidates if c is not None]
    if len(found) < min_agreeing:
        return None
    return float(median(found))


def header_row_bottom(
    words: Sequence[Word], header: str, *, tolerance: float = 3.0
) -> float | None:
    """Bottom y of the line whose text is exactly ``header``, or ``None``.

    Words are grouped into lines by their top coordinate; ``tolerance`` is the
    rounding applied, since glyphs on one baseline vary by a fraction of a point.
    """
    lines: dict[int, list[Word]] = {}
    for word in words:
        lines.setdefault(int(_f(word, "top") / tolerance), []).append(word)

    for group in lines.values():
        ordered = sorted(group, key=lambda w: _f(w, "x0"))
        text = " ".join(str(w["text"]) for w in ordered)
        if text.strip() == header:
            return max(_f(w, "bottom") for w in group)
    return None
