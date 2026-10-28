"""The committed overlay must track the committed corpus (M3a-P30Y, gap G-02).

The overlay was built once in M2b-P20 and then drifted through nine corpus events
(1,185 rows against 1,156 rules, missing five schema fields) because nothing
compared the two. These tests fail as soon as the corpus moves without a rebuild.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

_ROOT = Path(__file__).parent.parent
_RULES = _ROOT / "corpus" / "rules" / "rules_enriched.jsonl"
_OVERLAY = _ROOT / "corpus" / "overlay"
_SCHEMA = _ROOT / "corpus" / "schema" / "rule_schema.json"


def _rules() -> list[dict]:
    return [json.loads(line) for line in _RULES.read_text(encoding="utf-8").splitlines()]


def _db() -> sqlite3.Connection:
    return sqlite3.connect(_OVERLAY / "overlay.db")


def test_overlay_row_count_matches_corpus() -> None:
    con = _db()
    assert con.execute("SELECT COUNT(*) FROM rules").fetchone()[0] == len(_rules())
    con.close()


def test_overlay_holds_exactly_the_corpus_rules() -> None:
    con = _db()
    in_db = {r[0] for r in con.execute("SELECT rule_id FROM rules")}
    con.close()
    assert in_db == {r["rule_id"] for r in _rules()}


def test_overlay_carries_every_rule_schema_field() -> None:
    schema = json.loads(_SCHEMA.read_text(encoding="utf-8"))
    con = _db()
    columns = {row[1] for row in con.execute("PRAGMA table_info(rules)")}
    con.close()
    assert set(schema["properties"]) <= columns


def test_overlay_values_match_the_corpus() -> None:
    con = _db()
    con.row_factory = sqlite3.Row
    stored = {row["rule_id"]: row for row in con.execute("SELECT * FROM rules")}
    for rule in _rules():
        row = stored[rule["rule_id"]]
        for field in ("obligation", "severity", "category", "autonomy_level", "residue"):
            assert row[field] == rule.get(field), (rule["rule_id"], field)
        assert json.loads(row["categories"]) == rule.get("categories", [])
    con.close()


def test_csv_views_sum_to_the_row_count() -> None:
    n = len(_rules())
    with (_OVERLAY / "overlay_long.csv").open(encoding="utf-8", newline="") as f:
        assert sum(int(r["rule_count"]) for r in csv.DictReader(f)) == n
    with (_OVERLAY / "overlay_wide.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert (
        sum(int(v) for r in rows for k, v in r.items() if k not in ("category", "obligation")) == n
    )
