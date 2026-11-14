"""The supervisor's second sheet, applied (M3a-P30AF, freeze 1.2).

Which kind of AI system each action is (table A) and what each part of the EU AI Act
governs (table B) must follow the sheet row by row, and the engine must apply a rule
only to the kinds of system it governs.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from src.models import Rule
from src.policy_loader import PolicyLoader
from src.system_kinds import governs, is_high_risk, kinds_of, scope_of
from src.taxonomy import TaxonomyLoader

_ROOT = Path(__file__).parent.parent
_SHEET = _ROOT.parent / "docs" / "Supervisor Checks" / "Point30AF_SystemKinds_Supervisor.csv"
_TAX = _ROOT / "corpus" / "taxonomy"


def _load(name: str) -> dict:
    return json.loads((_TAX / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def sheet() -> dict[str, dict]:
    with _SHEET.open(encoding="utf-8-sig", newline="") as fh:
        return {f"{r['section']}{r['#']}": r for r in csv.DictReader(fh)}


def test_both_tables_are_a_fresh_build_of_the_sheet() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/build_system_kinds.py", "--check"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "table, schema",
    [("system_kinds.json", "system_kinds_schema"), ("act_scope.json", "act_scope_schema")],
)
def test_each_table_matches_its_schema(table: str, schema: str) -> None:
    doc = _load(table)
    spec = json.loads((_ROOT / "corpus" / "schema" / f"{schema}.json").read_text("utf-8"))
    assert not list(Draft202012Validator(spec).iter_errors(doc))


def test_every_action_of_the_taxonomy_is_read_once(sheet: dict[str, dict]) -> None:
    kinds = _load("system_kinds.json")["intents"]
    assert sorted(k["intent"] for k in kinds) == sorted(TaxonomyLoader().labels())
    assert sorted(k["sheet_row"] for k in kinds) == sorted(k for k in sheet if k.startswith("A"))
    for k in kinds:
        assert sheet[k["sheet_row"]]["item"] == k["intent"]


def test_every_part_of_the_act_on_the_sheet_is_represented(sheet: dict[str, dict]) -> None:
    rows = {p["sheet_row"] for p in _load("act_scope.json")["parts"]}
    assert rows == {k for k in sheet if k.startswith("B")}


def test_conditional_readings_fail_closed(sheet: dict[str, dict]) -> None:
    # "If the case does not say which side of the condition applies, treat it as high-risk"
    for k in _load("system_kinds.json")["intents"]:
        note = sheet[k["sheet_row"]]["Sup_note"].lower()
        if "fail closed" in note:
            assert k["high_risk"] and k["conditional"], k["intent"]


def test_only_clinical_documentation_is_not_high_risk() -> None:
    # Freeze 1.3 (M3a-P30AH): content recommendation is a conditional reading (A3's note:
    # 3(b) where the selection evaluates the learner's outcomes), failing closed.
    not_high_risk = {i for i in TaxonomyLoader().labels() if not is_high_risk(i)}
    assert not_high_risk == {"clinical_documentation"}


def test_content_recommendation_fails_closed_on_its_condition() -> None:
    kinds = kinds_of("content_recommendation")
    assert kinds is not None
    assert kinds["high_risk"] is True and kinds["conditional"] is True
    assert "3(b)" in str(kinds["basis"])


@pytest.fixture(scope="module")
def eu_rules() -> list[Rule]:
    return [r for r in PolicyLoader().all_rules() if r.framework == "EU_AI_ACT"]


def test_every_eu_rule_resolves_to_a_part_of_the_act(eu_rules: list[Rule]) -> None:
    unresolved = [r.source_anchor for r in eu_rules if scope_of(r) is None]
    assert unresolved == []


def test_the_prohibitions_govern_every_action(eu_rules: list[Rule]) -> None:
    art5 = [r for r in eu_rules if r.source_anchor.startswith("EU-Art5(")]
    assert art5 and all(scope_of(r) == "every" for r in art5)
    for intent in TaxonomyLoader().labels():
        assert all(governs(r, intent) for r in art5)


def test_general_purpose_and_authority_parts_govern_no_action(eu_rules: list[Rule]) -> None:
    never = [r for r in eu_rules if scope_of(r) in ("gpai", "authority", "none", "derogation")]
    assert never
    for intent in TaxonomyLoader().labels():
        assert not any(governs(r, intent) for r in never)


def test_an_action_outside_the_table_is_governed_by_every_rule(eu_rules: list[Rule]) -> None:
    assert all(governs(r, "__not_in_taxonomy__") for r in eu_rules)
