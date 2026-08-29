from __future__ import annotations

from functools import lru_cache

from src.models import Category
from src.taxonomy import TaxonomyLoader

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


def __getattr__(name: str) -> dict[str, frozenset[Category]]:
    # Preserve the public name INTENT_CATEGORY_MAP (now lazily derived from the taxonomy).
    if name == "INTENT_CATEGORY_MAP":
        return _intent_category_map()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
