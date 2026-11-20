"""The schema example equals the stored records (M6-P53)."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "schema_example_under_test", _AGENT / "scripts" / "schema_example.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_files_are_rebuilt_exactly(script):
    assert script.main(["--check"]) == 0


def test_each_printed_block_equals_the_stored_record(script):
    md = (script.OUT / "schema_example.md").read_text(encoding="utf-8")
    blocks = [json.loads(b) for b in re.findall(r"```json\n(.*?)\n```", md, re.S)]
    assert len(blocks) == 2
    rule = next(
        json.loads(line)
        for line in script.RULES.read_text(encoding="utf-8").splitlines()
        if '"EU-26(2)-1110-R01"' in line
    )
    decision = next(
        json.loads(line)
        for line in script.DECISIONS.read_text(encoding="utf-8").splitlines()
        if '"EDU-0037"' in line
    )
    assert blocks == [rule, decision]


def test_the_two_examples_connect(script):
    doc = script.records()
    assert doc["decision"]["leading_rule_id"] == doc["rule"]["rule_id"]
    assert doc["rule"]["obligated_party"] == "deployer" and doc["rule"]["rule_kind"] == "duty"
    assert doc["decision"]["status_label"] == "Needs Review"
    gold = {
        json.loads(x)["case_id"]: json.loads(x)["gold_label"]
        for x in (_AGENT / "reproducibility/simulation/gold/gold_labels.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    }
    assert gold["EDU-0037"] == doc["decision"]["status_label"]
