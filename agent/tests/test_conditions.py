"""A rule's condition recovered in full from its verbatim sentence (M3a-P30AE)."""

from __future__ import annotations

import re

import pytest

from src.conditions import exception_of, full_condition
from src.models import Rule
from src.policy_loader import PolicyLoader

_MODAL = re.compile(r"\b(?:shall|must|may|should)\b", re.IGNORECASE)


def _flat(text: str | None) -> str:
    return " ".join((text or "").split())


def _rule(sentence: str, condition: str | None) -> Rule:
    return Rule.model_validate(
        {
            "rule_id": "T-1-0001-R01",
            "clause_id": "T-1-0001",
            "framework": "EU_AI_ACT",
            "source_anchor": "EU-Art1",
            "actor": "provider",
            "obligation": "prohibited",
            "action": "x",
            "condition": condition,
            "sanction": None,
            "confidence": 1.0,
            "raw_sentence": sentence,
            "category": "safety",
            "severity": "critical",
            "action_class": "prohibit",
            "oversight_required": False,
            "affected_actors": ["provider"],
            "applicable_domains": ["general"],
            "ethical_principle": [],
        }
    )


@pytest.fixture(scope="module")
def conditioned() -> dict[str, Rule]:
    return {r.rule_id: r for r in PolicyLoader().all_rules() if r.condition}


def test_every_condition_of_the_frozen_corpus_is_recovered(conditioned: dict[str, Rule]) -> None:
    # Every stored condition occurs in its sentence; the recovered text starts with it,
    # is never shorter, and is a part of the verbatim sentence.
    assert len(conditioned) == 303
    extended = 0
    for rule in conditioned.values():
        stored, text = _flat(rule.condition), full_condition(rule)
        assert text is not None and text.startswith(stored), rule.rule_id
        assert text in _flat(rule.raw_sentence), rule.rule_id
        extended += len(text) > len(stored)
    assert extended == 197


def test_a_recovered_condition_stops_before_the_main_clause(
    conditioned: dict[str, Rule],
) -> None:
    # Only one recovered condition carries a modal verb beyond its stored part, and
    # that "may" belongs to the condition itself.
    running_on = [
        r.rule_id
        for r in conditioned.values()
        if _MODAL.search((full_condition(r) or "")[len(_flat(r.condition)) :])
    ]
    assert running_on == ["EU-26(5)-1113-R02"]


@pytest.mark.parametrize(
    "rule_id, expected",
    [
        (
            "EU-5(f)-0103-R01",
            "where the use of the AI system is intended to be put in place or into the "
            "market for medical or safety reasons",
        ),
        (
            "EU-78(3)-1364-R01",
            "when high-risk AI systems referred to in point 1, 6 or 7 of Annex III are used "
            "by law enforcement, border control, immigration or asylum authorities and when "
            "such disclosure would jeopardise public and national security interests",
        ),
        (
            "EU-26(8)-1116-R02",
            "When such deployers find that the high-risk AI system that they envisage using "
            "has not been registered in the EU database referred to in Article 71",
        ),
    ],
)
def test_the_walkthrough_conditions_read_in_full(
    conditioned: dict[str, Rule], rule_id: str, expected: str
) -> None:
    assert full_condition(conditioned[rule_id]) == expected


def test_the_blocking_exceptions_are_found(conditioned: dict[str, Rule]) -> None:
    blocking = {
        r.rule_id
        for r in conditioned.values()
        if exception_of(r) and (r.obligation == "prohibited" or r.severity == "critical")
    }
    assert blocking == {"EU-5(f)-0103-R01", "EU-5(h)-0105-R01"}
    assert exception_of(conditioned["EU-78(3)-1364-R01"]) is None


def test_no_condition_gives_none() -> None:
    rule = _rule("The provider shall not do x.", None)
    assert full_condition(rule) is None
    assert exception_of(rule) is None


def test_a_condition_not_in_its_sentence_falls_back_to_the_stored_text() -> None:
    rule = _rule("The provider shall not do x.", "where   it\nis late")
    assert full_condition(rule) == "where it is late"
    assert exception_of(rule) is None


def test_an_exception_is_read_before_or_at_the_start_of_the_condition() -> None:
    before = _rule("Doing x is prohibited, except where it is safe; and so on.", "where it")
    assert exception_of(before) == "where it is safe"
    opening = _rule("Doing x is prohibited unless it is safe.", "unless it")
    assert exception_of(opening) == "unless it is safe"
    plain = _rule("Doing x is prohibited where it is unsafe.", "where it")
    assert full_condition(plain) == "where it is unsafe"
    assert exception_of(plain) is None


def test_a_sentence_initial_condition_ends_at_its_main_clause() -> None:
    rule = _rule("Where a risk is found, the provider shall stop the system.", "Where a risk")
    assert full_condition(rule) == "Where a risk is found"
