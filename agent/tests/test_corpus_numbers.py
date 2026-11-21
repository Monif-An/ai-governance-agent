"""The corpus numbers the thesis quotes are counted from the frozen corpus (M6-P55)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "corpus_numbers_under_test", _AGENT / "scripts" / "corpus_numbers.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_file_is_rebuilt_exactly(script):
    assert script.main(["--check"]) == 0


def test_overlay_counts_equal_the_overlay_files(script):
    import csv

    doc = script.numbers()["overlay"]
    rows = list(
        csv.DictReader((_AGENT / "corpus" / "overlay" / "overlay_long.csv").open(encoding="utf-8"))
    )
    from_csv = {
        f"{r['category']}|{r['obligation']}|{r['framework']}": int(r["rule_count"]) for r in rows
    }
    assert doc["category_obligation_framework"] == from_csv


def test_counts_agree_with_the_freeze_record(script):
    doc = script.numbers()
    freeze_md = (_AGENT.parent / "docs" / "CORPUS_FREEZE.md").read_text(encoding="utf-8")
    assert (
        doc["freeze"]["version"]
        == json.loads((_AGENT / "corpus" / "corpus_freeze.json").read_text(encoding="utf-8"))[
            "version"
        ]
    )
    assert f"{doc['clauses']['total']:,}" in freeze_md
    assert f"{doc['rules']['total']:,}" in freeze_md
    assert doc["source_documents"] == 6
    assert sum(doc["clauses"]["by_framework"].values()) == doc["clauses"]["total"]
    assert sum(doc["rules"]["by_framework"].values()) == doc["rules"]["total"]
    assert sum(doc["clause_map"]["by_mapping_status"].values()) == doc["clauses"]["total"]
    assert sum(doc["rules"]["by_autonomy_level"].values()) == doc["rules"]["total"]
    assert doc["intents"]["total"] == 20
    k = doc["kinds_of_system"]
    assert k["high_risk"] + k["not_high_risk"] == 20


def test_eu_rules_by_provision_add_up(script):
    doc = script.numbers()
    assert sum(doc["eu_rules_by_provision"].values()) == doc["rules"]["by_framework"]["EU_AI_ACT"]
