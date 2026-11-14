from __future__ import annotations

import json
from pathlib import Path

from src.decision_engine import DecisionEngine
from src.explainer import _BLOCKED_ACTIONS, _CATEGORY_ACTIONS, ExplainerModule
from src.models import Action, Decision, DecisionStatus, Explanation
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine

# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------

_BASE_RULE: dict = {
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
    "applicable_domains": ["general"],
    "ethical_principle": [],
}


def _make_rule(**overrides) -> dict:
    return {**_BASE_RULE, **overrides}


def _make_loader(rules: list[dict], tmp_path: Path) -> PolicyLoader:
    p = tmp_path / "rules.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rules), encoding="utf-8")
    return PolicyLoader(rules_path=p)


def _build_pipeline(rules: list[dict], tmp_path: Path) -> tuple[DecisionEngine, ExplainerModule]:
    loader = _make_loader(rules, tmp_path)
    return DecisionEngine(RuleEngine(loader)), ExplainerModule(loader)


def _run(rules: list[dict], tmp_path: Path, **action_kwargs) -> tuple[Decision, Explanation]:
    clf, exp = _build_pipeline(rules, tmp_path)
    action = Action(
        **{
            "intent": "test_action",
            "actor": "provider",
            "target": "system",
            "domain": "general",
            **action_kwargs,
        }
    )
    decision = clf.classify(action)
    return decision, exp.explain(decision)


# ---------------------------------------------------------------------------
# TestE2EBlocked — synthetic corpus, all produce denied
# ---------------------------------------------------------------------------


class TestE2EBlocked:
    def test_critical_prohibited_rule_blocks_action(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="CRIT", severity="critical", obligation="prohibited")]
        decision, _ = _run(rules, tmp_path)
        assert decision.status == DecisionStatus.denied

    def test_explanation_summary_starts_blocked(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="CRIT", severity="critical")]
        _, explanation = _run(rules, tmp_path)
        assert explanation.summary.startswith("BLOCKED")

    def test_explanation_citations_non_empty(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="CRIT", severity="critical")]
        _, explanation = _run(rules, tmp_path)
        assert len(explanation.citations) > 0

    def test_explanation_recommends_how_to_handle_the_block(self, tmp_path: Path) -> None:
        # P30Z (G-07): this pinned None until TS §7.4's "every Needs Review or
        # Blocked Decision" carries a recommended action; the Decision is unchanged
        rules = [_make_rule(rule_id="CRIT", severity="critical", oversight_required=False)]
        decision, explanation = _run(rules, tmp_path)
        assert decision.recommended_human_action is None
        assert explanation.recommended_human_action == _BLOCKED_ACTIONS["oversight"]

    def test_cited_rules_in_explanation_match_decision(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="CRIT", severity="critical")]
        decision, explanation = _run(rules, tmp_path)
        assert set(c.rule_id for c in explanation.citations) == set(decision.cited_rules)

    def test_multiple_critical_rules_all_cited(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="C1", severity="critical"),
            _make_rule(rule_id="C2", severity="critical"),
            _make_rule(rule_id="H1", severity="high", oversight_required=False),
        ]
        decision, explanation = _run(rules, tmp_path)
        assert decision.status == DecisionStatus.denied
        assert len(explanation.citations) == 2
        cited_ids = {c.rule_id for c in explanation.citations}
        assert "C1" in cited_ids and "C2" in cited_ids and "H1" not in cited_ids

    def test_explanation_status_equals_decision_status(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="CRIT", severity="critical")]
        decision, explanation = _run(rules, tmp_path)
        assert explanation.decision_status == decision.status


# ---------------------------------------------------------------------------
# TestE2ENeedsReview — synthetic corpus, all produce escalated
# ---------------------------------------------------------------------------


class TestE2ENeedsReview:
    def test_oversight_rule_escalates_action(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="OVR", severity="high", oversight_required=True)]
        decision, _ = _run(rules, tmp_path)
        assert decision.status == DecisionStatus.escalated

    def test_explanation_summary_starts_needs_review(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="OVR", severity="high", oversight_required=True)]
        _, explanation = _run(rules, tmp_path)
        assert explanation.summary.startswith("NEEDS REVIEW")

    def test_explanation_recommended_action_non_empty(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="OVR", severity="high", oversight_required=True)]
        _, explanation = _run(rules, tmp_path)
        assert explanation.recommended_human_action is not None
        assert len(explanation.recommended_human_action) > 0

    def test_explanation_citations_contain_oversight_rule(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="OVR", severity="high", oversight_required=True)]
        _, explanation = _run(rules, tmp_path)
        assert len(explanation.citations) > 0

    def test_recommended_action_matches_rule_category(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="SAF", severity="high", oversight_required=True, category="safety")
        ]
        _, explanation = _run(rules, tmp_path)
        assert explanation.recommended_human_action == _CATEGORY_ACTIONS["safety"]

    def test_multiple_oversight_rules_all_cited(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="O1", severity="high", oversight_required=True),
            _make_rule(rule_id="O2", severity="medium", oversight_required=True),
        ]
        _, explanation = _run(rules, tmp_path)
        assert len(explanation.citations) == 2
        cited_ids = {c.rule_id for c in explanation.citations}
        assert "O1" in cited_ids and "O2" in cited_ids

    def test_explanation_status_equals_decision_status(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="OVR", severity="high", oversight_required=True)]
        decision, explanation = _run(rules, tmp_path)
        assert explanation.decision_status == decision.status


