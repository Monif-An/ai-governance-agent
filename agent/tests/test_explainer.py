from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.decision_engine import DecisionEngine
from src.explainer import _BLOCKED_ACTIONS, _CATEGORY_ACTIONS, ExplainerModule
from src.models import Action, Decision, DecisionStatus
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine

# ---------------------------------------------------------------------------
# Shared fixtures (mirrors test_decision_engine.py pattern)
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


def _make_explainer(rules: list[dict], tmp_path: Path) -> ExplainerModule:
    return ExplainerModule(_make_loader(rules, tmp_path))


def _make_decision(**overrides) -> Decision:
    defaults: dict = {
        "status": DecisionStatus.approved,
        "rationale": "test rationale",
        "cited_rules": [],
    }
    return Decision(**{**defaults, **overrides})


# ---------------------------------------------------------------------------
# TestSummaryBlocked
# ---------------------------------------------------------------------------


class TestSummaryBlocked:
    def test_summary_starts_with_blocked(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="CRIT", severity="critical")
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["CRIT"])
        assert exp.explain(decision).summary.startswith("BLOCKED")

    def test_summary_contains_citation_count(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="C1", severity="critical"),
            _make_rule(rule_id="C2", severity="critical"),
        ]
        exp = _make_explainer(rules, tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["C1", "C2"])
        assert "2" in exp.explain(decision).summary

    def test_summary_contains_framework_and_source_anchor(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="CRIT",
            severity="critical",
            framework="NIST_AI_RMF",
            source_anchor="NIST-GV-1.1",
        )
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["CRIT"])
        summary = exp.explain(decision).summary
        assert "NIST_AI_RMF" in summary
        assert "NIST-GV-1.1" in summary


# ---------------------------------------------------------------------------
# TestSummaryNeedsReview
# ---------------------------------------------------------------------------


class TestSummaryNeedsReview:
    def test_summary_starts_with_needs_review(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="OVR", severity="high", oversight_required=True)
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["OVR"])
        assert exp.explain(decision).summary.startswith("NEEDS REVIEW")

    def test_summary_contains_citation_count(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="O1", severity="high", oversight_required=True),
            _make_rule(rule_id="O2", severity="medium", oversight_required=True),
        ]
        exp = _make_explainer(rules, tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["O1", "O2"])
        assert "2" in exp.explain(decision).summary

    def test_summary_contains_framework_and_source_anchor(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="OVR",
            severity="high",
            framework="EU_AI_ACT",
            source_anchor="EU-Art14(1)",
        )
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["OVR"])
        summary = exp.explain(decision).summary
        assert "EU_AI_ACT" in summary
        assert "EU-Art14(1)" in summary


# ---------------------------------------------------------------------------
# TestSummaryApproved
# ---------------------------------------------------------------------------


class TestSummaryApproved:
    def test_summary_starts_with_safe_with_rules(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="R01", severity="medium", oversight_required=False)
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=["R01"])
        assert exp.explain(decision).summary.startswith("SAFE")

    def test_summary_starts_with_safe_no_rules(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=[])
        assert exp.explain(decision).summary.startswith("SAFE")

    def test_summary_contains_count_when_rules_present(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="medium", oversight_required=False),
            _make_rule(rule_id="R02", severity="low", oversight_required=False),
        ]
        exp = _make_explainer(rules, tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=["R01", "R02"])
        assert "2" in exp.explain(decision).summary

    def test_summary_no_framework_when_no_citations(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=[])
        summary = exp.explain(decision).summary
        assert "No applicable" in summary


# ---------------------------------------------------------------------------
# TestSummaryIsStatusDriven (M3a-P30I follow-on)
# ---------------------------------------------------------------------------


class TestSummaryIsStatusDriven:
    """A non-approved verdict must never be summarised as SAFE.

    Before P30I nothing could be escalated or denied with no citation, so the
    empty-citation branch could assume Safe. A local-policy floor can force a
    verdict on an action no corpus rule matched, which made that assumption a
    self-contradicting explanation ("NEEDS REVIEW" header over a "SAFE" summary).
    """

    def test_escalated_without_citations_is_not_summarised_safe(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=[])
        summary = exp.explain(decision).summary
        assert summary.startswith("NEEDS REVIEW")
        assert not summary.startswith("SAFE")

    def test_denied_without_citations_is_not_summarised_safe(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=[])
        assert exp.explain(decision).summary.startswith("BLOCKED")

    def test_approved_without_citations_still_says_safe(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=[])
        assert exp.explain(decision).summary.startswith("SAFE")


