from __future__ import annotations

import json
from pathlib import Path

from src.config import AgentConfig, PrecedencePolicy
from src.models import Action, Framework
from src.policy_loader import PolicyLoader
from src.rule_engine import _OBLIGATION_RANK, _SEVERITY_RANK, RuleEngine

# ---------------------------------------------------------------------------
# Shared fixtures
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


def _make_action(**overrides) -> Action:
    defaults = {
        "intent": "test_action",
        "actor": "provider",
        "target": "system",
        "domain": "general",
    }
    return Action(**{**defaults, **overrides})


# ---------------------------------------------------------------------------
# TestDomainMatching
# ---------------------------------------------------------------------------


class TestDomainMatching:
    def test_matching_domain_returns_rule(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(domain="general"))
        assert len(result) == 1

    def test_non_matching_domain_returns_empty(self, tmp_path: Path) -> None:
        # "finance" rather than "education": since P30D the MVP domains inherit
        # high_risk_systems, so they DO reach this fixture. A domain that inherits
        # nothing is what this test is actually about.
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(domain="finance"))
        assert result == []

    def test_multi_domain_rule_matched_by_either_domain(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        assert len(engine.evaluate(_make_action(domain="general"))) == 1
        assert len(engine.evaluate(_make_action(domain="high_risk_systems"))) == 1

    def test_two_rules_same_domain_both_returned(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", applicable_domains=["general"]),
            _make_rule(rule_id="R02", applicable_domains=["general"], severity="low"),
        ]
        engine = _make_engine(rules, tmp_path)
        result = engine.evaluate(_make_action(domain="general"))
        assert len(result) == 2

    def test_unknown_domain_returns_empty(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(domain="nonexistent_domain"))
        assert result == []


# ---------------------------------------------------------------------------
# TestActorMatching
# ---------------------------------------------------------------------------


class TestActorMatching:
    def test_empty_affected_actors_matches_any_actor(self, tmp_path: Path) -> None:
        universal = _make_rule(affected_actors=[])
        engine = _make_engine([universal], tmp_path)
        assert len(engine.evaluate(_make_action(actor="anyone"))) == 1
        assert len(engine.evaluate(_make_action(actor="other_actor"))) == 1

    def test_specific_actor_matches(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(actor="provider"))
        assert len(result) == 1

    def test_wrong_actor_excluded(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(actor="deployer"))
        assert result == []

    def test_multi_actor_rule_matches_any_listed_actor(self, tmp_path: Path) -> None:
        rule = _make_rule(affected_actors=["provider", "deployer", "importer"])
        engine = _make_engine([rule], tmp_path)
        assert len(engine.evaluate(_make_action(actor="provider"))) == 1
        assert len(engine.evaluate(_make_action(actor="deployer"))) == 1
        assert len(engine.evaluate(_make_action(actor="importer"))) == 1

    def test_an_actor_that_names_no_role_is_matched_as_the_deployer(self, tmp_path: Path) -> None:
        # P30AD D-8: a teacher or clinician uses the system under a deployer's authority
        rules = [
            _make_rule(rule_id="R01", affected_actors=["provider"]),
            _make_rule(rule_id="R02", affected_actors=["deployer"]),
        ]
        engine = _make_engine(rules, tmp_path)
        for actor in ("teacher", "clinician", "unknown_actor"):
            assert [r.rule_id for r in engine.evaluate(_make_action(actor=actor))] == ["R02"]


# ---------------------------------------------------------------------------
# TestObligatedParty (M3a-P30AD) — a rule binds only the party it obligates
# ---------------------------------------------------------------------------


class TestObligatedParty:
    def _ids(self, rules: list[dict], tmp_path: Path, actor: str) -> list[str]:
        engine = _make_engine(rules, tmp_path)
        return sorted(r.rule_id for r in engine.evaluate(_make_action(actor=actor)))

    def test_a_known_party_binds_only_itself_not_the_parties_mentioned(
        self, tmp_path: Path
    ) -> None:
        # "the provider shall inform the notified body": both mentioned, provider bound
        rule = _make_rule(
            rule_id="INFORM",
            affected_actors=["notified body", "provider"],
            obligated_party="provider",
        )
        assert self._ids([rule], tmp_path, "provider") == ["INFORM"]
        assert self._ids([rule], tmp_path, "deployer") == []

    def test_an_authoritys_duty_never_decides_an_operators_action(self, tmp_path: Path) -> None:
        rule = _make_rule(
            rule_id="NB",
            affected_actors=["notified bodies", "provider"],
            obligated_party="authority",
        )
        for actor in ("provider", "deployer", "teacher"):
            assert self._ids([rule], tmp_path, actor) == []

    def test_an_operator_duty_binds_every_operator(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="OP", affected_actors=["operators"], obligated_party="operator")
        for actor in ("provider", "deployer", "importer", "teacher"):
            assert self._ids([rule], tmp_path, actor) == ["OP"]

    def test_plurals_and_case_are_folded(self, tmp_path: Path) -> None:
        bound = _make_rule(rule_id="DEP", affected_actors=["deployers"], obligated_party="deployer")
        mentioned = _make_rule(rule_id="MEN", affected_actors=["deployers"])
        for actor in ("deployer", "Deployers"):
            assert self._ids([bound, mentioned], tmp_path, actor) == ["DEP", "MEN"]

    def test_a_carve_out_is_never_matched(self, tmp_path: Path) -> None:
        rule = _make_rule(rule_id="EXC", affected_actors=[], rule_kind="exception")
        assert self._ids([rule], tmp_path, "provider") == []

    def test_an_unknown_party_keeps_the_earlier_test(self, tmp_path: Path) -> None:
        universal = _make_rule(rule_id="ALL", affected_actors=[])
        provider_only = _make_rule(rule_id="PRO", affected_actors=["provider"])
        assert self._ids([universal, provider_only], tmp_path, "provider") == ["ALL", "PRO"]
        assert self._ids([universal, provider_only], tmp_path, "deployer") == ["ALL"]


# ---------------------------------------------------------------------------
# TestMostRestrictiveOrdering
# ---------------------------------------------------------------------------


class TestMostRestrictiveOrdering:
    def test_critical_before_high_before_medium_before_low(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="LOW", severity="low", obligation="permitted"),
            _make_rule(rule_id="CRIT", severity="critical", obligation="prohibited"),
            _make_rule(rule_id="MED", severity="medium", obligation="recommended"),
            _make_rule(rule_id="HIGH", severity="high", obligation="mandatory"),
        ]
        engine = _make_engine(rules, tmp_path)
        result = engine.evaluate(_make_action())
        assert [r.rule_id for r in result] == ["CRIT", "HIGH", "MED", "LOW"]

    def test_obligation_tiebreaks_same_severity(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="MAND", severity="high", obligation="mandatory"),
            _make_rule(rule_id="PROH", severity="high", obligation="prohibited"),
            _make_rule(rule_id="PERM", severity="high", obligation="permitted"),
            _make_rule(rule_id="RECD", severity="high", obligation="recommended"),
        ]
        engine = _make_engine(rules, tmp_path)
        result = engine.evaluate(_make_action())
        assert [r.rule_id for r in result] == ["PROH", "MAND", "RECD", "PERM"]

    def test_single_match_returns_list_of_one(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action())
        assert len(result) == 1

    def test_severity_rank_non_increasing(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id=f"R{i:02d}", severity=s, obligation="mandatory")
            for i, s in enumerate(["low", "critical", "medium", "high"])
        ]
        engine = _make_engine(rules, tmp_path)
        result = engine.evaluate(_make_action())
        ranks = [_SEVERITY_RANK[r.severity] for r in result]
        assert ranks == sorted(ranks, reverse=True)


