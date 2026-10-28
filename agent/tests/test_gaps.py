"""Structural validation tests for corpus/overlay/gaps.json.

M3a-P30Y: the gaps were re-read against the current corpus. Every gap carries a
status; a closed gap keeps its M2b reading as history and says why it closed, and an
open gap's title must quote the count the overlay holds today.
"""

import json
import sqlite3
from pathlib import Path

GAPS: list[dict] = json.loads(Path("corpus/overlay/gaps.json").read_text(encoding="utf-8"))
DB_FILE = Path("corpus/overlay/overlay.db")
OPEN = [g for g in GAPS if g["status"] != "closed"]

REQUIRED_FIELDS = {
    "gap_id",
    "status",
    "status_note",
    "title",
    "category",
    "gap_type",
    "stronger",
    "weaker",
    "thesis_implication",
    "m2b",
}


def test_at_least_ten_gaps_and_seven_open():
    assert len(GAPS) >= 10
    assert len(OPEN) >= 7


def test_all_gaps_have_required_fields():
    for g in GAPS:
        missing = REQUIRED_FIELDS - set(g.keys())
        assert not missing, f"{g.get('gap_id','?')} missing: {missing}"


def test_ids_are_stable_and_unique():
    ids = [g["gap_id"] for g in GAPS]
    assert ids == [f"GAP-{n:02d}" for n in range(1, len(GAPS) + 1)]


def test_statuses_are_known():
    assert {g["status"] for g in GAPS} <= {"holds", "moved", "closed", "new"}


def test_open_gap_stronger_count_positive_and_above_weaker():
    for g in OPEN:
        stronger_n = g["stronger"]["rule_count"]
        assert stronger_n > 0, g["gap_id"]
        assert max(w["rule_count"] for w in g["weaker"]) < stronger_n, g["gap_id"]


def test_open_gap_title_quotes_the_live_count():
    for g in OPEN:
        assert f"= {g['stronger']['rule_count']}" in g["title"] or (
            f"{g['stronger']['rule_count']} rules" in g["title"]
        ), g["gap_id"]


def test_closed_gaps_keep_history_and_say_why():
    for g in GAPS:
        if g["status"] == "closed":
            assert g["m2b"] and g["m2b"]["title"] and len(g["status_note"]) > 40, g["gap_id"]
        if g["status"] == "new":
            assert g["m2b"] is None, g["gap_id"]


def test_counts_reproduce_from_the_overlay():
    con = sqlite3.connect(DB_FILE)

    def count(fw: str, cat: str, obl: str) -> int:
        return con.execute(
            "SELECT COUNT(*) FROM rules, json_each(rules.categories) AS c "
            "WHERE framework=? AND obligation=? AND c.value=?",
            (fw, obl, cat),
        ).fetchone()[0]

    for g in GAPS:
        s = g["stronger"]
        assert s["rule_count"] == count(s["framework"], g["category"], s["obligation"])
        for w in g["weaker"]:
            assert w["rule_count"] == count(w["framework"], g["category"], w["obligation"])
    con.close()


def test_sample_rules_have_source_anchor():
    for g in OPEN:
        for sr in g["stronger"]["sample_rules"]:
            assert sr.get("source_anchor"), f"{g['gap_id']}: sample_rule missing source_anchor"
