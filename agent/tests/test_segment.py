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
    _is_heading,
    _next_in_list,
    _para_successors,
    _trailing_headings,
    body_of,
    eu_heading,
    segment,
    split_clauses,
    split_eu,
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

    def test_the_eu_entries_were_retired(self):
        # M3a-P30Y: since P30T the CHAPTER/SECTION terminators end each EU article
        # before its trailing title, so the 21 curated EU entries could never fire;
        # regenerating without them was byte-identical. (P30R had already dropped
        # the Official Journal page-header entry the same way.)
        assert "EU_AI_ACT" not in _trailing_headings()
        body = "Some binding obligation applies.\nPROHIBITED AI PRACTICES"
        assert trim_trailing_heading("EU_AI_ACT", body) == body

    def test_the_shipped_eu_extract_needs_no_heading_trim(self):
        # the terminators, not the table, keep a chapter title out of an article
        text = (_PROCESSED / "eu.txt").read_text(encoding="utf-8")
        bodies = [body for _, body in segment("EU_AI_ACT", text)]
        assert not any(b.rstrip().endswith("PROHIBITED AI PRACTICES") for b in bodies)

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


# --- M3a-P30T: EU structural splitting -----------------------------------------
# Fixtures are the Act's own text, shortened only where a line is long.

_ART6 = """Classification rules for high-risk AI systems
1. Irrespective of whether an AI system is placed on the market, that AI system shall be
considered to be high-risk where both of the following conditions are fulfilled:
(a) the AI system is intended to be used as a safety component of a product;
(b) the product is required to undergo a third-party conformity assessment.
2. In addition to the high-risk AI systems referred to in paragraph 1, AI systems in Annex III shall be
considered to be high-risk.
3. By derogation from paragraph 2, an AI system referred to in Annex III shall not be considered high-risk.
The first subparagraph shall apply where any of the following conditions is fulfilled:
(a) the AI system is intended to perform a narrow procedural task;
(b) the AI system is intended to improve the result of a previously completed human activity;
(c) the AI system is intended to detect decision-making patterns;
(d) the AI system is intended to perform a preparatory task to an assessment relevant for the use cases
listed in Annex III.
Notwithstanding the first subparagraph, an AI system referred to in Annex III shall always be considered
high-risk where the AI system performs profiling of natural persons.
4. A provider who considers that an AI system referred to in Annex III is not high-risk shall document its
assessment before that system is placed on the market or put into service."""

_ART5 = """Prohibited AI practices
1. The following AI practices shall be prohibited:
(a) the use of subliminal techniques;
(b) the exploitation of vulnerabilities;
(c) social scoring;
(d) risk assessments of natural persons;
(e) untargeted scraping of facial images;
(f) emotion recognition in the workplace;
(g) the use of biometric categorisation systems;
(h) the use of real-time remote biometric identification systems, unless and in so far as such use is
strictly necessary for one of the following objectives:
(i) the targeted search for specific victims of abduction;
(ii) the prevention of a specific, substantial and imminent threat;
(iii) the localisation or identification of a person suspected of having committed a criminal offence.
Point (h) of the first subparagraph is without prejudice to Article 9 of Regulation (EU) 2016/679.
2. The use of real-time remote biometric identification systems shall be deployed only to confirm identity."""


def _split(body: str, annex: bool = False) -> list[tuple[str, str, str]]:
    return list(split_eu(body, annex=annex))


def _anchors(body: str, annex: bool = False) -> list[str]:
    return [anchor for _, anchor, _ in _split(body, annex)]


