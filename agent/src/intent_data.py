"""Labelled action descriptions for the action-intent classifier (M3b-P32).

Two sets with different provenance, kept apart on purpose. The held-out set
(`corpus/intents/heldout.jsonl`) is hand-authored, was committed before the
training grammar existed, and is what the classifier's headline figures are
measured on. The training set is generated from that grammar. A test set drawn
from the generator would let the model score itself on the frames it was built
from, so the two must never share a sentence: ``near_duplicates`` is the check.
A third, small set (`heldout_scholar.jsonl`, 2 per intent) was written by the
scholar alone and is reported separately as the fully independent figure.

`load_examples` mirrors `PolicyLoader` and `TaxonomyLoader`: JSON Schema, then
Pydantic, then the taxonomy, warning and skipping a bad record.
"""

from __future__ import annotations

import json
import random
import re
import warnings
from enum import StrEnum
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict, Field
from pydantic import ValidationError as PydanticValidationError

from src.taxonomy import IntentSpec, TaxonomyLoader

_PKG_ROOT = Path(__file__).parent.parent
INTENTS_DIR = _PKG_ROOT / "corpus" / "intents"
HELDOUT_PATH = INTENTS_DIR / "heldout.jsonl"
# the scholar's own sentences, written before the reviews: the fully independent subset
SCHOLAR_PATH = INTENTS_DIR / "heldout_scholar.jsonl"
TRAIN_PATH = INTENTS_DIR / "train.jsonl"
# M3b-P38: the grammar 1.1.0 training set, frozen. P33-P37 were selected and scored
# on it, so their scripts read this copy and their committed results stay exact.
ARCHIVE_DIR = INTENTS_DIR / "archive"
TRAIN_1_1_PATH = ARCHIVE_DIR / "train_1.1.0.jsonl"
MANIFEST_1_1_PATH = ARCHIVE_DIR / "manifest_1.1.0.json"
GRAMMAR_PATH = INTENTS_DIR / "grammar.json"
REPRODUCIBILITY_PATH = _PKG_ROOT / "config" / "reproducibility.json"
_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "intent_example_schema.json"
_GRAMMAR_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "intent_grammar_schema.json"

# The training size per intent: mid-range of the 200-500 the plan allows (D-32-3).
PER_INTENT = 300
_SLOT = re.compile(r"\{([a-z][a-z0-9_]*)\}")
# A frame that keeps producing sentences already seen is exhausted; this bounds the
# attempts per intent so a too-small lexicon ends the run instead of spinning.
_ATTEMPTS_PER_SENTENCE = 50

# Two descriptions at or above this token-set overlap are the same sentence with a
# slot changed ("override the grade for student A" / "... for student B").
NEAR_DUPLICATE_JACCARD = 0.8


class Source(StrEnum):
    seed = "seed"
    template = "template"
    heldout = "heldout"
    scholar = "scholar"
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


def load_seed(name: str, path: Path | None = None) -> int:
    """A seed from the single reproducibility file (TS §12.3); never hard-coded."""
    doc = json.loads((path or REPRODUCIBILITY_PATH).read_text(encoding="utf-8"))
    return int(doc["seeds"][name])


def load_grammar(path: Path | None = None) -> dict[str, Any]:
    """The training grammar as stored; check it with ``grammar_problems`` before use."""
    loaded: dict[str, Any] = json.loads((path or GRAMMAR_PATH).read_text(encoding="utf-8"))
    return loaded


def _lexicon(grammar: dict[str, Any], intent: str, domain: str) -> dict[str, list[str]]:
    # the intent's own words win over the domain's, which win over the shared ones
    return {
        **grammar["shared"],
        **grammar["domains"].get(domain, {}),
        **grammar["intents"][intent]["lexicon"],
    }


def grammar_problems(grammar: dict[str, Any], taxonomy: TaxonomyLoader | None = None) -> list[str]:
    """Everything that would make the grammar unusable, as messages; empty when sound."""
    schema = json.loads(_GRAMMAR_SCHEMA_PATH.read_text(encoding="utf-8"))
    problems = [e.message for e in Draft202012Validator(schema).iter_errors(grammar)]
    if problems:
        return problems

    tax = taxonomy or TaxonomyLoader()
    labels = set(tax.labels())
    problems += [f"no frames for {label}" for label in sorted(labels - set(grammar["intents"]))]
    problems += [
        f"{name} is not in the taxonomy" for name in sorted(set(grammar["intents"]) - labels)
    ]
    for spec in tax.all_intents():
        if spec.intent not in grammar["intents"]:
            continue
        linked = grammar["intents"][spec.intent].get("linked", [])
        if any(set(row) != set(linked[0]) for row in linked):
            problems.append(f"{spec.intent}: linked rows do not all fill the same slots")
        lexicon = {**_lexicon(grammar, spec.intent, spec.domain), **_linked_slots(linked)}
        frames = grammar["intents"][spec.intent]["frames"]
        if len({f["register"] for f in frames}) < 2:
            problems.append(f"{spec.intent}: frames use a single register")
        for frame in frames:
            for slot in _SLOT.findall(frame["pattern"]):
                if slot not in lexicon:
                    problems.append(f"{spec.intent}.{frame['id']}: no lexicon for {{{slot}}}")
    return problems


