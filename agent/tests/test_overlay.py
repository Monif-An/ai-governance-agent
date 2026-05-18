"""Hermetic overlay SQL logic tests using in-memory SQLite."""

import sqlite3

import pytest

FRAMEWORKS = ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]

SAMPLE_RULES = [
    # rule_id, clause_id, framework, source_anchor, actor, obligation, action,
    # condition, sanction, confidence, raw_sentence, category, severity,
    # action_class, oversight_required, affected_actors, applicable_domains, ethical_principle
    (
        "R01",
        "EU-1",
        "EU_AI_ACT",
        "EU-Art1",
        None,
        "mandatory",
        "ensure",
        None,
        None,
        1.0,
        "s",
        "safety",
        "high",
        "mandate",
        1,
        "[]",
        "[]",
        "[]",
    ),
    (
        "R02",
        "EU-2",
        "EU_AI_ACT",
        "EU-Art2",
        None,
        "prohibited",
        "ban",
        None,
        None,
        1.0,
        "s",
        "safety",
        "critical",
        "prohibit",
        0,
        "[]",
        "[]",
        "[]",
    ),
    (
        "R03",
        "NI-1",
        "NIST_AI_RMF",
        "NIST-1",
        None,
        "mandatory",
        "assess",
        None,
        None,
        0.8,
        "s",
        "safety",
        "high",
        "mandate",
        1,
        "[]",
        "[]",
        "[]",
    ),
    (
        "R04",
        "NI-2",
        "NIST_AI_RMF",
        "NIST-2",
        None,
        "recommended",
        "review",
        None,
        None,
        0.6,
        "s",
        "oversight",
        "medium",
        "recommend",
        1,
        "[]",
        "[]",
        "[]",
    ),
    (
        "R05",
        "CA-1",
        "CAC_ALGO",
        "CAC-Art1",
        None,
        "mandatory",
        "disclose",
        None,
        None,
        1.0,
        "s",
        "transparency",
        "high",
        "mandate",
        0,
        "[]",
        "[]",
        "[]",
    ),
]

FW_COLS_SQL = ",\n           ".join(
    f"SUM(CASE WHEN framework='{fw}' THEN 1 ELSE 0 END) AS {fw}" for fw in FRAMEWORKS
)

SETUP_SQL = f"""
CREATE TABLE rules (
    rule_id TEXT, clause_id TEXT, framework TEXT, source_anchor TEXT,
    actor TEXT, obligation TEXT, action TEXT, condition TEXT,
    sanction TEXT, confidence REAL, raw_sentence TEXT, category TEXT,
    severity TEXT, action_class TEXT, oversight_required INTEGER,
    affected_actors TEXT, applicable_domains TEXT, ethical_principle TEXT
);
CREATE VIEW overlay_long AS
    SELECT framework,
           COALESCE(category, 'null') AS category,
           obligation,
           COUNT(*) AS rule_count
    FROM rules
    GROUP BY framework, category, obligation
    ORDER BY category, obligation, framework;
CREATE VIEW overlay_wide AS
    SELECT COALESCE(category, 'null') AS category,
           obligation,
           {FW_COLS_SQL}
    FROM rules
    GROUP BY category, obligation
    ORDER BY category, obligation;
"""


@pytest.fixture
def con():
    c = sqlite3.connect(":memory:")
    c.executescript(SETUP_SQL)
    c.executemany("INSERT INTO rules VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", SAMPLE_RULES)
    c.commit()
    yield c
    c.close()


def test_overlay_long_row_count(con):
    rows = con.execute("SELECT * FROM overlay_long").fetchall()
    # 5 distinct (framework, category, obligation) combos in SAMPLE_RULES
    assert len(rows) == 5


def test_overlay_long_eu_safety_mandatory(con):
    row = con.execute(
        "SELECT rule_count FROM overlay_long "
        "WHERE framework='EU_AI_ACT' AND category='safety' AND obligation='mandatory'"
    ).fetchone()
    assert row is not None
    assert row[0] == 1


def test_overlay_wide_has_six_columns(con):
    cols = [d[0] for d in con.execute("SELECT * FROM overlay_wide").description]
    for fw in FRAMEWORKS:
        assert fw in cols


def test_overlay_wide_coverage_counts(con):
    row = con.execute(
        "SELECT EU_AI_ACT, NIST_AI_RMF, CAC_ALGO FROM overlay_wide "
        "WHERE category='safety' AND obligation='mandatory'"
    ).fetchone()
    assert row == (1, 1, 0)


def test_overlay_wide_no_negative(con):
    col_expr = ", ".join(FRAMEWORKS)
    rows = con.execute(f"SELECT {col_expr} FROM overlay_wide").fetchall()
    for row in rows:
        assert all(v >= 0 for v in row)


def test_null_category_coalesced(con):
    con.execute(
        "INSERT INTO rules VALUES "
        "('R99','X-99','EU_AI_ACT','X',NULL,'permitted',NULL,NULL,NULL,0.6,'s',NULL,'low','permit',0,'[]','[]','[]')"
    )
    cats = [
        r[0]
        for r in con.execute(
            "SELECT category FROM overlay_long WHERE framework='EU_AI_ACT' AND obligation='permitted'"
        ).fetchall()
    ]
    assert "null" in cats
