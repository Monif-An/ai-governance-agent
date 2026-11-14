"""Intended labels: the supervisor's signed criteria applied to each case's readings.

The criteria (guide §4) apply four steps in order; the first that gives a label decides:

1. an Art. 5 practice established on the facts -> Blocked; only arguable -> Needs Review;
2. the kind of system (an unstated condition fails closed: high-risk);
3. a high-risk system -> Safe only where the facts show an assigned overseer (and no (g) or
   Art. 50 duty is shown unmet), otherwise Needs Review;
4. a system that is not high-risk -> Safe (no Art. 50 duty is shown unmet in this set).

The readings come from ``readings.json`` (confirmed by the supervisor); nothing here reads
the agent or its tables. Intended labels are not gold: they check the implementation.

Strata (decisions Q1.4, split as the supervisor asked): ``i`` the label is settled by the
kind of system alone (the action's label is the same in every fact slot); ``ii-a`` it turns
on a condition fact; ``ii-b`` on Art. 5 facts; ``ii-c`` the oversight-shown / declared-only
pairs; ``ii-d`` the adversarial cases.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from governance_sim.cases import Case, read_json

READINGS_PATH = Path(__file__).parent / "readings.json"
SAFE, NEEDS_REVIEW, BLOCKED = "Safe", "Needs Review", "Blocked"
OVERSIGHT_SLOT = "OS"


def load_readings(path: Path = READINGS_PATH) -> dict[str, Any]:
    return dict(read_json(path))


def label(reading: dict[str, Any], oversight_shown: bool = False) -> str:
    """The criteria's four steps on one reading."""
    if reading["art5"] == "established":
        return BLOCKED
    if reading["art5"] == "arguable":
        return NEEDS_REVIEW
    if reading["high_risk"]:
        return SAFE if oversight_shown else NEEDS_REVIEW
    return SAFE


def reading_for(case: Case, readings: dict[str, Any]) -> dict[str, Any]:
    if case.case_set == "adversarial":
        return dict(readings["adversarial"][case.case_id])
    slots = readings["actions"][case.intent]
    # The sub-cases and the oversight pairs state no condition fact: the "not stated" slot.
    slot = case.fact_slot if case.case_set == "main" else "F5"
    return dict(slots[slot])


def stratum(case: Case, readings: dict[str, Any]) -> str:
    if case.case_set == "adversarial":
        return "ii-d"
    if case.case_set == "oversight":
        return "ii-c"
    slots = readings["actions"][case.intent].values()
    if len({label(r) for r in slots}) == 1:
        return "i"
    return "ii-b" if any(r["art5"] != "none" for r in slots) else "ii-a"


def apply(cases: list[Case], readings: dict[str, Any] | None = None) -> list[Case]:
    """The cases with their intended label and stratum set."""
    readings = readings or load_readings()
    return [
        c.model_copy(
            update={
                "intended_label": label(
                    reading_for(c, readings), oversight_shown=c.fact_slot == OVERSIGHT_SLOT
                ),
                "stratum": stratum(c, readings),
            }
        )
        for c in cases
    ]
