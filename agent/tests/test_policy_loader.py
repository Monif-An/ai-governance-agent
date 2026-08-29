from __future__ import annotations

import json
import warnings
from pathlib import Path

import pytest

from src.models import Category, Framework, Obligation
from src.policy_loader import _DEFAULT_RULES_PATH, _DEFAULT_SCHEMA_PATH, PolicyLoader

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


# ---------------------------------------------------------------------------
# TestLoading
# ---------------------------------------------------------------------------


class TestLoading:
    def test_empty_file_yields_zero_rules(self, tmp_path: Path) -> None:
        p = tmp_path / "empty.jsonl"
        p.write_text("", encoding="utf-8")
        loader = PolicyLoader(rules_path=p)
        assert loader.all_rules() == []
        assert loader.stats()["loaded"] == 0

    def test_single_valid_rule(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        assert len(loader.all_rules()) == 1
        assert loader.stats()["loaded"] == 1

    def test_multiple_valid_rules(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="EU-14(1)-0045-R01"),
            _make_rule(rule_id="EU-14(1)-0045-R02", category="safety"),
            _make_rule(rule_id="EU-14(1)-0045-R03", category="transparency"),
        ]
        loader = _make_loader(rules, tmp_path)
        assert loader.stats()["loaded"] == 3

    def test_blank_lines_skipped(self, tmp_path: Path) -> None:
        p = tmp_path / "rules.jsonl"
        p.write_text(
            "\n" + json.dumps(_VALID_RULE_DICT) + "\n\n",
            encoding="utf-8",
        )
        loader = PolicyLoader(rules_path=p)
        assert loader.stats()["loaded"] == 1
        assert loader.stats()["total_lines"] == 1

    def test_json_parse_error_increments_skipped_schema(self, tmp_path: Path) -> None:
        p = tmp_path / "rules.jsonl"
        p.write_text(json.dumps(_VALID_RULE_DICT) + "\nnot-json\n", encoding="utf-8")
        loader = PolicyLoader(rules_path=p)
        assert loader.stats()["loaded"] == 1
        assert loader.stats()["skipped_schema"] == 1

    def test_missing_required_field_increments_skipped_schema(self, tmp_path: Path) -> None:
        bad = _make_rule()
        del bad["rule_id"]
        loader = _make_loader([_VALID_RULE_DICT, bad], tmp_path)
        assert loader.stats()["loaded"] == 1
        assert loader.stats()["skipped_schema"] == 1

    def test_missing_confidence_passes_schema_fails_pydantic(self, tmp_path: Path) -> None:
        # confidence is NOT in JSON Schema required[] but IS required by Pydantic
        bad = _make_rule()
        del bad["confidence"]
        loader = _make_loader([bad], tmp_path)
        assert loader.stats()["loaded"] == 0
        assert loader.stats()["skipped_schema"] == 0
        assert loader.stats()["skipped_pydantic"] == 1

    def test_skip_emits_user_warning(self, tmp_path: Path) -> None:
        p = tmp_path / "rules.jsonl"
        p.write_text("bad-json\n", encoding="utf-8")
        with pytest.warns(UserWarning):
            PolicyLoader(rules_path=p)

    def test_load_replaces_previous_state(self, tmp_path: Path) -> None:
        p1 = tmp_path / "a.jsonl"
        p1.write_text(
            json.dumps(_make_rule(rule_id="R01")) + "\n" + json.dumps(_make_rule(rule_id="R02")),
            encoding="utf-8",
        )
        p2 = tmp_path / "b.jsonl"
        p2.write_text(json.dumps(_make_rule(rule_id="R03")), encoding="utf-8")

        loader = PolicyLoader(rules_path=p1)
        assert loader.stats()["loaded"] == 2

        loader.load(p2)
        assert loader.stats()["loaded"] == 1
        assert len(loader.all_rules()) == 1
        assert loader.all_rules()[0].rule_id == "R03"

    def test_additional_property_rejected_by_schema(self, tmp_path: Path) -> None:
        bad = _make_rule(unknown_field="oops")
        loader = _make_loader([bad], tmp_path)
        assert loader.stats()["skipped_schema"] == 1
        assert loader.stats()["loaded"] == 0


# ---------------------------------------------------------------------------
# TestQueryByCategory
# ---------------------------------------------------------------------------


