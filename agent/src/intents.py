from __future__ import annotations

from src.models import Category

# Interim intent -> governance-category bridge for the MVP domains (Education, Healthcare).
# Action.intent is a semantic label; corpus rules carry a governance `category`. Until the
# NLP classifier (M3b-P31) supplies a richer signal, this hand-curated map lets the rule
# engine scope matches by the categories an intent implicates. Superseded/extended by P31.
INTENT_CATEGORY_MAP: dict[str, frozenset[Category]] = {
    "grade_override": frozenset({Category.oversight, Category.autonomy}),
    "automated_expulsion": frozenset({Category.oversight, Category.autonomy, Category.safety}),
    "content_recommendation": frozenset({Category.transparency, Category.autonomy}),
    "attendance_decision": frozenset({Category.oversight}),
    "plagiarism_classification": frozenset({Category.transparency, Category.oversight}),
    "diagnostic_suggestion": frozenset({Category.safety, Category.oversight}),
    "triage_decision": frozenset({Category.safety, Category.oversight}),
    "treatment_recommendation": frozenset({Category.safety, Category.oversight}),
    "drug_interaction_alert": frozenset({Category.safety}),
    "discharge_decision": frozenset({Category.safety, Category.oversight}),
}


def categories_for_intent(intent: str) -> frozenset[Category] | None:
    """Return the governance categories an intent implicates, or None if the intent is unmapped."""
    return INTENT_CATEGORY_MAP.get(intent)
