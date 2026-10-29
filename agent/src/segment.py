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
    # M3a-P30T: a chapter or section label ends the article before it. The curated
    # trim removed the title under such a label but not the label itself, so ten
    # articles ended in "SECTION 2" or "CHAPTER III / HIGH-RISK AI SYSTEMS"; once
    # paragraphs are split, that tail would become a clause of its own.
    "EU_AI_ACT": (
        r"^\s*ANNEX\s+[IVXLC]+\b",
        r"^\s*CHAPTER\s+[IVXLC]+\s*$",
        r"^\s*SECTION\s+\d+\s*$",
    ),
    "EU_ANNEX": (),
    # M3a-P30R: once the table's columns are read separately, a category cell is
    # no longer followed by its own subcategories, so a trailing cell could run on
    # into the next prose section ("5.4 Manage"). That heading is a boundary too.
    # M3a-P30Y: the last subcategory (MANAGE 4.3) is followed by "6. AI RMF Profiles",
    # a single-level section number.
    "NIST_AI_RMF": (
        r"^\s*Appendix\s*[A-Z]\s*:",
        r"^\s*\d+\.\d+\s+[A-Z]",
        r"^\s*\d+\.\s+[A-Z]",
    ),
    # M3a-P30U: the paragraph after Principle 7 ("It is important to ensure that
    # these Principles are updated...") closes the list of principles as a whole;
    # it belongs to no principle, and RQ1 round 3 failed NITI1-7 for carrying it.
    "NITI_PART1": (r"^\s*Appendix\b", r"^\s*It is important to ensure that these Principles\b"),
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


# --- M3a-P30T: EU structural splitting --------------------------------------
#
# The EU AI Act numbers its text in levels -- Article 6, paragraph 3, point (d),
# sub-point (i) -- but paragraphs are written "3." rather than "(3)", so
# ``_PARA_PATTERN`` never split them. A point therefore swallowed every later
# paragraph up to the next point (EU-6(d) ran 371 tokens through paragraphs 4-8),
# and its anchor lost the paragraph level, so EU-Art10(a) named the (a) of both
# paragraph 2 and paragraph 5: 84 anchors were shared by 196 clauses. The roman
# sub-points (i)-(v) also collided with the letters: "(i)" and "(v)" were split
# as letters and "(ii)"-"(iv)" not at all.
#
# A marker is accepted only where the structure allows it: a paragraph number
# must be the next one, a point must continue an open list or open a new one
# after a colon, and either must follow a line that ends a unit. That last test
# is what keeps a wrapped cross-reference ("Article 49(4), point" / "(d), with")
# from being read as point (d).

_EU_PARA = re.compile(r"[ \t]*(\d+(?:\.\d+)*)\.[ \t]+(?=\S)")
_EU_POINT = re.compile(r"[ \t]*\(([a-z]{1,5}|\d{1,3})\)\s*")
_EU_SECTION = re.compile(r"[ \t]*Section\s+([A-Z]|\d{1,2})(?:\.|\s+—|[ \t]*$)")
_UNIT_END = re.compile(r"(?:[.:;)]|;\s*(?:and|or))\s*$")
_ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii")


def _next_in_list(kind: str, last: str) -> str | None:
    """The marker that would continue a list whose last item is ``last``."""
    if kind == "roman":
        i = _ROMAN.index(last)
        return _ROMAN[i + 1] if i + 1 < len(_ROMAN) else None
    if kind == "num":
        return str(int(last) + 1)
    return chr(ord(last) + 1)


def _list_kind(token: str) -> str | None:
    """The kind of list ``token`` can open, or None if it cannot open one."""
    return {"a": "letter", "i": "roman", "1": "num"}.get(token)


def _para_successors(current: tuple[int, ...] | None) -> set[tuple[int, ...]]:
    """Paragraph numbers that may follow ``current``: next sibling, first child, or an ancestor's next."""
    if current is None:
        return {(1,)}
    out = {current + (1,)}
    for depth in range(len(current)):
        out.add(current[:depth] + (current[depth] + 1,))
    return out


def body_of(line: str) -> str:
    """A line without its leading paragraph number."""
    m = _EU_PARA.match(line)
    return (line[m.end() :] if m else line).strip()


