"""The supervisor's pre-freeze memo, applied to the corpus (M3a-P30AD, freeze 1.1).

Every row of the memo CSV must end in the enriched corpus as the curated corrections
state, and the readings the memo says must not change must hold.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).parent.parent
_CORRECTIONS = _ROOT / "corpus" / "taxonomy" / "rule_corrections.json"
_ENRICHED = _ROOT / "corpus" / "rules" / "rules_enriched.jsonl"
_EXTRACTED = _ROOT / "corpus" / "rules" / "rules.jsonl"


@pytest.fixture(scope="module")
def corrections() -> dict:
    return json.loads(_CORRECTIONS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def enriched() -> dict[str, dict]:
    lines = _ENRICHED.read_text(encoding="utf-8").splitlines()
    return {r["rule_id"]: r for r in map(json.loads, lines)}


def test_the_corrections_file_is_a_fresh_build_of_the_memo() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/build_rule_corrections.py", "--check"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_corrections_file_matches_its_schema(corrections: dict) -> None:
    from jsonschema import Draft202012Validator

    schema = json.loads(
        (_ROOT / "corpus" / "schema" / "rule_corrections_schema.json").read_text("utf-8")
    )
    assert not list(Draft202012Validator(schema).iter_errors(corrections))


def test_every_correction_ends_in_the_corpus_as_stated(
    corrections: dict, enriched: dict[str, dict]
) -> None:
    for c in corrections["corrections"]:
        rule_id = c["rule_id"]
        if c.get("retire"):
            assert rule_id not in enriched, rule_id
            continue
        rule = enriched[rule_id]
        assert rule["rule_kind"] == c.get("rule_kind", "duty"), rule_id
        if "obligated_party" in c:
            assert rule["obligated_party"] == c["obligated_party"], rule_id
        if "obligation" in c:
            assert rule["obligation"] == c["obligation"], rule_id
        if rule["rule_kind"] == "exception":
            assert rule["oversight_required"] is False, rule_id


def test_the_counts_are_the_ones_recorded_in_the_freeze(corrections: dict) -> None:
    entries = corrections["corrections"]
    memo = [c for c in entries if c["source"] == "memo"]
    sheet = [c for c in entries if c["source"] == "sheet"]
    assert len(memo) == 156 and len(sheet) == 9
    assert sum(1 for c in entries if c.get("retire")) == 5
    assert sum(1 for c in memo if c.get("rule_kind") == "exception") == 26
    # P30AF: the second sheet's carve-outs (section C) and the row-139 exception (D1)
    assert {c["rule_id"] for c in sheet if c.get("rule_kind") == "exception"} == {
        "EU-25(4)-1108-R02",
        "EU-26(5)-1113-R05",
        "EU-26(10)-1118-R07",
        "EU-46(3)-1193-R03",
        "EU-50(4)-1213-R04",
        "EU-72(2)-1328-R03",
        "EU-74(7)-1346-R01",
        "EU-111(2)-1441-R01",
    }
    assert [(c["sheet_row"], c["rule_id"]) for c in sheet if "exception" in c] == [
        ("D1", "EU-5(d)-0101-R01")
    ]
    assert {c["rule_id"] for c in entries if "obligation" in c} == {
        "EU-78(3)-1364-R01",
        "CAC-ALGO-29-0840-R01",
    }
    assert [s["rule_id"] for s in corrections["not_applied"]] == ["EU-5(d)-0101-R01"]


def test_retired_ids_stay_in_the_extraction_so_they_are_never_reissued(
    corrections: dict,
) -> None:
    extracted = {json.loads(line)["rule_id"] for line in _EXTRACTED.read_text("utf-8").splitlines()}
    for c in corrections["corrections"]:
        if c.get("retire"):
            assert c["rule_id"] in extracted


def test_the_row_not_applied_keeps_its_prohibition(enriched: dict[str, dict]) -> None:
    # Memo row 139 reads the Art. 5(1)(d) prohibition as a carve-out; it is kept as stored
    rule = enriched["EU-5(d)-0101-R01"]
    assert rule["obligation"] == "prohibited" and rule["rule_kind"] == "duty"


@pytest.mark.parametrize(
    "rule_id, obligation, party",
    [
        # memo D-7: readings that must not change
        ("EU-26(8)-1116-R02", "prohibited", "deployer"),  # actor fixed, still prohibited
        ("EU-23(2)-1095-R01", "prohibited", None),  # an importer's genuine "shall not"
        ("EU-24(2)-1101-R01", "prohibited", None),  # a distributor's genuine "shall not"
        ("EU-73(6)-1335-R03b", "prohibited", None),  # the remaining inert blocker
        ("EU-5(f)-0103-R01", "prohibited", None),  # emotion inference in education
    ],
)
def test_what_the_memo_says_must_not_change(
    enriched: dict[str, dict], rule_id: str, obligation: str, party: str | None
) -> None:
    rule = enriched[rule_id]
    assert rule["obligation"] == obligation
    assert rule["rule_kind"] == "duty"
    if party is not None:
        assert rule["obligated_party"] == party


def test_the_74_12_access_duty_binds_the_providers(enriched: dict[str, dict]) -> None:
    # memo D-7 (3): "market surveillance authorities shall be granted access by providers"
    matches = [r for k, r in enriched.items() if k.startswith("EU-74(12)")]
    assert matches and all(r["obligated_party"] == "provider" for r in matches)


def test_the_art_5_1_d_prohibition_states_its_exception(enriched: dict[str, dict]) -> None:
    # Second sheet D1: a prohibition, with its carve-out tail recorded as its exception
    from src.conditions import exception_of
    from src.models import Rule

    rule = Rule.model_validate(enriched["EU-5(d)-0101-R01"])
    assert rule.obligation == "prohibited" and rule.rule_kind == "duty"
    text = exception_of(rule)
    assert text is not None and text.startswith("this prohibition shall not apply to AI systems")
    assert text in " ".join(rule.raw_sentence.split())
