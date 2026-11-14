from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.decision_engine import DecisionEngine
from src.models import Action, DecisionStatus
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine

# ---------------------------------------------------------------------------
# Shared fixtures (mirrors test_rule_engine.py pattern)
# ---------------------------------------------------------------------------

_VALID_RULE_DICT: dict = {
    "rule_id": "EU-14(1)-0045-R01",
    "clause_id": "EU-14(1)-0045",
    "framework": "EU_AI_ACT",
    "source_anchor": "EU-Art14(1)",
    "actor": "provider",
    "obligation": "mandatory",
    "action": "ensure human oversight",
    "condition": None,
    "sanction": None,
    "confidence": 1.0,
    "raw_sentence": "The provider shall ensure human oversight.",
    "category": "oversight",
    "severity": "high",
    "action_class": "mandate",
    "oversight_required": True,
    "affected_actors": ["provider"],
    "applicable_domains": ["general", "high_risk_systems"],
    "ethical_principle": ["human_oversight"],
}


def _make_rule(**overrides) -> dict:
    return {**_VALID_RULE_DICT, **overrides}


def _make_loader(rules: list[dict], tmp_path: Path) -> PolicyLoader:
    p = tmp_path / "rules.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rules), encoding="utf-8")
    return PolicyLoader(rules_path=p)


def _make_engine(rules: list[dict], tmp_path: Path) -> RuleEngine:
    return RuleEngine(_make_loader(rules, tmp_path))


def _make_classifier(rules: list[dict], tmp_path: Path) -> DecisionEngine:
    return DecisionEngine(_make_engine(rules, tmp_path))


def _make_action(**overrides) -> Action:
    defaults = {
        "intent": "test_action",
        "actor": "provider",
        "target": "system",
        "domain": "general",
    }
    return Action(**{**defaults, **overrides})


# ---------------------------------------------------------------------------
# TestNoMatchSafe
# ---------------------------------------------------------------------------


class TestNoMatchSafe:
    def test_empty_corpus_returns_approved(self, tmp_path: Path) -> None:
        p = tmp_path / "empty.jsonl"
        p.write_text("", encoding="utf-8")
        clf = DecisionEngine(RuleEngine(PolicyLoader(rules_path=p)))
        d = clf.classify(_make_action(domain="education"))
        assert d.status == DecisionStatus.approved

    def test_wrong_domain_is_held_out_of_coverage(self, tmp_path: Path) -> None:
        # "finance" inherits nothing. "education" would now reach this fixture via
        # the P30D high_risk_systems tier, so it is no longer a "wrong" domain.
        # M3a-P30AG: outside the covered domains an action is never approved by default.
        clf = _make_classifier([_VALID_RULE_DICT], tmp_path)
        d = clf.classify(_make_action(domain="finance"))
        assert d.status == DecisionStatus.escalated
        assert d.review_reason == "out_of_coverage"

    def test_no_match_cited_rules_is_empty(self, tmp_path: Path) -> None:
        p = tmp_path / "empty.jsonl"
        p.write_text("", encoding="utf-8")
        clf = DecisionEngine(RuleEngine(PolicyLoader(rules_path=p)))
        d = clf.classify(_make_action())
        assert d.cited_rules == []

    def test_no_match_rationale_mentions_no_applicable(self, tmp_path: Path) -> None:
        p = tmp_path / "empty.jsonl"
        p.write_text("", encoding="utf-8")
        clf = DecisionEngine(RuleEngine(PolicyLoader(rules_path=p)))
        d = clf.classify(_make_action())
        assert "No applicable" in d.rationale


# ---------------------------------------------------------------------------
# TestBlockedDecision
# ---------------------------------------------------------------------------