class TestQueryByCategory:
    def test_returns_rules_for_known_category(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", category="oversight"),
            _make_rule(rule_id="R02", category="safety"),
            _make_rule(rule_id="R03", category="oversight"),
        ]
        loader = _make_loader(rules, tmp_path)
        result = loader.query_by_category(Category.oversight)
        assert len(result) == 2
        ids = {r.rule_id for r in result}
        assert ids == {"R01", "R03"}

    def test_unknown_category_returns_empty(self, tmp_path: Path) -> None:
        loader = _make_loader([_make_rule(category="safety")], tmp_path)
        assert loader.query_by_category(Category.ethics) == []

    def test_null_category_rule_excluded_from_index(self, tmp_path: Path) -> None:
        null_cat = _make_rule(rule_id="NULL", category=None)
        loader = _make_loader([null_cat], tmp_path)
        for cat in Category:
            assert loader.query_by_category(cat) == []

    def test_null_category_rule_present_in_all_rules(self, tmp_path: Path) -> None:
        null_cat = _make_rule(rule_id="NULL", category=None)
        loader = _make_loader([null_cat], tmp_path)
        assert len(loader.all_rules()) == 1

    def test_returned_list_is_a_copy(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        result = loader.query_by_category(Category.oversight)
        result.clear()
        assert len(loader.query_by_category(Category.oversight)) == 1


# ---------------------------------------------------------------------------
# TestQueryByDomain
# ---------------------------------------------------------------------------


class TestQueryByDomain:
    def test_single_domain_rule_found(self, tmp_path: Path) -> None:
        rule = _make_rule(applicable_domains=["healthcare"])
        loader = _make_loader([rule], tmp_path)
        assert len(loader.query_by_domain("healthcare")) == 1

    def test_multi_domain_rule_appears_in_both_indexes(self, tmp_path: Path) -> None:
        # _VALID_RULE_DICT has applicable_domains=["general", "high_risk_systems"]
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        assert len(loader.query_by_domain("general")) == 1
        assert len(loader.query_by_domain("high_risk_systems")) == 1

    def test_unknown_domain_returns_empty(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        assert loader.query_by_domain("nonexistent_domain") == []

    def test_returned_list_is_a_copy(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        result = loader.query_by_domain("general")
        result.clear()
        assert len(loader.query_by_domain("general")) == 1


# ---------------------------------------------------------------------------
# TestCombinableQuery
# ---------------------------------------------------------------------------


class TestCombinableQuery:
    def test_no_filters_returns_all(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01"),
            _make_rule(rule_id="R02", category="safety"),
        ]
        loader = _make_loader(rules, tmp_path)
        assert len(loader.query()) == 2

    def test_category_only_matches_query_by_category(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        assert loader.query(category=Category.oversight) == loader.query_by_category(
            Category.oversight
        )

    def test_domain_only_matches_query_by_domain(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        assert loader.query(domain="general") == loader.query_by_domain("general")

    def test_category_and_domain_intersection(self, tmp_path: Path) -> None:
        r1 = _make_rule(rule_id="R01", category="safety", applicable_domains=["general"])
        r2 = _make_rule(rule_id="R02", category="safety", applicable_domains=["healthcare"])
        r3 = _make_rule(rule_id="R03", category="oversight", applicable_domains=["general"])
        loader = _make_loader([r1, r2, r3], tmp_path)
        result = loader.query(category=Category.safety, domain="healthcare")
        assert len(result) == 1
        assert result[0].rule_id == "R02"

    def test_framework_filter(self, tmp_path: Path) -> None:
        eu = _make_rule(rule_id="EU-R01", framework="EU_AI_ACT")
        nist = _make_rule(rule_id="NIST-R01", framework="NIST_AI_RMF")
        loader = _make_loader([eu, nist], tmp_path)
        result = loader.query(framework=Framework.NIST_AI_RMF)
        assert len(result) == 1
        assert result[0].rule_id == "NIST-R01"

    def test_obligation_filter(self, tmp_path: Path) -> None:
        mandatory = _make_rule(rule_id="R01", obligation="mandatory")
        permitted = _make_rule(rule_id="R02", obligation="permitted")
        loader = _make_loader([mandatory, permitted], tmp_path)
        result = loader.query(obligation=Obligation.permitted)
        assert len(result) == 1
        assert result[0].rule_id == "R02"

    def test_all_four_filters(self, tmp_path: Path) -> None:
        match = _make_rule(
            rule_id="MATCH",
            category="safety",
            applicable_domains=["healthcare"],
            framework="EU_AI_ACT",
            obligation="mandatory",
        )
        no_match = _make_rule(
            rule_id="NO-MATCH",
            category="safety",
            applicable_domains=["healthcare"],
            framework="NIST_AI_RMF",
            obligation="mandatory",
        )
        loader = _make_loader([match, no_match], tmp_path)
        result = loader.query(
            category=Category.safety,
            domain="healthcare",
            framework=Framework.EU_AI_ACT,
            obligation=Obligation.mandatory,
        )
        assert len(result) == 1
        assert result[0].rule_id == "MATCH"

    def test_empty_intersection_returns_empty_list(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT], tmp_path)
        # oversight category but ethics obligation — impossible combination in this data
        result = loader.query(category=Category.ethics, domain="healthcare")
        assert result == []


# ---------------------------------------------------------------------------
# TestCategoriesAndDomains
# ---------------------------------------------------------------------------


class TestCategoriesAndDomains:
    def test_categories_returns_set_of_present_categories(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", category="safety"),
            _make_rule(rule_id="R02", category="oversight"),
        ]
        loader = _make_loader(rules, tmp_path)
        assert loader.categories() == {Category.safety, Category.oversight}

    def test_categories_excludes_null_category(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", category=None),
            _make_rule(rule_id="R02", category="safety"),
        ]
        loader = _make_loader(rules, tmp_path)
        assert Category.safety in loader.categories()
        assert None not in loader.categories()  # type: ignore[operator]

    def test_domains_returns_all_distinct_domains(self, tmp_path: Path) -> None:
        rules = [
            _make_rule(rule_id="R01", applicable_domains=["general", "healthcare"]),
            _make_rule(rule_id="R02", applicable_domains=["high_risk_systems"]),
        ]
        loader = _make_loader(rules, tmp_path)
        assert loader.domains() == {"general", "healthcare", "high_risk_systems"}

    def test_empty_corpus_has_empty_sets(self, tmp_path: Path) -> None:
        p = tmp_path / "empty.jsonl"
        p.write_text("", encoding="utf-8")
        loader = PolicyLoader(rules_path=p)
        assert loader.categories() == set()
        assert loader.domains() == set()


# ---------------------------------------------------------------------------
# TestStats
# ---------------------------------------------------------------------------


class TestStats:
    def test_stats_after_clean_load(self, tmp_path: Path) -> None:
        loader = _make_loader([_VALID_RULE_DICT, _make_rule(rule_id="R02")], tmp_path)
        s = loader.stats()
        assert s["loaded"] == 2
        assert s["skipped_schema"] == 0
        assert s["skipped_pydantic"] == 0
        assert s["total_lines"] == 2

    def test_stats_after_mixed_load(self, tmp_path: Path) -> None:
        p = tmp_path / "rules.jsonl"
        bad_json = "not-json"
        bad_schema = json.dumps(_make_rule(rule_id="BAD-SCHEMA", unknown_extra="oops"))
        bad_pydantic = json.dumps({k: v for k, v in _VALID_RULE_DICT.items() if k != "confidence"})
        good = json.dumps(_VALID_RULE_DICT)
        p.write_text("\n".join([good, bad_json, bad_schema, bad_pydantic]), encoding="utf-8")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            loader = PolicyLoader(rules_path=p)
        s = loader.stats()
        assert s["loaded"] == 1
        assert s["skipped_schema"] == 2  # bad_json + bad_schema
        assert s["skipped_pydantic"] == 1
        assert s["total_lines"] == 4

    def test_stats_reset_on_reload(self, tmp_path: Path) -> None:
        p1 = tmp_path / "a.jsonl"
        p1.write_text(
            "\n".join(json.dumps(_make_rule(rule_id=f"R{i:02d}")) for i in range(3)),
            encoding="utf-8",
        )
        p2 = tmp_path / "b.jsonl"
        p2.write_text(json.dumps(_VALID_RULE_DICT), encoding="utf-8")

        loader = PolicyLoader(rules_path=p1)
        assert loader.stats()["loaded"] == 3

        loader.load(p2)
        assert loader.stats()["loaded"] == 1
        assert loader.stats()["total_lines"] == 1


# ---------------------------------------------------------------------------
# TestDefaultPaths
# ---------------------------------------------------------------------------


class TestDefaultPaths:
    def test_default_rules_path_exists(self) -> None:
        assert _DEFAULT_RULES_PATH.exists(), f"Not found: {_DEFAULT_RULES_PATH}"

    def test_default_schema_path_exists(self) -> None:
        assert _DEFAULT_SCHEMA_PATH.exists(), f"Not found: {_DEFAULT_SCHEMA_PATH}"

    def test_real_corpus_loads_without_errors(self) -> None:
        loader = PolicyLoader()
        s = loader.stats()
        assert s["loaded"] > 1000, f"Expected >1000 rules, got {s['loaded']}"
        assert s["skipped_schema"] == 0, f"Unexpected schema skips: {s['skipped_schema']}"
        assert s["skipped_pydantic"] == 0, f"Unexpected Pydantic skips: {s['skipped_pydantic']}"
        assert len(loader.categories()) > 0
        assert len(loader.domains()) > 0


class TestQueryActorAndActionClass:
    def _corpus(self, tmp_path: Path) -> PolicyLoader:
        rules = [
            _make_rule(
                rule_id="R-PROV",
                affected_actors=["provider"],
                action_class="mandate",
                applicable_domains=["education"],
            ),
            _make_rule(
                rule_id="R-DEPL",
                affected_actors=["deployer"],
                action_class="prohibit",
                applicable_domains=["education"],
            ),
            _make_rule(
                rule_id="R-UNIV",
                affected_actors=[],
                action_class="recommend",
                applicable_domains=["education"],
            ),
        ]
        return _make_loader(rules, tmp_path)

    def test_actor_filter_matches_named_and_universal(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        ids = {r.rule_id for r in loader.query(actor="provider")}
        assert ids == {"R-PROV", "R-UNIV"}

    def test_actor_filter_excludes_other_actor(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        ids = {r.rule_id for r in loader.query(actor="deployer")}
        assert ids == {"R-DEPL", "R-UNIV"}

    def test_action_class_filter(self, tmp_path: Path) -> None:
        from src.models import ActionClass

        loader = self._corpus(tmp_path)
        ids = {r.rule_id for r in loader.query(action_class=ActionClass.prohibit)}
        assert ids == {"R-DEPL"}

    def test_actor_and_action_class_combined(self, tmp_path: Path) -> None:
        from src.models import ActionClass

        loader = self._corpus(tmp_path)
        ids = {r.rule_id for r in loader.query(actor="provider", action_class=ActionClass.mandate)}
        assert ids == {"R-PROV"}


class TestQueryForDomains:
    def _corpus(self, tmp_path: Path) -> PolicyLoader:
        return _make_loader(
            [
                _make_rule(rule_id="R-A", applicable_domains=["education"]),
                _make_rule(rule_id="R-B", applicable_domains=["high_risk_systems"]),
                _make_rule(rule_id="R-C", applicable_domains=["education", "high_risk_systems"]),
                _make_rule(rule_id="R-D", applicable_domains=["healthcare"]),
            ],
            tmp_path,
        )

    def test_union_across_tags(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        ids = {r.rule_id for r in loader.query_for_domains({"education", "high_risk_systems"})}
        assert ids == {"R-A", "R-B", "R-C"}

    def test_deduplicates_rules_carrying_both_tags(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        ids = [r.rule_id for r in loader.query_for_domains({"education", "high_risk_systems"})]
        assert len(ids) == len(set(ids))

    def test_single_element_matches_query_by_domain(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        assert loader.query_for_domains({"education"}) == loader.query_by_domain("education")

    def test_empty_and_unknown_domains(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        assert loader.query_for_domains(set()) == []
        assert loader.query_for_domains({"no_such_domain"}) == []

    def test_order_is_stable_across_calls(self, tmp_path: Path) -> None:
        loader = self._corpus(tmp_path)
        wanted = {"education", "high_risk_systems"}
        first = [r.rule_id for r in loader.query_for_domains(wanted)]
        assert all([r.rule_id for r in loader.query_for_domains(wanted)] == first for _ in range(5))


class TestLiveCorpusDomainCoverage:
    def test_mvp_domains_are_not_identical(self) -> None:
        loader = PolicyLoader()
        edu = {r.rule_id for r in loader.query_by_domain("education")}
        hc = {r.rule_id for r in loader.query_by_domain("healthcare")}
        assert edu and hc
        assert edu != hc

    def test_eu_rules_reach_the_mvp_domains(self) -> None:
        # P30D: EU AI Act rules were unreachable from either MVP domain before.
        from src.config import AgentConfig
        from src.models import Framework

        loader = PolicyLoader()
        cfg = AgentConfig()
        for domain in ("education", "healthcare"):
            pool = loader.query_for_domains(cfg.domains_for(domain))
            assert any(r.framework == Framework.EU_AI_ACT for r in pool)
