"""Hermetic unit tests for src/parse.py — regex only, no spaCy model loaded."""

from src.parse import (
    _art5_mint_clauses,
    detect_obligation,
    extract_actor,
    extract_condition,
    parse_clause,
    split_compound_obligation,
)


class _Doc:
    """A stand-in for a spaCy doc: sentences split on '. ', and no parse tree.

    With no tokens, ``extract_action`` finds no verb, so every rule built from it
    has confidence below 1.0 -- enough to test which text a clause leaves unused.
    """

    def __init__(self, text: str) -> None:
        self.text = text

    def __iter__(self):
        return iter(())

    @property
    def sents(self):
        parts = [p for p in self.text.split(". ") if p.strip()]
        return [_Doc(p if p.endswith(".") else p + ".") for p in parts]

    def as_doc(self):
        return self


def _clause(text: str, clause_id: str = "EU-9(1)-9001") -> dict:
    return {
        "clause_id": clause_id,
        "framework": "EU_AI_ACT",
        "source_anchor": "EU-Art9(1)",
        "raw_text": text,
    }


def test_detect_obligation_mandatory():
    assert detect_obligation("The provider shall register the system.") == "mandatory"


def test_detect_obligation_prohibited():
    assert detect_obligation("Providers shall not use biometric data.") == "prohibited"


def test_detect_obligation_recommended():
    assert detect_obligation("Operators should document all decisions.") == "recommended"


def test_detect_obligation_none():
    assert detect_obligation("AI systems operate autonomously.") is None


def test_extract_condition():
    result = extract_condition(
        "Providers shall disclose where the system uses deep synthesis technology."
    )
    assert result is not None
    assert "where" in result.lower()


def test_extract_actor_regex():
    result = extract_actor("The provider shall ensure human oversight.", doc=None)
    assert result is not None
    assert "provider" in result.lower()


# ---------------------------------------------------------------------------
# Scope carve-outs are not prohibitions (M3a-P30E Part B)
# ---------------------------------------------------------------------------


class TestScopeCarveOuts:
    """A negated verb that limits scope / applicability / a definition is not a
    prohibition of conduct and must reclassify to mandatory, while a genuine
    prohibition keeps its 'prohibited' obligation."""

    def test_shall_not_affect_is_not_prohibited(self):
        assert (
            detect_obligation("This Regulation shall not affect Regulation (EU) 2016/679.")
            == "mandatory"
        )

    def test_shall_not_apply_is_not_prohibited(self):
        assert (
            detect_obligation("This paragraph shall not apply in cases where consent is given.")
            == "mandatory"
        )

    def test_shall_not_be_considered_is_not_prohibited(self):
        assert (
            detect_obligation("Such a system shall not be considered to be high-risk.")
            == "mandatory"
        )

    def test_shall_not_preclude_is_not_prohibited(self):
        assert detect_obligation("This shall not preclude the use of the system.") == "mandatory"

    def test_shall_not_constitute_is_not_prohibited(self):
        assert (
            detect_obligation("The change shall not constitute a substantial modification.")
            == "mandatory"
        )

    def test_interposed_adverbial_still_detected(self):
        # "shall not, in any event, affect ..." — the adverbial must not hide the carve-out.
        assert (
            detect_obligation("This Regulation shall not, in any event, affect the competences.")
            == "mandatory"
        )

    def test_genuine_prohibition_still_prohibited(self):
        assert (
            detect_obligation("Providers shall not use algorithms to register fake accounts.")
            == "prohibited"
        )

    def test_embedded_derogation_keeps_prohibition(self):
        # An Article 5 practice that embeds a narrowing derogation ("this prohibition
        # shall not apply to ...") keeps prohibitive force — the word 'prohibition' guards it.
        text = (
            "The use of an AI system for social scoring is prohibited; this prohibition "
            "shall not apply to systems used to support human assessment."
        )
        assert detect_obligation(text) == "prohibited"

    def test_must_not_conduct_still_prohibited(self):
        assert detect_obligation("Organizations must not use deep synthesis to defraud.") == (
            "prohibited"
        )