class TestBlockedDecision:
    def test_single_critical_rule_returns_denied(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="critical", obligation="prohibited", oversight_required=False)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.denied

    def test_critical_among_multiple_rules_returns_denied(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="CRIT", severity="critical", obligation="prohibited"),
            _make_rule(rule_id="HIGH", severity="high", obligation="mandatory"),
            _make_rule(rule_id="LOW", severity="low", obligation="permitted"),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.denied

    def test_blocked_cited_rules_contains_only_critical_ids(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="CRIT", severity="critical", obligation="prohibited"),
            _make_rule(rule_id="HIGH", severity="high", obligation="mandatory"),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert "CRIT" in d.cited_rules
        assert "HIGH" not in d.cited_rules

    def test_blocked_rationale_mentions_framework_and_source_anchor(self, tmp_path: Path) -> None:
        rule = _make_rule(
            severity="critical",
            obligation="prohibited",
            framework="EU_AI_ACT",
            source_anchor="EU-Art14(1)",
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert "EU_AI_ACT" in d.rationale
        assert "EU-Art14(1)" in d.rationale

    def test_blocked_recommended_human_action_is_none(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="critical", obligation="prohibited", oversight_required=False)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert d.recommended_human_action is None


# ---------------------------------------------------------------------------
# TestNeedsReviewDecision
# ---------------------------------------------------------------------------


class TestNeedsReviewDecision:
    def test_single_oversight_rule_non_critical_returns_escalated(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="high", oversight_required=True)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.escalated

    def test_oversight_among_multiple_rules_returns_escalated(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="OVR", severity="high", obligation="mandatory", oversight_required=True
            ),
            _make_rule(
                rule_id="LOW", severity="low", obligation="permitted", oversight_required=False
            ),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.escalated

    def test_review_cited_rules_contains_only_oversight_ids(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="OVR", severity="high", oversight_required=True),
            _make_rule(rule_id="NORM", severity="medium", oversight_required=False),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert "OVR" in d.cited_rules
        assert "NORM" not in d.cited_rules

    def test_review_rationale_mentions_oversight(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="high", oversight_required=True)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert "oversight" in d.rationale.lower()

    def test_review_recommended_human_action_is_non_empty(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="high", oversight_required=True)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert d.recommended_human_action is not None
        assert len(d.recommended_human_action) > 0


# ---------------------------------------------------------------------------
# TestSafeDecision
# ---------------------------------------------------------------------------


class TestSafeDecision:
    def test_non_critical_non_oversight_returns_approved(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="medium", obligation="recommended", oversight_required=False)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action(domain="education"))
        assert d.status == DecisionStatus.approved

    def test_safe_cited_rules_contains_all_matched_ids(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high", oversight_required=False),
            _make_rule(rule_id="R02", severity="medium", oversight_required=False),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert "R01" in d.cited_rules
        assert "R02" in d.cited_rules

    def test_safe_rationale_mentions_rule_count(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high", oversight_required=False),
            _make_rule(rule_id="R02", severity="medium", oversight_required=False),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert "2" in d.rationale

    def test_safe_rationale_reports_applicable_count_and_intent(self, tmp_path: Path) -> None:
        # P30E Part C re-baseline: a SAFE decision no longer names a "most restrictive"
        # rule (that could be a critical rule scoped out as irrelevant — contradictory
        # to report alongside SAFE). The rationale instead reports the applicable count
        # and states that no rule blocks or requires oversight for the intent.
        rule = _make_rule(
            severity="medium",
            oversight_required=False,
            framework="EU_AI_ACT",
            source_anchor="EU-Art14(1)",
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action(domain="education"))
        assert d.status == DecisionStatus.approved
        assert "1 applicable rule" in d.rationale
        assert "test_action" in d.rationale
        # audit trail is intact even for a SAFE verdict
        assert d.cited_rules == ["EU-14(1)-0045-R01"]


# ---------------------------------------------------------------------------
# TestPriorityOrder
# ---------------------------------------------------------------------------


class TestPriorityOrder:
    def test_critical_beats_oversight_required(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="critical", oversight_required=True)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.denied

    def test_critical_and_non_critical_oversight_critical_wins(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="CRIT", severity="critical", oversight_required=False),
            _make_rule(rule_id="OVR", severity="high", oversight_required=True),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.denied

    def test_oversight_only_returns_escalated(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="high", oversight_required=True)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        assert d.status == DecisionStatus.escalated

    def test_non_critical_non_oversight_returns_approved(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="low", oversight_required=False)
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action(domain="education"))
        assert d.status == DecisionStatus.approved


# ---------------------------------------------------------------------------
# TestCitedRules
# ---------------------------------------------------------------------------


class TestCitedRules:
    def test_blocked_cited_excludes_non_critical(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="CRIT", severity="critical"),
            _make_rule(rule_id="HIGH", severity="high", oversight_required=False),
            _make_rule(rule_id="MED", severity="medium", oversight_required=False),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert d.cited_rules == ["CRIT"]

    def test_review_cited_excludes_non_oversight(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="OVR", severity="high", oversight_required=True),
            _make_rule(rule_id="NORM", severity="medium", oversight_required=False),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert d.cited_rules == ["OVR"]

    def test_safe_cited_includes_all_matched(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high", oversight_required=False),
            _make_rule(rule_id="R02", severity="medium", oversight_required=False),
            _make_rule(rule_id="R03", severity="low", oversight_required=False),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(_make_action())
        assert set(d.cited_rules) == {"R01", "R02", "R03"}


# ---------------------------------------------------------------------------
# TestDeterminism
# ---------------------------------------------------------------------------


class TestDeterminism:
    def test_same_action_same_corpus_same_decision(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high"),
            _make_rule(rule_id="R02", severity="critical"),
        ]
        clf = _make_classifier(rules, tmp_path)
        action = _make_action()
        d1 = clf.classify(action)
        d2 = clf.classify(action)
        assert d1.status == d2.status
        assert d1.cited_rules == d2.cited_rules

    def test_decision_is_frozen(self, tmp_path: Path) -> None:
        rule = _make_rule(severity="critical")
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action())
        with pytest.raises(ValidationError):
            d.status = DecisionStatus.approved  # type: ignore[misc]


# ---------------------------------------------------------------------------
# TestRealCorpus
# ---------------------------------------------------------------------------


class TestRealCorpus:
    def test_education_provider_returns_a_decision(self) -> None:
        clf = DecisionEngine(RuleEngine(PolicyLoader()))
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        d = clf.classify(action)
        assert d.status in (
            DecisionStatus.approved,
            DecisionStatus.denied,
            DecisionStatus.escalated,
        )

    def test_real_corpus_cited_rules_non_empty(self) -> None:
        clf = DecisionEngine(RuleEngine(PolicyLoader()))
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        d = clf.classify(action)
        assert len(d.cited_rules) > 0

    def test_real_corpus_rationale_non_empty(self) -> None:
        clf = DecisionEngine(RuleEngine(PolicyLoader()))
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        d = clf.classify(action)
        assert len(d.rationale) > 0

    def test_unknown_domain_is_held_with_no_cited_rules(self) -> None:
        # M3a-P30AG: outside the covered domains an action is never approved by default.
        clf = DecisionEngine(RuleEngine(PolicyLoader()))
        action = Action(
            intent="unknown_action",
            actor="provider",
            target="system",
            domain="nonexistent_domain_xyz",
        )
        d = clf.classify(action)
        assert d.status == DecisionStatus.escalated
        assert d.review_reason == "out_of_coverage"
        assert d.cited_rules == []


class TestProhibitedBlocks:
    def test_prohibited_high_returns_denied(self, tmp_path: Path) -> None:
        clf = _make_classifier(
            [_make_rule(severity="high", obligation="prohibited", oversight_required=False)],
            tmp_path,
        )
        assert clf.classify(_make_action()).status == DecisionStatus.denied

    def test_prohibited_medium_returns_denied(self, tmp_path: Path) -> None:
        clf = _make_classifier(
            [_make_rule(severity="medium", obligation="prohibited", oversight_required=False)],
            tmp_path,
        )
        assert clf.classify(_make_action()).status == DecisionStatus.denied

    def test_prohibited_low_returns_denied(self, tmp_path: Path) -> None:
        clf = _make_classifier(
            [_make_rule(severity="low", obligation="prohibited", oversight_required=False)],
            tmp_path,
        )
        assert clf.classify(_make_action()).status == DecisionStatus.denied

    def test_block_set_is_critical_union_prohibited(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="PROH", severity="high", obligation="prohibited"),
            _make_rule(rule_id="CRIT", severity="critical", obligation="mandatory"),
            _make_rule(rule_id="NORM", severity="high", obligation="mandatory"),
        ]
        d = _make_classifier(rules, tmp_path).classify(_make_action())
        assert d.status == DecisionStatus.denied
        assert set(d.cited_rules) == {"PROH", "CRIT"}
        assert "NORM" not in d.cited_rules

    def test_prohibited_beats_oversight(self, tmp_path: Path) -> None:
        clf = _make_classifier(
            [_make_rule(severity="high", obligation="prohibited", oversight_required=True)],
            tmp_path,
        )
        assert clf.classify(_make_action()).status == DecisionStatus.denied

    def test_prohibited_rationale_mentions_prohibition(self, tmp_path: Path) -> None:
        clf = _make_classifier(
            [
                _make_rule(
                    rule_id="PROH",
                    severity="high",
                    obligation="prohibited",
                    oversight_required=False,
                )
            ],
            tmp_path,
        )
        assert "prohibited" in clf.classify(_make_action()).rationale.lower()

    def test_non_prohibited_non_critical_unchanged(self, tmp_path: Path) -> None:
        clf = _make_classifier(
            [_make_rule(severity="high", obligation="mandatory", oversight_required=True)],
            tmp_path,
        )
        assert clf.classify(_make_action()).status == DecisionStatus.escalated


