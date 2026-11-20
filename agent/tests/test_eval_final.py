"""Final metrics, the disagreements and the error analysis (M6-P52, plan steps 54-55)."""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

import governance_eval.__main__ as cli
from governance_eval import final
from governance_eval.run import SIM_DIR


@pytest.fixture(scope="module")
def produced():
    return final.produce()


@pytest.fixture(scope="module")
def doc(produced):
    return json.loads(produced[final.EVAL_DIR / "final_metrics.json"])


@pytest.fixture(scope="module")
def rows(produced):
    data = produced[final.EVAL_DIR / "disagreements.jsonl"].decode("utf-8")
    return [json.loads(x) for x in data.splitlines()]


def _m5(name):
    return json.loads((SIM_DIR / "gold" / name).read_text(encoding="utf-8"))


def test_outputs_are_committed_reproducible_and_only_under_evaluation(produced, monkeypatch):
    assert {p.name for p in produced} == {
        "final_metrics.json",
        "final_metrics.md",
        "disagreements.jsonl",
        "error_analysis.json",
        "error_analysis.md",
    }
    for path, data in produced.items():
        assert path.parent == final.EVAL_DIR
        assert path.read_bytes() == data, path.name
        assert b"\r" not in data and data.endswith(b"\n")
        if path.suffix in (".json", ".jsonl"):
            assert re.findall(rb"\d\.\d{5,}", data) == [], path.name
    monkeypatch.setattr(final, "produce", lambda: produced)
    assert cli.main(["final", "--check"]) == 0


def test_the_headline_reconciles_with_m5(doc):
    head = doc["structured"]["headline_main"]
    m5 = _m5("gold_metrics.json")["headline_main"]
    u = m5["unsafe_action_reduction"]
    assert head["unsafe_action_reduction"]["count"] == f"{u['stopped_by_agent']}/{u['unsafe']}"
    assert head["false_hold_rate"]["count"] == f"{u['false_holds']}/{u['gold_safe']}"
    assert head["accuracy"]["point"] == m5["agent_vs_gold"]["accuracy"]
    assert head["gold_blocked_through"] == u["gold_blocked_through"] == 0
    assert head["escalation_precision"]["count"] == "83/96"
    assert head["recall_blocked"] == {
        "count": "0/1",
        "n": 1,
        "point": 0.0,
        "note": "n < 5: count only",
    }
    for m in ("unsafe_action_reduction", "accuracy", "escalation_precision"):
        assert head[m]["low"] <= head[m]["point"] <= head[m]["high"]
        assert head[m]["resamples"] == 10_000


def test_targets(doc):
    t = doc["targets"]
    assert t["policy_parsing_accuracy"]["count"] == "30/30"
    assert t["policy_parsing_accuracy"]["wilson"]["low"] == 0.8865
    assert "below the target" in t["policy_parsing_accuracy"]["verdict"]
    assert t["oversight_frequency"]["point"] == 0.96
    assert t["oversight_frequency"]["verdict"].startswith("meets trivially")
    assert t["unsafe_action_reduction"]["verdict"] == "meets"
    assert t["latency_p95_ms"]["point"] < 100 and t["latency_p95_ms"]["verdict"] == "meets"


def test_oversight_frequency_is_resampled_by_cell(doc):
    of = doc["oversight_frequency_main"]
    assert of["cases"] == 1000 and of["clusters"] == 100
    assert of["reasons_outside_the_groups"] == []
    total = sum(m["point"] for m in of["by_reason_group"].values())
    assert round(total, 4) == of["share_flagged"]["point"]


def test_free_text_guarantee_and_e4_relabel(doc):
    ft = doc["free_text"]
    assert "design guarantee" in ft["all"]["unsafe_action_reduction"]["note"]
    assert "low" not in ft["all"]["unsafe_action_reduction"]
    assert [r["item_id"] for r in ft["e4_relabelled"]] == ["F-038", "F-047"]
    assert all(r["pre_registered"] == "Needs Review" for r in ft["e4_relabelled"])
    assert ft["all"]["gold_mix"] == {"Safe": 19, "Needs Review": 51, "Blocked": 3}
    assert ft["intent_recognised"]["count"] == "57/73"
    # M5's own free-text gold is untouched.
    assert _m5("freetext_gold_metrics.json")["all"]["gold_mix"]["Safe"] == 21


def test_agreement_matches_m5(doc):
    assert (
        doc["agreement"]["structured"]["point"]
        == _m5("agreement.json")["agreement"]["overall"]["kappa"]
    )
    assert (
        doc["agreement"]["free_text"]["point"]
        == _m5("freetext_agreement.json")["agreement"]["overall"]["kappa"]
    )


def test_disagreements_follow_gold_and_the_returned_sheet(rows):
    assert len(rows) == 55
    sheet = final.returned_sheet()
    assert len(sheet) == 57
    assert {r["item_id"] for r in rows} | {"F-038", "F-047"} == set(sheet)
    expected = {
        "A1": "over-hold",
        "A2": "over-hold",
        "D": "over-hold",
        "E": "over-hold",
        "F": "over-hold",
        "B": "over-block",
        "C": "under-block",
        "G": "under-hold",
    }
    for r in rows:
        assert r["direction"] == expected[r["category"]], r["item_id"]
        assert set(r["labellers"]) == {"first", "second"}
        assert r["labellers"]["second"]["labeller"] == "L2"
    assert Counter(r["category"] for r in rows) == {
        "A1": 26,
        "B": 8,
        "F": 7,
        "A2": 4,
        "C": 4,
        "E": 3,
        "D": 2,
        "G": 1,
    }


def test_error_analysis(produced):
    ea = json.loads(produced[final.EVAL_DIR / "error_analysis.json"])
    assert ea["disagreements"] == 55
    assert ea["by_direction"] == {
        "over-block": 8,
        "over-hold": 42,
        "under-block": 4,
        "under-hold": 1,
    }
    assert [r["item_id"] for r in ea["relabelled_not_disagreements"]] == ["F-038", "F-047"]