# ---------------------------------------------------------------------------
# TestCitations
# ---------------------------------------------------------------------------


class TestCitations:
    def test_one_cited_rule_produces_one_citation(self, tmp_path: Path) -> None:
        exp = _make_explainer([_VALID_RULE_DICT], tmp_path)
        decision = _make_decision(cited_rules=["EU-14(1)-0045-R01"])
        assert len(exp.explain(decision).citations) == 1

    def test_multiple_cited_rules_produce_multiple_citations(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01"),
            _make_rule(rule_id="R02"),
            _make_rule(rule_id="R03"),
        ]
        exp = _make_explainer(rules, tmp_path)
        decision = _make_decision(cited_rules=["R01", "R02", "R03"])
        assert len(exp.explain(decision).citations) == 3

    def test_citation_fields_match_source_rule(self, tmp_path: Path) -> None:
        exp = _make_explainer([_VALID_RULE_DICT], tmp_path)
        decision = _make_decision(cited_rules=["EU-14(1)-0045-R01"])
        c = exp.explain(decision).citations[0]
        assert c.rule_id == "EU-14(1)-0045-R01"
        assert c.framework == "EU_AI_ACT"
        assert c.source_anchor == "EU-Art14(1)"
        assert c.category == "oversight"
        assert c.severity == "high"
        assert c.obligation == "mandatory"
        assert c.raw_sentence == "The provider shall ensure human oversight."

    def test_unknown_rule_id_is_skipped(self, tmp_path: Path) -> None:
        exp = _make_explainer([_VALID_RULE_DICT], tmp_path)
        decision = _make_decision(cited_rules=["NONEXISTENT-ID"])
        assert exp.explain(decision).citations == []

    def test_unknown_rule_id_does_not_crash(self, tmp_path: Path) -> None:
        exp = _make_explainer([_VALID_RULE_DICT], tmp_path)
        decision = _make_decision(cited_rules=["BAD-ID-1", "EU-14(1)-0045-R01", "BAD-ID-2"])
        citations = exp.explain(decision).citations
        assert len(citations) == 1
        assert citations[0].rule_id == "EU-14(1)-0045-R01"


# ---------------------------------------------------------------------------
# TestRecommendedAction
# ---------------------------------------------------------------------------


class TestRecommendedAction:
    # P30Z (G-07): a Blocked explanation carries a recommended action (TS §7.4)
    @pytest.mark.parametrize(
        "category", ["safety", "oversight", "transparency", "autonomy", "ethics", None]
    )
    def test_denied_returns_the_blocked_action_for_its_category(
        self, tmp_path: Path, category: str | None
    ) -> None:
        rule = _make_rule(rule_id="CRIT", severity="critical", category=category)
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["CRIT"])
        assert exp.explain(decision).recommended_human_action == _BLOCKED_ACTIONS[category]

    def test_denied_without_citations_still_recommends(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=[])
        assert exp.explain(decision).recommended_human_action == _BLOCKED_ACTIONS[None]

    def test_the_hold_reason_reaches_the_explanation(self, tmp_path: Path) -> None:
        # P30N (C-1): the guarantee the Decision states must survive one layer out
        rule = _make_rule(rule_id="CRIT", severity="critical")
        exp = _make_explainer([rule], tmp_path)
        held = _make_decision(
            status=DecisionStatus.escalated, cited_rules=["CRIT"], hold_reason="condition"
        )
        assert exp.explain(held).hold_reason == "condition"
        plain = _make_decision(status=DecisionStatus.escalated, cited_rules=["CRIT"])
        assert exp.explain(plain).hold_reason is None

    def test_declared_control_reaches_the_explanation(self, tmp_path: Path) -> None:
        # P30AC: like hold_reason, the marker survives one layer out
        exp = _make_explainer([_make_rule(rule_id="OVR")], tmp_path)
        for value in ("accepted", "not_accepted", None):
            status = DecisionStatus.approved if value == "accepted" else DecisionStatus.escalated
            d = _make_decision(status=status, cited_rules=["OVR"], declared_control=value)
            assert exp.explain(d).declared_control == value

    def test_not_accepted_declaration_recommends_confirming_it(self, tmp_path: Path) -> None:
        # P30AC: the decision's own "confirm the declared control" text, not the
        # category's generic one
        exp = _make_explainer([_make_rule(rule_id="OVR", category="oversight")], tmp_path)
        d = _make_decision(
            status=DecisionStatus.escalated,
            cited_rules=["OVR"],
            recommended_human_action="Confirm that the declared human control is in place.",
            declared_control="not_accepted",
        )
        assert exp.explain(d).recommended_human_action == d.recommended_human_action

    def test_accepted_declaration_is_named_in_the_safe_summary(self, tmp_path: Path) -> None:
        # P30AC: a Safe that rests on a declaration says it was not verified
        exp = _make_explainer([_make_rule(rule_id="OVR")], tmp_path)
        d = _make_decision(cited_rules=["OVR"], declared_control="accepted")
        summary = exp.explain(d).summary
        assert summary.startswith("SAFE on the action's declared human control (not verified)")
        assert "EU-Art14(1)" in summary
        plain = exp.explain(_make_decision(cited_rules=["OVR"])).summary
        assert plain.startswith("SAFE — Action satisfies")

    def test_every_blocked_action_says_do_not_proceed(self) -> None:
        assert all(text.startswith("Do not proceed") for text in _BLOCKED_ACTIONS.values())
        assert set(_BLOCKED_ACTIONS) == set(_CATEGORY_ACTIONS)

    def test_approved_returns_none(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="R01", severity="medium", oversight_required=False)
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=["R01"])
        assert exp.explain(decision).recommended_human_action is None

    def test_escalated_safety_returns_safety_action(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="SAF", severity="high", category="safety")
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["SAF"])
        assert exp.explain(decision).recommended_human_action == _CATEGORY_ACTIONS["safety"]

    def test_escalated_oversight_returns_oversight_action(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="OVR", severity="high", category="oversight")
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["OVR"])
        assert exp.explain(decision).recommended_human_action == _CATEGORY_ACTIONS["oversight"]

    def test_escalated_ethics_returns_ethics_action(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="ETH", severity="high", category="ethics")
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["ETH"])
        assert exp.explain(decision).recommended_human_action == _CATEGORY_ACTIONS["ethics"]

    def test_escalated_null_category_returns_fallback_action(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="NULL", severity="high", category=None)
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["NULL"])
        assert exp.explain(decision).recommended_human_action == _CATEGORY_ACTIONS[None]


