"""Framework-specific text cleaners.

Each cleaner takes raw text extracted from a source document and returns the
same text with predictable noise (running headers, footers, page numbers)
removed. We do not use one universal cleaner because empirically generic
cleaners over-trim and lose article boundaries.
"""

from __future__ import annotations

import re


def clean_eu_ai_act(text: str) -> str:
    """Clean EU AI Act text.

    Strips the Official Journal running header, the language code, the date
    stamp and page numbers, in both the pre-2024 and the 2024 layouts.

    The 2024 consolidated text does not use the pre-2024 header this function
    was originally written for ("L 240/12  Official Journal..."), so until
    M3a-P30R those patterns matched nothing and the furniture survived into 104
    clauses -- once as the text of a `mandatory` rule. The 2024 block is four
    lines at each page break, with the page number on either side of the ELI:

        142/144 ELI: http://data.europa.eu/eli/reg/2024/1689/oj
        EN
        OJ L, 12.7.2024
    """
    # --- 2024 layout (M3a-P30R) -------------------------------------------
    # ELI permalink, with an optional "n/144" page number before or after it
    text = re.sub(
        r"^\s*(?:\d{1,3}/\d{1,3}\s+)?ELI:\s*\S+(?:\s+\d{1,3}/\d{1,3})?\s*$",
        "",
        text,
        flags=re.MULTILINE,
    )
    # "OJ L, 12.7.2024" date stamp on its own line
    text = re.sub(r"^\s*OJ L,\s*\d{1,2}\.\d{1,2}\.\d{4}\s*$", "", text, flags=re.MULTILINE)
    # the bare "EN" language code on its own line
    text = re.sub(r"^\s*EN\s*$", "", text, flags=re.MULTILINE)
    # "n/144" page number on its own line
    text = re.sub(r"^\s*\d{1,3}/\d{1,3}\s*$", "", text, flags=re.MULTILINE)
    # Footnotes citing another act, "(57) Directive (EU) 2016/943 ... (OJ L 157,
    # 15.6.2016, p. 1)." -- printed at the foot of the page, so the extractor puts
    # them between two paragraphs of an article. M3a-P30T: the old splitter made
    # each one a clause; the structural splitter would append it to the paragraph.
    text = re.sub(
        r"^\(\d{1,3}\)[ \t]+(?:Council[ \t]+|Commission[ \t]+)?"
        r"(?:Directive|Regulation|Decision|Framework[ \t]+Decision|Recommendation)\b"
        r"[^\n]*(?:\n[^\n]*){0,4}?\(OJ[ \t]+L[^)\n]*\)\.?[ \t]*$",
        "",
        text,
        flags=re.MULTILINE,
    )

    # --- pre-2024 layout (kept: costs nothing, and an older PDF may appear) --
    # OJ header: "L 240/12 Official Journal of the European Union 12.7.2024"
    text = re.sub(r"^L\s+\d+/\d+\s+Official Journal.*$", "", text, flags=re.MULTILINE)
    # Date stamp lines: "12.7.2024  EN"
    text = re.sub(r"^\d{1,2}\.\d{1,2}\.\d{4}\s+EN\s*$", "", text, flags=re.MULTILINE)
    # Bare page numbers on their own line
    text = re.sub(r"^\s*\d{1,4}\s*$", "", text, flags=re.MULTILINE)
    # Collapse runs of blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def clean_nist(text: str) -> str:
    """Clean NIST AI RMF 1.0 text.

    Strips the "NIST AI 100-1" running header and bare page numbers.
    """
    text = re.sub(r"^NIST AI 100-1\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d{1,4}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


# Upright chart-axis labels alone on a line. The rotated ones that used to be
# listed here -- "deweiver", "reep", "fo", "rebmuN", "noitacilbuP", "IA", the
# reverse of "reviewed peer of Number Publication AI" -- are gone before the
# cleaner sees them, because the extractor now drops non-upright glyphs
# (``preprocess.upright_only``). They were removed rather than left as dead
# patterns, the way ``section_headings.json`` v1.1.0 dropped its unreachable
# entries. "Year" is NOT rotated in the source, so it stays.
_NITI_AXIS_LABELS = ("Year",)


def clean_niti(text: str) -> str:
    """Clean NITI Aayog Responsible AI text (Parts 1 and 2).

    Strips "8 | Responsible AI #AIFORALL" style page footers, bare page numbers,
    and -- since M3a-P30R -- the figure furniture that was landing inside clause
    bodies: axis labels, chart tick values, figure captions and footnote
    reference lines. Used for both Part 1 and Part 2.
    """
    text = re.sub(r"^\d+\s*\|.*$", "", text, flags=re.MULTILINE)

    # --- figure and footnote furniture (M3a-P30R) --------------------------
    # "Fig. 4: Peer-reviewed AI publications from India 2010- 2019"
    text = re.sub(r"^\s*Fig\.\s*\d+\s*:.*$", "", text, flags=re.MULTILINE)
    # footnote reference lines: "57 https://ncert.nic.in/..." and their wrapped tail
    text = re.sub(r"^\s*\d{1,3}\s+https?://.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\S*(?:\.pdf|\.html|\.htm)\S*;?\s*$", "", text, flags=re.MULTILINE)
    # chart tick values alone on a line: "10,000", "2,500"
    text = re.sub(r"^\s*\d{1,3}(?:,\d{3})+\s*$", "", text, flags=re.MULTILINE)
    # x-axis year rows: "2012 2014 2016 2018"
    text = re.sub(r"^\s*(?:(?:19|20)\d{2}[ \t]*){2,}$", "", text, flags=re.MULTILINE)
    # figure attribution: "(Source: arXiv | Data from Stanford AI Index 2021)"
    text = re.sub(r"^\s*\(Source:.*\)\s*$", "", text, flags=re.MULTILINE)
    # the Part 2 running title, 22 occurrences, page furniture like the footer above
    text = re.sub(r"^\s*Towards Responsible AI for All\s*$", "", text, flags=re.MULTILINE)
    # axis labels, exact whole lines only
    labels = "|".join(re.escape(label) for label in _NITI_AXIS_LABELS)
    text = re.sub(rf"^\s*(?:{labels})\s*$", "", text, flags=re.MULTILINE)

    text = re.sub(r"^\s*\d{1,4}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


def clean_cac(text: str) -> str:
    """Clean CAC China Law Translate text.

    The text is already very clean (peer-reviewed academic translation), so we
    only strip the China Law Translate front-matter lines and normalise
    whitespace.
    """
    text = re.sub(r"^By China Law Translate.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^Promulgation Date:.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^Title:.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text


_HYPHEN_BREAK = re.compile(r"([A-Za-z]{2,})-[ \t]*\n[ \t]*([a-z]{2,})")


def build_lexicon(text: str, *, min_length: int = 3) -> frozenset[str]:
    """Words to judge hyphen breaks against.

    Built from a source whose extraction is clean, which is why the base comes
    from the EU AI Act. A document may also serve as its own lexicon once its
    spacing is sound -- but not before: when NIST was read at the default word
    tolerance its own vocabulary held the merged runs, so "recommendations" was
    absent while "recommenda-tions" was judged against it.
    """
    return frozenset(w.lower() for w in re.findall(rf"\b[A-Za-z]{{{min_length},}}\b", text))


_INLINE_HYPHENATED = re.compile(r"(?<![A-Za-z])([A-Za-z]{2,})-([a-z]{2,})(?![A-Za-z-])")


def rejoin_hyphenation(text: str, lexicon: frozenset[str]) -> str:
    """Repair words broken across a line by a hyphen.

    ``develop-\\nment`` is one word split by typesetting, while ``end-\\nusers``
    is a genuine compound that keeps its hyphen. The two are told apart by the
    joined form: ``development`` is a word, ``endusers`` is not.

    A compound that happens to break at its own hyphen would otherwise be
    re-spelled, because its joined form is often a word too: NITI Part 2 writes
    "multi-disciplinary", and dropping the hyphen gives the real word
    "multidisciplinary". So the document's own usage wins first -- a break is
    left hyphenated when the same pair appears hyphenated on one line elsewhere
    in the text.

    Without a lexicon this is a no-op, so the result degrades to the text as it
    was rather than to a guess.
    """
    if not lexicon:
        return text

    attested = {(m.group(1).lower(), m.group(2).lower()) for m in _INLINE_HYPHENATED.finditer(text)}

    def _join(match: re.Match[str]) -> str:
        head, tail = match.group(1), match.group(2)
        if (head.lower(), tail.lower()) in attested:
            return f"{head}-{tail}"
        return f"{head}{tail}" if (head + tail).lower() in lexicon else f"{head}-{tail}"

    return _HYPHEN_BREAK.sub(_join, text)


CLEANERS = {
    "EU_AI_ACT": clean_eu_ai_act,
    "NIST_AI_RMF": clean_nist,
    "NITI_PART1": clean_niti,
    "NITI_PART2": clean_niti,
    "CAC_ALGO": clean_cac,
    "CAC_DEEP": clean_cac,
}