def _is_heading(kind: str, text: str) -> bool:
    """Whether a unit's first line is a heading, after which a list may open at once.

    Annex VII's "3. Quality management system" is followed directly by "3.1.",
    and Annex X's "1. Schengen Information System" by "(a)". A paragraph whose
    first line is ordinary prose wraps mid-sentence, so it is longer than this.
    """
    if kind == "section":
        return True
    return kind == "para" and len(text.split()) <= 8 and not _UNIT_END.search(text)


class _EuUnit:
    """One clause being assembled: where its text starts, and how it is named."""

    def __init__(self, start: int, stem: str, anchor: str, kind: str) -> None:
        self.start = start
        self.stem = stem
        self.anchor = anchor
        self.kind = kind
        self.end = start
        self.group = anchor
        self.top_point = ""
        self.lines: list[int] = []


def split_eu(body: str, annex: bool = False) -> Iterator[tuple[str, str, str]]:
    """Split an EU article or annex body into paragraphs, points and sub-points.

    Yields ``(stem_suffix, anchor_suffix, text)``. The stem suffix is the leaf
    marker, as ``split_paragraphs`` gave it, so an unchanged point keeps its
    clause id; the anchor suffix is the full path, ``(3)(d)``, so it names one
    provision. The title is never clause text: it is the clause's heading. Only an
    annex has sections (Annex VIII's A, B and C each restart their numbering).
    """
    state = _EuState(body, annex)
    pos = 0
    for line in body.split("\n"):
        start, pos = pos, pos + len(line) + 1
        state.feed(line, start)
    state.units[-1].end = len(body)

    # M3a-P30V: a head no paragraph 1 took over (an article without numbered
    # paragraphs) starts after the title too; one that is only a title is then empty
    head = state.units[0]
    if head.kind == "head" and head.start == 0:
        head.start = state.title_end
    for unit in _with_trailing_subparagraphs(state.units, body):
        text = body[unit.start : unit.end].strip()
        if text:
            yield unit.stem, unit.anchor, text


# A wrapped title's next line starts lower-case, or follows a line ending in a word
# that cannot end a title ("...in accordance with" / "Article 49").
_TITLE_CONTINUES = re.compile(
    r"\b(?:with|of|in|to|for|and|or|the|their|its|on|by|under|from|a|an|at|as)\s*$",
    re.IGNORECASE,
)


def _title_end(body: str) -> int:
    """Offset just past an EU article or annex title (its first, possibly wrapped, line)."""
    lines = body.split("\n")
    end = len(lines[0])
    for previous, line in zip(lines, lines[1:], strict=False):
        if not (line[:1].islower() or _TITLE_CONTINUES.search(previous)):
            break
        end += 1 + len(line)
    return min(end, len(body))


def eu_heading(body: str) -> str:
    """The title of an EU article or annex body, on one line (M3a-P30U clause metadata)."""
    return " ".join(body[: _title_end(body)].split())


