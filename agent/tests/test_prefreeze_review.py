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


# The sheets were drawn from, and audited on, the 1,156-rule corpus at 8d95f28 (populations
# B 631, C 304). The NIST table-end fix after the audit removed 8 rules, one of them in
# sheet C; every other row must still name a live rule with the same sentence.
_RETIRED_AFTER_AUDIT = {"NIST-MAP 5.2-0680-R01"}


def test_sheets_still_describe_the_live_corpus(script: Any) -> None:
    live = {r["rule_id"]: r for r in script.load_rules()}
    for name in ("A_reaudit", "B_autonomy", "C_principles"):
        for row in _sheet(name):
            if row["rule_id"] in _RETIRED_AFTER_AUDIT:
                assert row["rule_id"] not in live
                continue
            assert live[row["rule_id"]]["raw_sentence"] == row["raw_sentence"], row["rule_id"]


def test_sheets_carry_the_supervisors_verdicts() -> None:
    columns = {
        "A_reaudit": "Sup_ACCEPTED(Y/N)",
        "B_autonomy": "Sup_correctly_unspecified(Y/N)",
        "C_principles": "Sup_correctly_empty(Y/N)",
    }
    for name, column in columns.items():
        assert {r[column] for r in _sheet(name)} <= {"Y", "N"}, name
    assert sum(r["Sup_ACCEPTED(Y/N)"] == "Y" for r in _sheet("A_reaudit")) == 15


def test_rows_are_unique_and_twenty(script: Any) -> None:
    for name in ("A_reaudit", "B_autonomy", "C_principles"):
        ids = [r["rule_id"] for r in _sheet(name)]
        assert len(ids) == len(set(ids)) == 20, name