class TestEuParagraphsAreSplit:
    def test_each_paragraph_and_point_is_its_own_clause(self):
        assert _anchors(_ART6) == [
            "(1)",
            "(1)(a)",
            "(1)(b)",
            "(2)",
            "(3)",
            "(3)(a)",
            "(3)(b)",
            "(3)(c)",
            "(3)(d)",
            "(3)-after(d)",
            "(4)",
        ]

    def test_the_title_is_not_part_of_paragraph_1(self):
        # M3a-P30U: paragraph 1 keeps the head's stem (and so its clause id), but
        # the title names the whole article and is carried as metadata instead
        stem, anchor, text = _split(_ART6)[0]
        assert (stem, anchor) == ("", "(1)")
        assert text.startswith("Irrespective of whether")
        assert "Classification rules" not in text
        assert text.endswith("conditions are fulfilled:")

    def test_an_article_without_paragraphs_drops_its_title_too(self):
        # M3a-P30V: one rule, no exception; the title is the clause's heading
        body = "Tasks of the Board\nThe Board shall advise the Commission."
        assert _split(body) == [("", "", "The Board shall advise the Commission.")]

    def test_point_d_no_longer_runs_on_into_the_next_paragraphs(self):
        d = next(t for _, a, t in _split(_ART6) if a == "(3)(d)")
        assert d.endswith("listed in Annex III.")
        assert "Notwithstanding" not in d
        assert "4." not in d

    def test_a_point_keeps_its_leaf_stem_so_its_clause_id_survives(self):
        stems = {a: s for s, a, _ in _split(_ART6)}
        assert stems["(3)(d)"] == "(d)"
        assert stems["(4)"] == "(4)"

    def test_the_subparagraph_after_the_last_point_belongs_to_the_paragraph(self):
        stem, anchor, text = next(u for u in _split(_ART6) if "after" in u[1])
        assert (stem, anchor) == ("(3)", "(3)-after(d)")
        assert text.startswith("Notwithstanding the first subparagraph")

    def test_a_paragraph_without_points_is_one_clause(self):
        two = next(t for _, a, t in _split(_ART6) if a == "(2)")
        assert two.startswith("In addition to")
        assert two.endswith("high-risk.")

    def test_an_article_without_numbered_paragraphs_keeps_its_old_anchors(self):
        body = "Tasks of the Board\nThe Board shall:\n(a) contribute to coordination;\n(b) collect expertise."
        assert _split(body) == [
            ("", "", "The Board shall:"),  # M3a-P30V: the title is the heading
            ("(a)", "(a)", "contribute to coordination;"),
            ("(b)", "(b)", "collect expertise."),
        ]


class TestEuRomanSubPoints:
    def test_roman_sub_points_sit_under_their_point(self):
        assert _anchors(_ART5) == [
            "(1)",
            "(1)(a)",
            "(1)(b)",
            "(1)(c)",
            "(1)(d)",
            "(1)(e)",
            "(1)(f)",
            "(1)(g)",
            "(1)(h)",
            "(1)(h)(i)",
            "(1)(h)(ii)",
            "(1)(h)(iii)",
            "(1)-after(h)",
            "(2)",
        ]

    def test_i_after_h_ending_in_a_colon_is_roman_not_a_letter(self):
        stems = [s for s, a, _ in _split(_ART5) if a.startswith("(1)(h)(")]
        assert stems == ["(i)", "(ii)", "(iii)"]

    def test_i_after_h_ending_in_a_semicolon_is_the_letter(self):
        letters = "".join(f"({c}) task {c};\n" for c in "abcdefg")
        body = f"Heading\nThe Board shall:\n{letters}(h) cooperate with others;\n(i) contribute."
        assert _anchors(body)[-1] == "(i)"

    def test_a_list_resumes_its_letters_after_a_roman_run(self):
        body = (
            "Heading\nThe Board shall:\n(a) coordinate;\n(b) collect;\n(c) advise;\n(d) harmonise;\n"
            "(e) issue opinions on:\n(i) codes of conduct;\n"
            "(ii) technical specifications;\n(f) support the Commission."
        )
        assert _anchors(body)[-1] == "(f)"

    def test_a_numbered_list_with_a_nested_letter_list(self):
        body = (
            "Definitions\nFor the purposes of this Regulation:\n(1) 'risk' means a combination;\n"
            "(2) 'product' means either:\n(a) a good;\n(b) a service;\n(3) 'user' means a person."
        )
        assert _anchors(body) == ["", "(1)", "(2)", "(2)(a)", "(2)(b)", "(3)"]

    def test_the_last_roman_numeral_ends_the_run(self):
        assert _next_in_list("roman", "xii") is None
        assert _next_in_list("roman", "iv") == "v"
        assert _next_in_list("num", "9") == "10"


