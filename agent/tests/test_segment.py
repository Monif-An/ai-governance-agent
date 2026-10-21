"""Unit tests for the article/paragraph segmenter.

The class-based tests at the end cover the M3a-P30Q clause-boundary fixes: the
structural terminators that stop a last section running to end of file, the
curated trailing-heading trim, and the EU annex pass.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.preprocess import build_anchor
from src.segment import (
    PASSES,
    PATTERNS,
    TERMINATORS,
    _trailing_headings,
    segment,
    split_paragraphs,
    trim_trailing_heading,
)

_ROOT = Path(__file__).parent.parent
_HEADINGS = _ROOT / "corpus" / "taxonomy" / "section_headings.json"
_PROCESSED = _ROOT / "corpus" / "processed"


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


class TestTerminatorsStopTheLastSection:
    def test_niti1_principle_7_stops_before_its_appendices(self):
        text = (_PROCESSED / "niti1.txt").read_text(encoding="utf-8")
        bodies = {num: body for num, body in segment("NITI_PART1", text)}
        assert "Appendix" not in bodies["7"]
        assert len(bodies["7"].split()) < 200

    def test_nist_last_subcategory_stops_before_its_appendices(self):
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        bodies = {num: body for num, body in segment("NIST_AI_RMF", text)}
        assert "Appendix A:" not in bodies["MANAGE 4.2"]

    def test_cac_article_15_does_not_absorb_the_chapter_heading(self):
        text = (_PROCESSED / "cac-algo.txt").read_text(encoding="utf-8")
        bodies = {num: body for num, body in segment("CAC_ALGO", text)}
        assert "Chapter III" not in bodies["15"]

    def test_eu_last_article_stops_before_the_annexes(self):
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        articles = {num: body for num, body in segment("EU_AI_ACT", text) if num.isdigit()}
        assert "ANNEX I" not in articles["113"]

    def test_every_pass_declares_its_terminators(self):
        for framework, keys in PASSES.items():
            for key in keys:
                assert key in TERMINATORS, framework

    def test_every_pattern_still_captures_section_and_body(self):
        # a malformed terminator would make the compiled pattern silently wrong
        for key in PATTERNS:
            assert PATTERNS[key].groups == 2, key


class TestTrailingHeadingTrim:
    def test_niti2_section_drops_the_following_heading(self):
        text = (_PROCESSED / "niti2.txt").read_text(encoding="utf-8")
        bodies = {num: body for num, body in segment("NITI_PART2", text)}
        assert not bodies["4.1.8"].rstrip().endswith("Compliance mechanisms")

    def test_eu_article_drops_a_trailing_chapter_title(self):
        headings = _trailing_headings()["EU_AI_ACT"]
        assert "PROHIBITED AI PRACTICES" in headings
        body = "Some binding obligation applies.\nPROHIBITED AI PRACTICES"
        assert trim_trailing_heading("EU_AI_ACT", body) == "Some binding obligation applies."

    def test_the_page_header_entry_was_retired(self):
        # M3a-P30R: clean_eu_ai_act now removes the Official Journal block at
        # source, so this entry became unreachable and was dropped from the
        # authority rather than left as a dead rule.
        assert "OJ L, 12.7.2024" not in _trailing_headings()["EU_AI_ACT"]

    def test_an_audited_non_heading_is_never_trimmed(self):
        # "Kingdom and Singapore" is a wrapped prose fragment, recorded trim=false
        body = "Comparable regimes exist in the United\nKingdom and Singapore"
        assert trim_trailing_heading("NITI_PART2", body) == body

    def test_consecutive_headings_are_all_dropped(self):
        body = "A real obligation sentence.\nCompliance mechanisms\nRole of Government"
        assert trim_trailing_heading("NITI_PART2", body) == "A real obligation sentence."

    def test_a_body_that_is_only_a_heading_is_left_alone(self):
        # never trim away the entire body; an empty clause is worse than a heading
        assert trim_trailing_heading("NITI_PART2", "Compliance mechanisms") == (
            "Compliance mechanisms"
        )

    def test_ordinary_prose_is_untouched(self):
        body = "The provider shall ensure human oversight.\nThe deployer shall keep logs."
        assert trim_trailing_heading("EU_AI_ACT", body) == body

    def test_unknown_framework_is_a_no_op(self):
        assert trim_trailing_heading("NOT_A_FRAMEWORK", "x\ny") == "x\ny"


class TestEuAnnexPass:
    def test_annexes_are_segmented_in_their_own_right(self):
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        labels = [num for num, _ in segment("EU_AI_ACT", text) if num.startswith("Annex")]
        assert "AnnexIII" in labels
        assert len(set(labels)) == 13

    def test_annex_iii_yields_the_high_risk_use_case_list(self):
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        body = next(b for num, b in segment("EU_AI_ACT", text) if num == "AnnexIII")
        clauses = list(split_paragraphs(body))
        assert len(clauses) >= 20

    def test_annex_anchor_is_not_an_article_anchor(self):
        assert build_anchor("EU_AI_ACT", "EU", "AnnexIII", "(a)") == "EU-AnnexIII(a)"
        assert build_anchor("EU_AI_ACT", "EU", "113", "(a)") == "EU-Art113(a)"

    def test_an_article_line_inside_an_annex_does_not_start_a_clause(self):
        # Annex VIII really does contain a line reading only "Article 49"; before the
        # region split the article pass began a match there and produced a second,
        # EU-Art49-anchored copy of the annex.
        text = """Article 49