# ---------------------------------------------------------------------------
# TestCombinedMatching
# ---------------------------------------------------------------------------


class TestCombinedMatching:
    def test_domain_and_actor_both_match(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(domain="general", actor="provider"))
        assert len(result) == 1

    def test_domain_matches_actor_does_not(self, tmp_path: Path) -> None:
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(domain="general", actor="deployer"))
        assert result == []

    def test_actor_matches_domain_does_not(self, tmp_path: Path) -> None:
        # "finance" inherits nothing; "education" would now reach this fixture
        # through the P30D high_risk_systems tier.
        engine = _make_engine([_VALID_RULE_DICT], tmp_path)
        result = engine.evaluate(_make_action(domain="finance", actor="provider"))
        assert result == []

    def test_universal_rule_included_when_domain_matches(self, tmp_path: Path) -> None:
        universal = _make_rule(rule_id="UNIV", affected_actors=[])
        specific = _make_rule(rule_id="SPEC", affected_actors=["provider"])
        engine = _make_engine([universal, specific], tmp_path)
        result = engine.evaluate(_make_action(domain="general", actor="deployer"))
        ids = {r.rule_id for r in result}
        assert "UNIV" in ids
        assert "SPEC" not in ids

    def test_mixed_universal_and_specific_rules(self, tmp_path: Path) -> None:
        universal = _make_rule(rule_id="UNIV", affected_actors=[], severity="medium")
        specific = _make_rule(rule_id="SPEC", affected_actors=["provider"], severity="critical")
        engine = _make_engine([universal, specific], tmp_path)
        result = engine.evaluate(_make_action(domain="general", actor="provider"))
        assert len(result) == 2
        assert result[0].rule_id == "SPEC"


