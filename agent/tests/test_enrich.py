"""Hermetic unit tests for src/enrich.py — no file I/O, no spaCy model."""

from src.enrich import (
    classify_categories,
    classify_category,
    classify_severity,
    derive_action_class,
    derive_autonomy_level,
    derive_ethical_principle,
    derive_oversight_required,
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