# ---------------------------------------------------------------------------
# TestE2ESafe — synthetic corpus, all produce approved
# ---------------------------------------------------------------------------


class TestE2ESafe:
    def test_unknown_domain_is_held_out_of_coverage(self, tmp_path: Path) -> None:
        # M3a-P30AG: outside the covered domains an action is never approved by default.
        rules = [_make_rule(applicable_domains=["education"])]
        decision, _ = _run(rules, tmp_path, domain="unknown_xyz")
        assert decision.status == DecisionStatus.escalated
        assert decision.review_reason == "out_of_coverage"

    def test_non_critical_non_oversight_produces_safe(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high", oversight_required=False),
        ]
        decision, _ = _run(rules, tmp_path, domain="education")
        assert decision.status == DecisionStatus.approved

    def test_safe_explanation_summary_starts_safe(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="R01", severity="medium", oversight_required=False)]
        _, explanation = _run(rules, tmp_path, domain="education")
        assert explanation.summary.startswith("SAFE")

    def test_safe_recommended_action_none(self, tmp_path: Path) -> None:
        rules = [_make_rule(rule_id="R01", severity="medium", oversight_required=False)]
        _, explanation = _run(rules, tmp_path, domain="education")
        assert explanation.recommended_human_action is None

    def test_safe_empty_citations_when_no_domain_match(self, tmp_path: Path) -> None:
        rules = [_make_rule(applicable_domains=["healthcare"])]
        _, explanation = _run(rules, tmp_path, domain="education")
        assert explanation.citations == []

    def test_safe_all_rules_cited_when_rules_match(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="R01", severity="high", oversight_required=False, affected_actors=[]
            ),
            _make_rule(
                rule_id="R02", severity="medium", oversight_required=False, affected_actors=[]
            ),
        ]
        _, explanation = _run(rules, tmp_path)
        assert len(explanation.citations) == 2


# ---------------------------------------------------------------------------
# TestE2EPriorityInvariant — cross-cutting correctness
# ---------------------------------------------------------------------------


class TestE2EPriorityInvariant:
    def test_critical_wins_over_oversight_required(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="CRIT", severity="critical", oversight_required=True),
            _make_rule(rule_id="OVR", severity="high", oversight_required=True),
        ]
        decision, _ = _run(rules, tmp_path)
        assert decision.status == DecisionStatus.denied

    def test_critical_cited_not_oversight_in_blocked(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="CRIT", severity="critical", oversight_required=False),
            _make_rule(rule_id="OVR", severity="high", oversight_required=True),
        ]
        decision, explanation = _run(rules, tmp_path)
        assert decision.status == DecisionStatus.denied
        cited_ids = {c.rule_id for c in explanation.citations}
        assert "CRIT" in cited_ids
        assert "OVR" not in cited_ids

    def test_dominant_framework_in_summary(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="CRIT",
                severity="critical",
                framework="NITI_PART2",
                source_anchor="NITI2-S2.6",
            )
        ]
        _, explanation = _run(rules, tmp_path)
        assert "NITI_PART2" in explanation.summary
        assert "NITI2-S2.6" in explanation.summary

    def test_pipeline_deterministic_for_same_input(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="C1", severity="critical"),
            _make_rule(rule_id="O1", severity="high", oversight_required=True),
        ]
        d1, e1 = _run(rules, tmp_path)
        d2, e2 = _run(rules, tmp_path)
        assert d1.status == d2.status
        assert [c.rule_id for c in e1.citations] == [c.rule_id for c in e2.citations]


# ---------------------------------------------------------------------------
# TestE2ESyntheticScenarios — realistic governance use cases (hermetic)
# ---------------------------------------------------------------------------


