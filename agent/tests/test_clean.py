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


class TestEuFootnotes:
    # M3a-P30T: the two footnotes that fall inside article bodies, as extracted.
    def test_a_wrapped_footnote_citing_another_act_is_dropped(self):
        text = (
            "national public authorities or bodies referred to in Article 77(1).\n"
            "(57) Directive (EU) 2016/943 of the European Parliament and of the Council of 8 June 2016 on the\n"
            "protection of undisclosed know-how and business information (trade secrets) against their unlawful\n"
            "acquisition, use and disclosure (OJ L 157, 15.6.2016, p. 1).\n"
            "2. Where the market surveillance authority considers"
        )
        out = clean_eu_ai_act(text)
        assert "2016/943" not in out
        assert "Article 77(1)." in out
        assert "2. Where the market surveillance authority considers" in out

    def test_a_numbered_point_of_the_regulation_is_kept(self):
        text = "(1) 'AI system' means a machine-based system;\n(2) 'risk' means the combination."
        assert clean_eu_ai_act(text).strip() == text

    def test_a_cited_act_without_an_oj_reference_is_kept(self):
        text = (
            "(45) Commission Decision of 24.1.2024 establishing the European AI Office C/2024/390."
        )
        assert clean_eu_ai_act(text).strip() == text


class TestNitiFigureFurniture:
    def test_drops_the_upright_axis_label(self):
        # The rotated labels ("rebmuN fo IA noitacilbuP" = "Number of AI
        # Publication" turned 90 degrees) are dropped at extraction now, by
        # preprocess.upright_only. "Year" is upright in the source, so the
        # cleaner still owns it.
        text = "Research has grown six-fold.\nYear\n"
        out = CLEANERS["NITI_PART2"](text)
        assert "Year" not in out
        assert "Research has grown six-fold." in out

    def test_an_axis_label_inside_a_sentence_is_untouched(self):
        # the whole-line anchor is what makes this safe: "Year" is also a word
        text = "Publications grew every Year of the decade.\n"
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

    def test_a_compound_the_document_writes_hyphenated_keeps_its_hyphen(self):
        # NITI Part 2 writes "multi-disciplinary", and the joined form is a real
        # word too, so the lexicon alone would re-spell the source. The
        # document's own usage decides: the same pair appears hyphenated on one
        # line elsewhere, so the break keeps the hyphen.
        lex = build_lexicon("multidisciplinary teams collaborate")
        text = "a multi-disciplinary team\nand a multi-\ndisciplinary review"
        out = rejoin_hyphenation(text, lex)
        assert "multi-disciplinary review" in out
        assert "multidisciplinary" not in out

    def test_without_that_attestation_the_joined_form_still_wins(self):
        lex = build_lexicon("multidisciplinary teams collaborate")
        assert rejoin_hyphenation("multi-\ndisciplinary", lex) == "multidisciplinary"

    def test_the_attestation_must_be_the_same_pair(self):
        # "multi-lingual" elsewhere says nothing about "multi-disciplinary"
        lex = build_lexicon("multidisciplinary multilingual")
        out = rejoin_hyphenation("a multi-lingual corpus\nand multi-\ndisciplinary work", lex)
        assert "multidisciplinary work" in out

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
