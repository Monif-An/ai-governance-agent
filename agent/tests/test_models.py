from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from src.models import (
    PUBLIC_LABELS,
    Action,
    ActionClass,
    ActionContext,
    AutonomyLevel,
    Category,
    CitedRuleExplanation,
    Decision,
    DecisionStatus,
    Explanation,
    Framework,
    Obligation,
    PrincipleSource,
    Rule,
    Severity,
    autonomy_satisfies,
)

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


class TestFrameworkEnum:
    def test_all_values_present(self):
        values = {m.value for m in Framework}
        assert values == {
            "EU_AI_ACT",
            "NIST_AI_RMF",
            "NITI_PART1",
            "NITI_PART2",
            "CAC_ALGO",
            "CAC_DEEP",
        }

    def test_serializes_as_string(self):
        assert Framework.EU_AI_ACT == "EU_AI_ACT"
        assert json.dumps({"f": Framework.EU_AI_ACT}) == '{"f": "EU_AI_ACT"}'


class TestObligationEnum:
    def test_all_values_present(self):
        values = {m.value for m in Obligation}
        assert values == {"mandatory", "prohibited", "recommended", "permitted"}


class TestSeverityEnum:
    def test_all_values_present(self):
        values = {m.value for m in Severity}
        assert values == {"critical", "high", "medium", "low"}


class TestActionClassEnum:
    def test_all_values_present(self):
        values = {m.value for m in ActionClass}
        assert values == {"mandate", "prohibit", "recommend", "permit"}


class TestCategoryEnum:
    def test_all_values_present(self):
        values = {m.value for m in Category}
        assert values == {"safety", "oversight", "autonomy", "transparency", "ethics"}


class TestDecisionStatusEnum:
    def test_all_values_present(self):
        values = {m.value for m in DecisionStatus}
        assert values == {"approved", "denied", "escalated"}

    def test_every_status_has_one_public_label(self):
        # P30Z (G-05): the thesis vocabulary, owned by the model
        assert PUBLIC_LABELS == {
            DecisionStatus.approved: "Safe",
            DecisionStatus.escalated: "Needs Review",
            DecisionStatus.denied: "Blocked",
        }

    def test_deferred_is_gone(self):
        with pytest.raises(ValueError):
            DecisionStatus("deferred")


class TestAction:
    def test_minimal_action(self):
        a = Action(
            intent="deploy_model",
            actor="operator",
            target="healthcare-classifier-v2",
            domain="healthcare",
        )
        assert a.intent == "deploy_model"
        assert a.payload == {}

    def test_action_with_payload(self):
        a = Action(
            intent="approve_override",
            actor="provider",
            target="bias-check-module",
            domain="general",
            payload={"reason": "emergency patch", "ticket": "OPS-991"},
        )
        assert a.payload["ticket"] == "OPS-991"

    def test_action_missing_required_field(self):
        with pytest.raises(ValidationError) as exc_info:
            Action(intent="deploy_model", actor="operator", domain="healthcare")
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("target",) for e in errors)

    def test_action_domain_is_free_string(self):
        a = Action(
            intent="deploy_model",
            actor="deployer",
            target="self-driving-car-system",
            domain="autonomous_vehicles",
        )
        assert a.domain == "autonomous_vehicles"