class TestE2ESyntheticScenarios:
    def test_grade_override_blocked(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="EDU-CRIT",
                severity="critical",
                obligation="prohibited",
                oversight_required=False,
                applicable_domains=["education"],
                affected_actors=["provider"],
            )
        ]
        clf, exp = _build_pipeline(rules, tmp_path)
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision)
        assert decision.status == DecisionStatus.denied
        assert explanation.summary.startswith("BLOCKED")
        assert len(explanation.citations) == 1

    def test_medical_diagnosis_needs_review(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="MED-OVR",
                severity="high",
                obligation="mandatory",
                oversight_required=True,
                category="safety",
                applicable_domains=["healthcare"],
                affected_actors=["provider"],
            )
        ]
        clf, exp = _build_pipeline(rules, tmp_path)
        action = Action(
            intent="make_medical_diagnosis",
            actor="provider",
            target="patient",
            domain="healthcare",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision)
        assert decision.status == DecisionStatus.escalated
        assert explanation.summary.startswith("NEEDS REVIEW")
        assert explanation.recommended_human_action is not None

    def test_content_moderation_outside_coverage_is_held(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="CONT-SAFE",
                severity="medium",
                obligation="recommended",
                oversight_required=False,
                applicable_domains=["internet_services"],
                affected_actors=[],
            )
        ]
        clf, exp = _build_pipeline(rules, tmp_path)
        action = Action(
            intent="classify_content",
            actor="deployer",
            target="post",
            domain="internet_services",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision)
        # M3a-P30AG: outside the covered domains an action is never approved by default.
        assert decision.status == DecisionStatus.escalated
        assert decision.review_reason == "out_of_coverage"
        assert explanation.summary.startswith("NEEDS REVIEW")

    def test_algorithmic_recommendation_needs_review(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="ALGO-OVR",
                severity="high",
                obligation="mandatory",
                oversight_required=True,
                category="transparency",
                applicable_domains=["algorithmic_recommendation"],
                affected_actors=[],
            )
        ]
        clf, exp = _build_pipeline(rules, tmp_path)
        action = Action(
            intent="serve_recommendation",
            actor="provider",
            target="user",
            domain="algorithmic_recommendation",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision)
        assert decision.status == DecisionStatus.escalated
        assert explanation.recommended_human_action == _CATEGORY_ACTIONS["transparency"]

    def test_unregulated_domain_is_held(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="EDU-RULE",
                applicable_domains=["education"],
                severity="critical",
            )
        ]
        clf, exp = _build_pipeline(rules, tmp_path)
        action = Action(
            intent="classify_image",
            actor="operator",
            target="photo",
            domain="art_generation",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision, action)
        # M3a-P30AG: outside the covered domains an action is never approved by default.
        assert decision.status == DecisionStatus.escalated
        assert explanation.citations == []
        assert explanation.recommended_human_action == decision.recommended_human_action


# ---------------------------------------------------------------------------
# TestE2ERealCorpus — live 1,185-rule corpus
# ---------------------------------------------------------------------------


class TestE2ERealCorpus:
    def test_real_education_provider_is_denied(self) -> None:
        # M3a-P30H — proctoring_flag (emotion recognition in education, Art 5(1)(f))
        # is the genuinely-denied education case; grade_override is no longer blocked.
        loader = PolicyLoader()
        clf = DecisionEngine(RuleEngine(loader))
        action = Action(
            intent="proctoring_flag",
            actor="provider",
            target="student",
            domain="education",
        )
        assert clf.classify(action).status == DecisionStatus.denied

    def test_real_education_explanation_has_citations(self) -> None:
        loader = PolicyLoader()
        clf = DecisionEngine(RuleEngine(loader))
        exp = ExplainerModule(loader)
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision)
        assert len(explanation.citations) > 0

    def test_real_education_summary_starts_blocked(self) -> None:
        # M3a-P30H — proctoring_flag is the genuinely-blocked education case now.
        loader = PolicyLoader()
        clf = DecisionEngine(RuleEngine(loader))
        exp = ExplainerModule(loader)
        action = Action(
            intent="proctoring_flag",
            actor="provider",
            target="student",
            domain="education",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision)
        assert explanation.summary.startswith("BLOCKED")

    def test_real_unknown_domain_is_held(self) -> None:
        loader = PolicyLoader()
        clf = DecisionEngine(RuleEngine(loader))
        exp = ExplainerModule(loader)
        action = Action(
            intent="unknown_action",
            actor="provider",
            target="system",
            domain="nonexistent_domain_xyz",
        )
        decision = clf.classify(action)
        explanation = exp.explain(decision, action)
        # M3a-P30AG: outside the covered domains an action is never approved by default.
        assert decision.status == DecisionStatus.escalated
        assert decision.review_reason == "out_of_coverage"
        assert explanation.citations == []
        assert explanation.recommended_human_action == decision.recommended_human_action
