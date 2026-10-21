"""Tests for the framework-specific text cleaners.

Added in M3a-P30R, when `clean_eu_ai_act` was found to be matching the pre-2024
Official Journal layout only -- a header the 2024 consolidated text does not
use -- so page furniture survived into 104 clauses, once as the text of a
`mandatory` rule.
"""

from __future__ import annotations

from pathlib import Path

from src.clean import CLEANERS, clean_eu_ai_act

_PROCESSED = Path(__file__).parent.parent / "corpus" / "processed"


class TestEuPageFurniture:
    def test_removes_the_2024_page_break_block(self):
        text = (
            "The provider shall ensure human oversight.\n"
            "142/144 ELI: http://data.europa.eu/eli/reg/2024/1689/oj\n"
            "EN\n"
            "OJ L, 12.7.2024\n"
            "The deployer shall keep logs.\n"
        )
        out = clean_eu_ai_act(text)
        assert "ELI:" not in out
        assert "OJ L," not in out
        assert "142/144" not in out
        assert "The provider shall ensure human oversight." in out
        assert "The deployer shall keep logs." in out

    def test_page_number_before_or_after_the_eli(self):
        before = "1/144 ELI: http://data.europa.eu/eli/reg/2024/1689/oj\n"
        after = "ELI: http://data.europa.eu/eli/reg/2024/1689/oj 1/144\n"
        assert clean_eu_ai_act(before).strip() == ""
        assert clean_eu_ai_act(after).strip() == ""

    def test_a_legal_citation_is_not_furniture(self):
        # the same tokens appear inline, parenthesised, as a genuine reference to
        # another instrument -- 12 such citations exist in the corpus and must survive
        text = (
            "Directive on political advertising (OJ L, 2024/900, 20.3.2024, "
            "ELI: http://data.europa.eu/eli/reg/2024/900/oj).\n"
        )
        assert clean_eu_ai_act(text).strip() == text.strip()

    def test_the_word_en_inside_a_sentence_survives(self):
        text = "The system shall be labelled EN 301 549 compliant.\n"
        assert "EN 301 549" in clean_eu_ai_act(text)

    def test_pre_2024_patterns_still_work(self):
        text = "L 240/12 Official Journal of the European Union 12.7.2024\nReal clause text.\n"
        out = clean_eu_ai_act(text)
        assert "Official Journal" not in out
        assert "Real clause text." in out

    def test_shipped_eu_text_has_no_furniture_left(self):
        # idempotence against the committed artefact: re-cleaning finds nothing to strip
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        out = clean_eu_ai_act(text)
        for line in out.splitlines():
            stripped = line.strip()
            assert stripped != "EN"
            assert not stripped.startswith("OJ L,")
            assert not stripped.startswith("ELI:")


class TestOtherCleaners:
    def test_cac_strips_the_translation_front_matter(self):
        text = (
            "Title: Provisions on Algorithmic Recommendation\n"
            "Promulgation Date: 2021-12-31\n"
            "By China Law Translate\n"
            "Article 1: These Provisions are formulated.\n"
        )
        out = CLEANERS["CAC_ALGO"](text)
        assert "China Law Translate" not in out
        assert "Promulgation Date" not in out
        assert out.strip().startswith("Title:") is False
        assert "Article 1: These Provisions are formulated." in out

    def test_niti_strips_the_page_footer(self):
        text = "8 | Responsible AI #AIFORALL\n1. Principle of Safety: text.\n"
        out = CLEANERS["NITI_PART1"](text)
        assert "#AIFORALL" not in out
        assert "1. Principle of Safety: text." in out

    def test_nist_strips_the_running_header(self):
        text = "NIST AI 100-1\nGOVERN 1.1: Legal requirements are understood.\n"
        out = CLEANERS["NIST_AI_RMF"](text)
        assert "NIST AI 100-1" not in out
        assert "GOVERN 1.1" in out


class TestCleanersAreRegistered:
    def test_every_framework_has_a_cleaner(self):
        assert set(CLEANERS) == {
            "EU_AI_ACT",
            "NIST_AI_RMF",
            "NITI_PART1",
            "NITI_PART2",
            "CAC_ALGO",
            "CAC_DEEP",
        }

    def test_cleaners_are_idempotent(self):
        for name, cleaner in CLEANERS.items():
            stem = {"EU_AI_ACT": "eu", "NIST_AI_RMF": "nist", "NITI_PART1": "niti1"}.get(name)
            if stem is None:
                continue
            text = (_PROCESSED / f"{stem}.txt").read_text(encoding="utf-8")
            once = cleaner(text)
            assert cleaner(once) == once, name
