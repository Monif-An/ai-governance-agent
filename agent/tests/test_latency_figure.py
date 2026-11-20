"""The latency measurement and its figure (M6-P53).

The timings are one dated run committed as data (checksum in the manifest); the figure
drawn from them is reproduced byte for byte. A live re-run is checked only against limits,
never byte-compared.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

import pytest

from governance_eval import latency, run

_AGENT = Path(__file__).parent.parent
_EVAL = _AGENT / "reproducibility" / "evaluation"


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(
        f"{name}_under_test", _AGENT / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def plot() -> Any:
    return _load("plot_latency")


@pytest.fixture(scope="module")
def measurement() -> dict[str, Any]:
    return json.loads((_EVAL / "latency_measurement.json").read_text(encoding="utf-8"))


def test_the_measurement_matches_its_manifest_checksum():
    manifest = json.loads((_EVAL / "manifest.json").read_text(encoding="utf-8"))
    data = (_EVAL / "latency_measurement.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == manifest["sha256"]["latency_measurement.json"]


def test_the_measurement_covers_every_case_and_records_its_environment(measurement):
    sets = [r["set"] for r in measurement["timings"]]
    assert sets.count("structured") == 1085 and sets.count("free text") == 73
    assert {"date", "os", "cpu", "cores", "python"} <= set(measurement["environment"])
    assert measurement["classifier_startup_ms_excluded"] > 1000


def test_the_measurement_is_never_overwritten_by_accident():
    assert _load("measure_latency").main([]) == 1  # refuses without --force; measures nothing


def test_the_figure_is_rebuilt_byte_for_byte(plot):
    assert plot.main(["--check"]) == 0
    assert plot.PNG.exists()


def test_the_figure_numbers_meet_the_requirement(plot):
    doc = plot.numbers()
    for s in doc["sets"].values():
        assert s["meets_requirement"] and s["p95_ms"] < doc["requirement_ms_p95"]


def test_a_live_rerun_is_checked_against_limits_only(measurement):
    live = latency.agent_path(run.load_cases())
    p95 = latency.percentile(live, 95)
    assert p95 < latency.TARGET_P95_MS
    if not os.environ.get("CI"):
        # Locally, a loose consistency check against the committed run (D53-5); on the CI
        # runner, a different machine, only the requirement.
        committed = [r["ms"] for r in measurement["timings"] if r["set"] == "structured"]
        assert p95 <= 2 * latency.percentile(committed, 95)
