"""Tests for the framework-specific text cleaners.

Added in M3a-P30R, when `clean_eu_ai_act` was found to be matching the pre-2024
Official Journal layout only -- a header the 2024 consolidated text does not
use -- so page furniture survived into 104 clauses, once as the text of a
`mandatory` rule.
"""

from __future__ import annotations

from pathlib import Path

from src.clean import CLEANERS, build_lexicon, clean_eu_ai_act, rejoin_hyphenation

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


class TestNitiFigureFurniture:
    def test_drops_rotated_axis_labels(self):
        # pdfplumber reads a 90-degree axis label character-by-character in
        # reverse: "rebmuN fo IA noitacilbuP" is "Number of AI Publication"
        text = "Research has grown six-fold.\nrebmuN\nfo\nIA\nnoitacilbuP\nYear\n"
        out = CLEANERS["NITI_PART2"](text)
        for label in ("rebmuN", "noitacilbuP", "IA", "Year"):
            assert label not in out
        assert "Research has grown six-fold." in out

    def test_a_reversed_label_inside_a_sentence_is_untouched(self):
        # the whole-line anchor is what makes this safe: "fo" and "of" both exist
        text = "The number of AI publications grew.\n"
        assert CLEANERS["NITI_PART2"](text).strip() == text.strip()

    def test_drops_chart_ticks_year_rows_and_sources(self):
        text = (
            "Publications grew steadily.\n"
            "10,000\n2,500\n"
            "2012 2014 2016 2018\n"
            "(Source: arXiv | Data from Stanford AI Index 2021)\n"
        )
        out = CLEANERS["NITI_PART2"](text)
        assert "10,000" not in out and "2,500" not in out
        assert "2012" not in out
        assert "(Source:" not in out
        assert "Publications grew steadily." in out

    def test_drops_figure_captions_and_footnote_references(self):
        text = (
            "Body text here.\n"
            "Fig. 4: Peer-reviewed AI publications from India 2010- 2019\n"
            "57 https://ncert.nic.in/pdf/syllabus/CSHSS.pdf;\n"
            "Computer_Science_SrSec_2021-22.pdf;\n"
        )
        out = CLEANERS["NITI_PART2"](text)
        assert "Fig. 4" not in out
        assert "ncert.nic.in" not in out
        assert "Computer_Science_SrSec" not in out
        assert "Body text here." in out

    def test_a_year_inside_a_sentence_survives(self):
        text = "The Act applies from 2026 onwards.\n"
        assert "2026" in CLEANERS["NITI_PART2"](text)

    def test_drops_the_part2_running_title(self):
        text = "Towards Responsible AI for All\nSection body.\n"
        out = CLEANERS["NITI_PART2"](text)
        assert "Towards Responsible AI for All" not in out
        assert "Section body." in out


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


class TestHyphenRejoin:
    LEX = build_lexicon(
        "development management metrics integrated recommendation organizational "
        "experimentation dimensions verification automation intelligence department"
    )

    def test_a_typeset_break_is_closed_up(self):
        assert rejoin_hyphenation("develop-\nment", self.LEX) == "development"
        assert rejoin_hyphenation("met-\nrics", self.LEX) == "metrics"

    def test_a_genuine_compound_keeps_its_hyphen(self):
        # "endusers" is not a word, so the hyphen was the author's, not the typesetter's
        assert rejoin_hyphenation("end-\nusers", self.LEX) == "end-users"
        assert rejoin_hyphenation("decision-\nmaking", self.LEX) == "decision-making"

    def test_indentation_around_the_break_is_absorbed(self):
        assert rejoin_hyphenation("develop-  \n   ment", self.LEX) == "development"

    def test_an_uppercase_continuation_is_not_a_word_break(self):
        # a new sentence or a proper noun after the break is left alone
        text = "risk-\nManagement"
        assert rejoin_hyphenation(text, self.LEX) == text

    def test_without_a_lexicon_it_is_a_no_op(self):
        assert rejoin_hyphenation("develop-\nment", frozenset()) == "develop-\nment"

    def test_the_lexicon_is_lowercased_and_length_filtered(self):
        lex = build_lexicon("Development AI of")
        assert "development" in lex
        assert "of" not in lex  # below min_length

    def test_the_shipped_corpus_has_almost_no_breaks_left(self):
        import json

        root = Path(__file__).parent.parent
        clauses = [
            json.loads(line)
            for line in (root / "corpus" / "clauses" / "clauses.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line.strip()
        ]
        broken = [
            c["clause_id"]
            for c in clauses
            if any(line.rstrip().endswith("-") for line in c["raw_text"].splitlines()[:-1])
        ]
        assert len(broken) <= 2, broken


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