class TestRule:
    def test_round_trip_from_dict(self):
        rule = Rule.model_validate(_VALID_RULE_DICT)
        assert rule.rule_id == "EU-14(1)-0045-R01"
        assert rule.framework == Framework.EU_AI_ACT
        assert rule.obligation == Obligation.mandatory
        assert rule.severity == Severity.high
        assert rule.action_class == ActionClass.mandate
        assert rule.category == Category.oversight
        assert rule.oversight_required is True

    def test_null_optional_fields(self):
        d = dict(_VALID_RULE_DICT)
        d.update(actor=None, action=None, condition=None, sanction=None, category=None)
        rule = Rule.model_validate(d)
        assert rule.actor is None
        assert rule.category is None

    def test_list_deduplication_preserves_order(self):
        d = dict(_VALID_RULE_DICT)
        d["affected_actors"] = ["provider", "deployer", "provider", "operator", "deployer"]
        rule = Rule.model_validate(d)
        assert rule.affected_actors == ["provider", "deployer", "operator"]

    def test_list_deduplication_all_three_fields(self):
        d = dict(_VALID_RULE_DICT)
        d["applicable_domains"] = ["general", "general", "high_risk_systems"]
        d["ethical_principle"] = ["human_oversight", "human_oversight"]
        rule = Rule.model_validate(d)
        assert rule.applicable_domains == ["general", "high_risk_systems"]
        assert rule.ethical_principle == ["human_oversight"]

    def test_v13_audit_fields_default(self):
        rule = Rule.model_validate(dict(_VALID_RULE_DICT))
        assert rule.residue is None
        assert rule.manual_review_required is False
        assert rule.principle_source == PrincipleSource.none

    def test_v13_audit_fields_round_trip(self):
        d = dict(_VALID_RULE_DICT) | {
            "residue": "Unused sentence.",
            "manual_review_required": True,
            "principle_source": "derived",
        }
        rule = Rule.from_jsonl_line(json.dumps(d))
        assert (rule.residue, rule.manual_review_required) == ("Unused sentence.", True)
        assert rule.principle_source == PrincipleSource.derived

    def test_empty_lists_default(self):
        d = dict(_VALID_RULE_DICT)
        d.pop("affected_actors", None)
        d.pop("applicable_domains", None)
        d.pop("ethical_principle", None)
        rule = Rule.model_validate(d)
        assert rule.affected_actors == []

    def test_confidence_upper_bound(self):
        d = dict(_VALID_RULE_DICT)
        d["confidence"] = 1.1
        with pytest.raises(ValidationError):
            Rule.model_validate(d)

    def test_confidence_lower_bound(self):
        d = dict(_VALID_RULE_DICT)
        d["confidence"] = -0.1
        with pytest.raises(ValidationError):
            Rule.model_validate(d)

    def test_invalid_framework_rejected(self):
        d = dict(_VALID_RULE_DICT)
        d["framework"] = "GDPR"
        with pytest.raises(ValidationError):
            Rule.model_validate(d)

    def test_invalid_obligation_rejected(self):
        d = dict(_VALID_RULE_DICT)
        d["obligation"] = "optional"
        with pytest.raises(ValidationError):
            Rule.model_validate(d)

    def test_missing_required_field(self):
        d = dict(_VALID_RULE_DICT)
        del d["rule_id"]
        with pytest.raises(ValidationError) as exc_info:
            Rule.model_validate(d)
        errors = exc_info.value.errors()
        assert any(e["loc"] == ("rule_id",) for e in errors)

    def test_from_jsonl_line_nist(self):
        line = json.dumps(
            {
                "rule_id": "NIST-GOVERN 6.2-0662-R01",
                "clause_id": "NIST-GOVERN 6.2-0662",
                "framework": "NIST_AI_RMF",
                "source_anchor": "NIST-GOVERN6.2",
                "actor": None,
                "obligation": "permitted",
                "action": None,
                "condition": None,
                "sanction": None,
                "confidence": 0.6,
                "raw_sentence": (
                    "Engagement with external collaborators, end users, potentially impacted "
                    "communities, and others may vary based on the risk level of a particular "
                    "AI system, the makeup of the internal team, and organizational policies."
                ),
                "category": "safety",
                "severity": "low",
                "action_class": "permit",
                "oversight_required": False,
                "affected_actors": [],
                "applicable_domains": ["general"],
                "ethical_principle": [],
            }
        )
        rule = Rule.from_jsonl_line(line)
        assert rule.framework == Framework.NIST_AI_RMF
        assert rule.obligation == Obligation.permitted
        assert rule.confidence == 0.6
        assert rule.actor is None

    def test_from_jsonl_line_cac_algo(self):
        line = json.dumps(
            {
                "rule_id": "CAC-ALGO-4-0815-R01",
                "clause_id": "CAC-ALGO-4-0815",
                "framework": "CAC_ALGO",
                "source_anchor": "CAC-ALGO-Art4",
                "actor": "provision",
                "obligation": "mandatory",
                "action": "obey laws and regulations",
                "condition": None,
                "sanction": None,
                "confidence": 1.0,
                "raw_sentence": (
                    "The provision of algorithmic recommendation services shall obey laws "
                    "and regulations, respect social mores and ethics."
                ),
                "category": "transparency",
                "severity": "medium",
                "action_class": "mandate",
                "oversight_required": False,
                "affected_actors": [],
                "applicable_domains": ["algorithmic_recommendation", "internet_services"],
                "ethical_principle": ["fairness", "transparency"],
            }
        )
        rule = Rule.from_jsonl_line(line)
        assert rule.framework == Framework.CAC_ALGO
        assert rule.category == Category.transparency
        assert "fairness" in rule.ethical_principle


