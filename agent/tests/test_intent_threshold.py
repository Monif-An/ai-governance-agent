"""Tests for the committed confidence threshold, `reproducibility/intent_threshold.json` (M3b-P35).

τ was chosen from grouped-CV confidences and committed before any test set was
scored; these tests keep the file, the rule and the AgentConfig default together.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from src.config import AgentConfig
from src.intent_data import load_seed

_ROOT = Path(__file__).parent.parent


def _script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "eval_intent_threshold_under_test", _ROOT / "scripts" / "eval_intent_threshold.py"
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


def test_agent_config_default_is_the_committed_tau(doc: dict[str, Any]) -> None:
    assert AgentConfig().confidence_threshold == doc["cv"]["tau"]


def test_tau_follows_the_pre_registered_rule(script: Any, doc: dict[str, Any]) -> None:
    assert doc["rule"]["selective_target"] == 0.99
    assert doc["rule"]["spec_default_floor"] == 0.60
    assert [p["tau"] for p in doc["cv"]["curve"]] == script.GRID
    tau, data = script.choose_tau(doc["cv"]["curve"])
    assert (tau, data) == (doc["cv"]["tau"], doc["cv"]["tau_from_data"])


def test_tau_is_computed_on_the_final_model_and_the_p34_folds(
    script: Any, doc: dict[str, Any]
) -> None:
    comparison = json.loads(script.COMPARISON_PATH.read_text(encoding="utf-8"))
    assert doc["final_model"] == comparison["final_model"]
    assert doc["reproduces_p34"] is True
    assert doc["protocol"]["cv_seed"]["value"] == load_seed("intent_cv")
    assert doc["cv"]["n"] == 6000


def _point(tau: float, accuracy: float | None) -> dict[str, Any]:
    return {"tau": tau, "selective_accuracy": accuracy}


def test_rule_floors_at_the_spec_default_and_falls_back(script: Any) -> None:
    assert script.choose_tau([_point(0.4, 0.995), _point(0.6, 0.999)]) == (0.6, 0.4)
    assert script.choose_tau([_point(0.6, 0.98), _point(0.75, 0.99)]) == (0.75, 0.75)
    assert script.choose_tau([_point(0.6, 0.98), _point(0.95, None)]) == (0.95, None)


def test_curve_is_monotone_in_coverage(doc: dict[str, Any]) -> None:
    coverage = [p["coverage"] for p in doc["cv"]["curve"]]
    assert coverage == sorted(coverage, reverse=True)
    assert sum(b["n"] for b in doc["cv"]["reliability"]) == 6000


def test_evaluate_refuses_a_second_scoring(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_threshold.json"
    path.write_text(json.dumps({"heldout": {"n": 200}}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "scored once" in capsys.readouterr().out


def test_evaluate_refuses_an_uncommitted_tau(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_threshold.json"
    path.write_text(json.dumps({"heldout": None}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--evaluate"]) == 1
    assert "commit tau first" in capsys.readouterr().out


def test_test_set_figures_reproduce_from_a_refit(script: Any, doc: dict[str, Any]) -> None:
    recomputed = script.evaluate(doc)
    assert set(recomputed) == {"heldout", "scholar", "out_of_scope"}
    for key in recomputed:
        assert recomputed[key] == doc[key]


def test_reporting_kept_tau_and_covers_every_test_sentence(doc: dict[str, Any]) -> None:
    assert doc["heldout"]["at_tau"]["tau"] == doc["cv"]["tau"]
    assert (doc["heldout"]["n"], doc["scholar"]["n"], doc["out_of_scope"]["n"]) == (200, 40, 40)
    oos = doc["out_of_scope"]
    assert oos["below_tau"] == sum(i["confidence"] < doc["cv"]["tau"] for i in oos["items"])
    assert sum(d["n"] for d in oos["by_domain"].values()) == 40
