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

    Strips Official Journal running headers ("L 240/12  Official Journal..."),
    date headers, and bare-line page numbers.
    """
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


def clean_niti(text: str) -> str:
    """Clean NITI Aayog Responsible AI text (Parts 1 and 2).

    Strips "8 | Responsible AI #AIFORALL" style page footers and bare page
    numbers. Used for both Part 1 and Part 2.
    """
    text = re.sub(r"^\d+\s*\|.*$", "", text, flags=re.MULTILINE)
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
    "EU_AI_ACT":   clean_eu_ai_act,
    "NIST_AI_RMF": clean_nist,
    "NITI_PART1":  clean_niti,
    "NITI_PART2":  clean_niti,
    "CAC_ALGO":    clean_cac,
    "CAC_DEEP":    clean_cac,
}