class TestEuMarkersAreAcceptedOnlyWhereTheStructureAllowsThem:
    def test_a_wrapped_cross_reference_is_not_a_point(self):
        # Article 60(4): "... Article 49(4), point" / "(d), with a Union-wide ..."
        body = (
            "Testing\n1. Providers may test.\n2. Providers may test only where:\n"
            "(a) a plan is drawn up;\n(b) the authority has approved it;\n"
            "(c) the testing has been registered according to Article 49(4), point\n"
            "(d), with a Union-wide unique single identification number;\n"
            "(d) the provider is established in the Union."
        )
        split = _split(body)
        assert [a for _, a, _ in split] == ["(1)", "(2)", "(2)(a)", "(2)(b)", "(2)(c)", "(2)(d)"]
        assert "(d), with a Union-wide" in split[4][2]

    def test_a_wrapped_number_is_not_a_paragraph(self):
        body = "Heading\n1. The Commission shall act under the procedure in Article\n5. The rest of it."
        assert _anchors(body) == ["(1)"]

    def test_a_paragraph_number_out_of_sequence_is_not_a_paragraph(self):
        body = "Heading\n1. First paragraph.\n3. Not the next paragraph."
        assert _anchors(body) == ["(1)"]

    def test_a_letter_out_of_sequence_is_not_a_point(self):
        body = "Heading\nThe Board shall:\n(a) cooperate;\n(c) not the next letter."
        assert _anchors(body) == ["", "(a)"]

    def test_a_letter_with_no_open_list_is_not_a_point(self):
        body = "Heading\nThe Board shall act.\n(b) a stray letter."
        assert _anchors(body) == [""]

    def test_a_line_with_no_marker_continues_the_unit(self):
        body = "Heading\nThe Board shall:\n(a) cooperate with the\nCommission;"
        assert _split(body)[-1][2] == "cooperate with the\nCommission;"

    def test_an_empty_head_yields_nothing(self):
        assert _anchors("(a) a point before any heading") == ["(a)"]


class TestEuAnnexStructure:
    def test_annex_iii_names_the_area_as_well_as_the_point(self):
        body = (
            "High-risk AI systems referred to in Article 6(2)\nThe areas are the following:\n"
            "1. Biometrics, in so far as their use is permitted:\n"
            "(a) remote biometric identification systems.\n"
            "This shall not include AI systems intended to be used for biometric verification;\n"
            "(b) AI systems intended to be used for biometric categorisation;\n"
            "3. Education and vocational training:\n"
            "(b) AI systems intended to evaluate learning outcomes."
        )
        anchors = _anchors(body, annex=True)
        assert anchors.count("(1)(b)") == 1

    def test_a_points_own_second_sentence_stays_in_it_when_more_points_follow(self):
        body = (
            "Title\nThe areas are the following:\n1. Biometrics:\n"
            "(a) remote biometric identification systems.\n"
            "This shall not include biometric verification;\n(b) biometric categorisation."
        )
        a = next(t for _, an, t in _split(body, annex=True) if an == "(1)(a)")
        assert a.endswith("This shall not include biometric verification;")

    def test_dotted_numbers_follow_a_heading(self):
        body = (
            "Conformity based on an assessment\n1. Introduction\n2. Overview\n"
            "3. Quality management system\n"
            "3.1. The application of the provider shall include:\n(a) the name of the provider;\n"
            "(b) the list of AI systems.\n4. Control of the technical documentation.\n"
            "4.1. An application shall be lodged.\n"
            "4.2. The application shall include:\n(b) a written declaration;"
        )
        anchors = _anchors(body, annex=True)
        assert "(3.1)(b)" in anchors
        assert "(4.2)" in anchors

    def test_a_list_may_open_under_a_heading_line(self):
        body = (
            "Union legislative acts\n1. Schengen Information System\n(a) Regulation (EU) 2018/1860;\n"
            "(b) Regulation (EU) 2018/1861.\n2. Visa Information System\n(a) Regulation (EU) 2021/1133."
        )
        assert _anchors(body, annex=True) == ["(1)", "(1)(a)", "(1)(b)", "(2)", "(2)(a)"]

    def test_sections_restart_the_numbering_and_name_themselves(self):
        body = (
            "Information to be submitted\nSection A — Information by providers\n"
            "The following information shall be provided:\n1. The name of the provider;\n"
            "2. The trade name;\nSection B — Information by deployers\n"
            "The following information shall be provided:\n1. The name of the deployer;"
        )
        # the title alone is not a clause (M3a-P30U): it is the heading metadata
        assert _anchors(body, annex=True) == ["-A", "-A(1)", "-A(2)", "-B", "-B(1)"]

    def test_numbering_may_continue_across_a_section(self):
        body = (
            "List of legislation\nSection A. Legislation based on the New Legislative Framework\n"
            "1. Directive 2006/42/EC;\nSection B. List of other Union harmonisation legislation\n"
            "2. Regulation (EC) No 300/2008;"
        )
        assert _anchors(body, annex=True)[-1] == "-B(2)"

    def test_an_article_has_no_sections(self):
        body = "Heading\nSection A. is not a section here;"
        assert _anchors(body) == [""]