# ---------------------------------------------------------------------------
# M3a-P30F — extended carve-outs, subject-guard, and new actors
# ---------------------------------------------------------------------------


class TestResidualNegations:
    """P30F Part 4 — further non-conduct negations reclassify to mandatory."""

    def test_shall_not_exceed_is_not_prohibited(self):
        assert (
            detect_obligation(
                "Certificates shall be valid for a period which shall not exceed five years."
            )
            == "mandatory"
        )

    def test_shall_not_decrease_is_not_prohibited(self):
        assert (
            detect_obligation("This measure shall not decrease the overall level of protection.")
            == "mandatory"
        )

    def test_shall_not_be_provided_for_is_not_prohibited(self):
        assert (
            detect_obligation("This information shall not be provided for high-risk AI systems.")
            == "mandatory"
        )

    def test_shall_not_have_any_negative_effect_is_not_prohibited(self):
        assert (
            detect_obligation("The testing shall not have any negative effect on the subjects.")
            == "mandatory"
        )


class TestProhibitionSubjectGuard:
    """P30F Part 4 — the guard keeps prohibitive force only when a *prohibition*
    is the subject of the negation, not merely mentioned as an object."""

    def test_prohibition_as_object_reclassifies(self):
        # "shall not affect the prohibitions" — object -> a scope carve-out
        assert (
            detect_obligation("This Article shall not affect the prohibitions that apply.")
            == "mandatory"
        )

    def test_prohibition_as_subject_kept(self):
        # "this prohibition shall not apply" — subject -> the practice keeps force
        assert (
            detect_obligation("This prohibition shall not apply to research uses.") == "prohibited"
        )

    def test_genuine_conduct_prohibition_kept(self):
        assert (
            detect_obligation("Providers must not use algorithms to register fake accounts.")
            == "prohibited"
        )


class TestEconomicOperators:
    """P30F Part 3 — importer / distributor / authorised representative extract."""

    def test_importer_extracted(self):
        assert extract_actor(
            "Where an importer has reason to consider non-conformity.", doc=None
        ) == ("importer")

    def test_distributor_extracted(self):
        assert (
            extract_actor("A distributor shall verify the CE marking.", doc=None) == "distributor"
        )


class TestCompoundSplit:
    """M3a-P30J Part B — split a coordinated mandate + prohibition into two clauses."""

    def test_splits_mandate_and_prohibition_keeping_subject(self):
        text = (
            "The provider shall cooperate with the competent authorities, and shall not "
            "perform any investigation which involves altering the AI system."
        )
        res = split_compound_obligation(text)
        assert res is not None
        mandate, prohibition = res
        assert mandate.startswith("The provider shall cooperate")
        assert "shall not" not in mandate
        # the prohibition half is rebuilt with the shared leading subject
        assert prohibition.startswith("The provider shall not perform")

    def test_mandate_half_is_mandatory_prohibition_half_is_prohibited(self):
        text = (
            "The provider shall cooperate with the authorities, and shall not perform any "
            "investigation which involves altering the system."
        )
        mandate, prohibition = split_compound_obligation(text)
        assert detect_obligation(mandate) == "mandatory"
        assert detect_obligation(prohibition) == "prohibited"

    def test_does_not_split_double_prohibition(self):
        # "shall not X and shall not Y" — the first half is not a mandate, so no split
        text = "The operator shall not collect data and shall not share it externally."
        assert split_compound_obligation(text) is None

    def test_does_not_split_plain_mandate(self):
        assert split_compound_obligation("The provider shall register the system.") is None

    def test_does_not_split_plain_prohibition(self):
        assert split_compound_obligation("Providers shall not use biometric data.") is None

    def test_subjectless_prohibition_half_when_no_leading_subject(self):
        # a coordinated pair with no leading subject before the first 'shall'
        text = "shall document the process and shall not delete the logs."
        res = split_compound_obligation(text)
        assert res is not None
        _, prohibition = res
        assert prohibition.startswith("shall not delete")


