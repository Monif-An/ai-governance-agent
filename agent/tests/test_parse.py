"""Hermetic unit tests for src/parse.py — regex only, no spaCy model loaded."""

from src.parse import detect_obligation, extract_actor, extract_condition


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
