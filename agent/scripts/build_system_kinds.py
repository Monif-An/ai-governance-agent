"""Build the two applicability tables from the supervisor's second sheet (M3a-P30AF).

    python scripts/build_system_kinds.py            # write both tables
    python scripts/build_system_kinds.py --check    # fail if either is not a fresh build

Reads ``docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.csv`` and writes

- ``corpus/taxonomy/system_kinds.json``: for each of the 20 actions, whether it is a
  high-risk AI system (and on what basis), which Art. 50 paragraphs it falls under;
- ``corpus/taxonomy/act_scope.json``: for each part of the EU AI Act, which kind of
  system its duties govern.

The supervisor answered in prose, so the reading of each row is written below, row by
row, and the script copies his basis and notes verbatim from the sheet. A row whose
answer and reading disagree fails the build (``tests/test_system_kinds.py`` checks
that every row of sections A and B is represented).
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

SHEET = Path("../docs/Supervisor Checks/Point30AF_SystemKinds_Supervisor.csv")
KINDS_OUT = Path("corpus/taxonomy/system_kinds.json")
SCOPE_OUT = Path("corpus/taxonomy/act_scope.json")
VERSION = "1.1.0"
DECISION = "Sup_decision(AGREE/CHANGE)"

# --- Table A: the reading of each action (sheet section A) -----------------------------
# high_risk: the supervisor's reading, with conditional readings failing closed ("if the
# case does not say which side of the condition applies, treat it as high-risk").
# basis: short form for the rationale. art50: paragraphs of Art. 50 it falls under.
KINDS: dict[str, dict] = {
    "grade_override": {"row": "A1", "high_risk": True, "basis": "Annex III 3(b)"},
    "automated_expulsion": {"row": "A2", "high_risk": True, "basis": "Annex III 3(a)"},
    # M3a-P30AH: A3's note makes this a conditional reading ("It becomes 3(b) (= action 8)
    # where the selection is driven by evaluating the learner's outcomes"), so an unstated
    # condition fails closed like the other conditional rows (supervisor, decision D1).
    "content_recommendation": {
        "row": "A3",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 3(b) where the selection is driven by evaluating the learner's outcomes",
    },
    "attendance_decision": {
        "row": "A4",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 1(a) or 3(a), where it uses remote biometric identification "
        "or decides access",
    },
    "plagiarism_classification": {
        "row": "A5",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 3(d) (tests) or 3(b) (where the label affects the mark)",
    },
    "admission_screening": {"row": "A6", "high_risk": True, "basis": "Annex III 3(a)"},
    "proctoring_flag": {
        "row": "A7",
        "high_risk": True,
        "basis": "Annex III 3(d)",
        "art50": ["50(3)"],
    },
    "learning_path_adaptation": {"row": "A8", "high_risk": True, "basis": "Annex III 3(b)"},
    "student_risk_prediction": {
        "row": "A9",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 3(b), 3(c) or 3(a), depending on its use",
    },
    "feedback_generation": {
        "row": "A10",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 3(b), unless the provider has documented an Art. 6(3) derogation",
        "art50": ["50(2)"],
    },
    "diagnostic_suggestion": {
        "row": "A11",
        "high_risk": True,
        "basis": "Art. 6(1) + Annex I (MDR 2017/745)",
    },
    "triage_decision": {
        "row": "A12",
        "high_risk": True,
        "basis": "Annex III 5(d) (emergency triage), otherwise Art. 6(1) + Annex I (MDR)",
    },
    "treatment_recommendation": {
        "row": "A13",
        "high_risk": True,
        "basis": "Art. 6(1) + Annex I (MDR 2017/745)",
    },
    "drug_interaction_alert": {
        "row": "A14",
        "high_risk": True,
        "basis": "Art. 6(1) + Annex I (MDR 2017/745)",
    },
    "discharge_decision": {
        "row": "A15",
        "high_risk": True,
        "conditional": True,
        "basis": "Art. 6(1) + Annex I (MDR 2017/745)",
    },
    "resource_allocation": {
        "row": "A16",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 5(a) or 5(d), where it grants a healthcare service to a person "
        "or prioritises emergency dispatch",
    },
    "clinical_documentation": {"row": "A17", "high_risk": False, "basis": None, "art50": ["50(2)"]},
    "patient_monitoring_alert": {
        "row": "A18",
        "high_risk": True,
        "basis": "Art. 6(1) + Annex I (MDR 2017/745)",
    },
    "eligibility_determination": {
        "row": "A19",
        "high_risk": True,
        "conditional": True,
        "basis": "Annex III 5(a), or 5(c) for private health insurance",
    },
    "referral_routing": {
        "row": "A20",
        "high_risk": True,
        "conditional": True,
        "basis": "Art. 6(1) + Annex I (MDR), where routing rests on a clinical assessment",
    },
}

# --- Table B: what each part of the Act governs (sheet section B) ----------------------
# governs: every | high_risk | art50 | art50(1)..art50(4) | gpai | derogation |
#          annex_x_systems | authority | none
SCOPE: list[dict] = [
    {"row": "B1", "articles": [1, 4], "governs": "every"},
    {"row": "B2", "articles": [5, 5], "governs": "every"},
    {"row": "B3", "articles": [6, 6], "paragraphs": [1, 2, 3], "governs": "none"},
    {"row": "B3", "articles": [6, 6], "paragraphs": [4], "governs": "derogation"},
    {"row": "B3", "articles": [6, 6], "paragraphs": [5, 6, 7, 8], "governs": "authority"},
    {"row": "B3", "articles": [7, 7], "governs": "authority"},
    {"row": "B4", "articles": [8, 15], "governs": "high_risk"},
    {"row": "B5", "articles": [16, 27], "governs": "high_risk"},
    {"row": "B6", "articles": [28, 39], "governs": "authority"},
    {"row": "B7", "articles": [40, 42], "governs": "authority"},
    {"row": "B7", "articles": [43, 49], "governs": "high_risk"},
    {"row": "B8", "articles": [50, 50], "paragraphs": [1], "governs": "art50(1)"},
    {"row": "B9", "articles": [50, 50], "paragraphs": [2], "governs": "art50(2)"},
    {"row": "B10", "articles": [50, 50], "paragraphs": [3], "governs": "art50(3)"},
    {"row": "B11", "articles": [50, 50], "paragraphs": [4], "governs": "art50(4)"},
    {"row": "B12", "articles": [50, 50], "paragraphs": [5, 6], "governs": "art50"},
    {"row": "B12", "articles": [50, 50], "paragraphs": [7], "governs": "authority"},
    {"row": "B12", "articles": [50, 50], "paragraphs": [None], "governs": "art50"},
    {"row": "B13", "articles": [51, 56], "governs": "gpai"},
    {"row": "B14", "articles": [57, 59], "governs": "authority"},
    {"row": "B14", "articles": [60, 61], "governs": "high_risk"},
    {"row": "B14", "articles": [62, 62], "governs": "authority"},
    {"row": "B14", "articles": [63, 63], "governs": "high_risk"},
    {"row": "B15", "articles": [64, 70], "governs": "authority"},
    {"row": "B16", "articles": [71, 71], "governs": "high_risk"},
    {"row": "B17", "articles": [72, 73], "governs": "high_risk"},
    # "authority, except operators' duties towards it": the party filter keeps an
    # operator's own duty and drops an authority's, so the part itself governs every system
    {"row": "B18", "articles": [74, 84], "governs": "every"},
    {"row": "B19", "articles": [85, 85], "governs": "none"},
    {"row": "B19", "articles": [86, 86], "governs": "high_risk"},
    {"row": "B19", "articles": [87, 87], "governs": "none"},
    {"row": "B20", "articles": [88, 94], "governs": "gpai"},
    {"row": "B21", "articles": [95, 96], "governs": "none"},
    {"row": "B22", "articles": [97, 98], "governs": "authority"},
    {"row": "B23", "articles": [99, 101], "governs": "authority"},
    {"row": "B24", "articles": [102, 113], "governs": "none"},
    {"row": "B25", "annex": "I", "governs": "none"},
    {"row": "B26", "annex": "III", "governs": "none"},
    {"row": "B27", "annex": "IV", "governs": "high_risk"},
    {"row": "B28", "annex": "V", "governs": "high_risk"},
    {"row": "B29", "annex": "VI", "governs": "high_risk"},
    {"row": "B30", "annex": "VII", "governs": "high_risk"},
    {"row": "B31", "annex": "VIII", "governs": "high_risk"},
    {"row": "B32", "annex": "IX", "governs": "high_risk"},
    # "high-risk (Art. 111)" with the note "None of the MVP actions is a large-scale EU IT
    # system": the duties govern Annex X systems only
    {"row": "B33", "annex": "X", "governs": "annex_x_systems"},
    {"row": "B34", "annex": "XI", "governs": "gpai"},
    {"row": "B35", "annex": "XII", "governs": "gpai"},
    {"row": "B36", "annex": "XIII", "governs": "gpai"},
]


def _sheet_rows(sheet: Path) -> dict[str, dict]:
    with sheet.open(encoding="utf-8-sig", newline="") as fh:
        return {f"{r['section']}{r['#']}": r for r in csv.DictReader(fh)}


def build(sheet: Path = SHEET) -> tuple[dict, dict]:
    rows = _sheet_rows(sheet)
    intents = []
    for intent, k in KINDS.items():
        row = rows[k["row"]]
        if row["item"].strip() != intent:
            raise ValueError(f"{k['row']} is {row['item']!r}, not {intent!r}")
        intents.append(
            {
                "intent": intent,
                "sheet_row": k["row"],
                "decision": row[DECISION].strip().upper(),
                "high_risk": k["high_risk"],
                "conditional": k.get("conditional", False),
                "basis": k["basis"],
                "art50": k.get("art50", []),
                "supervisor_reading": " ".join(row["Sup_reading"].split()) or None,
                "supervisor_basis": " ".join(row["Sup_basis"].split()) or None,
                "supervisor_note": " ".join(row["Sup_note"].split()) or None,
            }
        )
    parts = []
    for s in SCOPE:
        row = rows[s["row"]]
        entry = {k: v for k, v in s.items() if k != "row"}
        entry = {
            "sheet_row": s["row"],
            "part": row["item"].strip(),
            **entry,
            "decision": row[DECISION].strip().upper(),
            "supervisor_note": " ".join(row["Sup_note"].split()) or None,
        }
        parts.append(entry)
    common = {"version": VERSION, "source": SHEET.as_posix().removeprefix("../")}
    kinds = {
        **common,
        "description": (
            "Which kind of AI system each action of the taxonomy is, read by the supervisor "
            "(second sheet, section A). Conditional readings fail closed: where the case does "
            "not say which side of the condition applies, the action is high-risk."
        ),
        "intents": intents,
    }
    scope = {
        **common,
        "description": (
            "Which kind of AI system the duties of each part of the EU AI Act govern, read by "
            "the supervisor (second sheet, section B). A rule applies to an action only where "
            "its part governs a kind of system the action is."
        ),
        "parts": parts,
    }
    return kinds, scope


def render(doc: dict) -> str:
    return json.dumps(doc, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="fail if not a fresh build")
    args = parser.parse_args()
    kinds, scope = build()
    stale = []
    for path, doc in ((KINDS_OUT, kinds), (SCOPE_OUT, scope)):
        text = render(doc)
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != text:
                stale.append(str(path))
        else:
            path.write_bytes(text.encode("utf-8"))
    if args.check:
        print("STALE: " + ", ".join(stale) if stale else "OK")
        return 1 if stale else 0
    print(
        f"{len(kinds['intents'])} intents -> {KINDS_OUT}; {len(scope['parts'])} parts -> {SCOPE_OUT}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