# ---------------------------------------------------------------------------
# TestDecisionStatus
# ---------------------------------------------------------------------------


class TestDecisionStatus:
    def test_explanation_status_matches_denied(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="CRIT", severity="critical")
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["CRIT"])
        assert exp.explain(decision).decision_status == DecisionStatus.denied

    def test_explanation_status_matches_escalated(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="OVR")
        exp = _make_explainer([rule], tmp_path)
        decision = _make_decision(status=DecisionStatus.escalated, cited_rules=["OVR"])
        assert exp.explain(decision).decision_status == DecisionStatus.escalated

    def test_explanation_status_matches_approved(self, tmp_path: Path) -> None:
        exp = _make_explainer([], tmp_path)
        decision = _make_decision(status=DecisionStatus.approved, cited_rules=[])
        assert exp.explain(decision).decision_status == DecisionStatus.approved


# ---------------------------------------------------------------------------
# TestDeterminism
# ---------------------------------------------------------------------------


class TestDeterminism:
    def test_same_decision_same_corpus_same_explanation(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="critical"),
            _make_rule(rule_id="R02", severity="high"),
        ]
        exp = _make_explainer(rules, tmp_path)
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["R01", "R02"])
        e1 = exp.explain(decision)
        e2 = exp.explain(decision)
        assert e1.summary == e2.summary
        assert [c.rule_id for c in e1.citations] == [c.rule_id for c in e2.citations]

    def test_explanation_is_frozen(self, tmp_path: Path) -> None:
        exp = _make_explainer([_VALID_RULE_DICT], tmp_path)
        decision = _make_decision(cited_rules=["EU-14(1)-0045-R01"])
        e = exp.explain(decision)
        with pytest.raises(ValidationError):
            e.summary = "mutated"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# TestRealCorpus
# ---------------------------------------------------------------------------