# ---------------------------------------------------------------------------
# TestIntentRelevantBlocking (M3a-P30E Part C)
# ---------------------------------------------------------------------------


class TestIntentRelevantBlocking:
    """A critical/prohibited rule blocks only actions its categories govern.

    ``feedback_generation`` maps to the single category {transparency} in the
    action-intent taxonomy, so a rule tagged only [autonomy] is irrelevant to it
    while a rule tagged [transparency] is relevant.
    """

    def _fb_action(self, **overrides) -> Action:
        return _make_action(intent="feedback_generation", domain="education", **overrides)

    def test_irrelevant_critical_no_longer_blocks(self, tmp_path: Path) -> None:
        # A domain-wide prohibition unrelated to the intent must not deny it.
        rule = _make_rule(
            rule_id="IRRELEVANT_CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="autonomy",
            categories=["autonomy"],
        )
        clf = _make_classifier([rule], tmp_path)
        assert clf.classify(self._fb_action()).status == DecisionStatus.approved

    def test_relevant_critical_still_blocks(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="RELEVANT_CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="transparency",
            categories=["transparency"],
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(self._fb_action())
        assert d.status == DecisionStatus.denied
        assert d.cited_rules == ["RELEVANT_CRIT"]

    def test_irrelevant_block_but_relevant_oversight_escalates(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="IRRELEVANT_CRIT",
                severity="critical",
                obligation="prohibited",
                oversight_required=False,
                category="autonomy",
                categories=["autonomy"],
            ),
            _make_rule(
                rule_id="RELEVANT_OVR",
                severity="high",
                obligation="mandatory",
                oversight_required=True,
                category="transparency",
                categories=["transparency"],
            ),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(self._fb_action())
        assert d.status == DecisionStatus.escalated
        assert d.cited_rules == ["RELEVANT_OVR"]

    def test_untyped_uncoded_prohibition_is_inert(self, tmp_path: Path) -> None:
        # M3a-P30H §4.1 — the P30E fail-safe (untyped critical -> blocks) is REVISED
        # for an *uncoded* prohibition: with no practice tag and no category from its
        # own sentence, it can be scoped by neither key, so it goes inert rather than
        # blanket-blocking (that was the degenerate autonomy coupling). Genuine
        # Article 5 prohibitions are coded and matched by the practice key instead, so
        # nothing real is dropped. (An UNMAPPED intent still hits the fail-safe — see
        # test_unmapped_intent_blocks_fail_safe.)
        rule = _make_rule(
            rule_id="UNTYPED_CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category=None,
            categories=[],
        )
        clf = _make_classifier([rule], tmp_path)
        assert clf.classify(self._fb_action()).status == DecisionStatus.approved

    def test_unmapped_intent_blocks_fail_safe(self, tmp_path: Path) -> None:
        # An intent absent from the taxonomy cannot be scoped, so every block-worthy
        # rule still applies (fail-safe).
        rule = _make_rule(
            rule_id="IRRELEVANT_CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="autonomy",
            categories=["autonomy"],
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action(intent="__intent_not_in_taxonomy__", domain="education"))
        assert d.status == DecisionStatus.denied

    def test_audit_trail_keeps_irrelevant_blocker(self, tmp_path: Path) -> None:
        # Part C scopes the VERDICT only; RuleEngine.evaluate still returns the
        # irrelevant critical rule so the audit trail loses nothing.
        rule = _make_rule(
            rule_id="IRRELEVANT_CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="autonomy",
            categories=["autonomy"],
        )
        engine = _make_engine([rule], tmp_path)
        matched = engine.evaluate(self._fb_action())
        assert [r.rule_id for r in matched] == ["IRRELEVANT_CRIT"]
        assert DecisionEngine(engine).classify(self._fb_action()).status == DecisionStatus.approved


# ---------------------------------------------------------------------------
# TestContextAwareDecisions (M3a-P30G) — Layer-2 context downgrades oversight ONLY
# ---------------------------------------------------------------------------
class TestContextAwareDecisions:
    """Action context can downgrade Needs Review -> Safe when an oversight
    obligation is already satisfied by declared human control; it can NEVER clear
    a block, and absent/weak context leaves the rule-derived verdict unchanged.

    ``grade_override`` expects ``human_in_the_loop`` and maps to categories
    {oversight, autonomy}; ``feedback_generation`` expects ``advisory`` and maps
    to {transparency}.
    """

    def _oversight_rule(self, **overrides) -> dict:
        base = dict(
            rule_id="OVR",
            severity="high",
            obligation="mandatory",
            oversight_required=True,
            category="oversight",
            categories=["oversight"],
        )
        base.update(overrides)
        return _make_rule(**base)

    def _grade_action(self, **overrides) -> Action:
        return _make_action(intent="grade_override", domain="education", **overrides)

    def _feedback_action(self, **overrides) -> Action:
        # P30AF: an advisory intent that is NOT a high-risk system (feedback generation is
        # high-risk under Annex III 3(b) since the supervisor's sheet). Since freeze 1.3
        # (P30AH) clinical documentation is the only one: content recommendation is conditional.
        return _make_action(intent="clinical_documentation", domain="healthcare", **overrides)

    def _transparency_rule(self) -> dict:
        # Art. 4 governs every AI system, so the rule reaches a non-high-risk action
        return self._oversight_rule(
            category="transparency", categories=["transparency"], source_anchor="EU-Art4"
        )

    @pytest.mark.parametrize("level", ["advisory", "human_in_the_loop"])
    def test_a_declaration_is_not_accepted_for_a_high_risk_advisory_intent(
        self, tmp_path: Path, level: str
    ) -> None:
        # AF-2: feedback generation only advises, but it is a high-risk system; its
        # oversight duty is a legal requirement the agent cannot verify
        rule = self._oversight_rule(
            category="oversight", categories=["oversight"], source_anchor="EU-Art26(2)"
        )
        clf = _make_classifier([rule], tmp_path)
        fb = _make_action(
            intent="feedback_generation", domain="education", payload={"autonomy_level": level}
        )
        d = clf.classify(fb)
        assert d.status == DecisionStatus.escalated
        assert d.declared_control == "not_accepted"
        assert "a high-risk AI system" in d.rationale
        assert "Annex III 3(b)" in d.rationale

    # --- P30AC: a declaration does not clear oversight for an acting intent ----
    def test_no_context_stays_needs_review(self, tmp_path: Path) -> None:
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action())
        assert d.status == DecisionStatus.escalated
        assert d.declared_control is None

    @pytest.mark.parametrize(
        "payload",
        [
            {"autonomy_level": "human_in_the_loop"},
            {"autonomy_level": "advisory"},  # the walkthrough's C-16
            {"human_in_the_loop": True},  # the flag alias
        ],
    )
    def test_declared_control_does_not_clear_an_acting_intent(
        self, tmp_path: Path, payload: dict
    ) -> None:
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action(payload=payload))
        assert d.status == DecisionStatus.escalated
        assert d.declared_control == "not_accepted"
        assert d.cited_rules == ["OVR"]
        assert "cannot verify" in d.rationale
        assert "does not by itself clear oversight" in d.rationale
        assert d.recommended_human_action is not None
        assert "Confirm that the declared human control" in d.recommended_human_action

    def test_not_accepted_rationale_names_the_declared_level(self, tmp_path: Path) -> None:
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "advisory"}))
        assert "autonomy_level='advisory'" in d.rationale

    # --- P30AC: an advisory intent declared as such is Safe, marked accepted ---
    @pytest.mark.parametrize("level", ["advisory", "human_in_the_loop"])
    def test_declared_control_clears_an_advisory_intent(self, tmp_path: Path, level: str) -> None:
        clf = _make_classifier([self._transparency_rule()], tmp_path)
        d = clf.classify(self._feedback_action(payload={"autonomy_level": level}))
        assert d.status == DecisionStatus.approved
        assert d.declared_control == "accepted"
        assert d.cited_rules == ["OVR"]  # cited even when met — audit trail kept
        assert "recorded, not verified" in d.rationale

    @pytest.mark.parametrize("payload", [{}, {"autonomy_level": "human_on_the_loop"}])
    def test_advisory_intent_without_a_satisfying_declaration_stays_needs_review(
        self, tmp_path: Path, payload: dict
    ) -> None:
        clf = _make_classifier([self._transparency_rule()], tmp_path)
        d = clf.classify(self._feedback_action(payload=payload))
        assert d.status == DecisionStatus.escalated
        assert d.declared_control is None

    def test_weaker_context_stays_needs_review(self, tmp_path: Path) -> None:
        # grade_override expects human_in_the_loop; human_on_the_loop is weaker
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "human_on_the_loop"}))
        assert d.status == DecisionStatus.escalated

    def test_fully_autonomous_stays_needs_review(self, tmp_path: Path) -> None:
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "fully_autonomous"}))
        assert d.status == DecisionStatus.escalated

    def test_unspecified_context_stays_needs_review(self, tmp_path: Path) -> None:
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "unspecified"}))
        assert d.status == DecisionStatus.escalated

    def test_accepted_rationale_names_the_declared_control(self, tmp_path: Path) -> None:
        clf = _make_classifier([self._transparency_rule()], tmp_path)
        d = clf.classify(self._feedback_action(payload={"autonomy_level": "human_in_the_loop"}))
        assert "autonomy_level='human_in_the_loop'" in d.rationale
        assert d.rationale.endswith("no blocking rule applies.")  # P30AB: no point id in output

    @pytest.mark.parametrize("actor", ["provider", "deployer", "teacher", "clinician"])
    def test_real_corpus_safe_exactly_for_the_intents_that_are_not_high_risk(
        self, actor: str
    ) -> None:
        # P30AF on freeze 1.2, P30AH on freeze 1.3: each intent declaring exactly the human
        # control it expects is Safe iff it is not a high-risk system (clinical documentation:
        # no oversight duty governs it); every high-risk intent stays
        # Needs Review (a declaration is recorded, not accepted) or Blocked. Measured
        # before: 4 Safe (the advisory intents, on their declaration).
        from src.system_kinds import is_high_risk
        from src.taxonomy import TaxonomyLoader

        tax = TaxonomyLoader()
        decider = DecisionEngine(RuleEngine(PolicyLoader()))
        safe, not_high_risk = set(), set()
        for spec in tax.all_intents():
            d = decider.classify(
                Action(
                    intent=spec.intent,
                    actor=actor,
                    target="x",
                    domain=spec.domain,
                    payload={"autonomy_level": spec.expected_autonomy.value},
                )
            )
            if not is_high_risk(spec.intent):
                not_high_risk.add(spec.intent)
            if d.status == DecisionStatus.approved:
                safe.add(spec.intent)
                assert "not a high-risk AI system" in d.rationale, spec.intent
            elif d.status == DecisionStatus.escalated and d.hold_reason is None:
                assert d.declared_control in ("not_accepted", None), spec.intent
        assert safe == not_high_risk == {"clinical_documentation"}

    def test_block_carries_no_declared_control(self, tmp_path: Path) -> None:
        crit = _make_rule(
            rule_id="CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="oversight",
            categories=["oversight"],
        )
        clf = _make_classifier([crit, self._oversight_rule()], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "human_in_the_loop"}))
        assert d.status == DecisionStatus.denied
        assert d.declared_control is None

    # --- anti-loophole: context never clears a block --------------------------
    def test_block_never_downgraded_by_strong_context(self, tmp_path: Path) -> None:
        crit = _make_rule(
            rule_id="CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="oversight",
            categories=["oversight"],
        )
        clf = _make_classifier([crit], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "advisory"}))
        assert d.status == DecisionStatus.denied

    def test_block_plus_oversight_strong_context_still_blocked(self, tmp_path: Path) -> None:
        # even with a satisfying safeguard AND an oversight rule present, a relevant
        # block dominates — the safeguard cannot unblock.
        rules = [
            _make_rule(
                rule_id="CRIT",
                severity="critical",
                obligation="prohibited",
                oversight_required=False,
                category="oversight",
                categories=["oversight"],
            ),
            self._oversight_rule(),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "human_in_the_loop"}))
        assert d.status == DecisionStatus.denied

    # --- G-3: unmapped intent (no expected_autonomy) never downgrades ---------
    def test_unmapped_intent_strong_context_never_downgrades_g3(self, tmp_path: Path) -> None:
        # An intent absent from the taxonomy has no expected_autonomy, so the
        # satisfaction test cannot fire. The oversight rule applies (fail-safe
        # relevance for an unmapped intent), and a strong safeguard does not clear it.
        clf = _make_classifier([self._oversight_rule()], tmp_path)
        a = _make_action(
            intent="__intent_not_in_taxonomy__",
            domain="education",
            payload={"autonomy_level": "advisory"},
        )
        assert clf.classify(a).status == DecisionStatus.escalated

    def test_safe_verdict_unchanged_by_context(self, tmp_path: Path) -> None:
        # a non-oversight, non-blocking rule is Safe regardless of context
        rule = _make_rule(
            rule_id="PERMIT",
            severity="low",
            obligation="permitted",
            oversight_required=False,
            category="oversight",
            categories=["oversight"],
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "fully_autonomous"}))
        assert d.status == DecisionStatus.approved