class TestDecision:
    def test_approved_decision(self):
        d = Decision(
            status=DecisionStatus.approved,
            rationale="All mandatory controls are satisfied by the operator.",
            cited_rules=["EU-14(1)-0045-R01", "EU-15-0183-R10"],
        )
        assert d.status == DecisionStatus.approved
        assert len(d.cited_rules) == 2
        assert d.recommended_human_action is None

    def test_escalated_decision_with_action(self):
        d = Decision(
            status="escalated",
            rationale="Confidence below threshold; requires human review.",
            cited_rules=[],
            recommended_human_action="Route to AI Safety Officer for manual assessment.",
        )
        assert d.status == DecisionStatus.escalated
        assert d.recommended_human_action is not None

    def test_decision_default_cited_rules(self):
        d = Decision(status=DecisionStatus.escalated, rationale="Awaiting additional context.")
        assert d.cited_rules == []

    def test_invalid_status_rejected(self):
        with pytest.raises(ValidationError):
            Decision(status="maybe", rationale="Unclear.")

    def test_missing_rationale_rejected(self):
        with pytest.raises(ValidationError):
            Decision(status=DecisionStatus.denied)


class TestCitedRuleExplanation:
    def test_all_fields_accessible(self):
        c = CitedRuleExplanation(
            rule_id="EU-14(1)-0045-R01",
            framework="EU_AI_ACT",
            source_anchor="EU-Art14(1)",
            category="oversight",
            severity="high",
            obligation="mandatory",
            raw_sentence="The provider shall ensure human oversight.",
        )
        assert c.rule_id == "EU-14(1)-0045-R01"
        assert c.framework == "EU_AI_ACT"
        assert c.source_anchor == "EU-Art14(1)"
        assert c.category == "oversight"
        assert c.severity == "high"
        assert c.obligation == "mandatory"
        assert "oversight" in c.raw_sentence

    def test_null_category_allowed(self):
        c = CitedRuleExplanation(
            rule_id="R01",
            framework="NIST_AI_RMF",
            source_anchor="NIST-GV-1.1",
            category=None,
            severity="low",
            obligation="permitted",
            raw_sentence="Some rule text.",
        )
        assert c.category is None

    def test_missing_required_field_rejected(self):
        with pytest.raises(ValidationError):
            CitedRuleExplanation(
                framework="EU_AI_ACT",
                source_anchor="EU-Art14(1)",
                category="safety",
                severity="high",
                obligation="mandatory",
                raw_sentence="Missing rule_id.",
            )

    def test_is_frozen(self):
        c = CitedRuleExplanation(
            rule_id="R01",
            framework="EU_AI_ACT",
            source_anchor="EU-Art14(1)",
            category="safety",
            severity="high",
            obligation="mandatory",
            raw_sentence="Test.",
        )
        with pytest.raises(ValidationError):
            c.rule_id = "MUTATED"  # type: ignore[misc]


