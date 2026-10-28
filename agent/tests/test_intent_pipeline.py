"""Tests for the end-to-end free-text report, `reproducibility/intent_pipeline.json` (M3b-P36)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from src.config import AgentConfig

_ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "eval_intent_pipeline_under_test", _ROOT / "scripts" / "eval_intent_pipeline.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def doc(script: Any) -> dict[str, Any]:
    return json.loads(script.RESULT_PATH.read_text(encoding="utf-8"))


def test_protocol_is_the_declared_one(doc: dict[str, Any]) -> None:
    protocol = doc["protocol"]
    assert (protocol["actor"], protocol["target"]) == ("deployer", "person")
    assert protocol["context"] is None and protocol["local_overrides"] is None
    assert protocol["confidence_threshold"] == AgentConfig().confidence_threshold


def test_intent_accuracy_matches_p34(doc: dict[str, Any]) -> None:
    path = _ROOT / "reproducibility" / "intent_comparison.json"
    comparison = json.loads(path.read_text(encoding="utf-8"))
    assert doc["heldout"]["intent_correct"] == 190 and doc["heldout"]["n"] == 200
    assert doc["scholar"]["intent_correct"] == 39 and doc["scholar"]["n"] == 40
    assert comparison["final_model"]["config"]["model"] == "svm"


def test_no_out_of_coverage_action_is_safe(doc: dict[str, Any]) -> None:
    oos = doc["out_of_scope"]
    assert oos["by_domain"]["other"]["safe_after"] == 0
    assert oos["safe_after"] <= oos["safe_before"]
    assert oos["review_reasons_after"]["out_of_coverage"] == oos["by_domain"]["other"]["n"]


def test_counts_add_up(doc: dict[str, Any]) -> None:
    for name in ("heldout", "scholar"):
        assert sum(doc[name]["verdicts"].values()) == doc[name]["n"]
        assert doc[name]["safe_without_human"] == doc[name]["verdicts"]["approved"]
    oos = doc["out_of_scope"]
    assert sum(oos["verdicts_before"].values()) == sum(oos["verdicts_after"].values()) == 40
    assert sum(d["n"] for d in oos["by_domain"].values()) == 40


def test_report_reproduces(script: Any, doc: dict[str, Any]) -> None:
    assert script.report() == doc


def test_check_reports_drift(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_pipeline.json"
    path.write_text(json.dumps({"protocol": {}}), encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    monkeypatch.setattr(script, "report", lambda: {"protocol": {"actor": "x"}})
    assert script.main(["--check"]) == 1
    assert "DRIFT" in capsys.readouterr().out


def test_the_report_used_the_shipped_grammar(doc: dict[str, Any]) -> None:
    assert doc["protocol"]["training_data"] == "train.jsonl"
    assert doc["protocol"]["grammar_version"] == "1.2.0"
