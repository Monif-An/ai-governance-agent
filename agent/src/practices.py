"""Specific-practice relevance key (M3a-P30H, Layer 3).

Two curated artefacts drive it:
  * ``corpus/taxonomy/art5_practices.json`` — the P30K authority, reused here as the
    rule -> practice map: each Article 5 practice clause carries a ``practice_code``.
    Every practice clause produces exactly one rule (``{clause_id}-R01``), so the
    clause_id keys the lookup.
  * ``corpus/taxonomy/intent_practices.json`` — the intent -> practice matrix: each
    intent maps to the practices it could constitute, at level ``block`` or ``review``.

The decision engine uses these so a coded Article 5 prohibition is relevant to an
action only when the action's intent could actually constitute that practice — the
"sniffer dog" that replaces the coarse 5-category "metal detector" for the
genuine-prohibition set. Loaded lazily and cached; importing does no file I/O.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_PKG_ROOT = Path(__file__).parent.parent
_ART5_PATH = _PKG_ROOT / "corpus" / "taxonomy" / "art5_practices.json"
_MATRIX_PATH = _PKG_ROOT / "corpus" / "taxonomy" / "intent_practices.json"


@lru_cache(maxsize=1)
def _clause_practice() -> dict[str, str]:
    """{clause_id: practice_code} for every coded Article 5 practice (mint + EU-5(d))."""
    try:
        doc = json.loads(_ART5_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    return {p["clause_id"]: p["practice_code"] for p in doc.get("practices", [])}


@lru_cache(maxsize=1)
def _intent_matrix() -> dict[str, dict[str, str]]:
    """{intent: {practice_code: level}} — the hand-curated specific-practice matrix."""
    try:
        doc = json.loads(_MATRIX_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    out: dict[str, dict[str, str]] = {}
    for row in doc.get("intents", []):
        out[row["intent"]] = {c["practice_code"]: c["level"] for c in row.get("practices", [])}
    return out


def practice_for_clause(clause_id: str) -> str | None:
    """Return the Article 5 practice a clause codes, or None if the clause is not a coded practice."""
    return _clause_practice().get(clause_id)


def practice_level(intent: str, practice_code: str) -> str | None:
    """Return ``'block'`` / ``'review'`` if *intent* could constitute *practice_code*, else None."""
    return _intent_matrix().get(intent, {}).get(practice_code)
