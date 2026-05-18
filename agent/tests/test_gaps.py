"""Structural validation tests for corpus/overlay/gaps.json."""

import json
from pathlib import Path

GAPS: list[dict] = json.loads(
    Path("corpus/overlay/gaps.json").read_text(encoding="utf-8")
)

REQUIRED_FIELDS = {"gap_id", "title", "category", "gap_type", "stronger", "weaker", "thesis_implication"}


def test_at_least_ten_gaps():
    assert len(GAPS) >= 10


def test_all_gaps_have_required_fields():
    for g in GAPS:
        missing = REQUIRED_FIELDS - set(g.keys())
        assert not missing, f"{g.get('gap_id','?')} missing: {missing}"


def test_stronger_rule_count_positive():
    for g in GAPS:
        assert g["stronger"]["rule_count"] > 0, (
            f"{g['gap_id']}: stronger rule_count must be > 0"
        )


def test_weaker_count_less_than_stronger():
    for g in GAPS:
        stronger_n = g["stronger"]["rule_count"]
        weaker_max = max(w["rule_count"] for w in g["weaker"])
        assert weaker_max < stronger_n, (
            f"{g['gap_id']}: weaker max {weaker_max} >= stronger {stronger_n}"
        )


def test_sample_rules_have_source_anchor():
    for g in GAPS:
        for sr in g["stronger"]["sample_rules"]:
            assert sr.get("source_anchor"), (
                f"{g['gap_id']}: sample_rule missing source_anchor"
            )


def test_gap_ids_unique():
    ids = [g["gap_id"] for g in GAPS]
    assert len(ids) == len(set(ids)), f"Duplicate gap_ids: {ids}"
