from __future__ import annotations

from functools import lru_cache

from src.models import AutonomyLevel, Category
from src.taxonomy import IntentSpec, TaxonomyLoader

# Intent -> governance-category bridge for the MVP domains (Education, Healthcare).
# Since M3b-P31 the mapping is DERIVED from the action-intent taxonomy
# (corpus/taxonomy/action_intents.json) rather than hard-coded: the taxonomy is the
# single source of truth for both the classifier's labels and their category scoping.
# Loaded lazily and cached, so importing this module does no file I/O.


@lru_cache(maxsize=1)
def _intent_category_map() -> dict[str, frozenset[Category]]:
    return TaxonomyLoader().category_map()


def categories_for_intent(intent: str) -> frozenset[Category] | None:
    """Return the governance categories an intent implicates, or None if the intent is unmapped."""
    return _intent_category_map().get(intent)


@lru_cache(maxsize=1)
def _intent_autonomy_map() -> dict[str, AutonomyLevel]:
    # M3a-P30G — the intent -> expected-human-control map, from the same taxonomy.
    tax = TaxonomyLoader()
    return {spec.intent: spec.expected_autonomy for spec in tax.all_intents()}


def expected_autonomy_for_intent(intent: str) -> AutonomyLevel | None:
    """Return the human-control level an intent expects, or None if the intent is unmapped."""
    return _intent_autonomy_map().get(intent)


@lru_cache(maxsize=1)
def _intent_specs() -> dict[str, IntentSpec]:
    return {spec.intent: spec for spec in TaxonomyLoader().all_intents()}


def intent_spec(intent: str) -> IntentSpec | None:
    """The intent's taxonomy entry (ordered categories, description), or None (P30AE)."""
    return _intent_specs().get(intent)


@lru_cache(maxsize=1)
def covered_domains() -> tuple[str, ...]:
    """The domains the taxonomy has intents for, sorted (M3b-P36, BR-5)."""
    return tuple(sorted({spec.domain for spec in TaxonomyLoader().all_intents()}))


def __getattr__(name: str) -> dict[str, frozenset[Category]]:
    # Preserve the public name INTENT_CATEGORY_MAP (now lazily derived from the taxonomy).
    if name == "INTENT_CATEGORY_MAP":
        return _intent_category_map()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
