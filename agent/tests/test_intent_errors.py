"""Tests for the P37 error-analysis sample (`reproducibility/intent_errors*.{json,csv}`).

The sample is recomputed once per module (five grouped-CV fits) and compared with
the committed files; the scholar's cause columns are never recomputed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

from src.intent_data import TRAIN_1_1_PATH, load_examples, load_seed

_ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "analyse_intent_errors_under_test", _ROOT / "scripts" / "analyse_intent_errors.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def recomputed(script: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    doc, rows = script.sample()
    return doc, rows


@pytest.fixture(scope="module")
def doc(script: Any) -> dict[str, Any]:
    return json.loads(script.RESULT_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def csv_rows(script: Any) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = script._read_csv(script.CSV_PATH)
    return rows


def test_committed_tallies_reproduce(
    doc: dict[str, Any], recomputed: tuple[dict[str, Any], list[dict[str, Any]]]
) -> None:
    assert {**doc, "causes": None} == {**recomputed[0], "causes": None}


def test_committed_csv_reproduces_bar_the_causes(
    script: Any, csv_rows: list[dict[str, str]], recomputed: tuple[dict[str, Any], list[Any]]
) -> None:
    mechanical = [{k: v for k, v in r.items() if k not in script.SCHOLAR_COLUMNS} for r in csv_rows]
    assert mechanical == script._as_text(recomputed[1])
    assert list(csv_rows[0]) == script.COLUMNS


def test_cv_errors_match_p35(doc: dict[str, Any]) -> None:
    threshold = json.loads((_ROOT / "reproducibility" / "intent_threshold.json").read_text("utf-8"))
    cv = doc["cv"]
    assert cv["n"] == threshold["cv"]["n"] == 6000
    assert cv["errors"] == round(cv["n"] * (1 - threshold["cv"]["accuracy"])) == 172
    assert sum(p["n"] for p in cv["pairs"]) == sum(cv["by_intent"].values()) == 172
    assert sum(r["errors"] for r in cv["by_register"].values()) == 172


def test_the_sample_is_the_planned_fifty(
    doc: dict[str, Any], csv_rows: list[dict[str, str]]
) -> None:
    assert doc["sample"]["by_source"] == {"heldout": 10, "scholar": 1, "cv": 39, "out_of_scope": 14}
    assert sum(doc["cv"]["quotas"].values()) == 39
    ids = [r["id"] for r in csv_rows]
    assert len(ids) == len(set(ids)) == 64
    assert [int(r["row"]) for r in csv_rows] == list(range(1, 65))
    assert doc["protocol"]["sample_seed"]["value"] == load_seed("intent_error_sample") == 38


def test_cv_rows_follow_the_quotas_and_are_errors(
    doc: dict[str, Any], csv_rows: list[dict[str, str]]
) -> None:
    cv = [r for r in csv_rows if r["source"] == "cv"]
    counts = Counter(r["true_intent"] for r in cv)
    assert {k: v for k, v in doc["cv"]["quotas"].items() if v} == dict(counts)
    train = {e.id: e for e in load_examples(TRAIN_1_1_PATH)}
    for r in cv:
        assert r["true_intent"] == train[r["id"]].intent != r["predicted_intent"]
    for r in csv_rows:
        if r["source"] in ("heldout", "scholar"):
            assert r["true_intent"] != r["predicted_intent"]


def test_committed_causes_are_the_csv_tally(
    script: Any,
    doc: dict[str, Any],
    csv_rows: list[dict[str, str]],
    recomputed: tuple[dict[str, Any], list[dict[str, Any]]],
) -> None:
    assert script.problems_in(csv_rows, recomputed[1]) == []
    assert doc["causes"] == script.tally(csv_rows)


def test_every_error_has_one_primary_cause(doc: dict[str, Any]) -> None:
    causes = doc["causes"]
    assert causes["n"] == 50 and causes["out_of_scope_notes"] == 14
    assert sum(causes["primary"]["all"].values()) == 50
    assert sum(causes["primary"]["test"].values()) == 11
    assert sum(causes["primary"]["cv"].values()) == 39
    assert sum(sum(c.values()) for c in causes["by_pair"].values()) == 50


def _filled(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    out = []
    for r in rows:
        text = {k: str(v) for k, v in r.items()}
        if r["source"] == "out_of_scope":
            text["note"] = "looks in scope"
        else:
            text["primary_cause"] = "C1"
        out.append(text)
    return out


def test_ingest_accepts_a_complete_review(
    script: Any, recomputed: tuple[dict[str, Any], list[dict[str, Any]]]
) -> None:
    assert script.problems_in(_filled(recomputed[1]), recomputed[1]) == []


@pytest.mark.parametrize(
    ("row", "column", "value", "message"),
    [
        (0, "primary_cause", "", "is not one of"),
        (0, "primary_cause", "C9", "is not one of"),
        (0, "secondary_cause", "C1", "another code"),
        (60, "primary_cause", "C1", "takes a note"),
        (60, "note", "", "needs a note"),
        (0, "text", "edited", "differ from the committed sample"),
        (0, "true_intent", "attendance_decision", "differ from the committed sample"),
    ],
)
def test_ingest_refuses_a_bad_review(
    script: Any,
    recomputed: tuple[dict[str, Any], list[dict[str, Any]]],
    row: int,
    column: str,
    value: str,
    message: str,
) -> None:
    filled = _filled(recomputed[1])
    filled[row][column] = value
    assert any(message in p for p in script.problems_in(filled, recomputed[1]))


def test_ingest_refuses_a_missing_row(
    script: Any, recomputed: tuple[dict[str, Any], list[dict[str, Any]]]
) -> None:
    assert script.problems_in(_filled(recomputed[1])[:-1], recomputed[1])


def test_unseen_words_are_absent_from_training(script: Any, csv_rows: list[dict[str, str]]) -> None:
    vocabulary = set().union(*(script._words(e.text) for e in load_examples(TRAIN_1_1_PATH)))
    for r in csv_rows:
        if r["source"] != "cv":
            assert not set(r["unseen_words"].split()) & vocabulary


def test_unnatural_frames_exist_in_the_grammar(script: Any) -> None:
    grammar = json.loads((_ROOT / "corpus" / "intents" / "grammar.json").read_text("utf-8"))
    ids = {f"{i}.{f['id']}" for i, spec in grammar["intents"].items() for f in spec["frames"]}
    assert script.UNNATURAL_FRAMES <= ids


def test_out_of_scope_rows_are_the_covered_residue(csv_rows: list[dict[str, str]]) -> None:
    oos = [r for r in csv_rows if r["source"] == "out_of_scope"]
    assert all(r["domain"] in ("education", "healthcare") for r in oos)
    assert all(float(r["confidence"]) >= 0.6 and not r["true_intent"] for r in oos)


def test_quotas_use_largest_remainders(script: Any) -> None:
    # exact shares 1.5, 0.9, 0.6 -> floors 1, 0, 0; the two largest remainders go to b, c
    assert script._quotas(Counter({"a": 5, "b": 3, "c": 2}), 3) == {"a": 1, "b": 1, "c": 1}
    assert script._quotas(Counter({"a": 8, "b": 2}), 5) == {"a": 4, "b": 1}
    assert sum(script._quotas(Counter({"a": 1, "b": 1, "c": 1}), 2).values()) == 2


def test_sample_refuses_once_causes_exist(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "review.csv"
    script._write_csv([{**dict.fromkeys(script.COLUMNS, ""), "primary_cause": "C1"}], path)
    monkeypatch.setattr(script, "CSV_PATH", path)
    assert script.main(["--sample"]) == 1
    assert "sampled once" in capsys.readouterr().out