def _linked_slots(linked: list[dict[str, str]]) -> dict[str, list[str]]:
    """Every value each linked slot can take, so a frame can be checked against them."""
    slots = {slot for row in linked for slot in row}
    return {slot: [row[slot] for row in linked if slot in row] for slot in sorted(slots)}


def _tidy(text: str, register: str) -> str:
    text = " ".join(text.split()).replace(" ,", ",").replace(" :", ":")
    if register == Register.log:
        # a log value has no article ("document=progress note", not "=the progress note"),
        # and a log line keeps its case: "grade_change student=..." is not a sentence
        return re.sub(r"=(?:the|a|an) ", "=", text)
    return text[:1].upper() + text[1:]


def generate(
    grammar: dict[str, Any],
    seed: int,
    taxonomy: TaxonomyLoader | None = None,
    per_intent: int = PER_INTENT,
    avoid: TestSetFilter | None = None,
) -> list[IntentExample]:
    """The training set: each intent's taxonomy examples, then sentences from its frames.

    Deterministic for a given grammar, seed and ``avoid`` filter. Each intent draws
    from its own generator, seeded from the run seed and the label, so changing one
    intent's frames leaves every other intent's sentences unchanged. Frames take
    turns, so no frame dominates an intent, and no sentence appears twice anywhere in
    the set. A generated sentence that ``avoid`` finds too close to a test sentence is
    discarded and another drawn (see ``TestSetFilter``).
    """
    tax = taxonomy or TaxonomyLoader()
    seen: set[str] = set()
    out: list[IntentExample] = []
    for spec in tax.all_intents():
        out += _generate_intent(
            grammar, spec, random.Random(f"{seed}:{spec.intent}"), per_intent, seen, avoid
        )
    return out


class TestSetFilter:
    """Decontamination: refuses a generated sentence that nearly duplicates a test one.

    It only ever moves the training set away from the test sets, never towards them,
    and ``discarded`` counts what it refused so the manifest can report it.
    """

    __test__ = False  # not a pytest class, despite the name

    def __init__(self, texts: list[str]) -> None:
        self._tokens = [set(normalise(t).split()) for t in texts]
        self.discarded = 0

    def refuses(self, text: str) -> bool:
        words = set(normalise(text).split())
        if any(
            words and other and len(words & other) / len(words | other) >= NEAR_DUPLICATE_JACCARD
            for other in self._tokens
        ):
            self.discarded += 1
            return True
        return False


def decontamination_filter(taxonomy: TaxonomyLoader | None = None) -> TestSetFilter:
    """The filter the committed training set was built with: every test sentence there is."""
    tests = [path for path in (HELDOUT_PATH, SCHOLAR_PATH) if path.exists()]
    return TestSetFilter([e.text for path in tests for e in load_examples(path, taxonomy)])


def _fill(
    pattern: str,
    lexicon: dict[str, list[str]],
    rng: random.Random,
    linked: list[dict[str, str]] | None = None,
) -> str:
    """Fill each slot independently, except linked slots, which one linked row fills together.

    Some fillers only make sense in pairs (a glucose sensor reports blood glucose, knee
    pain goes to orthopaedics), so an intent can list linked rows; a frame that uses
    any of their slots draws one row for all of them.
    """
    if linked and set(_SLOT.findall(pattern)) & set(linked[0]):
        row = rng.choice(linked)
        lexicon = {**lexicon, **{slot: [value] for slot, value in row.items()}}
    return _SLOT.sub(lambda m: rng.choice(lexicon[m.group(1)]), pattern)


def _generate_intent(
    grammar: dict[str, Any],
    spec: IntentSpec,
    rng: random.Random,
    per_intent: int,
    seen: set[str],
    avoid: TestSetFilter | None = None,
) -> list[IntentExample]:
    lexicon = _lexicon(grammar, spec.intent, spec.domain)
    linked = grammar["intents"][spec.intent].get("linked", [])
    frames = sorted(grammar["intents"][spec.intent]["frames"], key=lambda f: f["id"])
    made: list[IntentExample] = []

    def keep(text: str, frame_id: str, register: str, source: Source) -> None:
        key = normalise(text)
        if key in seen:
            return
        if source == Source.template and avoid is not None and avoid.refuses(text):
            return
        seen.add(key)
        made.append(
            IntentExample(
                id=f"tr-{spec.intent}-{len(made) + 1:04d}",
                text=text,
                intent=spec.intent,
                domain=spec.domain,
                source=source,
                frame_id=frame_id,
                register=Register(register),
            )
        )

    for text in spec.examples:
        keep(text, f"{spec.intent}.seed", Register.imperative, Source.seed)
    for attempt in range(per_intent * _ATTEMPTS_PER_SENTENCE):
        if len(made) >= per_intent:
            break
        frame = frames[attempt % len(frames)]
        keep(
            _tidy(_fill(frame["pattern"], lexicon, rng, linked), frame["register"]),
            f"{spec.intent}.{frame['id']}",
            frame["register"],
            Source.template,
        )
    return made


def write_examples(examples: list[IntentExample], path: Path) -> None:
    """JSONL, LF line endings, keys in schema order, so a rebuild is byte-identical."""
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for example in examples:
            f.write(json.dumps(example.model_dump(mode="json", by_alias=True), ensure_ascii=False))
            f.write("\n")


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
