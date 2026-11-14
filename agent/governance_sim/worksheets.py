"""Blind worksheets for the two labellers (M5 plan steps 49, 49A).

The gold subset is 10 % of each domain's main cases, stratified by action (5 per action),
drawn with the seed ``simulation_gold_sample``; the 10 calibration cases (5 per domain,
not counted) come from the rest with ``simulation_calibration_sample``. Every adversarial
case is added. A worksheet carries the case as the labeller needs it and nothing else: no
intent name, no condition side, no targeted failure, no intended label, no agent output.
The key from item id to case id stays in the reproducibility folder.

Each labeller gets a copy of their own (``Labeller1`` = the expert, ``Labeller2`` = the
independent second labeller). The free-text scenario cards are split between the two
authors (``Practitioner1``, ``Practitioner2``) in turn within each domain, ordinary and
misleading-text cards separately, so each author has half of each kind; an author writes
one or two sentences per card. Names are recorded when known.
"""

from __future__ import annotations

import csv
import io
import json
import random
from collections import Counter
from typing import Any

from governance_sim.cases import REPO_ROOT, Card, Case, load_seeds
from governance_sim.generate import DOMAINS, build

SHEET_DIR = REPO_ROOT / "docs" / "Supervisor Checks"
GOLD_PER_INTENT = 5
CALIBRATION_PER_DOMAIN = 5
LABELLERS = ("Labeller1", "Labeller2")
PRACTITIONERS = ("Practitioner1", "Practitioner2")
FREETEXT_COLUMNS = ("item_id", "domain", "scenario", "instruction", "sentence_1", "sentence_2")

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


def _csv(rows: list[list[str]], columns: tuple[str, ...] = COLUMNS) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    return ("﻿" + buf.getvalue()).encode("utf-8")


def render() -> tuple[dict[str, bytes], bytes]:
    """(labelling and free-text sheets by name, the item key as JSON bytes)."""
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
    # Both labellers get the same items in the same order; each works on their own copy.
    sheets: dict[str, bytes] = {}
    for labeller in LABELLERS:
        sheets[f"Point47_Labelling_Worksheet_{labeller}.csv"] = _csv(rows)
        sheets[f"Point47_Labelling_Calibration_{labeller}.csv"] = _csv(cal_rows)

    cards = [c for c in built["freetext_cards"] if isinstance(c, Card)]
    key["freetext"] = {}
    authored: dict[str, list[list[str]]] = {p: [] for p in PRACTITIONERS}
    turn: Counter[tuple[str, bool]] = Counter()
    for n, card in enumerate(cards, 1):
        item_id = f"T-{n:02d}"
        group = (card.domain, card.adversarial_kind is not None)
        author = PRACTITIONERS[turn[group] % len(PRACTITIONERS)]
        turn[group] += 1
        key["freetext"][item_id] = {"card_id": card.card_id, "author": author}
        authored[author].append([item_id, card.domain, card.scenario, card.instruction, "", ""])
    for author, card_rows in authored.items():
        sheets[f"Point47_FreeText_{author}.csv"] = _csv(card_rows, FREETEXT_COLUMNS)
    key["counts"]["freetext_cards"] = {a: len(r) for a, r in authored.items()}
    key["people"] = {
        "Labeller1": "first labeller (the expert); name to be recorded",
        "Labeller2": "second, independent labeller; name to be recorded",
        "Practitioner1": "first free-text author; name to be recorded",
        "Practitioner2": "second free-text author; name to be recorded",
    }
    return sheets, (json.dumps(key, indent=2) + "\n").encode("utf-8")
