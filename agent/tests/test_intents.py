"""Tests for the intent -> category bridge (now derived from the taxonomy, P31)."""

from __future__ import annotations

import src.intents as intents_mod
from src.intents import categories_for_intent
from src.models import Category

# The original 10 mappings, pinned. If the taxonomy ever changes these, this test
# fails on purpose — it is the regression guard for pre-P31 scoping behaviour.
_ORIGINAL_10 = {
    "grade_override": {Category.oversight, Category.autonomy},
    "automated_expulsion": {Category.oversight, Category.autonomy, Category.safety},
    "content_recommendation": {Category.transparency, Category.autonomy},
    "attendance_decision": {Category.oversight},
    "plagiarism_classification": {Category.transparency, Category.oversight},
    "diagnostic_suggestion": {Category.safety, Category.oversight},
    "triage_decision": {Category.safety, Category.oversight},
    "treatment_recommendation": {Category.safety, Category.oversight},
    "drug_interaction_alert": {Category.safety},
    "discharge_decision": {Category.safety, Category.oversight},
}

_NEW_10 = [
    "admission_screening",
    "proctoring_flag",
    "learning_path_adaptation",
    "student_risk_prediction",
    "feedback_generation",
    "resource_allocation",
    "clinical_documentation",
    "patient_monitoring_alert",
    "eligibility_determination",
    "referral_routing",
]


def test_original_ten_map_byte_identically():
    for intent, expected in _ORIGINAL_10.items():
        assert categories_for_intent(intent) == frozenset(expected)


def test_new_ten_resolve_to_nonempty_sets():
    for intent in _NEW_10:
        cats = categories_for_intent(intent)
        assert cats is not None and len(cats) >= 1


def test_unmapped_intent_returns_none():
    assert categories_for_intent("totally_unknown_intent") is None


def test_map_keys_match_taxonomy_labels():
    from src.taxonomy import TaxonomyLoader

    assert set(intents_mod.INTENT_CATEGORY_MAP.keys()) == set(TaxonomyLoader().labels())
