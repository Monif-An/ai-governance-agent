"""Unit tests for the article/paragraph segmenter."""

from __future__ import annotations

from src.segment import PATTERNS, split_paragraphs


def test_eu_article_segmentation():
    text = """Article 14
This is the body of Article 14.

Article 15
This is the body of Article 15.
"""
    matches = list(PATTERNS["EU_AI_ACT"].finditer(text))
    assert len(matches) == 2
    assert matches[0].group(1) == "14"
    assert matches[1].group(1) == "15"
    assert "body of Article 14" in matches[0].group(2)


def test_eu_paragraph_split():
    body = """(1) High-risk AI systems shall be designed to ensure oversight.
(2) Human oversight shall aim to prevent or minimise risks.
(3) Oversight measures shall be commensurate with the risks."""
    paragraphs = list(split_paragraphs(body))
    assert len(paragraphs) == 3
    assert paragraphs[0] == ("(1)", "High-risk AI systems shall be designed to ensure oversight.")
    assert paragraphs[1][0] == "(2)"
    assert paragraphs[2][0] == "(3)"


def test_cac_article_segmentation():
    text = """Article 16: The providers of algorithmic recommendation services shall inform users.

Article 17: The providers of algorithmic recommendation services shall provide users with options."""
    matches = list(PATTERNS["CAC_ALGO"].finditer(text))
    assert len(matches) == 2
    assert matches[0].group(1) == "16"
    assert matches[1].group(1) == "17"


def test_nist_subcategory_segmentation():
    text = """GOVERN 1.5  Ongoing monitoring and periodic review of the AI risk management process.

MAP 2.1  The specific tasks and methods used to implement the AI system are defined."""
    matches = list(PATTERNS["NIST_AI_RMF"].finditer(text))
    assert len(matches) == 2
    assert matches[0].group(1) == "GOVERN 1.5"
    assert matches[1].group(1) == "MAP 2.1"


def test_niti_part1_principle_segmentation():
    # Real document format: "N. Principle of <Name>: <body text>"
    text = """1. Principle of Safety and Reliability: AI systems should be deployed reliably
as intended and sufficient safeguards must be in place.

2. Principle of Equality: AI systems must treat individuals under same
circumstances relevant to the decision equally."""
    matches = list(PATTERNS["NITI_PART1"].finditer(text))
    assert len(matches) == 2
    assert matches[0].group(1) == "1"
    assert matches[1].group(1) == "2"
    assert "deployed reliably" in matches[0].group(2)
    assert "treat individuals" in matches[1].group(2)


def test_split_paragraphs_with_preamble():
    body = """This is the article preamble before any numbered paragraphs.
(1) First numbered paragraph.
(2) Second numbered paragraph."""
    paragraphs = list(split_paragraphs(body))
    assert len(paragraphs) == 3
    assert paragraphs[0][0] == ""  # preamble has empty anchor suffix
    assert "preamble" in paragraphs[0][1]
    assert paragraphs[1] == ("(1)", "First numbered paragraph.")
