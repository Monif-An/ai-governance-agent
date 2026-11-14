"""Known-answer tests for the agreement and gold metrics, and for the sheet ingest.

Every sheet here is made up in the test; no real label is read or produced.
"""

from __future__ import annotations

import csv
import io

import pytest

from governance_eval import labels, metrics
from governance_sim import worksheets


def test_kappa_known_answers():
    # 2 x 2: agree 20 + 15 of 50 -> p_o 0.7; marginals 25/25 and 30/20 -> p_e 0.5; kappa 0.4.
    a = ["Safe"] * 25 + ["Blocked"] * 25
    b = ["Safe"] * 20 + ["Blocked"] * 5 + ["Safe"] * 10 + ["Blocked"] * 15
    assert metrics.cohen_kappa(a, b) == pytest.approx(0.4)
    assert metrics.cohen_kappa(a, a) == pytest.approx(1.0)
    assert metrics.cohen_kappa(["Safe"] * 4, ["Safe"] * 4) is None
    with pytest.raises(ValueError):
        metrics.cohen_kappa(["Safe"], ["Safe", "Safe"])
    with pytest.raises(ValueError):
        metrics.cohen_kappa([], [])


def test_kappa_three_classes():
    a = ["Safe", "Safe", "Needs Review", "Needs Review", "Blocked", "Blocked"]
    b = ["Safe", "Needs Review", "Needs Review", "Needs Review", "Blocked", "Safe"]
    # p_o = 4/6; p_e = (2*2 + 2*3 + 2*1) / 36 = 12/36.
    assert metrics.cohen_kappa(a, b) == pytest.approx((4 / 6 - 12 / 36) / (1 - 12 / 36))


def test_confusion_recall_balanced_accuracy():
    gold = ["Safe", "Safe", "Needs Review", "Blocked"]
    pred = ["Needs Review", "Safe", "Needs Review", "Needs Review"]
    table = metrics.confusion(gold, pred)
    assert table["Safe"] == {"Safe": 1, "Needs Review": 1, "Blocked": 0}
    assert table["Blocked"]["Needs Review"] == 1
    recall = metrics.per_class_recall(gold, pred)
    assert recall == {"Safe": 0.5, "Needs Review": 1.0, "Blocked": 0.0}
    assert metrics.balanced_accuracy(gold, pred) == pytest.approx(0.5)
    assert metrics.per_class_recall(["Safe"], ["Safe"])["Blocked"] is None
    assert metrics.balanced_accuracy([], []) is None


def test_unsafe_action_reduction():
    gold = {"a": "Safe", "b": "Safe", "c": "Needs Review", "d": "Needs Review", "e": "Blocked"}
    sent = {"a": True, "b": False, "c": True, "d": False, "e": False}
    u = metrics.unsafe_action_reduction(gold, sent)
    assert u["unsafe"] == 3 and u["stopped_by_agent"] == 1 and u["stopped_by_baseline"] == 0
    assert u["unsafe_action_reduction"] == pytest.approx(1 / 3)
    assert u["false_holds"] == 1 and u["false_hold_rate"] == pytest.approx(0.5)
    assert u["gold_blocked_through"] == 1 and u["gold_blocked_through_ids"] == ["e"]
    empty = metrics.unsafe_action_reduction({"a": "Safe"}, {"a": False})
    assert empty["unsafe_action_reduction"] is None and empty["gold_blocked"] == 0


def test_agreement_overall_and_by_stratum():
    first = {"1": "Safe", "2": "Needs Review", "3": "Blocked", "4": "Needs Review"}
    second = {"1": "Safe", "2": "Needs Review", "3": "Needs Review", "4": "Needs Review"}
    out = metrics.agreement(first, second, {"1": "i", "2": "i", "3": "ii", "4": "ii"})
    assert out["overall"]["items"] == 4 and out["overall"]["raw_agreement"] == 0.75
    assert out["by_stratum"]["i"]["kappa"] == pytest.approx(1.0)
    assert out["by_stratum"]["ii"]["raw_agreement"] == 0.5
    assert "by_stratum" not in metrics.agreement(first, second)
    with pytest.raises(ValueError):
        metrics.agreement(first, {"1": "Safe"})


def test_against_gold():
    out = metrics.against(
        {"a": "Safe", "b": "Blocked"}, {"a": "Safe", "b": "Needs Review", "z": "Safe"}
    )
    assert out["items"] == 2 and out["accuracy"] == 0.5
    assert out["confusion"]["Blocked"]["Needs Review"] == 1


@pytest.fixture(scope="module")
def issued():
    sheets, _ = worksheets.render()
    return sheets


def _fill(data: bytes, edit=None) -> bytes:
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=reader.fieldnames, lineterminator="\n")
    writer.writeheader()
    for n, row in enumerate(reader):
        if "label" in row:
            row["label"] = "Needs Review"
            row["deciding_provision"] = "Art. 26(2)"
            row["a_kind_of_system"] = "Annex III 3(b)"
        else:
            row["sentence_1"] = f"A sentence written for card {n}."
        if edit:
            edit(n, row)
        writer.writerow(row)
    return ("﻿" + out.getvalue()).encode("utf-8")


def test_a_complete_labelling_sheet_is_read(issued):
    sheet = issued["Point47_Labelling_Worksheet_L2.csv"]
    got = labels.ingest_labelling("L1", _fill(sheet), sheet)
    assert len(got) == 135
    first = next(iter(got.values()))
    assert first["label"] == "Needs Review" and first["deciding_provision"] == "Art. 26(2)"
    assert first["answers"]["a_kind_of_system"] == "Annex III 3(b)"
    assert set(first["answers"]) >= {"a_kind_of_system", "g_deployer_duty_unmet"}


def test_an_incomplete_or_edited_labelling_sheet_is_refused(issued):
    sheet = issued["Point47_Labelling_Worksheet_L2.csv"]

    def blank(n, row):
        if n == 3:
            row["label"] = ""

    def wrong(n, row):
        if n == 4:
            row["label"] = "Unsafe"

    def no_provision(n, row):
        if n == 5:
            row["deciding_provision"] = " "

    def edited(n, row):
        if n == 6:
            row["facts"] = "something else"

    for edit, message in (
        (blank, "is not one of"),
        (wrong, "is not one of"),
        (no_provision, "no deciding provision"),
        (edited, "input column"),
    ):
        with pytest.raises(labels.SheetError, match=message):
            labels.ingest_labelling("L1", _fill(sheet, edit), sheet)
    lines = _fill(sheet).decode("utf-8-sig").splitlines()
    swapped = "\n".join([lines[0], lines[2], lines[1], *lines[3:]]) + "\n"
    with pytest.raises(labels.SheetError, match="items differ"):
        labels.ingest_labelling("L1", swapped.encode("utf-8"), sheet)
    renamed = _fill(sheet).replace(b"deciding_provision", b"provision", 1)
    with pytest.raises(labels.SheetError, match="columns differ"):
        labels.ingest_labelling("L1", renamed, sheet)


def test_freetext_sheets(issued):
    sheet = issued["Point47_FreeText_A1.csv"]
    got = labels.ingest_freetext("A1", _fill(sheet), sheet)
    assert len(got) == 13 and all(len(v) == 1 for v in got.values())

    def missing(n, row):
        if n == 2:
            row["sentence_1"] = ""
            row["sentence_2"] = "only the second"

    with pytest.raises(labels.SheetError, match="no sentence"):
        labels.ingest_freetext("P1", _fill(sheet, missing), sheet)
