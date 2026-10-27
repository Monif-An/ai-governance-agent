"""Tests for the committed candidate comparison, `reproducibility/intent_comparison.json` (M3b-P34).

The comparison, the adoption decision and the final model were committed before
the best candidate was scored on the held-out set; these tests keep the file
consistent with the rule that produced it.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from src.intent_model import BaselineConfig, ModelConfig

_ROOT = Path(__file__).parent.parent


def _script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "eval_intent_candidates_under_test", _ROOT / "scripts" / "eval_intent_candidates.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def script() -> Any:
    return _script()


@pytest.fixture(scope="module")
def doc(script: Any) -> dict[str, Any]:
    return json.loads(script.RESULT_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def baseline_doc(script: Any) -> dict[str, Any]:
    return json.loads(script.BASELINE_PATH.read_text(encoding="utf-8"))


def test_comparison_is_paired_on_the_p33_folds(
    doc: dict[str, Any], baseline_doc: dict[str, Any]
) -> None:
    assert doc["baseline"]["reproduces_p33"] is True
    assert doc["baseline"]["fold_macro_f1"] == baseline_doc["cv"]["fold_macro_f1"]
    assert doc["baseline"]["config"] == baseline_doc["selected"]
    assert doc["protocol"]["cv_seed"] == baseline_doc["protocol"]["cv_seed"]


def test_every_planned_candidate_was_scored(doc: dict[str, Any]) -> None:
    families = [c["family"] for c in doc["candidates"]]
    assert [families.count(f) for f in "ABCD"] == [3, 9, 3, 2]
    svm = [c["config"] for c in doc["candidates"] if c["family"] == "D"]
    best_bc = max(
        (c for c in doc["candidates"] if c["family"] in "BC"), key=lambda c: c["cv_macro_f1_mean"]
    )["config"]
    assert all({**s, "model": "lr", "c": best_bc["c"]} == best_bc for s in svm)


def test_challenger_is_the_best_candidate(script: Any, doc: dict[str, Any]) -> None:
    scored = [(ModelConfig(**c["config"]), c["cv_macro_f1_mean"]) for c in doc["candidates"]]
    assert script.best(scored).model_dump() == doc["challenger"]["config"]


def test_decision_follows_the_pre_registered_rule(script: Any, doc: dict[str, Any]) -> None:
    decision = script.decide(doc["baseline"]["fold_macro_f1"], doc["challenger"]["fold_macro_f1"])
    assert script._rounded(decision) == doc["decision"]
    final = doc["final_model"]
    if doc["decision"]["adopt"]:
        assert final["kind"] == "candidate"
        assert ModelConfig(**final["config"]).model_dump() == doc["challenger"]["config"]
    else:
        assert final["kind"] == "baseline"
        assert BaselineConfig(**final["config"]).model_dump() == doc["baseline"]["config"]


def test_adoption_needs_both_the_gain_and_the_wins(script: Any) -> None:
    base = [0.90, 0.90, 0.90, 0.90, 0.90]
    assert script.decide(base, [0.92, 0.92, 0.92, 0.92, 0.89])["adopt"] is True
    assert script.decide(base, [0.95, 0.95, 0.95, 0.89, 0.89])["adopt"] is False
    assert script.decide(base, [0.905, 0.905, 0.905, 0.905, 0.905])["adopt"] is False


def test_ties_go_to_the_simpler_candidate(script: Any) -> None:
    lr = ModelConfig(features="union", c=10.0)
    svm = ModelConfig(features="union", model="svm", c=0.1)
    word = ModelConfig(features="word", c=30.0)
    narrow = ModelConfig(features="char", char_min=3, char_max=5, c=1.0)
    wide = ModelConfig(features="char", char_min=2, char_max=5, c=1.0)
    assert script.best([(svm, 0.95), (lr, 0.95)]) == lr
    assert script.best([(lr, 0.95), (word, 0.95)]) == word
    assert script.best([(wide, 0.95), (narrow, 0.95)]) == narrow


def test_evaluate_refuses_a_second_scoring(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_comparison.json"
    path.write_text(json.dumps({"heldout": {"macro_f1": 0.5}}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "scored once" in capsys.readouterr().out


def test_evaluate_refuses_an_uncommitted_comparison(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_comparison.json"
    path.write_text(json.dumps({"heldout": None}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "commit the comparison first" in capsys.readouterr().out


def test_challenger_heldout_figures_reproduce_from_a_refit(
    script: Any, doc: dict[str, Any]
) -> None:
    recomputed = script.evaluate(doc)
    assert set(recomputed) == {"heldout", "scholar"}
    assert recomputed["heldout"] == doc["heldout"]
    assert recomputed["scholar"] == doc["scholar"]


def test_heldout_scoring_quotes_the_baseline_and_keeps_the_decision(
    doc: dict[str, Any], baseline_doc: dict[str, Any]
) -> None:
    assert doc["baseline"]["heldout_macro_f1"] == baseline_doc["heldout"]["macro_f1"]
    assert doc["heldout"]["n"] == 200 and doc["scholar"]["n"] == 40
    assert doc["final_model"]["kind"] == ("candidate" if doc["decision"]["adopt"] else "baseline")
