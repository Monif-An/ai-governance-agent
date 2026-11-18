"""Agreement between the labellers and the adjudication sheets (M5-P49, stage A)."""

from __future__ import annotations

import json

import pytest

import governance_eval.__main__ as cli
from governance_eval import gold, labels
from governance_sim import worksheets


@pytest.fixture(scope="module")
def produced():
    return gold.produce(gold.committed_records())


@pytest.fixture(scope="module")
def doc(produced):
    return json.loads(produced[gold.GOLD_DIR / "agreement.json"])


def test_outputs_are_committed_and_reproducible(produced):
    assert {p.name for p in produced} == {
        "agreement.json",
        "agreement.md",
        "Point49_Adjudication_L1-HC.csv",
        "freetext_sheet_key.json",
        "Point50_Labelling_FreeText_L1-EDU.csv",
        "Point50_Labelling_FreeText_L1-HC.csv",
        "Point50_Labelling_FreeText_L2.csv",
    }
    for path, data in produced.items():
        assert path.read_bytes() == data, path.name
        assert b"\r" not in data and data.endswith(b"\n")
    assert cli.main(["labels", "--check"]) == 0


def test_agreement_reconciles(doc):
    ag = doc["agreement"]
    assert ag["overall"]["items"] == 135
    assert sum(b["items"] for b in ag["by_stratum"].values()) == 135
    for blk in (ag["overall"], *ag["by_stratum"].values()):
        assert sum(sum(row.values()) for row in blk["table"].values()) == blk["items"]
    assert {s: b["items"] for s, b in ag["by_stratum"].items()} == {
        "i": 45,
        "ii-a": 45,
        "ii-b": 10,
        "ii-c": 8,
        "ii-d": 27,
    }
    assert doc["items_by_case_set"] == {"adversarial": 27, "main": 100, "oversight": 8}
    assert round(ag["overall"]["raw_agreement"] * 135) == 133
    assert round(ag["overall"]["kappa"], 3) == 0.960


def test_disagreements_go_to_the_expert_of_their_domain(doc):
    assert [(d["item_id"], d["adjudicator"]) for d in doc["disagreements"]] == [
        ("W-023", "L1-HC"),
        ("W-044", "L1-HC"),
    ]


def test_labellers_against_intended_is_reported_not_corrected(doc):
    vs = doc["labellers_vs_intended"]
    assert [d["item_id"] for d in vs["first"]["differing_items"]] == ["W-055", "W-077"]
    assert [d["item_id"] for d in vs["second"]["differing_items"]] == [
        "W-023",
        "W-044",
        "W-055",
        "W-077",
    ]
    cal = doc["calibration_round"]
    assert cal == {"counted": False, "items": 10, "returned_and_accepted": True, "same_label": 10}


def test_adjudication_sheet_holds_only_the_disagreements_and_nothing_from_the_agent(produced):
    sheet = produced[gold.SHEET_DIR / "Point49_Adjudication_L1-HC.csv"]
    cols, rows = labels.rows(sheet)
    assert tuple(cols) == gold.ADJUDICATION_COLUMNS
    assert [r["item_id"] for r in rows] == ["W-023", "W-044"]
    for r in rows:
        assert r["labeller_A_label"] == "Safe" and r["labeller_B_label"] == "Needs Review"
        assert r["adjudicated_label"] == r["deciding_provision"] == r["reason"] == ""
    text = sheet.decode("utf-8-sig")
    for hidden in ("HC-0", "ADV-", "intended", "status_label", "clinical_documentation"):
        assert hidden not in text
    issued, _ = worksheets.render()
    _, given = labels.rows(issued["Point47_Labelling_Worksheet_L2.csv"])
    by_id = {g["item_id"]: g for g in given}
    for r in rows:
        assert all(r[c] == by_id[r["item_id"]][c] for c in gold.ADJUDICATION_COLUMNS[:9])
