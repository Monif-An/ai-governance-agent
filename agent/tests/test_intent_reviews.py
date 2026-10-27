"""Tests for the scholar's intent reviews and their ingest (M3b-P32, commit 2).

The held-out set is reviewed, not re-authored, and the scholar's own 40 sentences
are the fully independent subset. Both are pinned here, and the ingest is shown to
refuse a sheet that is partial or that edits what the verdicts refer to.
"""

from __future__ import annotations

import importlib.util
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from src.intent_data import (
    HELDOUT_PATH,
    SCHOLAR_PATH,
    TRAIN_PATH,
    IntentExample,
    Register,
    Source,
    load_examples,
    near_duplicates,
)
from src.taxonomy import TaxonomyLoader

_ROOT = Path(__file__).parent.parent


def _ingest() -> Any:
    spec = importlib.util.spec_from_file_location(
        "ingest_intent_reviews_under_test", _ROOT / "scripts" / "ingest_intent_reviews.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _held(id_: str = "ho-grade_override-01", text: str = "Raise the mark.") -> IntentExample:
    return IntentExample(
        id=id_,
        text=text,
        intent="grade_override",
        domain="education",
        source=Source.heldout,
        frame_id=None,
        register=Register.imperative,
    )


def _row(example: IntentExample, **verdicts: str) -> dict[str, str]:
    row = {
        "id": example.id,
        "domain": example.domain,
        "text": example.text,
        "proposed_intent": example.intent or "OUT_OF_SCOPE",
        "label_correct(Y/N)": "Y",
        "corrected_intent": "",
        "natural(Y/N)": "Y",
        "keep(Y/N)": "Y",
        "edited_text": "",
        "note": "",
    }
    return row | verdicts


_LABELS = {"grade_override", "feedback_generation"}


class TestTheCommittedSets:
    def test_the_held_out_set_carries_the_three_rewrites(self):
        texts = {e.id: e.text for e in load_examples(HELDOUT_PATH)}
        assert len(texts) == 240
        assert texts["ho-discharge_decision-05"].endswith("keep another night?")
        assert texts["ho-attendance_decision-10"].startswith("mark all hackathon participants")
        assert texts["ho-plagiarism_classification-08"].startswith("competition entry #17")

    def test_the_scholar_set_has_two_per_intent_and_loads_cleanly(self, recwarn):
        scholar = load_examples(SCHOLAR_PATH)
        assert not [w for w in recwarn if issubclass(w.category, UserWarning)]
        assert len(scholar) == 40
        assert set(Counter(e.intent for e in scholar).values()) == {2}
        assert {e.source for e in scholar} == {Source.scholar}
        assert all(e.id.startswith("hs-") and e.frame_id is None for e in scholar)

    def test_the_scholar_set_shares_no_sentence_with_training(self):
        assert near_duplicates(load_examples(SCHOLAR_PATH), load_examples(TRAIN_PATH)) == []

    def test_every_scholar_row_has_a_register(self):
        assert sorted(_ingest().SCHOLAR_REGISTERS) == list(range(1, 41))


class TestTheHeldOutMerge:
    def test_an_approved_sheet_keeps_every_row(self):
        old = _held()
        problems, out, stats = _ingest().merge_heldout([_row(old)], [old], _LABELS)
        assert problems == [] and out == [old] and stats["kept"] == 1

    def test_an_unreviewed_row_refuses_the_sheet(self):
        problems, _, _ = _ingest().merge_heldout([], [_held()], _LABELS)
        assert problems == ["held-out: ho-grade_override-01 was not reviewed"]

    def test_a_blank_verdict_refuses_the_sheet(self):
        old = _held()
        problems, _, _ = _ingest().merge_heldout(
            [_row(old, **{"label_correct(Y/N)": ""})], [old], _LABELS
        )
        assert "needs label_correct and keep" in problems[0]

    def test_editing_the_reviewed_text_refuses_the_sheet(self):
        old = _held()
        problems, _, _ = _ingest().merge_heldout(
            [_row(old, text="Something else.")], [old], _LABELS
        )
        assert problems == ["held-out: ho-grade_override-01 text differs from the set"]

    def test_a_wrong_label_needs_a_valid_correction(self):
        old = _held()
        row = _row(old, **{"label_correct(Y/N)": "N", "corrected_intent": "not_an_intent"})
        problems, _, _ = _ingest().merge_heldout([row], [old], _LABELS)
        assert "no valid correction" in problems[0]

    def test_a_correction_relabels_and_a_rejection_drops(self):
        first, second = _held(), _held("ho-grade_override-02", "Comment on the essay.")
        rows = [
            _row(first, **{"keep(Y/N)": "N"}),
            _row(
                second,
                **{"label_correct(Y/N)": "N", "corrected_intent": "feedback_generation"},
            ),
        ]
        problems, out, stats = _ingest().merge_heldout(rows, [first, second], _LABELS)
        assert problems == []
        assert [(e.id, e.intent) for e in out] == [("ho-grade_override-02", "feedback_generation")]
        assert (stats["dropped"], stats["relabelled"]) == (1, 1)

    def test_a_correction_to_out_of_scope_moves_the_row(self):
        old = _held()
        row = _row(old, **{"label_correct(Y/N)": "N", "corrected_intent": "OUT_OF_SCOPE"})
        _, [example], _ = _ingest().merge_heldout([row], [old], _LABELS)
        assert (example.intent, example.domain, example.source) == (
            None,
            "other",
            Source.out_of_scope,
        )

    def test_a_rewrite_replaces_the_text_and_takes_its_register(self):
        old = _held("ho-discharge_decision-05", "Propose ending the admission.")
        row = _row(old, edited_text="ok to discharge today?")
        _, [example], stats = _ingest().merge_heldout([row], [old], _LABELS)
        assert (example.text, example.text_register) == ("ok to discharge today?", "question")
        assert stats["rewritten"] == 1

    def test_a_rewrite_without_a_register_refuses_the_sheet(self):
        old = _held()
        problems, _, _ = _ingest().merge_heldout(
            [_row(old, edited_text="New words.")], [old], _LABELS
        )
        assert "give it a register" in problems[0]

    def test_a_re_run_sees_its_own_rewrite_and_changes_nothing(self):
        old = _held("ho-discharge_decision-05", "ok to discharge today?")
        row = _row(old, text="Propose ending the admission.", edited_text="ok to discharge today?")
        problems, [example], stats = _ingest().merge_heldout([row], [old], _LABELS)
        assert problems == [] and example.text == old.text and stats["rewritten"] == 1


class TestTheTrainingReview:
    @staticmethod
    def _train(n: int) -> list[IntentExample]:
        return [
            IntentExample(
                id=f"tr-grade_override-{i:04d}",
                text=f"Raise mark {i}",
                intent="grade_override",
                domain="education",
                source=Source.template,
                frame_id="grade_override.F01",
                register=Register.imperative,
            )
            for i in range(n)
        ]

    @staticmethod
    def _rows(train: list[IntentExample], wrong: int) -> list[dict[str, str]]:
        return [
            {
                "id": e.id,
                "text": e.text,
                "intent": e.intent or "",
                "frame_id": e.frame_id or "",
                "label_correct(Y/N)": "N" if i < wrong else "Y",
                "natural(Y/N)": "Y",
            }
            for i, e in enumerate(train)
        ]

    def test_ninety_five_percent_passes(self):
        train = self._train(20)
        assert _ingest().check_train_review(self._rows(train, 1), train) == ([], 19, 20)

    def test_below_ninety_five_percent_fails(self):
        train = self._train(20)
        problems, correct, _ = _ingest().check_train_review(self._rows(train, 2), train)
        assert correct == 18 and "below 95%" in problems[0]

    def test_a_row_that_differs_from_training_refuses_the_sheet(self):
        train = self._train(1)
        rows = self._rows(train, 0)
        rows[0]["text"] = "edited"
        problems, _, _ = _ingest().check_train_review(rows, train)
        assert problems == ["train review: tr-grade_override-0000 differs from the training set"]


class TestTheScholarSet:
    def test_every_intent_needs_exactly_two_sentences(self):
        rows = [
            {"#": "1", "intent": "grade_override", "domain": "education", "your_sentence": "x y"}
        ]
        problems, out = _ingest().build_scholar_set(rows, TaxonomyLoader())
        assert len(out) == 1 and out[0].id == "hs-grade_override-01"
        assert "scholar: grade_override has 1, expected 2" in problems

    @pytest.mark.parametrize(
        ("intent", "domain", "sentence", "message"),
        [
            ("grade_override", "healthcare", "x", "no healthcare intent"),
            ("not_an_intent", "education", "x", "no education intent"),
            ("grade_override", "education", "  ", "is empty"),
        ],
    )
    def test_a_bad_row_is_refused(self, intent, domain, sentence, message):
        rows = [{"#": "7", "intent": intent, "domain": domain, "your_sentence": sentence}]
        problems, out = _ingest().build_scholar_set(rows, TaxonomyLoader())
        assert out == [] and message in problems[0]
