"""Blind worksheets for the two labellers and the free-text authors (M5 plan steps 49, 49A).

The gold subset is 10 % of each domain's main cases, stratified by action (5 per action),
drawn with the seed ``simulation_gold_sample``, plus two oversight pairs per domain (an
oversight-shown case and its declared-only twin, P47 addendum B). Every adversarial case
is added. The 10 calibration cases (not counted) are, per domain, three main cases from
the rest and one oversight-shown and one declared-only case from two other actions, drawn
with ``simulation_calibration_sample``. A worksheet carries the case as the labeller needs
it and nothing else: no intent name, no condition side, no targeted failure, no intended
label, no agent output. The key from item id to case id stays in the reproducibility
folder.

People are named by code only (names are kept offline by the scholar): ``L1`` the expert
labeller and ``L2`` the independent second labeller, each with an identical copy of their
own; ``A1``-``A3`` the free-text authors, who share the scenario cards in turn (each writes
one or two sentences per card).
"""

from __future__ import annotations

import csv
import io
import json
import random
from typing import Any

from governance_sim.cases import REPO_ROOT, Card, Case, load_seeds
from governance_sim.generate import DOMAINS, OVERSIGHT_SLOT, build

SHEET_DIR = REPO_ROOT / "docs" / "Supervisor Checks"
GOLD_PER_INTENT = 5
GOLD_OVERSIGHT_PAIRS_PER_DOMAIN = 2
CALIBRATION_MAIN_PER_DOMAIN = 3
LABELLERS = ("L1", "L2")
AUTHORS = ("A1", "A2", "A3")
FREETEXT_COLUMNS = ("item_id", "domain", "scenario", "instruction", "sentence_1", "sentence_2")
PEOPLE = {
    "L1": "expert labeller",
    "L2": "independent second labeller",
    "A1": "free-text author",
    "A2": "free-text author",
    "A3": "free-text author",
}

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
    "g_deployer_duty_unmet",
    "label",
    "deciding_provision",
    "note",
)


def _pairs(cases: list[Case]) -> dict[str, tuple[Case, Case]]:
    """intent -> (oversight-shown case, its declared-only twin)."""
    shown = {c.intent: c for c in cases if c.fact_slot == OVERSIGHT_SLOT}
    declared = {c.intent: c for c in cases if c.fact_slot is None}
    return {i: (shown[i], declared[i]) for i in shown}


def sample(
    main: dict[str, list[Case]], oversight: dict[str, list[Case]]
) -> tuple[list[Case], list[Case]]:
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
        # The first three of the five drawn before addendum B, so those items are kept.
        rest = [c for c in cases if c.case_id not in chosen]
        calibration += cal_rng.sample(rest, 5)[:CALIBRATION_MAIN_PER_DOMAIN]
    for domain in DOMAINS:
        pairs = _pairs(oversight[domain])
        in_gold = gold_rng.sample(sorted(pairs), GOLD_OVERSIGHT_PAIRS_PER_DOMAIN)
        for intent in in_gold:
            gold += list(pairs[intent])
        shown_from, declared_from = cal_rng.sample(sorted(set(pairs) - set(in_gold)), 2)
        calibration += [pairs[shown_from][0], pairs[declared_from][1]]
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
    over = [c for c in built["cases_oversight"] if isinstance(c, Case)]
    oversight = {d: [c for c in over if c.report_domain == d] for d in DOMAINS}
    adversarial = [c for c in built["cases_adversarial"] if isinstance(c, Case)]
    gold, calibration = sample(main, oversight)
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
        "gold_main": sum(c.case_set == "main" for c in gold),
        "gold_oversight": sum(c.case_set == "oversight" for c in gold),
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
    authored: dict[str, list[list[str]]] = {a: [] for a in AUTHORS}
    for n, card in enumerate(cards, 1):
        item_id = f"T-{n:02d}"
        author = AUTHORS[(n - 1) % len(AUTHORS)]
        key["freetext"][item_id] = {"card_id": card.card_id, "author": author}
        authored[author].append([item_id, card.domain, card.scenario, card.instruction, "", ""])
    for author, card_rows in authored.items():
        sheets[f"Point47_FreeText_{author}.csv"] = _csv(card_rows, FREETEXT_COLUMNS)
    key["counts"]["freetext_cards"] = {a: len(r) for a, r in authored.items()}
    key["people"] = {code: f"{role}; name kept offline" for code, role in PEOPLE.items()}
    return sheets, (json.dumps(key, indent=2) + "\n").encode("utf-8")