class TestExplanation:
    def test_minimal_construction(self):
        e = Explanation(
            decision_status=DecisionStatus.approved,
            summary="SAFE — no rules matched.",
        )
        assert e.decision_status == DecisionStatus.approved
        assert e.citations == []
        assert e.recommended_human_action is None

    def test_with_citations(self):
        c = CitedRuleExplanation(
            rule_id="R01",
            framework="EU_AI_ACT",
            source_anchor="EU-Art14(1)",
            category="oversight",
            severity="high",
            obligation="mandatory",
            raw_sentence="Test sentence.",
        )
        e = Explanation(
            decision_status=DecisionStatus.escalated,
            summary="NEEDS REVIEW — 1 rule.",
            citations=[c],
        )
        assert len(e.citations) == 1
        assert e.citations[0].rule_id == "R01"

    def test_recommended_human_action_optional(self):
        e1 = Explanation(decision_status=DecisionStatus.approved, summary="SAFE — ok.")
        assert e1.recommended_human_action is None

        e2 = Explanation(
            decision_status=DecisionStatus.escalated,
            summary="NEEDS REVIEW.",
            recommended_human_action="Conduct a safety review.",
        )
        assert e2.recommended_human_action == "Conduct a safety review."

    def test_is_frozen(self):
        e = Explanation(decision_status=DecisionStatus.approved, summary="SAFE — ok.")
        with pytest.raises(ValidationError):
            e.summary = "MUTATED"  # type: ignore[misc]


class TestAutonomyLevelEnum:
    def test_all_values_present(self):
        assert {m.value for m in AutonomyLevel} == {
            "advisory",
            "human_in_the_loop",
            "human_on_the_loop",
            "fully_autonomous",
            "unspecified",
        }


class TestRuleAutonomyLevel:
    def test_defaults_to_unspecified_when_omitted(self):
        rule = Rule.model_validate(_VALID_RULE_DICT)
        assert rule.autonomy_level == AutonomyLevel.unspecified

    def test_supplied_value_round_trips(self):
        d = {**_VALID_RULE_DICT, "autonomy_level": "human_in_the_loop"}
        assert Rule.model_validate(d).autonomy_level == AutonomyLevel.human_in_the_loop

    def test_invalid_value_raises(self):
        d = {**_VALID_RULE_DICT, "autonomy_level": "sometimes"}
        with pytest.raises(ValidationError):
            Rule.model_validate(d)


class TestRuleCategories:
    def test_supplied_categories_round_trip(self):
        d = {**_VALID_RULE_DICT, "categories": ["safety", "oversight"]}
        assert Rule.model_validate(d).categories == [Category.safety, Category.oversight]

    def test_categories_deduplicated_order_preserved(self):
        d = {**_VALID_RULE_DICT, "categories": ["safety", "safety", "oversight"]}
        assert Rule.model_validate(d).categories == [Category.safety, Category.oversight]

    def test_backfill_from_category_when_absent(self):
        # a pre-v1.2.0 record (category, no categories) derives categories=[category]
        d = {k: v for k, v in _VALID_RULE_DICT.items() if k != "categories"}
        rule = Rule.model_validate(d)
        assert rule.categories == [Category(d["category"])]
        assert rule.category == rule.categories[0]

    def test_empty_when_no_category(self):
        d = {k: v for k, v in _VALID_RULE_DICT.items() if k != "categories"}
        d["category"] = None
        assert Rule.model_validate(d).categories == []

    def test_invalid_category_value_raises(self):
        d = {**_VALID_RULE_DICT, "categories": ["safety", "bogus"]}
        with pytest.raises(ValidationError):
            Rule.model_validate(d)


