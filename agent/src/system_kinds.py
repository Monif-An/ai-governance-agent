"""Which kind of AI system an action is, and which kinds a rule governs (M3a-P30AF).

Two curated tables, built from the supervisor's second sheet by
``scripts/build_system_kinds.py``:

- ``corpus/taxonomy/system_kinds.json``: for each action of the taxonomy, whether it is a
  high-risk AI system (conditional readings fail closed) and which Art. 50 paragraphs
  it falls under;
- ``corpus/taxonomy/act_scope.json``: for each part of the EU AI Act, the kind of system
  its duties govern (every system, high-risk, an Art. 50 type, general-purpose models,
  authorities, none).

A rule applies to an action only where its part governs a kind the action is. Two
fail-safes keep the earlier behaviour: a rule outside the EU AI Act, or an EU anchor no
part covers, governs every action; an action outside the table is governed by every rule.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Any

from src.models import Framework, Rule
from src.policy_loader import _PKG_ROOT

HIGH_RISK = "high_risk"
EVERY = "every"
ART50 = "art50"

_ARTICLE = re.compile(r"^EU-Art(\d+)(?:\((\d+)\))?")
_ANNEX = re.compile(r"^EU-Annex([IVX]+)(?![IVX])")


@lru_cache(maxsize=1)
def _kinds() -> dict[str, dict[str, Any]]:
    path = _PKG_ROOT / "corpus" / "taxonomy" / "system_kinds.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {k["intent"]: k for k in doc["intents"]}


@lru_cache(maxsize=1)
def _parts() -> tuple[dict[str, Any], ...]:
    path = _PKG_ROOT / "corpus" / "taxonomy" / "act_scope.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    # Entries that name paragraphs are more specific, so they are tried first.
    return tuple(sorted(doc["parts"], key=lambda p: 0 if "paragraphs" in p else 1))


def kinds_of(intent: str) -> dict[str, Any] | None:
    """The supervisor's reading of *intent*, or ``None`` when it is not in the table."""
    return _kinds().get(intent)


def is_high_risk(intent: str) -> bool:
    """True when *intent* is a high-risk AI system (an unknown intent is not reported so)."""
    kinds = kinds_of(intent)
    return bool(kinds and kinds["high_risk"])


@lru_cache(maxsize=4096)
def _scope_of_anchor(anchor: str) -> str | None:
    article = _ARTICLE.match(anchor)
    if article:
        number = int(article.group(1))
        paragraph = int(article.group(2)) if article.group(2) else None
        for part in _parts():
            if "articles" not in part:
                continue
            low, high = part["articles"]
            if not low <= number <= high:
                continue
            if "paragraphs" in part and paragraph not in part["paragraphs"]:
                continue
            return str(part["governs"])
        return None
    annex = _ANNEX.match(anchor)
    if annex:
        for part in _parts():
            if part.get("annex") == annex.group(1):
                return str(part["governs"])
    return None


def scope_of(rule: Rule) -> str | None:
    """The kind of system the part of the Act holding *rule* governs (None: not covered)."""
    if rule.framework != Framework.EU_AI_ACT:
        return None
    return _scope_of_anchor(rule.source_anchor)


def is_high_risk_duty(rule: Rule) -> bool:
    """True when *rule* belongs to a part of the Act that governs high-risk systems."""
    return scope_of(rule) == HIGH_RISK


def governs(rule: Rule, intent: str) -> bool:
    """True when *rule* applies to an action of kind *intent* (fail-safe: True if unknown)."""
    kinds = kinds_of(intent)
    if kinds is None:
        return True
    scope = scope_of(rule)
    if scope is None or scope == EVERY:
        return True
    if scope == HIGH_RISK:
        return bool(kinds["high_risk"])
    if scope == ART50:
        return bool(kinds["art50"])
    if scope.startswith(ART50 + "("):
        return scope.removeprefix("art") in kinds["art50"]  # "art50(2)" -> "50(2)"
    # general-purpose models, the Art. 6(4) derogation, Annex X systems, authorities,
    # parts that impose no duty on an operator's action: none of the actions is governed
    return False
