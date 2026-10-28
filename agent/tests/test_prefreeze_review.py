"""The pre-freeze review sheets are the seeded samples, blind (M3a-P30Y, G-16)."""

from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).parent.parent
_DOCS = _ROOT.parent / "docs" / "Supervisor Checks"


@pytest.fixture(scope="module")
def script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "make_prefreeze_review_under_test", _ROOT / "scripts" / "make_prefreeze_review.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _sheet(name: str) -> list[dict[str, str]]:
    with (_DOCS / f"Point30Y_PreFreeze_{name}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture(autouse=True)
def _cwd(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(_ROOT)


def test_sheets_are_the_seeded_samples(script: Any) -> None:
    rules = script.load_rules()
    expected = {
        "A_reaudit": script.sample_a(rules),
        "B_autonomy": script.sample_from(script.population_b(rules)),
        "C_principles": script.sample_from(script.population_c(rules)),
    }
    for name, sample in expected.items():
        assert [r["rule_id"] for r in _sheet(name)] == [r["rule_id"] for r in sample], name


def test_populations_are_the_reported_sizes(script: Any) -> None:
    rules = script.load_rules()
    assert len(rules) == 1156
    assert len(script.population_b(rules)) == 631
    assert len(script.population_c(rules)) == 304


def test_rows_are_unique_and_twenty(script: Any) -> None:
    for name in ("A_reaudit", "B_autonomy", "C_principles"):
        ids = [r["rule_id"] for r in _sheet(name)]
        assert len(ids) == len(set(ids)) == 20, name
