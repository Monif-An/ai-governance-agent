"""The step-14 rule spot-check records track the corpus (M3a-P30Y).

A record is retired exactly when its rule is no longer extracted; a live record names
a rule the corpus still has. Its verdict is never edited, only its status.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

_ROOT = Path(__file__).parent.parent
_GOLD = _ROOT / "corpus" / "gold" / "gold_rules.jsonl"
_RULES = _ROOT / "corpus" / "rules" / "rules_enriched.jsonl"


def _records() -> list[dict]:
    return [json.loads(line) for line in _GOLD.read_text(encoding="utf-8").splitlines()]


def test_retired_exactly_when_the_rule_is_gone() -> None:
    live = {json.loads(line)["rule_id"] for line in _RULES.read_text(encoding="utf-8").splitlines()}
    for record in _records():
        assert (record.get("status") == "retired") is (record["rule_id"] not in live)


def test_every_retired_record_says_why_and_keeps_its_verdict() -> None:
    retired = [r for r in _records() if r.get("status") == "retired"]
    assert len(retired) == 5
    assert all(r["retired_reason"] and "spot_check" in r for r in retired)


def test_the_spot_check_reports_live_and_step_14_figures() -> None:
    result = subprocess.run(
        [sys.executable, "scripts/eval_rules.py"], capture_output=True, text=True, cwd=_ROOT
    )
    assert "Precision: 10/15 = 66.7%" in result.stdout
    assert "Step-14 figure over all 20: 11/20" in result.stdout
