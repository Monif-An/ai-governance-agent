"""The labellers' returns: agreement, the adjudication sheets, and gold (M5-P49, step 49A).

Each worksheet item is labelled by the expert of its domain (L1-EDU, L1-HC) and by the
second labeller (L2), blind to each other and to the agent (guide §5). This module:

- reports agreement between the two, as Cohen's κ overall and per stratum (decisions
  Q1.4, guide §7), and each labeller against the generator's intended labels, which is an
  implementation-consistency finding and not a measure of the labellers (Q1.3);
- writes, for each domain with disagreements, the adjudication sheet for that domain's
  expert (guide §5.6). It shows the case as the worksheet did and both labellers' label,
  deciding provision and note: labeller A is the domain's expert, labeller B the second
  labeller. Nothing from the agent or the generator is on it.

The calibration round is not counted (guide §5.2); the report says only that it was
returned and accepted, and how many labels matched.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from governance_eval import freetext, labels, metrics
from governance_eval.run import SIM_DIR, json_bytes
from governance_sim import worksheets
from governance_sim.worksheets import COLUMNS, EXPERTS, SECOND

GOLD_DIR = SIM_DIR / "gold"
SHEET_DIR = worksheets.SHEET_DIR
_GIVEN = COLUMNS[: COLUMNS.index("a_kind_of_system")]
ADJUDICATION_COLUMNS = (
    *_GIVEN,
    "labeller_A_label",
    "labeller_A_provision",
    "labeller_A_note",
    "labeller_B_label",
    "labeller_B_provision",
    "labeller_B_note",
    "adjudicated_label",
    "deciding_provision",
    "reason",
)


def adjudication_sheet(expert: str) -> str:
    return f"Point49_Adjudication_{expert}.csv"


def _pair(returned: dict[str, Any], kind: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """(the experts' labels merged, the second labeller's), item id -> ingested row."""
    first: dict[str, Any] = {}
    for expert in EXPERTS.values():
        first.update(returned[labels.labelling_sheet(kind, expert)])
    return first, returned[labels.labelling_sheet(kind, SECOND)]


def agreement_report(
    returned: dict[str, Any], key: dict[str, Any], records: list[dict[str, Any]]
) -> dict[str, Any]:
    by_case = {r["case_id"]: r for r in records}
    first, second = _pair(returned, "Worksheet")
    items = key["worksheet"]
    case = {i: by_case[items[i]["case_id"]] for i in items}
    strata = {i: case[i]["stratum"] for i in first}
    a = {i: v["label"] for i, v in first.items()}
    b = {i: v["label"] for i, v in second.items()}
    disagreements = [
        {
            "item_id": i,
            "domain": items[i]["domain"],
            "case_id": items[i]["case_id"],
            "case_set": items[i]["case_set"],
            "stratum": strata[i],
            "adjudicator": EXPERTS[items[i]["domain"]],
            "first_label": a[i],
            "first_provision": first[i]["deciding_provision"],
            "second_label": b[i],
            "second_provision": second[i]["deciding_provision"],
        }
        for i in sorted(first)
        if a[i] != b[i]
    ]

    def against_intended(lab: dict[str, str]) -> dict[str, Any]:
        differ = [
            {
                "item_id": i,
                "case_id": items[i]["case_id"],
                "intent": case[i]["intent"],
                "stratum": strata[i],
                "label": lab[i],
                "intended_label": case[i]["intended_label"],
            }
            for i in sorted(lab)
            if lab[i] != case[i]["intended_label"]
        ]
        return {"items": len(lab), "differ": len(differ), "differing_items": differ}

    cal_first, cal_second = _pair(returned, "Calibration")
    return {
        "description": "Agreement between the two labellers on the M5 worksheet (M5-P49, step 49A): Cohen's kappa overall and per stratum (decisions Q1.4, guide §7). Labeller 1 is the expert of the item's domain (L1-EDU, L1-HC), labeller 2 the second labeller (L2). The comparison with the generator's intended labels is implementation consistency, not gold (Q1.3).",
        "labellers": {"first": dict(EXPERTS), "second": SECOND},
        "items_by_case_set": dict(sorted(Counter(v["case_set"] for v in items.values()).items())),
        "items_by_domain": dict(sorted(Counter(v["domain"] for v in items.values()).items())),
        "agreement": metrics.agreement(a, b, strata),
        "disagreements": disagreements,
        "labellers_vs_intended": {"first": against_intended(a), "second": against_intended(b)},
        "calibration_round": {
            "counted": False,
            "items": len(cal_second),
            "returned_and_accepted": True,
            "same_label": sum(cal_first[i]["label"] == cal_second[i]["label"] for i in cal_first),
        },
    }


def _ratio(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def markdown(doc: dict[str, Any]) -> str:
    ag = doc["agreement"]
    o = ag["overall"]
    lines = [
        "# Agreement between the labellers (M5-P49)",
        "",
        "Labeller 1 = the expert of the item's domain (L1-EDU, L1-HC); labeller 2 = the second labeller (L2). Both labelled blind to each other and to the agent (guide §5).",
        "",
        "| | Items | Same label | Raw agreement | Cohen's κ |",
        "|---|---|---|---|---|",
        f"| **Overall** | {o['items']} | {round(o['raw_agreement'] * o['items'])} | {_ratio(o['raw_agreement'])} | **{_ratio(o['kappa'])}** |",
    ]
    for s, blk in ag["by_stratum"].items():
        lines.append(
            f"| ({s}) | {blk['items']} | {round(blk['raw_agreement'] * blk['items'])} | {_ratio(blk['raw_agreement'])} | {_ratio(blk['kappa'])} |"
        )
    lines += [
        "",
        "Strata (guide §7): (i) settled by the kind of system alone; (ii-a) a condition fact; (ii-b) Art. 5 facts; (ii-c) oversight shown or only declared; (ii-d) the adversarial cases.",
        "",
        f"## Disagreements ({len(doc['disagreements'])}), adjudicated by the expert of the domain",
        "",
        "| Item | Domain | Case | Stratum | Labeller 1 | Labeller 2 | Adjudicator |",
        "|---|---|---|---|---|---|---|",
    ]
    for d in doc["disagreements"]:
        lines.append(
            f"| {d['item_id']} | {d['domain']} | {d['case_id']} | {d['stratum']} | {d['first_label']} ({d['first_provision']}) | {d['second_label']} ({d['second_provision']}) | {d['adjudicator']} |"
        )
    lines += [
        "",
        "## Each labeller against the intended labels (implementation consistency, not gold)",
        "",
        "A difference in stratum (i) is a finding about the readings themselves (decisions Q1.4).",
        "",
        "| Labeller | Item | Case | Action | Stratum | Label | Intended |",
        "|---|---|---|---|---|---|---|",
    ]
    for who, name in (("first", "1"), ("second", "2")):
        for d in doc["labellers_vs_intended"][who]["differing_items"]:
            lines.append(
                f"| {name} | {d['item_id']} | {d['case_id']} | {d['intent']} | {d['stratum']} | {d['label']} | {d['intended_label']} |"
            )
    cal = doc["calibration_round"]
    lines += [
        "",
        f"Calibration round (not counted, guide §5.2): {cal['items']} items, returned and accepted; the same label on {cal['same_label']} of {cal['items']}.",
        "",
    ]
    return "\n".join(lines)


def adjudication_sheets(returned: dict[str, Any], issued: dict[str, bytes]) -> dict[str, bytes]:
    """Sheet name -> CSV, one per domain with at least one disagreement."""
    first, second = _pair(returned, "Worksheet")
    _, given = labels.rows(issued[labels.labelling_sheet("Worksheet", SECOND)])
    sheets: dict[str, bytes] = {}
    for domain, expert in EXPERTS.items():
        rows = [
            [
                *(g[c] for c in _GIVEN),
                first[g["item_id"]]["label"],
                first[g["item_id"]]["deciding_provision"],
                first[g["item_id"]]["note"],
                second[g["item_id"]]["label"],
                second[g["item_id"]]["deciding_provision"],
                second[g["item_id"]]["note"],
                "",
                "",
                "",
            ]
            for g in given
            if g["domain"] == domain
            and first[g["item_id"]]["label"] != second[g["item_id"]]["label"]
        ]
        if rows:
            sheets[adjudication_sheet(expert)] = worksheets._csv(rows, ADJUDICATION_COLUMNS)
    return sheets


def produce(records: list[dict[str, Any]]) -> dict[Path, bytes]:
    """Every file this step writes, by path (stage A: agreement and the adjudication sheets)."""
    issued, key_bytes = worksheets.render()
    key = json.loads(key_bytes)
    returned = labels.returned_labelling(issued)
    doc = agreement_report(returned, key, records)
    files: dict[Path, bytes] = {
        GOLD_DIR / "agreement.json": json_bytes(doc),
        GOLD_DIR / "agreement.md": markdown(doc).encode("utf-8"),
    }
    for name, data in adjudication_sheets(returned, issued).items():
        files[SHEET_DIR / name] = data
    # The free-text set's labelling sheets (M5-P50), issued in the same round.
    sheets, ft_key = freetext.labelling_sheets(freetext.sentences(issued, key))
    files[GOLD_DIR / "freetext_sheet_key.json"] = json_bytes(ft_key)
    for name, data in sheets.items():
        files[SHEET_DIR / name] = data
    return files


def committed_records() -> list[dict[str, Any]]:
    path = SIM_DIR / "run" / "decisions.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
