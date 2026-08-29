"""Tests for the action-intent taxonomy loader (M3b-P31)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.models import AutonomyLevel, Category
from src.taxonomy import IntentSpec, TaxonomyLoader

_SCHEMA = Path("corpus/schema/action_intent_schema.json")
_VALID_INTENT = {
    "intent": "grade_override",
    "domain": "education",
    "description": "System alters a recorded grade.",
    "categories": ["oversight", "autonomy"],
    "expected_autonomy": "human_in_the_loop",
    "typical_actors": ["teacher"],
    "source_note": "anchored to NITI Part 2; enforced via NITI_PART2",
    "examples": ["change the grade", "override the mark", "adjust the score"],
}


def _write(tmp_path: Path, doc: dict) -> Path:
    p = tmp_path / "tax.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


class TestRealTaxonomy:
    def test_loads_twenty_intents(self):
        t = TaxonomyLoader()
        assert len(t.all_intents()) == 20
        assert t.taxonomy_version == "1.0.0"

    def test_labels_unique(self):
        labels = TaxonomyLoader().labels()
        assert len(labels) == len(set(labels)) == 20

    def test_ten_per_domain(self):
        t = TaxonomyLoader()
        assert len(t.by_domain("education")) == 10
        assert len(t.by_domain("healthcare")) == 10

    def test_every_domain_is_valid(self):
        for spec in TaxonomyLoader().all_intents():
            assert spec.domain in {"education", "healthcare"}

    def test_categories_valid_and_nonempty(self):
        for spec in TaxonomyLoader().all_intents():
            assert spec.categories
            assert all(isinstance(c, Category) for c in spec.categories)

    def test_expected_autonomy_valid(self):
        for spec in TaxonomyLoader().all_intents():
            assert isinstance(spec.expected_autonomy, AutonomyLevel)

    def test_metadata_present(self):
        for spec in TaxonomyLoader().all_intents():
            assert len(spec.examples) >= 3
            assert spec.description.strip()
            assert spec.source_note.strip()

    def test_labels_are_snake_case(self):
        for label in TaxonomyLoader().labels():
            assert label == label.lower()
            assert " " not in label
            assert label.replace("_", "").isalnum()

    def test_get_hit_and_miss(self):
        t = TaxonomyLoader()
        assert t.get("grade_override") is not None
        assert t.get("no_such_intent") is None

    def test_labels_order_is_stable(self):
        assert TaxonomyLoader().labels() == TaxonomyLoader().labels()

    def test_category_map_keys_match_labels(self):
        t = TaxonomyLoader()
        assert set(t.category_map().keys()) == set(t.labels())

    def test_every_intent_category_served_by_mvp_corpus(self):
        # Guard: no label is defined against a category the MVP corpus cannot serve.
        served = {"safety", "oversight", "autonomy", "transparency", "ethics"}
        for spec in TaxonomyLoader().all_intents():
            assert {c.value for c in spec.categories} <= served


class TestValidationDiscipline:
    def test_unknown_category_record_skipped_with_warning(self, tmp_path: Path):
        bad = {**_VALID_INTENT, "intent": "bad_one", "categories": ["not_a_category"]}
        path = _write(tmp_path, {"taxonomy_version": "1.0.0", "intents": [_VALID_INTENT, bad]})
        with pytest.warns(UserWarning):
            t = TaxonomyLoader(path=path, schema_path=_SCHEMA)
        assert t.get("bad_one") is None
        assert t.get("grade_override") is not None  # the good record still loaded

    def test_duplicate_label_warns_and_keeps_first(self, tmp_path: Path):
        dup = {**_VALID_INTENT, "description": "second copy."}
        path = _write(tmp_path, {"taxonomy_version": "1.0.0", "intents": [_VALID_INTENT, dup]})
        with pytest.warns(UserWarning):
            t = TaxonomyLoader(path=path, schema_path=_SCHEMA)
        assert len(t.all_intents()) == 1
        assert t.get("grade_override").description == "System alters a recorded grade."

    def test_missing_file_raises(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError):
            TaxonomyLoader(path=tmp_path / "nope.json", schema_path=_SCHEMA)


class TestIntentSpec:
    def test_is_frozen(self):
        spec = IntentSpec.model_validate(_VALID_INTENT)
        with pytest.raises(ValidationError):
            spec.intent = "mutated"  # type: ignore[misc]

    def test_round_trip(self):
        spec = IntentSpec.model_validate(_VALID_INTENT)
        assert spec.intent == "grade_override"
        assert spec.categories == [Category.oversight, Category.autonomy]
        assert spec.expected_autonomy == AutonomyLevel.human_in_the_loop
