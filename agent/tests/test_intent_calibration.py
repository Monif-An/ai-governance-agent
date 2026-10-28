"""Tests for the 37A calibration figures and `reproducibility/intent_calibration.json`."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "plot_intent_calibration_under_test", _ROOT / "scripts" / "plot_intent_calibration.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def doc(script: Any) -> dict[str, Any]:
    return json.loads(script.RESULT_PATH.read_text(encoding="utf-8"))


def test_committed_numbers_reproduce(script: Any, doc: dict[str, Any]) -> None:
    assert script.numbers() == doc
    assert script.main(["--check"]) == 0


def test_bins_cover_every_prediction(doc: dict[str, Any]) -> None:
    assert doc["n"] == {"cv": 6000, "heldout": 200}
    assert doc["tau"] == 0.6


def test_ece_matches_a_hand_computation(script: Any) -> None:
    bins = [
        {"n": 3, "accuracy": 1.0, "mean_confidence": 0.9},
        {"n": 1, "accuracy": 0.0, "mean_confidence": 0.5},
        {"n": 0, "accuracy": None, "mean_confidence": None},
    ]
    assert script.ece(bins) == pytest.approx((3 * 0.1 + 1 * 0.5) / 4)


def test_confusion_numbers_match_the_held_out_score(doc: dict[str, Any]) -> None:
    confusion = doc["confusion"]
    assert confusion["n"] == 200 and confusion["cross_domain"] == 0
    assert sum(d["correct"] for d in confusion["by_domain"].values()) == 190
    assert {d: v["n"] for d, v in confusion["by_domain"].items()} == {
        "education": 100,
        "healthcare": 100,
    }


def test_figures_are_written(script: Any, tmp_path: Path) -> None:
    paths = script.plot(tmp_path)
    assert [p.name for p in paths] == script.numbers()["figures"]
    assert all(p.stat().st_size > 10_000 for p in paths)


def test_committed_figures_exist(script: Any, doc: dict[str, Any]) -> None:
    for name in doc["figures"]:
        assert (script.FIGURES_DIR / name).is_file()


def test_check_reports_drift(
    script: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "intent_calibration.json"
    path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(script, "RESULT_PATH", path)
    assert script.main(["--check"]) == 1
    assert "DRIFT" in capsys.readouterr().out
