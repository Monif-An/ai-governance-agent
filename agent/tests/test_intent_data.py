"""Tests for the action-intent datasets (M3b-P32).

The held-out set is what the classifier's headline figures are measured on, so it
is pinned here: its size, its labels, and that nothing generated ever overlaps it.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from src.intent_data import (
    HELDOUT_PATH,
    IntentExample,
    Register,
    Source,
    jaccard,
    load_examples,
    near_duplicates,
    normalise,
)
from src.taxonomy import TaxonomyLoader

_ROOT = Path(__file__).parent.parent
_GUIDE = _ROOT / "corpus" / "intents" / "labelling_guide.md"


def _record(**overrides: object) -> dict:
    base = {
        "id": "ho-grade_override-99",
        "text": "change the recorded grade",
        "intent": "grade_override",
        "domain": "education",
        "source": "heldout",
        "frame_id": None,
        "register": "imperative",
    }
    return base | overrides


def _write(tmp_path: Path, *records: dict | str) -> Path:
    path = tmp_path / "set.jsonl"
    lines = [r if isinstance(r, str) else json.dumps(r) for r in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _example(id_: str, text: str) -> IntentExample:
    return IntentExample(
        id=id_,
        text=text,
        intent="grade_override",
        domain="education",
        source=Source.template,
        frame_id="grade_override.F01",
        register=Register.imperative,
    )


class TestTheCommittedHeldOutSet:
    def test_every_record_loads_without_a_warning(self, recwarn):
        examples = load_examples(HELDOUT_PATH)
        assert len(examples) == 240
        assert not [w for w in recwarn if issubclass(w.category, UserWarning)]

    def test_ten_per_intent_and_forty_out_of_scope(self):
        examples = load_examples(HELDOUT_PATH)
        counts = Counter(e.intent for e in examples if e.source == Source.heldout)
        assert counts == {label: 10 for label in TaxonomyLoader().labels()}
        assert sum(1 for e in examples if e.source == Source.out_of_scope) == 40

    def test_out_of_scope_is_never_a_class(self):
        for e in load_examples(HELDOUT_PATH):
            assert (e.intent is None) == (e.source == Source.out_of_scope), e.id

    def test_no_two_held_out_sentences_are_near_duplicates(self):
        examples = load_examples(HELDOUT_PATH)
        pairs = [p for p in near_duplicates(examples, examples) if p[0] != p[1]]
        assert pairs == []

    def test_no_held_out_sentence_came_from_a_frame(self):
        assert all(e.frame_id is None for e in load_examples(HELDOUT_PATH))

    def test_the_guide_covers_every_intent(self):
        guide = _GUIDE.read_text(encoding="utf-8")
        for label in TaxonomyLoader().labels():
            assert f"`{label}`" in guide, label


class TestTheLoaderSkipsBadRecords:
    def test_a_valid_record_loads(self, tmp_path):
        [example] = load_examples(_write(tmp_path, _record()))
        assert example.text_register == Register.imperative

    def test_not_json_is_skipped(self, tmp_path):
        with pytest.warns(UserWarning, match="not JSON"):
            assert load_examples(_write(tmp_path, "{oops", _record())) != []

    def test_an_out_of_scope_record_may_not_carry_an_intent(self, tmp_path):
        bad = _record(id="oos-99", source="out_of_scope", domain="other")
        with pytest.warns(UserWarning, match="schema invalid"):
            assert load_examples(_write(tmp_path, bad)) == []

    def test_a_held_out_record_may_not_carry_a_frame(self, tmp_path):
        with pytest.warns(UserWarning, match="schema invalid"):
            assert load_examples(_write(tmp_path, _record(frame_id="x.F01"))) == []

    def test_an_intent_outside_the_taxonomy_is_skipped(self, tmp_path):
        with pytest.warns(UserWarning, match="not a education intent"):
            assert load_examples(_write(tmp_path, _record(intent="grade_inflation"))) == []

    def test_an_intent_in_the_wrong_domain_is_skipped(self, tmp_path):
        with pytest.warns(UserWarning, match="not a healthcare intent"):
            assert load_examples(_write(tmp_path, _record(domain="healthcare"))) == []

    def test_blank_lines_are_ignored(self, tmp_path):
        assert len(load_examples(_write(tmp_path, _record(), "", _record(id="ho-x-2")))) == 2


class TestNearDuplicates:
    def test_normalise_drops_case_and_punctuation(self):
        assert normalise("Override  the GRADE, now!") == "override the grade now"

    def test_identical_sentences_score_one(self):
        assert jaccard("change the grade", "Change the grade.") == 1.0

    def test_empty_text_scores_zero(self):
        assert jaccard("", "anything") == 0.0

    def test_a_changed_slot_is_a_near_duplicate(self):
        a = _example("tr-a", "override the final grade for student alice in maths")
        b = _example("tr-b", "override the final grade for student bob in maths")
        assert near_duplicates([a], [b]) == [("tr-a", "tr-b", 0.8)]

    def test_different_sentences_are_not(self):
        a = _example("tr-a", "override the final grade")
        b = _example("tr-b", "write feedback on the essay")
        assert near_duplicates([a], [b]) == []