# ---------------------------------------------------------------------------
# TestDeterminism
# ---------------------------------------------------------------------------


class TestDeterminism:
    def test_same_action_same_result_twice(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high"),
            _make_rule(rule_id="R02", severity="critical"),
            _make_rule(rule_id="R03", severity="low"),
        ]
        engine = _make_engine(rules, tmp_path)
        action = _make_action()
        first = engine.evaluate(action)
        second = engine.evaluate(action)
        assert [r.rule_id for r in first] == [r.rule_id for r in second]

    def test_two_engines_same_data_same_order(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", severity="high", obligation="prohibited"),
            _make_rule(rule_id="R02", severity="critical", obligation="mandatory"),
        ]
        p = tmp_path / "rules.jsonl"
        p.write_text("\n".join(json.dumps(r) for r in rules), encoding="utf-8")
        engine_a = RuleEngine(PolicyLoader(rules_path=p))
        engine_b = RuleEngine(PolicyLoader(rules_path=p))
        action = _make_action()
        assert [r.rule_id for r in engine_a.evaluate(action)] == [
            r.rule_id for r in engine_b.evaluate(action)
        ]


# ---------------------------------------------------------------------------
# TestEdgeCases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_empty_corpus_returns_empty(self, tmp_path: Path) -> None:
        p = tmp_path / "empty.jsonl"
        p.write_text("", encoding="utf-8")
        engine = RuleEngine(PolicyLoader(rules_path=p))
        assert engine.evaluate(_make_action()) == []

    def test_general_domain_matches_all_general_rules(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", applicable_domains=["general"], affected_actors=[]),
            _make_rule(rule_id="R02", applicable_domains=["general"], affected_actors=[]),
            _make_rule(rule_id="R03", applicable_domains=["healthcare"], affected_actors=[]),
        ]
        engine = _make_engine(rules, tmp_path)
        result = engine.evaluate(_make_action(domain="general", actor="anyone"))
        assert len(result) == 2
        assert all("general" in r.applicable_domains for r in result)


# ---------------------------------------------------------------------------
# TestRealCorpus
# ---------------------------------------------------------------------------


class TestRealCorpus:
    def test_education_provider_returns_matches(self) -> None:
        engine = RuleEngine(PolicyLoader())
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        result = engine.evaluate(action)
        assert len(result) > 0

    def test_all_results_have_matching_domain(self) -> None:
        # Since P30D a match may come from the domain itself OR a tag it inherits
        # (education/healthcare inherit high_risk_systems), so an exact-tag
        # assertion no longer describes the matching rule.
        engine = RuleEngine(PolicyLoader())
        wanted = AgentConfig().domains_for("education")
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        result = engine.evaluate(action)
        assert all(wanted & set(r.applicable_domains) for r in result)

    def test_result_is_sorted_most_restrictive_first(self) -> None:
        engine = RuleEngine(PolicyLoader())
        action = Action(
            intent="grade_override",
            actor="provider",
            target="student",
            domain="education",
        )
        result = engine.evaluate(action)
        if len(result) > 1:
            ranks = [(_SEVERITY_RANK[r.severity], _OBLIGATION_RANK[r.obligation]) for r in result]
            assert ranks == sorted(ranks, reverse=True)

    def test_unknown_domain_returns_empty(self) -> None:
        engine = RuleEngine(PolicyLoader())
        action = Action(
            intent="unknown_action",
            actor="provider",
            target="system",
            domain="nonexistent_domain_xyz",
        )
        assert engine.evaluate(action) == []


# ---------------------------------------------------------------------------
# TestIntentScoping — intent-aware matching (P25 improvement)
# ---------------------------------------------------------------------------