class TestEuHelpers:
    def test_paragraph_successors(self):
        assert _para_successors(None) == {(1,)}
        assert _para_successors((3, 1)) == {(3, 1, 1), (3, 2), (4,)}

    def test_heading_shape(self):
        assert _is_heading("section", "anything at all, even prose.")
        assert _is_heading("para", "Quality management system")
        assert not _is_heading("para", "Control of the technical documentation.")
        assert not _is_heading("point", "Schengen")

    def test_body_of_drops_the_paragraph_number(self):
        assert body_of("3.1. The application") == "The application"
        assert body_of("(a) a point") == "(a) a point"


class TestSplitClausesDispatch:
    def test_eu_articles_and_annexes_use_the_structural_splitter(self):
        assert list(split_clauses("EU_AI_ACT", "6", _ART6))[-1][1] == "(4)"
        assert (
            list(split_clauses("EU_AI_ACT", "AnnexX", "T\n1. Schengen\n(a) R;"))[-1][1] == "(1)(a)"
        )

    def test_other_frameworks_keep_the_paragraph_splitter(self):
        body = "(1) First item.\n(2) Second item."
        assert list(split_clauses("CAC_ALGO", "16", body)) == [
            ("(1)", "(1)", "First item.", None),
            ("(2)", "(2)", "Second item.", None),
        ]

    def test_every_eu_clause_carries_its_article_title(self):
        headings = {h for *_, h in split_clauses("EU_AI_ACT", "6", _ART6)}
        assert headings == {"Classification rules for high-risk AI systems"}


class TestEuTitlesAreMetadata:
    """M3a-P30U: a title names the whole article or annex, never paragraph 1 alone."""

    def test_an_annex_lead_in_stays_a_clause_of_the_whole_annex(self):
        body = (
            "High-risk AI systems referred to in Article 6(2)\n"
            "High-risk AI systems are the AI systems listed in any of the following areas:\n"
            "1. Biometrics:\n(a) remote biometric identification systems."
        )
        split = _split(body, annex=True)
        assert split[0] == (
            "",
            "",
            "High-risk AI systems are the AI systems listed in any of the following areas:",
        )
        assert split[1][:2] == ("(1)", "(1)")
        assert split[1][2] == "Biometrics:"

    def test_a_title_wrapped_onto_a_lower_case_line(self):
        body = (
            "Further processing of personal data in the AI regulatory\nsandbox\n1. Personal data."
        )
        assert eu_heading(body) == (
            "Further processing of personal data in the AI regulatory sandbox"
        )
        assert _split(body)[0][2] == "Personal data."

    def test_a_title_wrapped_after_a_word_that_cannot_end_it(self):
        body = (
            "Information submitted in accordance with\nArticle 49\nSection A. Providers\n1. Name;"
        )
        assert eu_heading(body) == "Information submitted in accordance with Article 49"
        assert _anchors(body, annex=True)[0] == "-A"

    def test_a_short_title_stops_at_the_body(self):
        assert eu_heading("Tasks of the Board\nThe Board shall advise.") == "Tasks of the Board"

    # M3a-P30V: articles and annexes with no paragraph 1 follow the same rule
    def test_a_wrapped_title_leaves_an_article_without_paragraphs(self):
        body = (
            "Reporting of infringements and protection of\nreporting persons\n"
            "Directive (EU) 2019/1937 shall apply."
        )
        assert _split(body) == [("", "", "Directive (EU) 2019/1937 shall apply.")]

    def test_a_list_article_keeps_only_its_lead_in_as_the_head(self):
        body = (
            "Definitions\nFor the purposes of this Regulation:\n(1) 'risk' means a combination;\n"
            "(2) 'user' means a person."
        )
        split = _split(body)
        assert split[0] == ("", "", "For the purposes of this Regulation:")
        assert [a for _, a, _ in split] == ["", "(1)", "(2)"]

    def test_an_annex_without_numbered_points_drops_its_title(self):
        body = (
            "List of criminal offences\nCriminal offences referred to in Article 5:\n- terrorism."
        )
        assert _split(body, annex=True) == [
            ("", "", "Criminal offences referred to in Article 5:\n- terrorism.")
        ]

    def test_a_title_only_head_is_still_not_a_clause(self):
        body = (
            "Information submitted in accordance with\nArticle 49\nSection A. Providers\n1. Name;"
        )
        assert all(text != "" for *_, text in _split(body, annex=True))
        assert "Information submitted" not in _split(body, annex=True)[0][2]

    def test_the_title_stays_available_as_the_heading(self):
        body = "Entry into force and application\nThis Regulation shall enter into force."
        [(stem, anchor, text, heading)] = list(split_clauses("EU_AI_ACT", "113", body))
        assert (stem, anchor, text) == ("", "", "This Regulation shall enter into force.")
        assert heading == "Entry into force and application"