class TestRealCorpus:
    def _get_denied_decision(self) -> Decision:
        # M3a-P30H — the genuinely-denied education case is now proctoring_flag
        # (emotion recognition in education, Article 5(1)(f)); grade_override is no
        # longer blocked (its predictive-policing false-block was cleared).
        loader = PolicyLoader()
        clf = DecisionEngine(RuleEngine(loader))
        action = Action(
            intent="proctoring_flag",
            actor="provider",
            target="student",
            domain="education",
        )
        return clf.classify(action)

    def test_real_denied_decision_has_non_empty_citations(self) -> None:
        loader = PolicyLoader()
        exp = ExplainerModule(loader)
        decision = self._get_denied_decision()
        explanation = exp.explain(decision)
        assert len(explanation.citations) > 0

    def test_real_denied_decision_summary_non_empty(self) -> None:
        loader = PolicyLoader()
        exp = ExplainerModule(loader)
        decision = self._get_denied_decision()
        assert len(exp.explain(decision).summary) > 0

    def test_real_denied_summary_starts_blocked(self) -> None:
        loader = PolicyLoader()
        exp = ExplainerModule(loader)
        decision = self._get_denied_decision()
        assert exp.explain(decision).summary.startswith("BLOCKED")

    def test_real_unknown_domain_safe_summary(self) -> None:
        loader = PolicyLoader()
        exp = ExplainerModule(loader)
        decision = Decision(
            status=DecisionStatus.approved,
            rationale="No applicable governance rules found for this action.",
            cited_rules=[],
        )
        explanation = exp.explain(decision)
        assert explanation.summary.startswith("SAFE")
        assert explanation.citations == []
        assert explanation.recommended_human_action is None


# ---------------------------------------------------------------------------
# TestCitationCap (M3a-P30E Part A)
# ---------------------------------------------------------------------------


class TestCitationCap:
    """The explanation is capped to AgentConfig.max_citations, ranked
    most-restrictive-first, with total_cited carrying the true count. The
    Decision's own cited_rules is never truncated."""

    def _many(self, n: int, tmp_path: Path, severity: str = "critical") -> tuple:
        rules = [_make_rule(rule_id=f"R{i:02d}", severity=severity) for i in range(n)]
        exp = _make_explainer(rules, tmp_path)
        decision = _make_decision(
            status=DecisionStatus.denied, cited_rules=[f"R{i:02d}" for i in range(n)]
        )
        return exp, decision

    def test_default_cap_is_five(self, tmp_path: Path) -> None:
        exp, decision = self._many(7, tmp_path)
        e = exp.explain(decision)
        assert len(e.citations) == 5
        assert e.total_cited == 7

    def test_summary_reports_true_total_not_capped(self, tmp_path: Path) -> None:
        exp, decision = self._many(7, tmp_path)
        assert "7" in exp.explain(decision).summary

    def test_decision_cited_rules_stays_complete(self, tmp_path: Path) -> None:
        _, decision = self._many(7, tmp_path)
        # the audit trail on the Decision is untouched by explanation capping
        assert len(decision.cited_rules) == 7

    def test_cap_not_triggered_when_total_below_max(self, tmp_path: Path) -> None:
        exp, decision = self._many(3, tmp_path)
        e = exp.explain(decision)
        assert len(e.citations) == 3
        assert e.total_cited == 3

    def test_cap_is_configurable(self, tmp_path: Path) -> None:
        from src.config import AgentConfig

        rules = [_make_rule(rule_id=f"R{i:02d}", severity="critical") for i in range(5)]
        exp = ExplainerModule(_make_loader(rules, tmp_path), AgentConfig(max_citations=2))
        decision = _make_decision(
            status=DecisionStatus.denied, cited_rules=[f"R{i:02d}" for i in range(5)]
        )
        e = exp.explain(decision)
        assert len(e.citations) == 2
        assert e.total_cited == 5

    def test_local_policy_citation_outranks_a_critical_rule(self, tmp_path: Path) -> None:
        # The overlay is cited only when it *raised* the verdict, so it is the cause
        # and must lead — even against a critical prohibition that did not block.
        from src.config import AgentConfig

        rules = [_make_rule(rule_id="CRIT", severity="critical", obligation="prohibited")]
        exp = ExplainerModule(_make_loader(rules, tmp_path), AgentConfig(max_citations=1))
        decision = _make_decision(
            status=DecisionStatus.denied, cited_rules=["CRIT", "LOCAL-POLICY:house-rule"]
        )
        e = exp.explain(decision)
        assert [c.rule_id for c in e.citations] == ["LOCAL-POLICY:house-rule"]
        assert e.total_cited == 2

    def test_citations_ranked_most_restrictive_first(self, tmp_path: Path) -> None:
        # A low-severity rule listed first must not outrank a critical one in the cap.
        rules = [
            _make_rule(rule_id="LOW", severity="low", obligation="permitted"),
            _make_rule(rule_id="CRIT", severity="critical", obligation="prohibited"),
            _make_rule(rule_id="MED", severity="medium", obligation="mandatory"),
        ]
        from src.config import AgentConfig

        exp = ExplainerModule(_make_loader(rules, tmp_path), AgentConfig(max_citations=1))
        decision = _make_decision(status=DecisionStatus.denied, cited_rules=["LOW", "CRIT", "MED"])
        e = exp.explain(decision)
        assert [c.rule_id for c in e.citations] == ["CRIT"]
        assert e.total_cited == 3


