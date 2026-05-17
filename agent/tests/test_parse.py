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
