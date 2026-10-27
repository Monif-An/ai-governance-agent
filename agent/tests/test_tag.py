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


class TestPhrasesAcrossLineBreaks:
    """M3a-P30W: clause text keeps the PDF's line breaks; a phrase must not depend on them."""

    @staticmethod
    def _glossary() -> dict:
        from src.tag import phrase_pattern

        aliases = {"market_surveillance": ["market surveillance authority"], "bias": ["bias"]}
        return {
            term: [re.compile(r"\b" + phrase_pattern(a) + r"\b", re.IGNORECASE) for a in names]
            for term, names in aliases.items()
        }

    def test_a_phrase_split_by_a_line_break_is_found(self):
        text = "complaints to the relevant market\nsurveillance authority."
        assert tag_clause(text, self._glossary()) == ["market_surveillance"]

    def test_a_phrase_with_several_spaces_is_found(self):
        assert tag_clause("market   surveillance authority", self._glossary()) == [
            "market_surveillance"
        ]

    def test_a_single_word_alias_still_needs_word_boundaries(self):
        assert tag_clause("unbiased outputs", self._glossary()) == []

    def test_the_shipped_glossary_reads_split_phrases(self):
        from src.tag import GLOSSARY_PATH, load_glossary

        terms = tag_clause(
            "the relevant market\nsurveillance authority", load_glossary(GLOSSARY_PATH)
        )
        assert "market_surveillance" in terms

    def test_no_committed_clause_depends_on_where_its_lines_break(self):
        # M3a-P30W gate G2: 14 clauses lost a term to a PDF line break.
        import json
        from pathlib import Path

        from src.tag import GLOSSARY_PATH, load_glossary

        glossary = load_glossary(GLOSSARY_PATH)
        path = Path(__file__).parent.parent / "corpus" / "clauses" / "clauses_tagged.jsonl"
        for line in path.read_text(encoding="utf-8").splitlines():
            clause = json.loads(line)
            flat = " ".join(clause["raw_text"].split())
            assert clause["terms"] == tag_clause(flat, glossary), clause["clause_id"]