class TestIntentScoping:
    def _scoping_corpus(self) -> list[dict]:
        return [
            _make_rule(
                rule_id="R-OVR",
                category="oversight",
                severity="high",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            ),
            _make_rule(
                rule_id="R-TRN",
                category="transparency",
                severity="high",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            ),
            _make_rule(
                rule_id="R-SAF",
                category="safety",
                severity="high",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            ),
        ]

    def test_mapped_intent_narrows_to_implicated_categories(self, tmp_path: Path) -> None:
        engine = _make_engine(self._scoping_corpus(), tmp_path)
        action = _make_action(intent="grade_override", domain="education")
        assert {r.rule_id for r in engine.evaluate(action)} == {"R-OVR"}

    def test_two_mapped_intents_differ(self, tmp_path: Path) -> None:
        engine = _make_engine(self._scoping_corpus(), tmp_path)
        grade = {
            r.rule_id
            for r in engine.evaluate(_make_action(intent="grade_override", domain="education"))
        }
        content = {
            r.rule_id
            for r in engine.evaluate(
                _make_action(intent="content_recommendation", domain="education")
            )
        }
        assert grade == {"R-OVR"}
        assert content == {"R-TRN"}
        assert grade != content

    def test_safety_net_keeps_critical_out_of_map(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="R-CRIT",
                category="safety",
                severity="critical",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            )
        ]
        engine = _make_engine(rules, tmp_path)
        action = _make_action(intent="grade_override", domain="education")
        assert {r.rule_id for r in engine.evaluate(action)} == {"R-CRIT"}

    def test_safety_net_keeps_prohibited_out_of_map(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="R-PROH",
                category="safety",
                severity="high",
                obligation="prohibited",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            )
        ]
        engine = _make_engine(rules, tmp_path)
        action = _make_action(intent="grade_override", domain="education")
        assert {r.rule_id for r in engine.evaluate(action)} == {"R-PROH"}

    def test_untyped_rule_retained(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="R-NULL",
                category=None,
                severity="high",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            )
        ]
        engine = _make_engine(rules, tmp_path)
        action = _make_action(intent="grade_override", domain="education")
        assert {r.rule_id for r in engine.evaluate(action)} == {"R-NULL"}

    def test_unmapped_intent_no_scoping(self, tmp_path: Path) -> None:
        engine = _make_engine(self._scoping_corpus(), tmp_path)
        action = _make_action(intent="totally_unknown_intent", domain="education")
        assert {r.rule_id for r in engine.evaluate(action)} == {"R-OVR", "R-TRN", "R-SAF"}

    def test_scoping_is_deterministic(self, tmp_path: Path) -> None:
        engine = _make_engine(self._scoping_corpus(), tmp_path)
        action = _make_action(intent="grade_override", domain="education")
        assert engine.evaluate(action) == engine.evaluate(action)

    def test_config_present_on_engine(self, tmp_path: Path) -> None:
        # sanity: passing no config still works (backward-compatible constructor)
        engine = _make_engine(self._scoping_corpus(), tmp_path)
        assert engine.evaluate(_make_action(intent="grade_override", domain="education"))

    def test_multilabel_secondary_category_scopes_in(self, tmp_path: Path) -> None:
        # 15B: a rule whose PRIMARY category is safety but which ALSO implicates oversight
        # must scope in for an oversight-mapped intent (grade_override). Under the old
        # single-label labelling this rule would read as 'safety' and be scoped out.
        rules = [
            _make_rule(
                rule_id="R-MULTI",
                category="safety",
                categories=["safety", "oversight"],
                severity="high",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            ),
            _make_rule(
                rule_id="R-SAF-ONLY",
                category="safety",
                categories=["safety"],
                severity="high",
                obligation="mandatory",
                affected_actors=[],
                applicable_domains=["education"],
                source_anchor="EU-Art4",
            ),
        ]
        engine = _make_engine(rules, tmp_path)
        kept = {
            r.rule_id
            for r in engine.evaluate(_make_action(intent="grade_override", domain="education"))
        }
        assert "R-MULTI" in kept  # secondary oversight category scopes it in
        assert "R-SAF-ONLY" not in kept  # pure-safety rule correctly scoped out


