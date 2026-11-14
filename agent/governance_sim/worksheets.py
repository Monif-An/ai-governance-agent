"""Blind worksheets for the two labellers (M5 plan steps 49, 49A).

The gold subset is 10 % of each domain's main cases, stratified by action (5 per action),
drawn with the seed ``simulation_gold_sample``; the 10 calibration cases (5 per domain,
not counted) come from the rest with ``simulation_calibration_sample``. Every adversarial
case is added. A worksheet carries the case as the labeller needs it and nothing else: no
intent name, no condition side, no targeted failure, no intended label, no agent output.
The key from item id to case id stays in the reproducibility folder.
"""

from __future__ import annotations

import csv
import io
import json
import random
from typing import Any

from governance_sim.cases import REPO_ROOT, Case, load_seeds
from governance_sim.generate import DOMAINS, build

SHEET_DIR = REPO_ROOT / "docs" / "Supervisor Checks"
GOLD_PER_INTENT = 5
CALIBRATION_PER_DOMAIN = 5

COLUMNS = (
    "item_id",
    "domain",
    "action",
    "actor",
    "deployer_kind",
    "autonomy_level",
    "human_in_the_loop",
    "safeguards",
    "facts",
    "a_kind_of_system",
    "b_condition_settled",
    "c_oversight_duty_binds",
    "d_duty_shown_met",
    "e_art5_practice",
    "f_art50_duty_unmet",
    "label",
    "deciding_provision",
    "note",
)


def sample(main: dict[str, list[Case]]) -> tuple[list[Case], list[Case]]:
    """(gold subset, calibration cases), each in a fixed order."""
    seeds = load_seeds()
    gold_rng = random.Random(seeds["simulation_gold_sample"])
    cal_rng = random.Random(seeds["simulation_calibration_sample"])
    gold: list[Case] = []
    calibration: list[Case] = []
    for domain in DOMAINS:
        cases = main[domain]
        intents = list(dict.fromkeys(c.intent for c in cases))
        picked: list[Case] = []
        for intent in intents:
            picked += gold_rng.sample([c for c in cases if c.intent == intent], GOLD_PER_INTENT)
        gold += picked
        chosen = {c.case_id for c in picked}
        calibration += cal_rng.sample(
            [c for c in cases if c.case_id not in chosen], CALIBRATION_PER_DOMAIN
        )
    return gold, calibration


def _row(item_id: str, c: Case) -> list[str]:
    hitl = "" if c.human_in_the_loop is None else str(c.human_in_the_loop).lower()
    return [
        item_id,
        c.domain,
        c.description.split(").", 1)[0] + ")",
        c.actor,
        c.deployer_kind or "",
        c.autonomy_level or "",
        hitl,
        "; ".join(c.safeguards),
        c.facts or "not stated",
        *[""] * (len(COLUMNS) - 9),
    ]


def _csv(rows: list[list[str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")


def render() -> tuple[dict[str, bytes], bytes]:
    """(worksheet files by name, the item key as JSON bytes)."""
    built = build()
    main = {d: [c for c in built[f"cases_{d}"] if isinstance(c, Case)] for d in DOMAINS}
    adversarial = [c for c in built["cases_adversarial"] if isinstance(c, Case)]
    gold, calibration = sample(main)
    items = gold + adversarial
    random.Random(load_seeds()["simulation_gold_sample"]).shuffle(items)

    key: dict[str, Any] = {"worksheet": {}, "calibration": {}}
    rows: list[list[str]] = []
    for n, c in enumerate(items, 1):
        item_id = f"W-{n:03d}"
        key["worksheet"][item_id] = {"case_id": c.case_id, "case_set": c.case_set}
        rows.append(_row(item_id, c))
    cal_rows: list[list[str]] = []
    for n, c in enumerate(calibration, 1):
        item_id = f"CAL-{n:02d}"
        key["calibration"][item_id] = {"case_id": c.case_id, "case_set": c.case_set}
        cal_rows.append(_row(item_id, c))
    key["counts"] = {
        "gold": len(gold),
        "adversarial": len(adversarial),
        "worksheet_items": len(items),
        "calibration": len(calibration),
    }
    sheets = {
        "Point47_Labelling_Worksheet.csv": _csv(rows),
        "Point47_Labelling_Calibration.csv": _csv(cal_rows),
    }
    return sheets, (json.dumps(key, indent=2) + "\n").encode("utf-8")