# ---------------------------------------------------------------------------
# TestSaysWhatWasConsidered (M3a-P30AE) — category by intent, held texts, owners
# ---------------------------------------------------------------------------


class TestSaysWhatWasConsidered:
    def _action(self, intent: str = "grade_override") -> Action:
        return Action(intent=intent, actor="provider", target="x", domain="education")

    def test_the_category_is_the_one_the_intent_and_the_leading_rule_share(
        self, tmp_path: Path
    ) -> None:
        # grade_override implicates {oversight, autonomy}; the rule is [safety, oversight]
        rule = _make_rule(rule_id="LEAD", category="safety", categories=["safety", "oversight"])
        exp = _make_explainer([rule], tmp_path)
        d = _make_decision(status=DecisionStatus.escalated, cited_rules=["LEAD"])
        assert exp.explain(d, self._action()).recommended_human_action == (
            "For this grade override, in which the system alters a recorded grade: "
            "establish a human review checkpoint for this action."
        )
        # without the action, the leading rule's category, as before
        assert exp.explain(d).recommended_human_action == _CATEGORY_ACTIONS["safety"]

    def test_without_a_shared_category_the_intents_first_one_is_used(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="LEAD", category=None, categories=[])
        exp = _make_explainer([rule], tmp_path)
        d = _make_decision(status=DecisionStatus.escalated, cited_rules=["LEAD"])
        text = exp.explain(d, self._action("feedback_generation")).recommended_human_action
        assert text == (
            "For this feedback generation, in which the system writes formative feedback "
            "on submitted work: document the decision rationale and ensure it is auditable."
        )

    def test_an_intent_outside_the_taxonomy_keeps_the_leading_rules_category(
        self, tmp_path: Path
    ) -> None:
        rule = _make_rule(rule_id="LEAD", category="safety", categories=["safety"])
        exp = _make_explainer([rule], tmp_path)
        d = _make_decision(status=DecisionStatus.escalated, cited_rules=["LEAD"])
        text = exp.explain(d, self._action("__not_in_taxonomy__")).recommended_human_action
        assert text == _CATEGORY_ACTIONS["safety"]

    def test_a_block_names_the_action_and_a_role_not_a_title(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="CRIT", severity="critical", category="safety")
        exp = _make_explainer([rule], tmp_path)
        d = _make_decision(status=DecisionStatus.denied, cited_rules=["CRIT"])
        text = exp.explain(d, self._action("proctoring_flag")).recommended_human_action
        assert text is not None
        assert text.startswith("For this proctoring flag, in which the system flags exam")
        assert text.endswith(
            "escalate to the person your organisation has made accountable for this "
            "system's safety."
        )

    def test_no_recommendation_names_an_owner_title(self) -> None:
        texts = list(_CATEGORY_ACTIONS.values()) + list(_BLOCKED_ACTIONS.values())
        for title in ("safety owner", "compliance owner", "ethics committee"):
            assert not any(title in t for t in texts), title

    def test_a_held_review_keeps_the_engines_recommendation(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="CRIT", severity="critical", category="safety")
        exp = _make_explainer([rule], tmp_path)
        d = _make_decision(
            status=DecisionStatus.escalated,
            cited_rules=["CRIT"],
            hold_reason="condition",
            recommended_human_action="Verify whether this condition is met for this action: 'x'.",
        )
        assert exp.explain(d, self._action()).recommended_human_action == (
            "Verify whether this condition is met for this action: 'x'."
        )

    def test_the_exception_reaches_the_explanation(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="CRIT", severity="critical")
        exp = _make_explainer([rule], tmp_path)
        d = _make_decision(
            status=DecisionStatus.denied, cited_rules=["CRIT"], exception="where it is safe"
        )
        assert exp.explain(d).exception == "where it is safe"
        assert exp.explain(_make_decision()).exception is None

    def test_on_the_frozen_corpus_a_grade_change_is_not_a_safety_assessment(self) -> None:
        loader = PolicyLoader()
        decider = DecisionEngine(RuleEngine(loader))
        exp = ExplainerModule(loader)
        action = self._action()
        text = exp.explain(decider.classify(action), action).recommended_human_action
        assert text is not None and "safety impact assessment" not in text
        assert text.startswith("For this grade override")
