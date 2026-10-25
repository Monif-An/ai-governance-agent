"""Labelled action descriptions for the action-intent classifier (M3b-P32).

Two sets with different provenance, kept apart on purpose. The held-out set
(`corpus/intents/heldout.jsonl`) is hand-authored, was committed before the
training grammar existed, and is what the classifier's headline figures are
measured on. The training set is generated from that grammar. A test set drawn
from the generator would let the model score itself on the frames it was built
from, so the two must never share a sentence: ``near_duplicates`` is the check.

`load_examples` mirrors `PolicyLoader` and `TaxonomyLoader`: JSON Schema, then
Pydantic, then the taxonomy, warning and skipping a bad record.
"""

from __future__ import annotations

import json
import re
import warnings
from enum import StrEnum
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError as PydanticValidationError

from src.taxonomy import TaxonomyLoader

_PKG_ROOT = Path(__file__).parent.parent
INTENTS_DIR = _PKG_ROOT / "corpus" / "intents"
HELDOUT_PATH = INTENTS_DIR / "heldout.jsonl"
TRAIN_PATH = INTENTS_DIR / "train.jsonl"
_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "intent_example_schema.json"

# Two descriptions at or above this token-set overlap are the same sentence with a
# slot changed ("override the grade for student A" / "... for student B").
NEAR_DUPLICATE_JACCARD = 0.8


class Source(StrEnum):
    seed = "seed"
    template = "template"
    heldout = "heldout"
    out_of_scope = "out_of_scope"


class Register(StrEnum):
    imperative = "imperative"
    declarative = "declarative"
    log = "log"
    question = "question"


class IntentExample(BaseModel):
    """One labelled action description; ``intent`` is None only when out of scope."""

    model_config = ConfigDict(frozen=True)

    id: str
    text: str
    intent: str | None
    domain: str
    source: Source
    frame_id: str | None
    # "register" is the JSON key, but the name is taken on BaseModel
    text_register: Register = Field(alias="register")


def load_examples(
    path: Path, taxonomy: TaxonomyLoader | None = None, schema_path: Path | None = None
) -> list[IntentExample]:
    """Load a JSONL set, skipping (with a warning) any record that fails a stage."""
    tax = taxonomy or TaxonomyLoader()
    domains = {spec.intent: spec.domain for spec in tax.all_intents()}
    validator = Draft202012Validator(
        json.loads((schema_path or _SCHEMA_PATH).read_text(encoding="utf-8"))
    )

    out: list[IntentExample] = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            warnings.warn(f"[{path.name}:{n}] not JSON: {exc}", UserWarning, stacklevel=2)
            continue
        errors = sorted(validator.iter_errors(record), key=lambda e: list(e.path))
        if errors:
            warnings.warn(
                f"[{path.name}:{n}] schema invalid: {errors[0].message}", UserWarning, stacklevel=2
            )
            continue
        try:
            example = IntentExample(**record)
        except PydanticValidationError as exc:  # pragma: no cover - the schema is stricter
            warnings.warn(f"[{path.name}:{n}] invalid: {exc}", UserWarning, stacklevel=2)
            continue
        if example.intent is not None and domains.get(example.intent) != example.domain:
            warnings.warn(
                f"[{path.name}:{n}] {example.intent!r} is not a {example.domain} intent "
                "in the taxonomy",
                UserWarning,
                stacklevel=2,
            )
            continue
        out.append(example)
    return out


def normalise(text: str) -> str:
    """Lower-case, punctuation-free, single-spaced: the form duplicates are judged on."""
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def jaccard(a: str, b: str) -> float:
    """Token-set overlap of two descriptions, after normalisation."""
    left, right = set(normalise(a).split()), set(normalise(b).split())
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def near_duplicates(
    first: list[IntentExample],
    second: list[IntentExample],
    threshold: float = NEAR_DUPLICATE_JACCARD,
) -> list[tuple[str, str, float]]:
    """Pairs across two sets that are the same sentence or nearly so."""
    found: list[tuple[str, str, float]] = []
    for a in first:
        for b in second:
            score = jaccard(a.text, b.text)
            if score >= threshold:
                found.append((a.id, b.id, round(score, 3)))
    return found
