"""The M5 figures (M5-P51): the numbers behind them agree with the committed tables."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "plot_simulation_under_test", _ROOT / "scripts" / "plot_simulation.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def doc(script: Any) -> dict[str, Any]:
    return json.loads(script.RESULT_PATH.read_text(encoding="utf-8"))


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def test_committed_numbers_are_recomputed_exactly(script, doc):
    assert script.numbers() == doc
    assert script.main(["--check"]) == 0
    for name in doc["figures"]:
        assert (script.FIGURES_DIR / name).is_file(), name


def test_confusion_matches_the_gold_metrics(script, doc):
    gm = _load(script.GOLD / "gold_metrics.json")["headline_main"]["agent_vs_gold"]["confusion"]
    cm = doc["agent_vs_gold_confusion"]
    labels = cm["labels"]
    assert cm["all"]["matrix"] == [[gm[g][a] for a in labels] for g in labels]
    assert cm["all"]["n"] == 100
    for r in range(3):
        for c in range(3):
            assert (
                cm["education"]["matrix"][r][c] + cm["healthcare"]["matrix"][r][c]
                == cm["all"]["matrix"][r][c]
            )


def test_unsafe_actions_match_the_gold_metrics(script, doc):
    for key, path, block in (
        ("structured_main", "gold_metrics.json", "headline_main"),
        ("free_text", "freetext_gold_metrics.json", "all"),
    ):
        u = _load(script.GOLD / path)[block]["unsafe_action_reduction"]
        f = doc["unsafe_actions"][key]
        assert f["baseline"] == {"unsafe_executed": u["unsafe"], "false_holds": 0}
        assert f["agent"]["unsafe_executed"] == u["unsafe"] - u["stopped_by_agent"]
        assert f["agent"]["false_holds"] == u["false_holds"]
    assert doc["unsafe_actions"]["structured_main"]["agent"] == {
        "unsafe_executed": 1,
        "false_holds": 13,
    }


def test_oversight_and_agreement_match_their_reports(script, doc):
    main = _load(script.RUN / "oversight.json")["overall"]["main"]
    of = doc["oversight_frequency"]
    assert sum(of["by_reason"].values()) == of["sent_to_human"] == main["sent_to_human"] == 960
    assert of["sent_to_human"] + of["not_sent"] == of["cases"] == 1000
    la = doc["labeller_agreement"]
    assert la["structured"]["overall"] == {"items": 135, "kappa": 0.9604}
    assert la["free_text"] == {"items": 73, "kappa": 0.9397}
    assert sum(v["items"] for k, v in la["structured"].items() if k != "overall") == 135
