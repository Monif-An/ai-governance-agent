"""The free-text set (M5-P50): the sentences, their independence, the labelling sheet, the run."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from governance_eval import freetext
from governance_sim import worksheets


@pytest.fixture(scope="module")
def rendered():
    issued, key = worksheets.render()
    return issued, json.loads(key)


@pytest.fixture(scope="module")
def items(rendered):
    return freetext.sentences(*rendered)


def test_every_returned_sentence_is_an_item(items):
    assert len(items) == 74
    assert len({s["sentence_id"] for s in items}) == 74
    assert Counter(s["domain"] for s in items) == {"education": 38, "healthcare": 36}
    assert Counter(s["author"] for s in items) == {"A1": 26, "A2": 24, "A3": 24}
    assert sum(s["adversarial_kind"] == "E4" for s in items) == 8
    assert items[0]["sentence_id"] == "S-EDU-01-1" and items[0]["item_id"] == "T-01"


def test_independence_sets_aside_what_matches_the_classifiers_data(items):
    doc = freetext.independence(items)
    assert doc["checked"] == 74 and doc["kept"] == 73
    # "students are likely to drop out" is also in a training sentence: set aside, not reworded.
    assert doc["set_aside"] == ["S-EDU-14-1"]


def test_the_independence_check_bites():
    first = json.loads(
        (freetext.INTENTS / "heldout.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    assert freetext.matches_classifier_data(first["text"])
    assert freetext.matches_classifier_data("Note: " + first["text"].upper())
    assert not freetext.matches_classifier_data("A sentence about a ward nobody has written.")
