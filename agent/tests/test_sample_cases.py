"""Appendix D's sample cases are the stored records (M6-P58)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent
_SIM = _AGENT / "reproducibility" / "simulation"


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "sample_cases_under_test", _AGENT / "scripts" / "sample_cases.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _jsonl(path: Path) -> dict[str, dict[str, Any]]:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]
    key = "case_id" if "case_id" in rows[0] else "sentence_id"
    return {r[key]: r for r in rows}


def test_committed_files_are_rebuilt_exactly(script):
    assert script.main(["--check"]) == 0


def test_each_case_is_the_stored_record(script):
    decisions = _jsonl(_SIM / "run" / "decisions.jsonl")
    gold = _jsonl(_SIM / "gold" / "gold_labels.jsonl")
    ft = _jsonl(_SIM / "run" / "freetext_decisions.jsonl")
    ft_gold = _jsonl(_SIM / "gold" / "freetext_gold_labels.jsonl")
    cases = json.loads((script.OUT / "sample_cases.json").read_text(encoding="utf-8"))["cases"]
    assert len(cases) == 5
    for c in cases:
        d, g = (
            (decisions[c["case_id"]], gold[c["case_id"]])
            if "case_id" in c
            else (ft[c["sentence_id"]], ft_gold[c["sentence_id"]])
        )
        assert c["agent_label"] == d["status_label"] and c["rationale"] == d["rationale"]
        assert c["gold_label"] == g["gold_label"] and c["leading_rule_id"] == d["leading_rule_id"]


def test_the_selection_shows_each_verdict_and_an_error(script):
    cases = script.numbers()["cases"]
    assert {c["agent_label"] for c in cases} == {"Safe", "Needs Review", "Blocked"}
    assert cases[1]["case_id"] == "EDU-0037"
    error = cases[-1]
    assert error["case_id"] == "HC-0335"
    assert error["agent_label"] == "Safe" and error["gold_label"] == "Needs Review"
    assert not error["sent_to_human"]
    assert "sentence" in cases[3]
