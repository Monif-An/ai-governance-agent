"""RQ1's rounds and the tools table are generated, not typed (M6-P56)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(
        f"{name}_under_test", _AGENT / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def rq1() -> Any:
    return _load("thesis_rq1")


def test_rq1_rounds_are_rebuilt_exactly(rq1):
    assert rq1.main(["--check"]) == 0


def test_every_round_is_reported_and_the_last_is_the_final_result(rq1):
    doc = rq1.numbers()
    assert [r["round"] for r in doc["rounds"]] == [1, 2, 3, 4]
    assert [r["count"] for r in doc["rounds"]] == ["22/30", "24/30", "28/30", "30/30"]
    final = json.loads(
        (_AGENT / "reproducibility" / "evaluation" / "final_metrics.json").read_text(
            encoding="utf-8"
        )
    )
    assert doc["rounds"][-1]["count"] == final["targets"]["policy_parsing_accuracy"]["count"]
    for r in doc["rounds"]:
        n = int(r["count"].split("/")[1])
        assert sum(int(v.split("/")[1]) for v in r["by_framework"].values()) == n


def test_tools_are_read_from_the_lockfiles():
    tools = _load("thesis_tools")
    assert tools.main(["--check"]) == 0
    doc = tools.numbers()
    assert doc["python"]["ci"] == "3.11"
    assert all(v["version"][0].isdigit() for v in doc["libraries"].values())
