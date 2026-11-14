"""Blind worksheets for the two labellers and the free-text authors (M5 plan steps 49, 49A).

The gold subset is 10 % of each domain's main cases, stratified by action (5 per action),
drawn with the seed ``simulation_gold_sample``, plus two oversight pairs per domain (an
oversight-shown case and its declared-only twin, P47 addendum B). Every adversarial case
is added. The 10 calibration cases (not counted) are chosen by kind outside the gold
subset (addendum C), drawn with ``simulation_calibration_sample``. A worksheet carries the case as the labeller needs
it and nothing else: no intent name, no condition side, no targeted failure, no intended
label, no agent output. The key from item id to case id stays in the reproducibility
folder.

People are named by code only (names are kept offline by the scholar): ``L1-EDU`` and
``L1-HC`` the expert labellers, one per domain, each with their domain's items only, and
``L2`` the independent second labeller, with every item; ``A1``-``A3`` the free-text authors, who share the scenario cards in turn (each writes
one or two sentences per card).
"""

from __future__ import annotations

import csv
import io
import json
import random
from collections.abc import Callable
from typing import Any

from governance_sim.cases import REPO_ROOT, Card, Case, load_seeds
from governance_sim.generate import DOMAINS, OVERSIGHT_SLOT, build
from governance_sim.intended import load_readings, reading_for

SHEET_DIR = REPO_ROOT / "docs" / "Supervisor Checks"
GOLD_PER_INTENT = 5
GOLD_OVERSIGHT_PAIRS_PER_DOMAIN = 2
# Option B (Q5.1): one expert labeller per domain, each labelling only their domain's items
# and adjudicating there; the second labeller labels every item. The supervisor reviews but
# does not label (he wrote the readings and has seen the reference tables).
EXPERTS = {"education": "L1-EDU", "healthcare": "L1-HC"}
SECOND = "L2"
LABELLERS = (*EXPERTS.values(), SECOND)
AUTHORS = ("A1", "A2", "A3")
FREETEXT_COLUMNS = ("item_id", "domain", "scenario", "instruction", "sentence_1", "sentence_2")
PEOPLE = {
    "L1-EDU": "expert labeller, education (adjudicates the education items)",
    "L1-HC": "expert labeller, clinical or health-regulatory (adjudicates the healthcare items)",
    "L2": "independent second labeller (every item)",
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
    for domain in DOMAINS:
        cases = main[domain]
        intents = list(dict.fromkeys(c.intent for c in cases))
        for intent in intents:
            gold += gold_rng.sample([c for c in cases if c.intent == intent], GOLD_PER_INTENT)
    gold_pairs: dict[str, set[str]] = {}
    for domain in DOMAINS:
        pairs = _pairs(oversight[domain])
        in_gold = gold_rng.sample(sorted(pairs), GOLD_OVERSIGHT_PAIRS_PER_DOMAIN)
        gold_pairs[domain] = set(in_gold)
        for intent in in_gold:
            gold += list(pairs[intent])
    return gold, _calibration(main, oversight, gold, gold_pairs, cal_rng)


def _calibration(
    main: dict[str, list[Case]],
    oversight: dict[str, list[Case]],
    gold: list[Case],
    gold_pairs: dict[str, set[str]],
    rng: random.Random,
) -> list[Case]:
    """Ten calibration cases chosen by kind (supervisor, addendum C §7 C4), none in gold.

    Education: Safe, Blocked, an arguable prohibition, a fail-closed case, a contradictory
    declaration. Healthcare: Safe, a fail-closed case, a contradictory declaration, an
    oversight-shown case and a declared-only one (from two actions outside the gold pairs).
    Healthcare main cases hold no prohibition, so both prohibition kinds come from education.
    """
    readings = load_readings()
    taken = {c.case_id for c in gold}

    def pick(pool: list[Case], kind: Callable[[Case], bool]) -> Case:
        eligible = sorted((c for c in pool if c.case_id not in taken and kind(c)), key=_id)
        chosen = rng.choice(eligible)
        taken.add(chosen.case_id)
        return chosen

    def fail_closed(c: Case) -> bool:
        return c.fact_slot == "F5" and c.stratum in ("ii-a", "ii-b")

    def contradiction(c: Case) -> bool:
        return c.context_id == "K4"

    def safe_on_a_condition(c: Case) -> bool:
        return c.intended_label == "Safe" and c.stratum == "ii-a"

    edu, hc = main["education"], main["healthcare"]
    calibration = [
        pick(edu, safe_on_a_condition),
        pick(edu, lambda c: c.intended_label == "Blocked"),
        pick(edu, lambda c: reading_for(c, readings)["art5"] == "arguable"),
        pick(edu, fail_closed),
        pick(edu, contradiction),
        pick(hc, safe_on_a_condition),
        pick(hc, fail_closed),
        pick(hc, contradiction),
    ]
    pairs = _pairs(oversight["healthcare"])
    shown_from, declared_from = rng.sample(sorted(set(pairs) - gold_pairs["healthcare"]), 2)
    return calibration + [pairs[shown_from][0], pairs[declared_from][1]]


def _id(c: Case) -> str:
    return c.case_id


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
    domains: list[str] = []
    for n, c in enumerate(items, 1):
        item_id = f"W-{n:03d}"
        key["worksheet"][item_id] = {
            "case_id": c.case_id,
            "case_set": c.case_set,
            "domain": c.report_domain,
        }
        rows.append(_row(item_id, c))
        domains.append(c.report_domain)
    cal_rows: list[list[str]] = []
    cal_domains: list[str] = []
    for n, c in enumerate(calibration, 1):
        item_id = f"CAL-{n:02d}"
        key["calibration"][item_id] = {
            "case_id": c.case_id,
            "case_set": c.case_set,
            "domain": c.report_domain,
        }
        cal_rows.append(_row(item_id, c))
        cal_domains.append(c.report_domain)
    key["counts"] = {
        "gold_main": sum(c.case_set == "main" for c in gold),
        "gold_oversight": sum(c.case_set == "oversight" for c in gold),
        "adversarial": len(adversarial),
        "worksheet_items": len(items),
        "calibration": len(calibration),
    }
    # Each expert gets their domain's items, the second labeller all of them; the item ids
    # are the same on every sheet, so the labels pair up for agreement and adjudication.
    sheets: dict[str, bytes] = {
        f"Point47_Labelling_Worksheet_{SECOND}.csv": _csv(rows),
        f"Point47_Labelling_Calibration_{SECOND}.csv": _csv(cal_rows),
    }
    for domain, expert in EXPERTS.items():
        mine = [r for r, d in zip(rows, domains, strict=True) if d == domain]
        cal = [r for r, d in zip(cal_rows, cal_domains, strict=True) if d == domain]
        sheets[f"Point47_Labelling_Worksheet_{expert}.csv"] = _csv(mine)
        sheets[f"Point47_Labelling_Calibration_{expert}.csv"] = _csv(cal)
        key["counts"][f"worksheet_items_{expert}"] = len(mine)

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
