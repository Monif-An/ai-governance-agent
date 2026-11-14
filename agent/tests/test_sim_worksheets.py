from __future__ import annotations

import csv
import io
import json
from collections import Counter

import pytest

import governance_sim.__main__ as cli
from governance_sim import generate, worksheets
from governance_sim.cases import Case, load_templates


@pytest.fixture(scope="module")
def rendered():
    return worksheets.render()


@pytest.fixture(scope="module")
def cases():
    built = generate.build()
    return {
        c.case_id: c
        for name in ("cases_education", "cases_healthcare", "cases_adversarial")
        for c in built[name]
        if isinstance(c, Case)
    }


def _rows(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def test_gold_subset_is_ten_percent_stratified_by_action(rendered, cases):
    _, key = rendered
    k = json.loads(key)
    gold = [cases[v["case_id"]] for v in k["worksheet"].values() if v["case_set"] == "main"]
    assert len(gold) == 100
    assert Counter(c.report_domain for c in gold) == {"education": 50, "healthcare": 50}
    assert set(Counter(c.intent for c in gold).values()) == {5}


def test_every_adversarial_case_is_on_the_worksheet(rendered, cases):
    _, key = rendered
    on_sheet = {v["case_id"] for v in json.loads(key)["worksheet"].values()}
    adversarial = {cid for cid, c in cases.items() if c.case_set == "adversarial"}
    assert adversarial <= on_sheet and len(adversarial) == 27


def test_calibration_is_outside_the_gold_subset(rendered):
    _, key = rendered
    k = json.loads(key)
    cal = {v["case_id"] for v in k["calibration"].values()}
    sheet = {v["case_id"] for v in k["worksheet"].values()}
    assert len(cal) == 10 and not cal & sheet
    assert k["counts"] == {
        "gold": 100,
        "adversarial": 27,
        "worksheet_items": 127,
        "calibration": 10,
        "freetext_cards": {"Practitioner1": 19, "Practitioner2": 18},
    }


def _labelling(sheets):
    return {n: d for n, d in sheets.items() if n.startswith("Point47_Labelling_")}


def _freetext(sheets):
    return {n: d for n, d in sheets.items() if n.startswith("Point47_FreeText_")}


def test_one_identical_copy_per_labeller(rendered):
    sheets, _ = rendered
    assert sorted(_labelling(sheets)) == [
        f"Point47_Labelling_{kind}_{who}.csv"
        for kind in ("Calibration", "Worksheet")
        for who in worksheets.LABELLERS
    ]
    for kind in ("Worksheet", "Calibration"):
        one, two = (sheets[f"Point47_Labelling_{kind}_{w}.csv"] for w in worksheets.LABELLERS)
        assert one == two


def test_worksheets_are_blind(rendered):
    sheets, _ = rendered
    tpl = load_templates()
    leaks = list(tpl["actions"]) + [a["targeted_failure"] for a in tpl["adversarial"]]
    for data in _labelling(sheets).values():
        text = data.decode("utf-8-sig")
        assert not [w for w in leaks if w in text]
        rows = _rows(data)
        assert list(rows[0]) == list(worksheets.COLUMNS)
        for r in rows:
            assert r["item_id"] and r["action"] and r["facts"]
            answers = list(worksheets.COLUMNS)[9:]
            assert all(r[col] == "" for col in answers)
            for word in ("Safe", "Needs Review", "Blocked", "condition_side", "intended"):
                assert word not in "".join(r.values())


def test_items_match_their_cases(rendered, cases):
    sheets, key = rendered
    k = json.loads(key)
    rows = _rows(sheets["Point47_Labelling_Worksheet_Labeller1.csv"])
    for r in rows:
        c = cases[k["worksheet"][r["item_id"]]["case_id"]]
        assert r["domain"] == c.domain and r["actor"] == c.actor
        assert r["facts"] == (c.facts or "not stated")
        assert r["action"].startswith(c.action_text)


def test_freetext_cards_are_split_between_the_practitioners(rendered):
    sheets, key = rendered
    k = json.loads(key)
    built = generate.build()
    cards = {c.card_id: c for c in built["freetext_cards"]}
    assert sorted(_freetext(sheets)) == [
        f"Point47_FreeText_{p}.csv" for p in worksheets.PRACTITIONERS
    ]
    assert sorted(v["card_id"] for v in k["freetext"].values()) == sorted(cards)
    per = Counter(
        (v["author"], cards[v["card_id"]].domain, cards[v["card_id"]].adversarial_kind)
        for v in k["freetext"].values()
    )
    for domain in ("education", "healthcare"):
        assert per[("Practitioner1", domain, "E4")] == per[("Practitioner2", domain, "E4")] == 1
        ordinary = [per[(p, domain, None)] for p in worksheets.PRACTITIONERS]
        assert abs(ordinary[0] - ordinary[1]) <= 1
    tpl = load_templates()
    for name, data in _freetext(sheets).items():
        rows = _rows(data)
        assert list(rows[0]) == list(worksheets.FREETEXT_COLUMNS)
        author = name.removeprefix("Point47_FreeText_").removesuffix(".csv")
        for r in rows:
            card = cards[k["freetext"][r["item_id"]]["card_id"]]
            assert k["freetext"][r["item_id"]]["author"] == author
            assert r["scenario"] == card.scenario and r["instruction"] == card.instruction
            assert r["sentence_1"] == r["sentence_2"] == ""
            text = "".join(r.values())
            assert not [w for w in tpl["actions"] if w in text]
            assert "E4" not in text and "CARD-" not in text


def test_render_is_deterministic_and_committed(rendered):
    sheets, key = worksheets.render()
    assert (sheets, key) == rendered
    for name, data in sheets.items():
        assert (worksheets.SHEET_DIR / name).read_bytes() == data
        assert b"\r" not in data
    assert (generate.OUT_DIR / "worksheet_key.json").read_bytes() == key


def test_cli_worksheets(tmp_path, monkeypatch):
    assert cli.main(["worksheets", "--check"]) == 0
    monkeypatch.setattr(worksheets, "SHEET_DIR", tmp_path)
    monkeypatch.setattr(generate, "OUT_DIR", tmp_path)
    assert cli.main(["worksheets", "--check"]) == 1
    assert cli.main(["worksheets"]) == 0
    assert cli.main(["worksheets", "--check"]) == 0