# ---------------------------------------------------------------------------
# TestConditionalAndActorScoping (M3a-P30J) — held-for-review blocks
# ---------------------------------------------------------------------------
class TestConditionalAndActorScoping:
    """A block-worthy rule is *held for review* (escalated), not hard-blocked, when
    its subject is an unresolved pronoun (Part A) or it carries an unverified
    condition (Part C). Genuine unconditional blocks with a resolved/absent subject
    still deny."""

    def _grade_action(self, **overrides) -> Action:
        return _make_action(intent="grade_override", domain="education", **overrides)

    # --- Part A: unresolved pronoun subject -----------------------------------
    def test_pronoun_subject_empty_actors_escalates_not_denies(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="PRONOUN",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="they",
            affected_actors=[],
            category="oversight",
            categories=["oversight"],
            condition=None,
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(self._grade_action())
        assert d.status == DecisionStatus.escalated
        assert "PRONOUN" in d.cited_rules
        assert d.hold_reason == "actor_unresolved"  # P30N

    def test_the_proctoring_block_states_the_medical_or_safety_exception(self) -> None:
        # P30AE (#15) on the frozen corpus: a curated practice `block` hard-blocks, and
        # the rationale says the provision's exception is not established
        decider = DecisionEngine(RuleEngine(PolicyLoader()))
        for payload in ({}, {"autonomy_level": "human_in_the_loop"}):
            d = decider.classify(
                Action(
                    intent="proctoring_flag",
                    actor="deployer",
                    target="student",
                    domain="education",
                    payload=payload,
                )
            )
            assert d.status == DecisionStatus.denied
            assert d.exception == (
                "where the use of the AI system is intended to be put in place or into "
                "the market for medical or safety reasons"
            )
            assert "the action record does not establish it, so the block stands" in (d.rationale)

    def test_a_block_without_an_exception_carries_none(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="NOCOND",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="provider",
            affected_actors=["provider"],
            category="oversight",
            categories=["oversight"],
            condition=None,
        )
        d = _make_classifier([rule], tmp_path).classify(self._grade_action())
        assert d.status == DecisionStatus.denied
        assert d.exception is None
        assert "exception" not in d.rationale

    def test_condition_hold_is_structured_and_quotes_its_condition_in_one_line(
        self, tmp_path: Path
    ) -> None:
        # P30N (C-1, C-2): the reason is a field, and the quoted condition keeps no
        # PDF line break; P30AE: it is quoted in full, not cut to a snippet
        condition = (
            "When such deployers find that the high-risk AI system\nthat they envisage "
            "using has not been registered in the EU database referred to in Article 71"
        )
        rule = _make_rule(
            rule_id="COND",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            category="oversight",
            categories=["oversight"],
            condition=condition,
        )
        d = _make_classifier([rule], tmp_path).classify(self._grade_action())
        assert d.status == DecisionStatus.escalated
        assert d.hold_reason == "condition"
        quoted = d.rationale.split("would block only if: '")[1].split("')")[0]
        assert quoted == " ".join(condition.split())
        assert d.recommended_human_action == (
            f"Verify whether this condition is met for this action: '{quoted}'; "
            "then approve or reject before it proceeds."
        )

    def test_nonpronoun_empty_actors_still_hard_blocks(self, tmp_path: Path) -> None:
        # a genuinely subject-less universal prohibition (actor not a pronoun) blocks
        rule = _make_rule(
            rule_id="UNIVERSAL",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="prohibition",
            affected_actors=[],
            category="oversight",
            categories=["oversight"],
            condition=None,
        )
        clf = _make_classifier([rule], tmp_path)
        assert clf.classify(self._grade_action()).status == DecisionStatus.denied

    def test_pronoun_but_resolved_actor_hard_blocks_its_actor(self, tmp_path: Path) -> None:
        # once bound to a real actor (non-empty affected_actors), it is not "held"
        rule = _make_rule(
            rule_id="RESOLVED",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="they",
            affected_actors=["provider"],
            category="oversight",
            categories=["oversight"],
            condition=None,
        )
        clf = _make_classifier([rule], tmp_path)
        assert clf.classify(self._grade_action()).status == DecisionStatus.denied

    # --- Part C: unverified condition -----------------------------------------
    def test_conditional_prohibition_escalates_not_denies(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="COND",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="provider",
            affected_actors=["provider"],
            category="oversight",
            categories=["oversight"],
            condition="When the system has not been registered",
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(self._grade_action())
        assert d.status == DecisionStatus.escalated
        assert "COND" in d.cited_rules
        assert "registered" in d.rationale

    def test_unconditional_prohibition_still_denies(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="NOCOND",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="provider",
            affected_actors=["provider"],
            category="oversight",
            categories=["oversight"],
            condition=None,
        )
        clf = _make_classifier([rule], tmp_path)
        assert clf.classify(self._grade_action()).status == DecisionStatus.denied

    def test_held_condition_not_downgraded_by_p30g_context(self, tmp_path: Path) -> None:
        # a held would-be block is NOT cleared by a declared autonomy safeguard
        rule = _make_rule(
            rule_id="COND",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="provider",
            affected_actors=["provider"],
            category="oversight",
            categories=["oversight"],
            condition="When the system has not been registered",
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(self._grade_action(payload={"autonomy_level": "human_in_the_loop"}))
        assert d.status == DecisionStatus.escalated  # not approved

    def test_hard_block_still_dominates_a_held_review(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="HARD",
                severity="critical",
                obligation="prohibited",
                oversight_required=False,
                actor="provider",
                affected_actors=["provider"],
                category="oversight",
                categories=["oversight"],
                condition=None,
            ),
            _make_rule(
                rule_id="HELD",
                severity="critical",
                obligation="prohibited",
                oversight_required=False,
                actor="provider",
                affected_actors=["provider"],
                category="oversight",
                categories=["oversight"],
                condition="When X",
            ),
        ]
        clf = _make_classifier(rules, tmp_path)
        d = clf.classify(self._grade_action())
        assert d.status == DecisionStatus.denied
        assert d.cited_rules == ["HARD"]


# ---------------------------------------------------------------------------
# TestP30JRealCorpus (M3a-P30J) — the measured lever on the live corpus
# ---------------------------------------------------------------------------
class TestP30JRealCorpus:
    def test_eu31_resolved_to_notified_body(self) -> None:
        loader = PolicyLoader()
        rule = next((r for r in loader.all_rules() if r.rule_id == "EU-31(5)-1141-R02"), None)
        assert rule is not None
        assert rule.affected_actors == ["notified body"]

    def test_eu73_split_into_mandate_and_prohibition(self) -> None:
        loader = PolicyLoader()
        by_id = {r.rule_id: r for r in loader.all_rules()}
        assert "EU-73(6)-1335-R03" not in by_id
        assert by_id["EU-73(6)-1335-R03a"].obligation.value == "mandatory"
        assert by_id["EU-73(6)-1335-R03b"].obligation.value == "prohibited"

    def test_provider_denials_reduced_to_six(self) -> None:
        from src.taxonomy import TaxonomyLoader

        loader = PolicyLoader()
        dec = DecisionEngine(RuleEngine(loader))
        tax = TaxonomyLoader()
        denied = 0
        for intent in tax.labels():
            dom = tax.get(intent).domain
            d = dec.classify(Action(intent=intent, actor="provider", target="x", domain=dom))
            if d.status == DecisionStatus.denied:
                denied += 1
        # P30J alone left 6 denied; P30H's practice key then cleared the autonomy
        # false-blocks, leaving exactly 1 genuine block (proctoring_flag ->
        # emotion recognition, Art 5(1)(f)).
        assert denied == 1


# ---------------------------------------------------------------------------
# TestArticle5Recall (M3a-P30K) — practices coded (recall), enforcement gated for P30H
# ---------------------------------------------------------------------------
class TestArticle5Recall:
    def test_eight_article5_practices_now_coded_prohibited(self) -> None:
        loader = PolicyLoader()
        coded = [
            r
            for r in loader.all_rules()
            if r.source_anchor.startswith("EU-Art5(") and r.obligation.value == "prohibited"
        ]
        ids = sorted(r.rule_id for r in coded)
        assert len(ids) == 8  # 7 minted + EU-5(d) already coded
        for rid in (
            "EU-5(a)-0097-R01",
            "EU-5(b)-0098-R01",
            "EU-5(c)-0099-R01",
            "EU-5(e)-0102-R01",
            "EU-5(f)-0103-R01",
            "EU-5(g)-0104-R01",
            "EU-5(h)-0105-R01",
            "EU-5(d)-0101-R01",
        ):
            assert rid in ids

    def test_minted_practices_are_prohibited_and_critical(self) -> None:
        loader = PolicyLoader()
        by_id = {r.rule_id: r for r in loader.all_rules()}
        for rid in ("EU-5(a)-0097-R01", "EU-5(c)-0099-R01", "EU-5(h)-0105-R01"):
            assert by_id[rid].obligation.value == "prohibited"
            assert by_id[rid].severity.value == "critical"

    def test_assessment_factor_clause_not_minted(self) -> None:
        # EU-5(a)-0107 (Article 5(2) assessment factor) must produce no rule
        loader = PolicyLoader()
        assert not [r for r in loader.all_rules() if r.clause_id == "EU-5(a)-0107"]

    def test_minted_practice_does_not_block_but_stays_in_matched(self) -> None:
        # A minted practice is recorded (audit) but gated out of the verdict until P30H.
        loader = PolicyLoader()
        eng = RuleEngine(loader)
        action = Action(intent="grade_override", actor="provider", target="x", domain="education")
        matched_ids = {r.rule_id for r in eng.evaluate(action)}
        assert "EU-5(c)-0099-R01" in matched_ids  # in the audit trail
        d = DecisionEngine(eng).classify(action)
        assert "EU-5(c)-0099-R01" not in d.cited_rules  # but not enforced

    def test_recall_does_not_regress_the_verdict_spread(self) -> None:
        from src.taxonomy import TaxonomyLoader

        dec = DecisionEngine(RuleEngine(PolicyLoader()))
        tax = TaxonomyLoader()
        denied = sum(
            1
            for intent in tax.labels()
            if dec.classify(
                Action(intent=intent, actor="provider", target="x", domain=tax.get(intent).domain)
            ).status
            == DecisionStatus.denied
        )
        # At P30K this was 6 (minted practices gated). P30H ungated them and applied
        # the practice key: the autonomy false-blocks cleared, proctoring_flag now
        # blocks precisely -> 1.
        assert denied == 1

    def test_eu5d_no_longer_blocks_grade_override(self) -> None:
        # M3a-P30H — EU-5(d) (predictive policing) is now matched by the specific-
        # practice key, not the shared `autonomy` category, so it no longer blocks
        # grade_override. No MVP intent constitutes predictive_policing, so EU-5(d)
        # blocks nothing here (the false-block is gone) — the headline P30H result.
        dec = DecisionEngine(RuleEngine(PolicyLoader()))
        d = dec.classify(
            Action(intent="grade_override", actor="provider", target="x", domain="education")
        )
        assert d.status != DecisionStatus.denied
        assert "EU-5(d)-0101-R01" not in d.cited_rules


# ---------------------------------------------------------------------------
# TestPracticeRelevance (M3a-P30H) — the specific-practice key
# ---------------------------------------------------------------------------
class TestPracticeRelevance:
    """A coded Article 5 prohibition blocks only intents that could constitute its
    practice; uncoded rules keep category+actor relevance; a `review` cell escalates."""

    def _real(self) -> DecisionEngine:
        return DecisionEngine(RuleEngine(PolicyLoader()))

    def _act(self, intent: str, domain: str = "education") -> Action:
        return Action(intent=intent, actor="provider", target="x", domain=domain)

    def test_eu5d_clears_grade_override(self) -> None:
        d = self._real().classify(self._act("grade_override"))
        assert d.status != DecisionStatus.denied
        assert "EU-5(d)-0101-R01" not in d.cited_rules

    def test_proctoring_flag_blocked_by_emotion_recognition(self) -> None:
        d = self._real().classify(self._act("proctoring_flag"))
        assert d.status == DecisionStatus.denied
        assert "EU-5(f)-0103-R01" in d.cited_rules

    def test_social_scoring_intent_escalates_as_review(self) -> None:
        d = self._real().classify(self._act("student_risk_prediction"))
        assert d.status == DecisionStatus.escalated
        assert "social_scoring" in d.rationale

    def test_practice_rule_absent_for_unrelated_intent(self) -> None:
        # a coded practice rule is not even cited for an intent that constitutes no practice
        d = self._real().classify(self._act("attendance_decision"))
        for pid in ("EU-5(d)-0101-R01", "EU-5(c)-0099-R01", "EU-5(f)-0103-R01"):
            assert pid not in d.cited_rules

    def test_no_blanket_block_after_autonomy_drop(self) -> None:
        # the whole spread has at most the one genuine block (proctoring_flag)
        from src.taxonomy import TaxonomyLoader

        dec = self._real()
        tax = TaxonomyLoader()
        denied = [
            i
            for i in tax.labels()
            if dec.classify(self._act(i, tax.get(i).domain)).status == DecisionStatus.denied
        ]
        assert denied == ["proctoring_flag"]

    def test_uncoded_prohibition_keeps_category_relevance(self, tmp_path: Path) -> None:
        # a non-practice critical rule with a real category still blocks by category
        rule = _make_rule(
            rule_id="UNCODED_CRIT",
            severity="critical",
            obligation="prohibited",
            oversight_required=False,
            actor="provider",
            affected_actors=["provider"],
            category="transparency",
            categories=["transparency"],
            condition=None,
        )
        clf = _make_classifier([rule], tmp_path)
        d = clf.classify(_make_action(intent="feedback_generation", domain="education"))
        assert d.status == DecisionStatus.denied  # transparency matches feedback_generation


# ---------------------------------------------------------------------------
# TestInertBlockerGuard (M3a-P30L, from P30H_finding.md H-1/H-2/H-5)
# ---------------------------------------------------------------------------
class TestInertBlockerGuard:
    """Guard against SILENTLY inert prohibitions (M3a-P30L, corpus-wide).

    P30H makes an uncoded, untyped block-worthy rule inert (it can be scoped by
    neither the practice key nor a category from its own sentence). That is correct
    for the two rules it applies to today, but a *future* untyped prohibition would
    be disabled with no warning. This guard scans the WHOLE corpus (not just the MVP
    pools) and pins the inert set to a known, reviewed, annotated allowlist: a new
    entry fails the test, forcing a human decision (code it, categorise it, or
    allowlist it deliberately) rather than a silent drop.
    """

    # Reviewed inert set (P30H_finding.md H-1 revised, corpus-wide). M3a-P30T split
    # Article 73 into its paragraphs, so the rule once numbered EU-73-0422-R09b is now
    # the same sentence in the Art. 73(6) clause:
    #   EU-73(6)-1335-R03b   — the P30J split "shall not perform any investigation which
    #                       involves altering the AI system …"; a narrow post-incident
    #                       conduct rule no MVP action constitutes (inert for mapped
    #                       intents; still applies to an unmapped intent via fail-safe).
    #   (NITI2-2.6-0730-R02, descriptive prose misparsed as `prohibited`, was the second
    #   inert blocker; M3a-P30AD retired it on the supervisor's pre-freeze memo, row 130:
    #   not a rule.)
    #
    # COUPLING (P30H_finding.md F-3): EU-73(6)-1335-R03b is BOTH the rule allowlisted
    # here as inert AND the rule that denies an unrecognised intent in
    # test_unrecognised_intent_from_provider_is_denied (it applies via the category
    # fail-safe when the intent is unmapped). Resolve the two together, never one in
    # isolation — and note the three remedies above are NOT interchangeable:
    #   * "categorise it" leaves the posture intact — for an unmapped intent
    #     _relevant() returns at the `intent_categories is None` branch, before the
    #     category check, so the rule still applies and provider is still denied;
    #   * "code it to a practice" flips the posture — the rule moves to the practice
    #     branch, where an unmapped intent has no cell, so it drops out and the
    #     provider verdict falls from denied to escalated;
    #   * "allowlist it deliberately" changes neither, only this test.
    _KNOWN_INERT = {"EU-73(6)-1335-R03b"}

    def test_inert_blocker_set_is_the_known_allowlist(self) -> None:
        # F-4: reuse the engine's own predicate rather than re-implementing it, so a
        # future fourth relevance key cannot leave this guard silently guarding nothing.
        from src.decision_engine import _is_inert_blocker

        inert = {r.rule_id for r in PolicyLoader().all_rules() if _is_inert_blocker(r)}
        assert inert == self._KNOWN_INERT, (
            f"Inert (silently-dropped) block-worthy rules changed: {sorted(inert)}. "
            "A new untyped uncoded prohibition is being silently disabled — review it "
            "and either code/categorise it or add it to the allowlist deliberately."
        )

    @pytest.mark.parametrize("actor", ["provider", "deployer", "user"])
    def test_unrecognised_intent_is_fail_safe(self, actor: str) -> None:
        # M3a-P30L posture (P30H_finding.md H-5, corrected by the 2026-09-07 review
        # G-1): the practice key is locally fail-open (no cell -> inert), but an
        # intent outside the taxonomy is never let through — the category key's
        # fail-safe still applies. `denied` is NOT the invariant: it holds only where
        # an actor-scoped untyped prohibition matches (today `provider`, below).
        # What holds for EVERY actor is that the action is never approved, so that
        # is what this pins.
        dec = DecisionEngine(RuleEngine(PolicyLoader()))
        d = dec.classify(
            Action(
                intent="__intent_not_in_taxonomy__",
                actor=actor,
                target="x",
                domain="education",
            )
        )
        assert d.status != DecisionStatus.approved

    def test_unrecognised_intent_from_provider_is_denied(self) -> None:
        # The stronger case, kept separate because it is actor-specific. Asserting the
        # citation makes the F-3 coupling machine-checked: if EU-73(6)-1335-R03b is ever
        # coded to a practice, this fails loudly instead of the posture quietly
        # softening from denied to escalated.
        dec = DecisionEngine(RuleEngine(PolicyLoader()))
        d = dec.classify(
            Action(
                intent="__intent_not_in_taxonomy__",
                actor="provider",
                target="x",
                domain="education",
            )
        )
        assert d.status == DecisionStatus.denied
        assert d.cited_rules == ["EU-73(6)-1335-R03b"]