Registration obligations for providers.

ANNEX VIII
Information to be submitted upon registration.
Article 49
Section A - Information to be submitted by providers.
"""
        sections = dict(segment("EU_AI_ACT", text))
        assert "Section A" not in sections["49"]
        assert "Section A" in sections["AnnexVIII"]

    def test_no_article_clause_carries_annex_text(self):
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        marker = "Information to be submitted by providers of high-risk AI systems"
        carriers = [num for num, body in segment("EU_AI_ACT", text) if marker in body]
        assert all(num.startswith("Annex") for num in carriers), carriers

    def test_annex_viii_is_captured_exactly_once(self):
        # Before the region split this text was in the corpus twice: once as
        # EU-AnnexVIII and once as a phantom EU-Art49 clause. The marker is specific
        # to Annex VIII -- Annex IX opens with the same words up to "Article 49".
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        marker = "in accordance with Article 49(1)"
        carriers = [num for num, body in segment("EU_AI_ACT", text) if marker in body]
        assert carriers == ["AnnexVIII"]

    def test_a_source_without_annexes_still_yields_its_articles(self):
        text = "Article 14\nThe body of Article 14.\n"
        sections = dict(segment("EU_AI_ACT", text))
        assert "14" in sections
        assert not [k for k in sections if k.startswith("Annex")]

    def test_only_the_eu_source_has_a_second_pass(self):
        assert PASSES["EU_AI_ACT"] == ("EU_AI_ACT", "EU_ANNEX")
        for framework, keys in PASSES.items():
            if framework != "EU_AI_ACT":
                assert len(keys) == 1


class TestCuratedAuthority:
    def test_every_entry_is_well_formed(self):
        doc = json.loads(_HEADINGS.read_text(encoding="utf-8"))
        for framework, entries in doc["headings"].items():
            assert framework in PASSES
            for e in entries:
                assert isinstance(e["text"], str) and e["text"].strip()
                assert isinstance(e["trim"], bool)

    def test_non_trimmed_entries_record_why(self):
        doc = json.loads(_HEADINGS.read_text(encoding="utf-8"))
        for entries in doc["headings"].values():
            for e in entries:
                if not e["trim"]:
                    assert e.get("note"), e["text"]

    def test_a_missing_authority_warns_and_keeps_the_text(self, monkeypatch, tmp_path):
        monkeypatch.setattr("src.segment._HEADINGS_PATH", tmp_path / "absent.json")
        _trailing_headings.cache_clear()
        try:
            with pytest.warns(UserWarning):
                assert _trailing_headings() == {}
        finally:
            _trailing_headings.cache_clear()
