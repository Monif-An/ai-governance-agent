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


# Rotated chart-axis labels, which pdfplumber reads character-by-character in
# reverse: "rebmuN fo IA noitacilbuP" is the y-axis label "Number of AI
# Publication" turned 90 degrees. Audited 2026-10-21 (M3a-P30R): each of these
# occurs in the corpus ONLY as a whole line and nowhere else, so an exact
# whole-line match cannot touch running text. A "reverse is also a word"
# heuristic was rejected -- it flags are/era, of/fo, no/on and peer/reep, and
# would delete real words.
_NITI_FIGURE_LABELS = ("deweiver", "reep", "fo", "rebmuN", "noitacilbuP", "IA", "Year")


def clean_niti(text: str) -> str:
    """Clean NITI Aayog Responsible AI text (Parts 1 and 2).

    Strips "8 | Responsible AI #AIFORALL" style page footers, bare page numbers,
    and -- since M3a-P30R -- the figure furniture that was landing inside clause
    bodies: rotated axis labels, chart tick values, figure captions and footnote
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
    # rotated axis labels, exact whole lines only
    labels = "|".join(re.escape(label) for label in _NITI_FIGURE_LABELS)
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


CLEANERS = {
    "EU_AI_ACT": clean_eu_ai_act,
    "NIST_AI_RMF": clean_nist,
    "NITI_PART1": clean_niti,
    "NITI_PART2": clean_niti,
    "CAC_ALGO": clean_cac,
    "CAC_DEEP": clean_cac,
}
