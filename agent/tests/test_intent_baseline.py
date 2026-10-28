"""Tests for the committed baseline results, `reproducibility/intent_baseline.json` (M3b-P33).

The target and the selection were committed before the held-out set was scored;
these tests keep the file consistent with the script that wrote it.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

from src.intent_data import TRAIN_1_1_PATH, load_seed
from src.intent_model import BaselineConfig
from src.taxonomy import TaxonomyLoader

_ROOT = Path(__file__).parent.parent


def _script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "eval_intent_baseline_under_test", _ROOT / "scripts" / "eval_intent_baseline.py"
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


def test_target_is_the_pre_registered_one(doc: dict[str, Any]) -> None:
    assert doc["target"]["heldout_macro_f1_min"] == 0.80
    assert doc["target"]["heldout_per_intent_f1_min"] == 0.60


def test_selection_follows_the_rule_over_the_grid(script: Any, doc: dict[str, Any]) -> None:
    assert len(doc["grid"]) == 16
    scored = [
        (
            BaselineConfig(tokenizer=g["tokenizer"], ngram_max=g["ngram_max"], c=g["c"]),
            g["cv_macro_f1_mean"],
        )
        for g in doc["grid"]
    ]
    assert script.choose(scored).model_dump() == doc["selected"]


def test_results_name_the_data_and_seeds_they_came_from(doc: dict[str, Any]) -> None:
    assert doc["data"]["train_sha256"] == hashlib.sha256(TRAIN_1_1_PATH.read_bytes()).hexdigest()
    assert doc["protocol"]["cv_seed"]["value"] == load_seed("intent_cv")
    assert doc["protocol"]["bootstrap_seed"]["value"] == load_seed("intent_bootstrap")
    assert doc["labels"] == TaxonomyLoader().labels()


def test_grouped_cv_is_reported_beside_the_leaky_split(doc: dict[str, Any]) -> None:
    cv = doc["cv"]
    assert len(cv["fold_macro_f1"]) == 5
    assert cv["ungrouped_macro_f1_mean"] > cv["macro_f1_mean"]
    assert sum(m["support"] for m in cv["per_intent"].values()) == 6000


def _cfg(tokenizer: str, ngram_max: int, c: float) -> BaselineConfig:
    return BaselineConfig(tokenizer=tokenizer, ngram_max=ngram_max, c=c)


def test_spacy_must_beat_sklearn_by_the_margin(script: Any) -> None:
    sk, sp = _cfg("sklearn", 1, 1.0), _cfg("spacy", 1, 1.0)
    assert script.choose([(sk, 0.90), (sp, 0.905)]) == sk
    assert script.choose([(sk, 0.90), (sp, 0.91)]) == sp


def test_ties_go_to_the_simpler_config(script: Any) -> None:
    a, b, c = _cfg("sklearn", 1, 3.0), _cfg("sklearn", 2, 1.0), _cfg("sklearn", 1, 1.0)
    assert script.choose([(a, 0.9), (b, 0.9), (c, 0.9), (_cfg("spacy", 1, 1.0), 0.5)]) == c


def test_evaluate_refuses_a_second_scoring(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_baseline.json"
    path.write_text(json.dumps({"heldout": {"macro_f1": 0.5}}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "scored once" in capsys.readouterr().out


def test_evaluate_refuses_an_uncommitted_selection(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_baseline.json"
    path.write_text(json.dumps({"heldout": None}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "commit the selection first" in capsys.readouterr().out


def test_diff_names_every_drifted_value(script: Any) -> None:
    assert script._diff({"a": {"b": 1}}, {"a": {"b": 1}}) == []
    assert script._diff({"a": {"b": 1}}, {"a": {"b": 2}, "c": 3}) == [
        ".a.b: committed 1 != recomputed 2",
        ".c: committed None != recomputed 3",
    ]


def test_heldout_figures_reproduce_from_a_refit(script: Any, doc: dict[str, Any]) -> None:
    recomputed = script.evaluate(doc)
    assert recomputed["heldout"] == doc["heldout"]
    assert recomputed["scholar"] == doc["scholar"]


def test_heldout_verdict_matches_the_target(doc: dict[str, Any]) -> None:
    heldout, target = doc["heldout"], doc["target"]
    assert heldout["n"] == 200 and doc["scholar"]["n"] == 40
    below = [
        k for k, m in heldout["per_intent"].items() if m["f1"] < target["heldout_per_intent_f1_min"]
    ]
    passed = heldout["macro_f1"] >= target["heldout_macro_f1_min"] and not below
    assert heldout["verdict"] == ("PASS" if passed else "FAIL")
    assert heldout["intents_below_floor"] == below
    assert len(heldout["errors"]) == round(200 * (1 - heldout["accuracy"]))
