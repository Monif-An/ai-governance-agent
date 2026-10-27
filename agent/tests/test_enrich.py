"""Hermetic unit tests for src/enrich.py — no spaCy model."""

import json

from src.enrich import (
    DOMAIN_MAP,
    classify_categories,
    classify_category,
    classify_severity,
    derive_action_class,
    derive_applicable_domains,
    derive_autonomy_level,
    derive_ethical_principle,
    derive_oversight_required,
    derive_principles,
    enrich_all,
    enrich_rule,
)


def test_derive_action_class():
    assert derive_action_class("mandatory") == "mandate"
    assert derive_action_class("prohibited") == "prohibit"
    assert derive_action_class("recommended") == "recommend"
    assert derive_action_class("permitted") == "permit"


def test_classify_severity_critical():
    assert classify_severity("prohibited", []) == "critical"


def test_classify_severity_high():
    assert classify_severity("mandatory", ["human_oversight"]) == "high"
    assert classify_severity("mandatory", ["safety", "bias"]) == "high"


def test_classify_severity_low():
    assert classify_severity("recommended", []) == "low"
    assert classify_severity("permitted", []) == "low"


def test_derive_oversight_required_true():
    assert derive_oversight_required(["human_oversight"], None, "") is True
    assert derive_oversight_required([], "notified body", "") is True
    assert derive_oversight_required([], None, "shall require human oversight") is True


def test_derive_ethical_principle():
    result = derive_ethical_principle(["fairness", "high_risk", "bias"])
    assert result == ["bias", "fairness"]
    assert derive_ethical_principle([]) == []
    assert derive_ethical_principle(["high_risk", "provider"]) == []


def test_derive_autonomy_level_prohibited_is_hitl():
    assert (
        derive_autonomy_level("prohibited", False, [], "no action allowed") == "human_in_the_loop"
    )


def test_derive_autonomy_level_oversight_is_hitl():
    assert derive_autonomy_level("mandatory", True, [], "some duty") == "human_in_the_loop"


def test_derive_autonomy_level_approval_keyword_is_hitl():
    assert (
        derive_autonomy_level("mandatory", False, [], "requires prior approval by a supervisor")
        == "human_in_the_loop"
    )


def test_derive_autonomy_level_monitor_is_hotl():
    assert (
        derive_autonomy_level("mandatory", False, [], "the provider shall monitor the system")
        == "human_on_the_loop"
    )


def test_derive_autonomy_level_recommended_is_advisory():
    assert (
        derive_autonomy_level("recommended", False, [], "should consider best practice")
        == "advisory"
    )
    assert derive_autonomy_level("permitted", False, [], "may do this") == "advisory"


def test_derive_autonomy_level_unspecified_default():
    assert derive_autonomy_level("mandatory", False, [], "a plain mandatory duty") == "unspecified"


# --- multi-label categories (15B) ---
def test_classify_categories_multiple_priority_order():
    # safety precedes oversight in _CATEGORY_ORDER
    assert classify_categories(["human_oversight", "safety"]) == ["safety", "oversight"]


def test_classify_categories_single_match():
    assert classify_categories(["transparency"]) == ["transparency"]


def test_classify_categories_no_terms_is_empty():
    assert classify_categories([]) == []
    assert classify_categories(["provider"]) == []  # not a category term


def test_category_equals_first_of_categories():
    for terms in (["safety", "bias"], ["transparency"], ["human_oversight"], []):
        cats = classify_categories(terms)
        assert classify_category(terms) == (cats[0] if cats else None)


# ---------------------------------------------------------------------------
# P30D — MVP sector tags are derived from clause content, not the framework
# ---------------------------------------------------------------------------


def test_education_signal_tags_education_only():
    d = derive_applicable_domains("NITI_PART2", "The model curriculum must be revised.")
    assert "education" in d
    assert "healthcare" not in d


def test_healthcare_signal_tags_healthcare_only():
    d = derive_applicable_domains("NITI_PART2", "Doctor-patient confidentiality must be clear.")
    assert "healthcare" in d
    assert "education" not in d


def test_no_sector_signal_returns_framework_base_only():
    # The regression guard: most NITI_PART2 rules carry no sector wording and must
    # NOT be tagged with either MVP domain — that collapse is the defect P30D fixes.
    assert derive_applicable_domains(
        "NITI_PART2", "The custodian shall monitor the Principles."
    ) == [
        "general",
        "india",
    ]


def test_both_signals_tags_both():
    d = derive_applicable_domains("NITI_PART2", "Guidance for the student and the patient.")
    assert "education" in d and "healthcare" in d


def test_niti_part2_base_no_longer_carries_sector_tags():
    assert "education" not in DOMAIN_MAP["NITI_PART2"]
    assert "healthcare" not in DOMAIN_MAP["NITI_PART2"]


def test_non_mvp_framework_base_untouched_without_signal():
    assert derive_applicable_domains("NIST_AI_RMF", "Govern risk across the organisation.") == [
        "general"
    ]
    assert derive_applicable_domains(
        "CAC_DEEP", "Deep synthesis providers shall label output."
    ) == [
        "deep_synthesis",
        "internet_services",
    ]


