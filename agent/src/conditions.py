"""A rule's condition in full, read from its verbatim sentence (M3a-P30AE).

The parser stores ``Rule.condition`` cut short (on the frozen corpus 197 of the 303
conditions are recovered longer, e.g. "...into the market for m"), but every stored
condition occurs word for word in the rule's ``raw_sentence``. So the full
condition is recovered at read time, from where the stored text starts in the
sentence to the end of that clause, without changing the corpus.

Whitespace is flattened first: clause text keeps its PDF line breaks.

M3a-P30AF: a few exceptions are not in the condition field at all (the Art. 5(1)(d)
prohibition carries its carve-out after a semicolon); the supervisor's curated text in
``corpus/taxonomy/rule_corrections.json`` (``exception``) is used for those.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache

from src.models import Rule
from src.policy_loader import _PKG_ROOT

# The end of the clause the condition belongs to: a semicolon, or a full stop that
# ends a sentence (followed by whitespace or the end of the text).
_CLAUSE_END = re.compile(r";|\.(?=\s|$)")
# A condition ends where a main clause begins ("When such deployers find ..., they
# shall not use ..."): a comma followed by a modal verb with no further comma in
# between.
_MAIN_CLAUSE = re.compile(r",\s+[^,;]*?\b(?:shall|must|may|should)\b", re.IGNORECASE)
# A condition introduced by one of these words is an exception to the provision.
_EXCEPTION_WORDS = ("except", "unless")


def _flat(text: str | None) -> str:
    return " ".join((text or "").split())


def _locate(rule: Rule) -> tuple[str, int] | None:
    """The flattened sentence and where the stored condition starts in it."""
    condition = _flat(rule.condition)
    if not condition:
        return None
    sentence = _flat(rule.raw_sentence)
    start = sentence.find(condition)
    if start < 0:
        return None
    return sentence, start


def full_condition(rule: Rule) -> str | None:
    """The rule's condition up to the end of its clause; ``None`` without a condition.

    Falls back to the stored (flattened) condition when it cannot be found in the
    sentence, so a caller never shows less than it did before.
    """
    stored = _flat(rule.condition)
    if not stored:
        return None
    located = _locate(rule)
    if located is None:
        return stored
    sentence, start = located
    end = _CLAUSE_END.search(sentence, start + len(stored))
    stop = end.start() if end else len(sentence)
    main = _MAIN_CLAUSE.search(sentence, start + len(stored), stop)
    if main is not None:
        stop = main.start()
    text = sentence[start:stop].rstrip(" ,:")
    return text if len(text) >= len(stored) else stored


@lru_cache(maxsize=1)
def _curated_exceptions() -> dict[str, str]:
    path = _PKG_ROOT / "corpus" / "taxonomy" / "rule_corrections.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {e["rule_id"]: e["exception"] for e in doc["corrections"] if "exception" in e}


def exception_of(rule: Rule) -> str | None:
    """The full condition when it is an exception to the provision, else ``None``.

    An exception is a condition introduced by "except" or "unless", whether that
    word opens the stored condition or comes just before it in the sentence. The
    test is lexical: a missed exception reads as before and never moves a verdict. A
    curated exception text (P30AF) takes precedence.
    """
    curated = _curated_exceptions().get(rule.rule_id)
    if curated is not None:
        return curated
    text = full_condition(rule)
    if text is None:
        return None
    first = text.split(" ", 1)[0].lower()
    if first in _EXCEPTION_WORDS:
        return text
    located = _locate(rule)
    if located is None:
        return None
    sentence, start = located
    before = sentence[:start].rstrip(" ,").rsplit(" ", 1)[-1].lower()
    return text if before in _EXCEPTION_WORDS else None