class _EuState:
    """The open paragraph and lists while an EU body is read line by line."""

    def __init__(self, body: str, annex: bool) -> None:
        self.units = [_EuUnit(0, "", "", "head")]
        self.body = body
        self.title_end = _title_end(body)
        self.annex = annex
        self.section = ""
        self.para: tuple[int, ...] | None = None
        self.section_restart = False
        # each open list: (kind, last token, anchor of the unit the list belongs to)
        self.lists: list[tuple[str, str, str]] = []
        self.prev = ""
        # a heading line ("3. Quality management system") ends no sentence, yet a
        # sub-number or a list may start on the very next line
        self.after_heading = True

    def para_anchor(self) -> str:
        return self.section + (f"({'.'.join(map(str, self.para))})" if self.para else "")

    def feed(self, line: str, start: int) -> None:
        stripped = line.strip()
        boundary = bool(_UNIT_END.search(self.prev)) or self.after_heading
        result: _EuUnit | bool | None = self._section(line, start)
        if result is None:
            result = self._paragraph(line, start, boundary)
        if result is None and boundary:
            result = self._point(line, start)
        if isinstance(result, _EuUnit):
            self.units[-1].end = start
            self.units.append(result)
        self.units[-1].lines.append(start)
        if stripped:
            kind = result.kind if isinstance(result, _EuUnit) else "para" if result else ""
            self.after_heading = not self.prev or _is_heading(kind, body_of(line))
            self.prev = stripped

    def _section(self, line: str, start: int) -> _EuUnit | None:
        m = _EU_SECTION.match(line) if self.annex else None
        if m is None:
            return None
        self.section, self.lists, self.section_restart = f"-{m.group(1)}", [], True
        return _EuUnit(start, self.section, self.section, "section")

    def _paragraph(self, line: str, start: int, boundary: bool) -> _EuUnit | bool | None:
        m = _EU_PARA.match(line)
        if m is None or not (boundary or m.group(1) == "1"):
            return None
        number = tuple(int(n) for n in m.group(1).split("."))
        allowed = _para_successors(self.para) | ({(1,)} if self.section_restart else set())
        if number not in allowed:
            return None
        self.para, self.lists, self.section_restart = number, [], False
        label = f"{self.section}({m.group(1)})"
        head = self.units[-1]
        if head.kind == "head" and number == (1,) and not self.section:
            # M3a-P30U: the title names the whole article, so it is metadata, not
            # paragraph 1's text. With nothing between title and "1.", paragraph 1
            # takes over the head's clause (and so its id); an annex's lead-in
            # sentence instead stays a clause of the whole annex.
            if not self.body[self.title_end : start].strip():
                head.start, head.lines = start + m.end(), []
                head.anchor = head.group = label
                return True
            head.start = self.title_end
            return _EuUnit(start + m.end(), label, label, "para")
        return _EuUnit(start + m.end(), label, label, "para")

    def _point(self, line: str, start: int) -> _EuUnit | None:
        m = _EU_POINT.match(line)
        if m is None:
            return None
        token = m.group(1)
        opens = _list_kind(token) if self.prev.endswith(":") or self.after_heading else None
        if opens:
            self.lists.append((opens, token, self.units[-1].anchor))
        elif not self._continue_list(token):
            return None
        parent = self.lists[-1][2]
        unit = _EuUnit(start + m.end(), f"({token})", f"{parent}({token})", "point")
        unit.group = self.para_anchor()
        unit.top_point = self.lists[0][1]
        return unit

    def _continue_list(self, token: str) -> bool:
        for depth in range(len(self.lists) - 1, -1, -1):
            kind, last, parent = self.lists[depth]
            if _next_in_list(kind, last) == token:
                self.lists = self.lists[:depth] + [(kind, token, parent)]
                return True
        return False


def _with_trailing_subparagraphs(units: list[_EuUnit], body: str) -> list[_EuUnit]:
    """Split unmarked text off the last point of each paragraph.

    In Article 6(3) the list (a)-(d) is followed by "Notwithstanding the first
    subparagraph, ...", which belongs to paragraph 3, not to point (d). Only the
    *last* point of a paragraph is split: Annex III 1(a)'s own second sentence,
    "This shall not include ...", is followed by point (b) and stays in (a).
    """
    out: list[_EuUnit] = []
    for i, unit in enumerate(units):
        out.append(unit)
        is_last = i + 1 == len(units) or units[i + 1].group != unit.group
        if unit.kind != "point" or not is_last:
            continue
        for prev_start, line_start in zip(unit.lines, unit.lines[1:], strict=False):
            previous = body[prev_start:line_start].strip()
            line = body[line_start : unit.end].lstrip()
            if previous.endswith(".") and line[:1].isupper():
                trailing = _EuUnit(line_start, unit.group, "", "after")
                trailing.anchor = f"{unit.group}-after({unit.top_point})"
                trailing.end, unit.end = unit.end, line_start
                out.append(trailing)
                break
    return out


def split_clauses(
    framework: str, section: str, body: str
) -> Iterator[tuple[str, str, str, str | None]]:
    """Yield ``(stem_suffix, anchor_suffix, text, heading)`` for one section of a framework.

    Only the EU AI Act numbers its paragraphs "1.", so only it needs the
    structural splitter; elsewhere the stem and anchor suffix are the same marker.
    Every EU clause carries its article or annex title as ``heading``.
    """
    if framework == "EU_AI_ACT":
        heading = eu_heading(body)
        for stem, anchor, text in split_eu(body, annex=section.startswith("Annex")):
            yield stem, anchor, text, heading
        return
    for suffix, text in split_paragraphs(body):
        yield suffix, suffix, text, None


def segment(framework: str, text: str) -> Iterator[tuple[str, str]]:
    """Yield ``(section_number, section_body)`` tuples for the given framework."""
    for key in PASSES[framework]:
        label = _SECTION_LABEL.get(key)
        for match in PATTERNS[key].finditer(_region(framework, key, text)):
            section = match.group(1).strip()
            body = trim_trailing_heading(framework, match.group(2).strip())
            if body:
                yield (label(section) if label else section), body