def test_sector_match_is_case_insensitive():
    assert "education" in derive_applicable_domains("NITI_PART2", "The STUDENT record is amended.")


def test_word_prefix_match_not_bare_substring():
    # "therap" inside "with other approaches" (OCR-joined) must not tag healthcare.
    assert "healthcare" not in derive_applicable_domains(
        "NIST_AI_RMF", "It should be consistent withotherapproachestomanagingAIrisks."
    )
    # ...but a real word beginning with the term still matches.
    assert "healthcare" in derive_applicable_domains("NIST_AI_RMF", "Therapeutic uses of AI.")


def test_excluded_terms_do_not_tag_procedural_boilerplate():
    # Audited false positives that earlier drafts produced.
    assert "education" not in derive_applicable_domains(
        "EU_AI_ACT", "Adopted in accordance with the examination procedure in Article 98(2)."
    )
    assert "healthcare" not in derive_applicable_domains(
        "EU_AI_ACT", "Risks to health, safety or fundamental rights shall be minimised."
    )


def test_unknown_framework_falls_back_to_general():
    assert derive_applicable_domains("NOT_A_FRAMEWORK", "") == ["general"]


def test_result_is_deterministic_and_deduplicated():
    text = "The student and the patient and the pupil and the clinician."
    first = derive_applicable_domains("NITI_PART2", text)
    assert first == derive_applicable_domains("NITI_PART2", text)
    assert len(first) == len(set(first))


class TestDerivedPrinciples:
    """M3a-P30U (G-15): four procedural terms imply a principle; role vocabulary does not."""

    def test_a_direct_ethical_term_wins_and_is_marked_direct(self):
        assert derive_principles(["fairness", "technical_documentation"]) == (
            ["fairness"],
            "direct",
        )

    def test_the_four_procedural_terms_map(self):
        assert derive_principles(["technical_documentation"]) == (["transparency"], "derived")
        assert derive_principles(["conformity_assessment"]) == (["accountability"], "derived")
        assert derive_principles(["risk_management"]) == (["safety"], "derived")
        assert derive_principles(["data_governance"]) == (["privacy"], "derived")

    def test_role_and_scope_vocabulary_implies_no_principle(self):
        terms = [
            "provider",
            "deployer",
            "notified_body",
            "high_risk",
            "foundation_model",
            "market_surveillance",
            "deep_synthesis",
            "algorithmic_recommendation",
        ]
        assert derive_principles(terms) == ([], "none")

    def test_derived_principles_are_unique_and_sorted(self):
        assert derive_principles(
            ["risk_management", "technical_documentation", "risk_management"]
        ) == (
            ["safety", "transparency"],
            "derived",
        )


_RULE = {
    "rule_id": "EU-9(1)-9001-R01",
    "clause_id": "EU-9(1)-9001",
    "framework": "EU_AI_ACT",
    "source_anchor": "EU-Art9(1)",
    "obligation": "mandatory",
    "actor": "provider",
    "raw_sentence": "The provider shall keep logs.",
    "residue": "An unused sentence.",
    "manual_review_required": True,
}


def test_enrichment_carries_the_parse_time_audit_fields_unchanged():
    enriched = enrich_rule(dict(_RULE), ["technical_documentation"])
    assert enriched["residue"] == "An unused sentence."
    assert enriched["manual_review_required"] is True
    assert (enriched["ethical_principle"], enriched["principle_source"]) == (
        ["transparency"],
        "derived",
    )


def test_enrich_all_lists_the_rules_left_without_a_principle(tmp_path):
    rules = tmp_path / "rules.jsonl"
    clauses = tmp_path / "clauses.jsonl"
    other = dict(_RULE, rule_id="EU-9(1)-9002-R01", clause_id="EU-9(1)-9002")
    rules.write_text(json.dumps(_RULE) + "\n" + json.dumps(other) + "\n", encoding="utf-8")
    clauses.write_text(
        json.dumps({"clause_id": "EU-9(1)-9001", "terms": ["fairness"]})
        + "\n"
        + json.dumps({"clause_id": "EU-9(1)-9002", "terms": ["provider"]})
        + "\n",
        encoding="utf-8",
    )
    assert enrich_all(rules, clauses, tmp_path / "rules_enriched.jsonl") == 2
    listed = (tmp_path / "ethical_principle_empty.txt").read_text(encoding="utf-8").split()
    assert listed == ["EU-9(1)-9002-R01"]


class TestPhrasesAcrossLineBreaks:
    """M3a-P30W: actors, sector terms and autonomy keywords survive a PDF line break."""

    def test_a_split_actor_is_one_line_in_affected_actors(self):
        from src.enrich import derive_affected_actors

        assert derive_affected_actors("The notified\nbodies shall verify.") == ["notified bodies"]

    def test_a_split_sector_phrase_tags_its_sector(self):
        assert "education" in derive_applicable_domains(
            "EU_AI_ACT", "access to vocational\ntraining"
        )

    def test_a_split_approval_keyword_is_human_in_the_loop(self):
        assert (
            derive_autonomy_level("mandatory", False, [], "requires prior\napproval by the board")
            == "human_in_the_loop"
        )
