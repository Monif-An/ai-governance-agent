import re

from src.tag import tag_clause


def _mini_glossary() -> dict:
    """In-memory 4-term glossary for hermetic testing — no disk I/O."""
    specs = {
        "provider": ["provider", "providers", "AI provider"],
        "high_risk": ["high-risk", "high risk", "high-risk AI"],
        "deep_synthesis": ["deep synthesis", "deep-synthesis", "deepfake"],
        "transparency": ["transparency", "transparent", "explainability"],
    }
    return {
        term: [re.compile(r"\b" + re.escape(a) + r"\b", re.IGNORECASE) for a in aliases]
        for term, aliases in specs.items()
    }


def test_tag_clause_no_match():
    g = _mini_glossary()
    assert tag_clause("The system shall operate correctly.", g) == []


def test_tag_clause_single_canonical_match():
    g = _mini_glossary()
    result = tag_clause("The provider must register the system.", g)
    assert result == ["provider"]


def test_tag_clause_alias_match():
    g = _mini_glossary()
    result = tag_clause("High-risk systems require conformity assessment.", g)
    assert "high_risk" in result


def test_tag_clause_multiple_terms():
    g = _mini_glossary()
    text = "The AI provider shall ensure transparency for high-risk systems."
    result = tag_clause(text, g)
    assert "provider" in result
    assert "transparency" in result
    assert "high_risk" in result


def test_tag_clause_case_insensitive():
    g = _mini_glossary()
    result = tag_clause("DEEP SYNTHESIS technology requires disclosure.", g)
    assert "deep_synthesis" in result


def test_tag_clause_result_is_sorted():
    g = _mini_glossary()
    text = "The provider shall ensure transparency for deep synthesis systems."
    result = tag_clause(text, g)
    assert result == sorted(result)