class TestNitiPrinciple7EndsAtItsOwnText:
    def test_the_closing_paragraph_of_the_principles_is_not_principle_7(self):
        text = (
            "7. Principle of protection and reinforcement of positive human values: AI should\n"
            "promote positive human values\n"
            "It is important to ensure that these Principles are updated in the future.\n"
            "Appendix 1"
        )
        [(section, body)] = list(segment("NITI_PART1", text))
        assert section == "7"
        assert body.endswith("promote positive human values")

    def test_eu_anchor_carries_the_full_path(self):
        assert build_anchor("EU_AI_ACT", "EU", "6", "(3)(d)") == "EU-Art6(3)(d)"
        assert build_anchor("EU_AI_ACT", "EU", "AnnexVIII", "-A(1)") == "EU-AnnexVIII-A(1)"


class TestEuChapterAndSectionLabelsEndAnArticle:
    def test_an_article_stops_before_a_section_label(self):
        text = (
            "Article 7\nAmendments\n1. The Commission shall act.\nSECTION 2\n"
            "Requirements\nArticle 8\nCompliance"
        )
        bodies = dict(segment("EU_AI_ACT", text))
        assert bodies["7"].endswith("The Commission shall act.")

    def test_an_article_stops_before_a_chapter_label(self):
        text = (
            "Article 5\nProhibited\n1. Practices are prohibited.\nCHAPTER III\n"
            "HIGH-RISK AI SYSTEMS\nArticle 6\nRules"
        )
        assert "CHAPTER" not in dict(segment("EU_AI_ACT", text))["5"]


class TestTheCommittedEuCorpus:
    """M3a-P30T acceptance gates G2 and G3, held against the shipped corpus."""

    @staticmethod
    def _eu() -> list[dict]:
        path = _ROOT / "corpus" / "clauses" / "clauses.jsonl"
        clauses = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        return [c for c in clauses if c["framework"] == "EU_AI_ACT"]

    def test_no_eu_anchor_names_more_than_one_clause(self):
        # 84 anchors were shared by 196 clauses before the paragraph split.
        anchors = [c["source_anchor"] for c in self._eu()]
        shared = sorted({a for a in anchors if anchors.count(a) > 1})
        assert shared == [], shared

    def test_no_eu_article_ends_in_a_chapter_or_section_label(self):
        for clause in self._eu():
            last = clause["raw_text"].splitlines()[-1].strip()
            assert not last.startswith(("CHAPTER ", "SECTION ")), clause["clause_id"]

    def test_long_eu_clauses_are_whole_paragraphs(self):
        # 67 EU clauses exceeded 200 tokens; the seven left are single paragraphs
        # with unnumbered subparagraphs, which are not split (D-T1).
        long = [c for c in self._eu() if len(c["raw_text"].split()) > 200]
        assert len(long) <= 10
        for clause in long:
            assert not any(
                line.lstrip().startswith("(") for line in clause["raw_text"].splitlines()[1:]
            ), clause["clause_id"]

    def test_no_whole_article_clause_repeats_its_title(self):
        # M3a-P30V gate G2: 21 such clauses carried their title in the text too.
        # Paragraph anchors are exempt: some paragraphs open with the title's words.
        whole = [c for c in self._eu() if "(" not in c["source_anchor"]]
        repeated = [c["source_anchor"] for c in whole if c["raw_text"].startswith(c["heading"])]
        assert repeated == [], repeated

    def test_every_eu_clause_has_a_heading(self):
        assert all(c["heading"] for c in self._eu())