class TestPrecedenceConfig:
    """AgentConfig (25B) — framework filter + precedence-policy ordering."""

    def _mixed(self) -> list[dict]:
        return [
            _make_rule(
                rule_id="LOW",
                severity="low",
                obligation="permitted",
                framework="NIST_AI_RMF",
                affected_actors=[],
                applicable_domains=["education"],
            ),
            _make_rule(
                rule_id="CRIT",
                severity="critical",
                obligation="prohibited",
                framework="EU_AI_ACT",
                affected_actors=[],
                applicable_domains=["education"],
            ),
            _make_rule(
                rule_id="MED",
                severity="medium",
                obligation="mandatory",
                framework="NITI_PART2",
                affected_actors=[],
                applicable_domains=["education"],
            ),
        ]

    def _ids(self, tmp_path: Path, config: AgentConfig | None) -> list[str]:
        engine = RuleEngine(_make_loader(self._mixed(), tmp_path), config)
        return [r.rule_id for r in engine.evaluate(_make_action(domain="education"))]

    def test_default_config_equals_no_config(self, tmp_path: Path) -> None:
        # parity guard: RuleEngine(loader) == RuleEngine(loader, AgentConfig())
        assert self._ids(tmp_path, None) == self._ids(tmp_path, AgentConfig())

    def test_most_restrictive_is_default_order(self, tmp_path: Path) -> None:
        assert self._ids(tmp_path, None) == ["CRIT", "MED", "LOW"]

    def test_most_permissive_reverses_order(self, tmp_path: Path) -> None:
        cfg = AgentConfig(precedence_policy=PrecedencePolicy.most_permissive)
        assert self._ids(tmp_path, cfg) == ["LOW", "MED", "CRIT"]

    def test_jurisdiction_priority_orders_by_framework(self, tmp_path: Path) -> None:
        # default order EU(0) < NIST(1) < NITI_PART2(3): CRIT(EU), LOW(NIST), MED(NITI2)
        cfg = AgentConfig(precedence_policy=PrecedencePolicy.jurisdiction_priority)
        assert self._ids(tmp_path, cfg) == ["CRIT", "LOW", "MED"]

    def test_active_frameworks_filters_out_others(self, tmp_path: Path) -> None:
        cfg = AgentConfig(active_frameworks=frozenset({Framework.EU_AI_ACT}))
        assert self._ids(tmp_path, cfg) == ["CRIT"]

    def test_safety_net_rule_retained_under_permissive(self, tmp_path: Path) -> None:
        cfg = AgentConfig(precedence_policy=PrecedencePolicy.most_permissive)
        assert "CRIT" in set(self._ids(tmp_path, cfg))


# ---------------------------------------------------------------------------
# TestDomainInheritance — P30D tier 1: MVP domains inherit high_risk_systems
# ---------------------------------------------------------------------------


class TestDomainInheritance:
    def _corpus(self) -> list[dict]:
        return [
            _make_rule(
                rule_id="R-HIGHRISK",
                applicable_domains=["general", "high_risk_systems"],
                affected_actors=[],
                categories=[],
                category=None,
            ),
            _make_rule(
                rule_id="R-EDU",
                applicable_domains=["education"],
                affected_actors=[],
                categories=[],
                category=None,
            ),
            _make_rule(
                rule_id="R-HC",
                applicable_domains=["healthcare"],
                affected_actors=[],
                categories=[],
                category=None,
            ),
        ]

    def _ids(self, tmp_path: Path, domain: str) -> set[str]:
        engine = _make_engine(self._corpus(), tmp_path)
        return {r.rule_id for r in engine.evaluate(_make_action(domain=domain))}

    def test_education_reaches_high_risk_rule(self, tmp_path: Path) -> None:
        # The point of P30D: an EU high-risk rule was previously unreachable here.
        assert "R-HIGHRISK" in self._ids(tmp_path, "education")

    def test_healthcare_reaches_high_risk_rule(self, tmp_path: Path) -> None:
        assert "R-HIGHRISK" in self._ids(tmp_path, "healthcare")

    def test_education_does_not_reach_healthcare_rule(self, tmp_path: Path) -> None:
        ids = self._ids(tmp_path, "education")
        assert "R-EDU" in ids
        assert "R-HC" not in ids

    def test_domain_without_inheritance_is_unaffected(self, tmp_path: Path) -> None:
        # 'general' inherits nothing, so it must not pull in the sector rules.
        assert self._ids(tmp_path, "general") == {"R-HIGHRISK"}

    def test_unknown_domain_still_returns_empty(self, tmp_path: Path) -> None:
        assert self._ids(tmp_path, "nonexistent_domain_xyz") == set()

    def test_no_duplicates_when_rule_carries_both_tags(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(
                rule_id="R-BOTH",
                applicable_domains=["education", "high_risk_systems"],
                affected_actors=[],
                categories=[],
                category=None,
            )
        ]
        engine = _make_engine(rules, tmp_path)
        matched = engine.evaluate(_make_action(domain="education"))
        assert [r.rule_id for r in matched] == ["R-BOTH"]

    def test_inheritance_is_config_driven(self, tmp_path: Path) -> None:
        cfg = AgentConfig(domain_inheritance={})
        engine = RuleEngine(_make_loader(self._corpus(), tmp_path), cfg)
        ids = {r.rule_id for r in engine.evaluate(_make_action(domain="education"))}
        assert ids == {"R-EDU"}

    def test_domains_for_expands_correctly(self) -> None:
        cfg = AgentConfig()
        assert cfg.domains_for("education") == {"education", "high_risk_systems"}
        assert cfg.domains_for("india") == {"india"}


