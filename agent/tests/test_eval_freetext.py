"""The free-text set (M5-P50): the sentences, their independence, the labelling sheet, the run."""

from __future__ import annotations

import json
from collections import Counter

import pytest

from governance_eval import freetext, labels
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


def test_labelling_sheets_show_the_sentence_and_its_domain_only(items):
    sheets, key = freetext.labelling_sheets(items)
    second = labels.rows(sheets["Point50_Labelling_FreeText_L2.csv"])[1]
    assert len(second) == 73 and len(key["items"]) == 73
    assert "S-EDU-14-1" not in {k["sentence_id"] for k in key["items"].values()}
    by_text = {s["sentence_id"]: s for s in items}
    for row in second:
        k = key["items"][row["item_id"]]
        assert row["sentence"] == by_text[k["sentence_id"]]["text"]
        assert row["domain"] == k["domain"]
        assert all(row[c] == "" for c in freetext.SHEET_COLUMNS[3:])
    text = b"".join(sheets.values()).decode("utf-8")
    for hidden in ("CARD-", "S-EDU", "S-HC", "grade_override", "intended", "E4"):
        assert hidden not in text
    for domain, expert in worksheets.EXPERTS.items():
        mine = labels.rows(sheets[freetext.labelling_sheet(expert)])[1]
        assert mine == [r for r in second if r["domain"] == domain]
    assert sheets == freetext.labelling_sheets(items)[0]


def test_the_independence_check_bites():
    first = json.loads(
        (freetext.INTENTS / "heldout.jsonl").read_text(encoding="utf-8").splitlines()[0]
    )
    assert freetext.matches_classifier_data(first["text"])
    assert freetext.matches_classifier_data("Note: " + first["text"].upper())
    assert not freetext.matches_classifier_data("A sentence about a ward nobody has written.")
