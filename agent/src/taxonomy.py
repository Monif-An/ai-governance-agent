"""Action-intent taxonomy (M3b-P31): the controlled label set the NLP classifier targets.

Data lives in `corpus/taxonomy/action_intents.json`, validated against
`corpus/schema/action_intent_schema.json`. `TaxonomyLoader` mirrors `PolicyLoader`:
two-stage validation (JSON Schema -> Pydantic), warn-and-skip on a bad record.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema import ValidationError as JSValidationError
from pydantic import BaseModel, ConfigDict
from pydantic import ValidationError as PydanticValidationError

from src.models import AutonomyLevel, Category

_PKG_ROOT = Path(__file__).parent.parent
_DEFAULT_TAXONOMY_PATH = _PKG_ROOT / "corpus" / "taxonomy" / "action_intents.json"
_DEFAULT_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "action_intent_schema.json"


class IntentSpec(BaseModel):
    """One action-intent label and the governance signal it carries."""

    model_config = ConfigDict(frozen=True)

    intent: str
    domain: str
    description: str
    categories: list[Category]
    expected_autonomy: AutonomyLevel
    typical_actors: list[str]
    source_note: str
    examples: list[str]


class TaxonomyLoader:
    """In-memory store of the action-intent taxonomy, keyed by label."""

    def __init__(self, path: Path | None = None, schema_path: Path | None = None) -> None:
        self._path = path or _DEFAULT_TAXONOMY_PATH
        self._schema_path = schema_path or _DEFAULT_SCHEMA_PATH
        self._intents: list[IntentSpec] = []
        self._by_label: dict[str, IntentSpec] = {}
        self.taxonomy_version: str = ""
        self._load()

    def _load(self) -> None:
        doc = json.loads(self._path.read_text(encoding="utf-8"))
        self.taxonomy_version = doc.get("taxonomy_version", "")
        schema = json.loads(self._schema_path.read_text(encoding="utf-8"))
        intent_validator = Draft202012Validator(schema["$defs"]["intent"])

        for record in doc.get("intents", []):
            label = record.get("intent", "<unknown>")
            # Stage 1 — JSON Schema structural validation (per record)
            try:
                intent_validator.validate(record)
            except JSValidationError as exc:
                warnings.warn(
                    f"Taxonomy record '{label}' invalid (schema): {exc.message}",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            # Stage 2 — Pydantic typed construction
            try:
                spec = IntentSpec.model_validate(record)
            except PydanticValidationError as exc:
                warnings.warn(
                    f"Taxonomy record '{label}' invalid (pydantic): {exc}",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            if spec.intent in self._by_label:
                warnings.warn(
                    f"Duplicate intent label '{spec.intent}' — keeping the first.",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            self._intents.append(spec)
            self._by_label[spec.intent] = spec

    def all_intents(self) -> list[IntentSpec]:
        """Return all loaded intent specs (file order)."""
        return list(self._intents)

    def get(self, intent: str) -> IntentSpec | None:
        """Return the spec for *intent*, or None if it is not in the taxonomy."""
        return self._by_label.get(intent)

    def expected_autonomy(self, intent: str) -> AutonomyLevel | None:
        """Return the human-control level *intent* expects, or None if unmapped.

        The reference value P30G's context satisfaction test compares an action's
        declared autonomy against. ``None`` (unmapped intent) means the test
        cannot fire — no downgrade (fail-safe, matching the P30E convention).
        """
        spec = self._by_label.get(intent)
        return spec.expected_autonomy if spec is not None else None

    def labels(self) -> list[str]:
        """Return the intent labels in stable file order — the classifier's class list."""
        return [spec.intent for spec in self._intents]

    def by_domain(self, domain: str) -> list[IntentSpec]:
        """Return all intent specs for *domain*."""
        return [spec for spec in self._intents if spec.domain == domain]

    def category_map(self) -> dict[str, frozenset[Category]]:
        """Return {intent: frozenset(categories)} — replaces the hard-coded INTENT_CATEGORY_MAP."""
        return {spec.intent: frozenset(spec.categories) for spec in self._intents}