# ---------------------------------------------------------------------------
# TestKindOfSystem (M3a-P30AF) — a rule applies only to the kind of system it governs
# ---------------------------------------------------------------------------


class TestKindOfSystem:
    def _rule(self, rule_id: str, anchor: str, **overrides) -> dict:
        base = dict(
            rule_id=rule_id,
            source_anchor=anchor,
            category="safety",
            categories=["safety"],
            affected_actors=[],
            applicable_domains=["education", "healthcare"],
        )
        base.update(overrides)
        return _make_rule(**base)

    def _ids(self, rules: list[dict], tmp_path: Path, intent: str, domain: str) -> set[str]:
        engine = _make_engine(rules, tmp_path)
        return {r.rule_id for r in engine.evaluate(_make_action(intent=intent, domain=domain))}

    def test_a_high_risk_duty_governs_only_a_high_risk_action(self, tmp_path: Path) -> None:
        rules = [
            self._rule("HR", "EU-Art14(2)"),
            # autonomy implicates grade_override, transparency clinical_documentation
            self._rule(
                "ALL", "EU-Art4", category="autonomy", categories=["autonomy", "transparency"]
            ),
        ]
        # grade_override is high-risk (Annex III 3(b)); clinical_documentation is not
        assert self._ids(rules, tmp_path, "grade_override", "education") == {"HR", "ALL"}
        assert self._ids(rules, tmp_path, "clinical_documentation", "healthcare") == {"ALL"}

    def test_a_high_risk_duty_is_kept_whatever_the_action_s_categories(
        self, tmp_path: Path
    ) -> None:
        # AF-1: feedback_generation implicates only transparency, but as a high-risk
        # system it carries the oversight duties of Chapter III
        rules = [self._rule("HR", "EU-Art26(2)", category="oversight", categories=["oversight"])]
        assert self._ids(rules, tmp_path, "feedback_generation", "education") == {"HR"}
        # outside Chapter III the category filter still applies
        rules = [self._rule("ALL", "EU-Art4", category="oversight", categories=["oversight"])]
        assert self._ids(rules, tmp_path, "feedback_generation", "education") == set()

    def test_general_purpose_and_authority_parts_never_govern_an_action(
        self, tmp_path: Path
    ) -> None:
        rules = [self._rule("GPAI", "EU-Art52(1)"), self._rule("GOV", "EU-Art64(1)")]
        assert self._ids(rules, tmp_path, "grade_override", "education") == set()

    def test_art_50_paragraphs_govern_only_their_type(self, tmp_path: Path) -> None:
        rules = [
            self._rule("P2", "EU-Art50(2)", category="transparency", categories=["transparency"]),
            self._rule("P4", "EU-Art50(4)", category="transparency", categories=["transparency"]),
        ]
        # clinical documentation generates text (50(2)); no action is an Art. 50(4) system
        assert self._ids(rules, tmp_path, "clinical_documentation", "healthcare") == {"P2"}
        assert self._ids(rules, tmp_path, "content_recommendation", "education") == set()

    def test_an_action_outside_the_table_keeps_every_rule(self, tmp_path: Path) -> None:
        rules = [self._rule("HR", "EU-Art14(2)"), self._rule("GPAI", "EU-Art52(1)")]
        assert self._ids(rules, tmp_path, "__not_in_taxonomy__", "education") == {"HR", "GPAI"}

    def test_a_rule_outside_the_eu_act_is_unchanged(self, tmp_path: Path) -> None:
        rule = self._rule(
            "NIST",
            "NIST-GOVERN1.1",
            framework="NIST_AI_RMF",
            clause_id="NIST-GOVERN 1.1-0950",
            category="transparency",
            categories=["transparency"],
        )
        assert self._ids([rule], tmp_path, "content_recommendation", "education") == {"NIST"}
