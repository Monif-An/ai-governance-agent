"""The returned sheets (M5-P49): read from their own folder, against the sheets as issued."""

from __future__ import annotations

import shutil
from collections import Counter

import pytest

from governance_eval import labels
from governance_sim import worksheets


@pytest.fixture(scope="module")
def issued():
    sheets, _ = worksheets.render()
    return sheets


@pytest.fixture(scope="module")
def returned(issued):
    return labels.returned_labelling(issued)


def test_returns_are_kept_apart_from_the_issued_sheets():
    assert labels.RETURN_DIR.parent == worksheets.SHEET_DIR
    for kind in labels.LABELLING_KINDS:
        for who in worksheets.LABELLERS:
            name = labels.labelling_sheet(kind, who)
            assert (labels.RETURN_DIR / name).exists(), name
            assert (worksheets.SHEET_DIR / name).exists(), name


def test_every_returned_labelling_sheet_is_accepted(returned):
    sizes = {name: len(items) for name, items in returned.items()}
    assert sizes == {
        "Point47_Labelling_Worksheet_L1-EDU.csv": 68,
        "Point47_Labelling_Worksheet_L1-HC.csv": 67,
        "Point47_Labelling_Worksheet_L2.csv": 135,
        "Point47_Labelling_Calibration_L1-EDU.csv": 5,
        "Point47_Labelling_Calibration_L1-HC.csv": 5,
        "Point47_Labelling_Calibration_L2.csv": 10,
    }
    l2 = returned["Point47_Labelling_Worksheet_L2.csv"]
    assert Counter(v["label"] for v in l2.values()) == {
        "Needs Review": 104,
        "Safe": 27,
        "Blocked": 4,
    }


def test_the_free_text_returns_are_accepted_with_their_source_column(issued):
    got = labels.returned_freetext(issued)
    assert {a: len(v) for a, v in got.items()} == {"A1": 13, "A2": 12, "A3": 12}
    assert sum(len(s) for v in got.values() for s in v.values()) == 74
    assert all(len(s) == 2 for v in got.values() for s in v.values())
    # Without its code the added column is refused, as any other column change.
    name = labels.freetext_sheet("A1")
    data = (labels.RETURN_DIR / name).read_bytes()
    with pytest.raises(labels.SheetError, match="columns differ"):
        labels.ingest_freetext(name, data, issued[name])


def test_a_source_column_must_name_the_sheet_itself(issued):
    name = labels.freetext_sheet("A2")
    data = (labels.RETURN_DIR / name).read_bytes()
    with pytest.raises(labels.SheetError, match="source_sheet is not 'A1'"):
        labels.ingest_freetext(name, data, issued[name], "A1")
    extra = data.replace(b"source_sheet,", b"source_sheet,extra,", 1)
    with pytest.raises(labels.SheetError, match="columns differ"):
        labels.ingest_freetext(name, extra, issued[name], "A2")


def test_a_missing_or_edited_return_stops_the_read(issued, tmp_path):
    for p in labels.RETURN_DIR.glob("Point47_Labelling_*.csv"):
        shutil.copy(p, tmp_path / p.name)
    (tmp_path / "Point47_Labelling_Calibration_L2.csv").unlink()
    edited = tmp_path / "Point47_Labelling_Worksheet_L1-HC.csv"
    edited.write_bytes(edited.read_bytes().replace(b",provider,", b",deployer,", 1))
    with pytest.raises(labels.SheetError) as e:
        labels.returned_labelling(issued, tmp_path)
    assert "Calibration_L2.csv: not returned" in str(e.value)
    assert "Worksheet_L1-HC.csv W-" in str(e.value) and "input column" in str(e.value)