# ---------------------------------------------------------------------------
# TestActionContext (M3a-P30G) — defensive parsing of Action.payload
# ---------------------------------------------------------------------------
class TestActionContext:
    def test_empty_payload_is_no_context_default(self):
        ctx = ActionContext.from_payload({})
        assert ctx.autonomy_level == AutonomyLevel.unspecified
        assert ctx.human_in_the_loop is False
        assert ctx.safeguards == []

    def test_none_payload_is_no_context_default(self):
        assert ActionContext.from_payload(None).autonomy_level == AutonomyLevel.unspecified

    def test_non_dict_payload_is_no_context_default(self):
        # never raises into the decision path, even on a malformed payload
        assert ActionContext.from_payload("not a dict").autonomy_level == AutonomyLevel.unspecified  # type: ignore[arg-type]

    def test_valid_autonomy_level_parsed(self):
        ctx = ActionContext.from_payload({"autonomy_level": "fully_autonomous"})
        assert ctx.autonomy_level == AutonomyLevel.fully_autonomous

    def test_invalid_autonomy_level_falls_back_to_unspecified(self):
        assert (
            ActionContext.from_payload({"autonomy_level": "nonsense"}).autonomy_level
            == AutonomyLevel.unspecified
        )

    def test_unknown_keys_ignored(self):
        ctx = ActionContext.from_payload({"foo": "bar", "autonomy_level": "advisory"})
        assert ctx.autonomy_level == AutonomyLevel.advisory

    def test_human_in_the_loop_flag_aliases_to_hitl_level(self):
        ctx = ActionContext.from_payload({"human_in_the_loop": True})
        assert ctx.autonomy_level == AutonomyLevel.human_in_the_loop
        assert ctx.human_in_the_loop is True

    def test_explicit_level_not_overridden_by_flag(self):
        # a stated stronger/other level wins; the flag does not downgrade it
        ctx = ActionContext.from_payload(
            {"autonomy_level": "fully_autonomous", "human_in_the_loop": True}
        )
        assert ctx.autonomy_level == AutonomyLevel.fully_autonomous

    def test_advisory_and_hitl_levels_set_hitl_flag_true(self):
        assert ActionContext.from_payload({"autonomy_level": "advisory"}).human_in_the_loop is True
        assert (
            ActionContext.from_payload({"autonomy_level": "human_in_the_loop"}).human_in_the_loop
            is True
        )

    def test_safeguards_list_carried(self):
        ctx = ActionContext.from_payload({"safeguards": ["human_review", "appeal_process"]})
        assert ctx.safeguards == ["human_review", "appeal_process"]

    def test_safeguards_non_list_ignored(self):
        assert ActionContext.from_payload({"safeguards": "human_review"}).safeguards == []

    def test_action_context_is_frozen(self):
        ctx = ActionContext.from_payload({"autonomy_level": "advisory"})
        with pytest.raises(ValidationError):
            ctx.autonomy_level = AutonomyLevel.fully_autonomous  # type: ignore[misc]


# ---------------------------------------------------------------------------
# TestAutonomySatisfies (M3a-P30G) — the satisfaction rank (findings G-1/G-2)
# ---------------------------------------------------------------------------
class TestAutonomySatisfies:
    def test_equal_level_satisfies(self):
        assert autonomy_satisfies(AutonomyLevel.human_in_the_loop, AutonomyLevel.human_in_the_loop)

    def test_hitl_satisfies_advisory_expected_g1(self):
        # G-1: advisory and human_in_the_loop are the SAME top tier — a human
        # approval gate is not weaker oversight than advisory-only.
        assert autonomy_satisfies(AutonomyLevel.human_in_the_loop, AutonomyLevel.advisory)
        assert autonomy_satisfies(AutonomyLevel.advisory, AutonomyLevel.human_in_the_loop)

    def test_on_the_loop_does_not_satisfy_hitl(self):
        assert not autonomy_satisfies(
            AutonomyLevel.human_on_the_loop, AutonomyLevel.human_in_the_loop
        )

    def test_on_the_loop_satisfies_itself(self):
        assert autonomy_satisfies(AutonomyLevel.human_on_the_loop, AutonomyLevel.human_on_the_loop)

    def test_fully_autonomous_never_satisfies_a_control_expectation(self):
        assert not autonomy_satisfies(AutonomyLevel.fully_autonomous, AutonomyLevel.advisory)
        assert not autonomy_satisfies(
            AutonomyLevel.fully_autonomous, AutonomyLevel.human_on_the_loop
        )

    def test_unspecified_carried_never_satisfies(self):
        assert not autonomy_satisfies(AutonomyLevel.unspecified, AutonomyLevel.advisory)

    def test_unspecified_expected_never_satisfies(self):
        assert not autonomy_satisfies(AutonomyLevel.advisory, AutonomyLevel.unspecified)