class TestArticle5MintSet:
    """M3a-P30K — the curated Article 5 practice mint set."""

    def test_mint_set_is_the_seven_verbless_practices(self):
        got = _art5_mint_clauses()
        assert got == {
            "EU-5(a)-0097",
            "EU-5(b)-0098",
            "EU-5(c)-0099",
            "EU-5(e)-0102",
            "EU-5(f)-0103",
            "EU-5(g)-0104",
            "EU-5(h)-0105",
        }

    def test_already_coded_and_excluded_clauses_not_minted(self):
        got = _art5_mint_clauses()
        assert "EU-5(d)-0101" not in got  # already coded (mint=false)
        assert "EU-5(a)-0107" not in got  # Article 5(2) assessment factor
        assert "EU-5(i)-0100" not in got  # social-scoring definitional sub-limb


class TestResidue:
    """M3a-P30U (G-01, FR-PP-8): text a clause yields no rule for is kept, not dropped."""

    def test_a_sentence_with_no_obligation_becomes_residue(self):
        text = "The provider shall keep logs. This Article applies from 2026."
        [rule] = parse_clause(_clause(text), _Doc)
        assert rule["residue"] == "This Article applies from 2026."
        assert rule["manual_review_required"] is True

    def test_every_rule_from_the_clause_carries_the_same_residue(self):
        text = "The provider shall keep logs. The deployer shall inform users. Recital text here."
        rules = parse_clause(_clause(text), _Doc)
        assert len(rules) == 2
        assert {r["residue"] for r in rules} == {"Recital text here."}

    def test_a_fully_used_clause_has_no_residue(self):
        text = "The provider shall keep logs. The deployer shall inform users."
        rules = parse_clause(_clause(text), _Doc)
        assert all(r["residue"] is None for r in rules)

    def test_incomplete_extraction_alone_still_needs_review(self):
        # no residue, but no action was extracted, so confidence is below 1.0
        [rule] = parse_clause(_clause("The provider shall keep logs."), _Doc)
        assert rule["residue"] is None
        assert rule["confidence"] < 1.0
        assert rule["manual_review_required"] is True

    def test_a_rule_below_the_floor_turns_its_sentence_into_residue(self):
        text = "The provider shall keep logs. The deployer shall inform users."
        rules = parse_clause(_clause(text), _Doc, min_conf=0.95)
        assert rules == []

    def test_a_minted_article_5_clause_is_fully_used(self):
        text = "the placing on the market of an AI system that deploys subliminal techniques."
        [rule] = parse_clause(_clause(text, clause_id="EU-5(a)-0097"), _Doc)
        assert rule["obligation"] == "prohibited"
        assert rule["residue"] is None
        assert rule["manual_review_required"] is False

    def test_an_empty_clause_yields_nothing(self):
        assert parse_clause(_clause("   "), _Doc) == []


class TestPhrasesAcrossLineBreaks:
    """M3a-P30W: a multi-word pattern must match whatever whitespace the PDF left."""

    def test_shall_not_split_by_a_line_break_is_a_prohibition(self):
        assert detect_obligation("The provider shall\nnot place the system on the market.") == (
            "prohibited"
        )

    def test_a_split_scope_carve_out_is_still_not_a_prohibition(self):
        assert detect_obligation("This paragraph shall\nnot apply to third parties.") == (
            "mandatory"
        )

    def test_is_required_to_split_by_a_line_break_is_a_mandate(self):
        assert detect_obligation("The product is\nrequired to undergo an assessment.") == (
            "mandatory"
        )

    def test_a_split_actor_is_found_and_stored_on_one_line(self):
        assert extract_actor("After consulting, the\nCommission adopts acts.", None) == (
            "the commission"
        )

    def test_a_split_condition_lead_is_found(self):
        condition = extract_condition("It applies to the\nextent those specifications cover it.")
        assert condition is not None and condition.startswith("to the\nextent")
