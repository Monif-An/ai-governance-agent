"""Tests for plot_overlay.py outputs and underlying data integrity."""

import json
import sqlite3
from pathlib import Path

OVERLAY_DIR = Path("corpus/overlay")
RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
DB_FILE = OVERLAY_DIR / "overlay.db"

EXPECTED_FRAMEWORKS = {
    "EU_AI_ACT",
    "NIST_AI_RMF",
    "NITI_PART1",
    "NITI_PART2",
    "CAC_ALGO",
    "CAC_DEEP",
}


def test_heatmap_file_created():
    f = OVERLAY_DIR / "heatmap_coverage.png"
    assert f.exists(), "heatmap_coverage.png not found"
    assert f.stat().st_size > 0, "heatmap_coverage.png is empty"


def test_principles_chart_created():
    f = OVERLAY_DIR / "principles_by_framework.png"
    assert f.exists(), "principles_by_framework.png not found"
    assert f.stat().st_size > 0, "principles_by_framework.png is empty"


def test_obligation_chart_created():
    f = OVERLAY_DIR / "obligation_by_framework.png"
    assert f.exists(), "obligation_by_framework.png not found"
    assert f.stat().st_size > 0, "obligation_by_framework.png is empty"


def test_heatmap_categories_present():
    # M3a-P30Y: the overlay had not been rebuilt since M2b-P20. Rebuilt, it shows four
    # of the five categories: since P30H no rule carries `autonomy` (it was only ever
    # reached through the dropped prohibited_practice -> autonomy coupling). Autonomy
    # is now read from `autonomy_level`, the third index, not from a category.
    con = sqlite3.connect(DB_FILE)
    present = {
        r[0] for r in con.execute("SELECT DISTINCT category FROM rules WHERE category IS NOT NULL")
    }
    con.close()
    assert present == {"safety", "oversight", "transparency", "ethics"}


def test_all_six_frameworks_in_db():
    con = sqlite3.connect(DB_FILE)
    fws = {r[0] for r in con.execute("SELECT DISTINCT framework FROM rules").fetchall()}
    con.close()
    assert fws == EXPECTED_FRAMEWORKS, f"Framework mismatch: {fws}"


def test_principle_fields_nonempty():
    count = 0
    with RULES_FILE.open(encoding="utf-8") as fh:
        for line in fh:
            if json.loads(line).get("ethical_principle"):
                count += 1
    assert count > 0, "No rules have a non-empty ethical_principle field"


def _csv(name: str) -> dict[str, list[int]]:
    lines = (OVERLAY_DIR / name).read_text(encoding="utf-8").splitlines()
    return {line.split(",")[0]: [int(c) for c in line.split(",")[1:]] for line in lines[1:]}


def test_autonomy_chart_created():
    f = OVERLAY_DIR / "autonomy_by_framework.png"
    assert f.exists() and f.stat().st_size > 0


def test_autonomy_by_framework_covers_every_rule():
    # M3a-P30Y (G-03): the third index, autonomy_level, has its own view
    view = _csv("autonomy_by_framework.csv")
    rules = [json.loads(line) for line in RULES_FILE.read_text(encoding="utf-8").splitlines()]
    assert sum(sum(counts) for counts in view.values()) == len(rules)
    assert view["fully_autonomous"] == [0] * len(EXPECTED_FRAMEWORKS)


def test_autonomy_by_domain_matches_the_engine_scope():
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from src.config import AgentConfig

    view = _csv("autonomy_by_domain.csv")
    rules = [json.loads(line) for line in RULES_FILE.read_text(encoding="utf-8").splitlines()]
    config = AgentConfig()
    for i, domain in enumerate(["education", "healthcare"]):
        scope = config.domains_for(domain)
        for level, counts in view.items():
            expected = sum(
                1
                for r in rules
                if r["autonomy_level"] == level and scope & set(r["applicable_domains"])
            )
            assert counts[i] == expected, (domain, level)
