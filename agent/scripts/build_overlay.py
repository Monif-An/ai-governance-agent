import csv
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import AgentConfig  # noqa: E402

RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
OVERLAY_DIR = Path("corpus/overlay")
DB_FILE = OVERLAY_DIR / "overlay.db"
LONG_CSV = OVERLAY_DIR / "overlay_long.csv"
WIDE_CSV = OVERLAY_DIR / "overlay_wide.csv"
# M3a-P30Y (G-03): the third index of ADR-4 (autonomy level) gets its own views.
AUTONOMY_FW_CSV = OVERLAY_DIR / "autonomy_by_framework.csv"
AUTONOMY_DOMAIN_CSV = OVERLAY_DIR / "autonomy_by_domain.csv"

FRAMEWORKS = ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]
AUTONOMY_LEVELS = [
    "fully_autonomous",
    "human_on_the_loop",
    "human_in_the_loop",
    "advisory",
    "unspecified",
]
MVP_DOMAINS = ["education", "healthcare"]

OVERLAY_DIR.mkdir(exist_ok=True)

rules = []
with RULES_FILE.open(encoding="utf-8") as f:
    for line in f:
        rules.append(json.loads(line))

if DB_FILE.exists():
    DB_FILE.unlink()

con = sqlite3.connect(DB_FILE)
cur = con.cursor()

# One row per rule-schema property: (column, SQL type, how to store it). The DDL and
# the INSERT are both built from this list, so their arity cannot drift apart.
# M3a-P30Y: the last five (schema v1.1.0-v1.3.0) were missing since M2b-P20; they
# are appended so every earlier column keeps its position.
_LIST = json.dumps
COLUMNS: list[tuple[str, str, object]] = [
    ("rule_id", "TEXT NOT NULL", None),
    ("clause_id", "TEXT NOT NULL", None),
    ("framework", "TEXT NOT NULL", None),
    ("source_anchor", "TEXT", None),
    ("actor", "TEXT", None),
    ("obligation", "TEXT NOT NULL", None),
    ("action", "TEXT", None),
    ("condition", "TEXT", None),
    ("sanction", "TEXT", None),
    ("confidence", "REAL", None),
    ("raw_sentence", "TEXT", None),
    ("category", "TEXT", None),
    ("severity", "TEXT", None),
    ("action_class", "TEXT", None),
    ("oversight_required", "INTEGER", int),
    ("affected_actors", "TEXT", _LIST),
    ("applicable_domains", "TEXT", _LIST),
    ("ethical_principle", "TEXT", _LIST),
    ("categories", "TEXT", _LIST),
    ("autonomy_level", "TEXT", None),
    ("principle_source", "TEXT", None),
    ("residue", "TEXT", None),
    ("manual_review_required", "INTEGER", int),
    # v1.4.0 (M3a-P30AD): the party a rule binds, and duty / exception.
    ("obligated_party", "TEXT", None),
    ("rule_kind", "TEXT", None),
]
_LIST_DEFAULT = {"affected_actors", "applicable_domains", "ethical_principle", "categories"}


def _row(r: dict) -> tuple:
    values = []
    for name, _sql, encode in COLUMNS:
        value = r.get(name, [] if name in _LIST_DEFAULT else None)
        values.append(encode(value) if encode is not None and value is not None else value)  # type: ignore[operator]
    return tuple(values)


cur.execute(
    "CREATE TABLE rules (\n    "
    + ",\n    ".join(f"{name} {sql}" for name, sql, _ in COLUMNS)
    + "\n)"
)
cur.executemany(
    f"INSERT INTO rules VALUES ({','.join('?' * len(COLUMNS))})", [_row(r) for r in rules]
)
assert cur.execute("SELECT COUNT(*) FROM rules").fetchone()[0] == len(rules)

cur.executescript(
    """
CREATE INDEX idx_framework            ON rules(framework);
CREATE INDEX idx_category             ON rules(category);
CREATE INDEX idx_obligation           ON rules(obligation);
CREATE INDEX idx_category_obligation  ON rules(category, obligation);
"""
)

fw_cols = ",\n           ".join(
    f"SUM(CASE WHEN framework='{fw}' THEN 1 ELSE 0 END) AS {fw}" for fw in FRAMEWORKS
)

cur.executescript(
    f"""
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
           {fw_cols}
    FROM rules
    GROUP BY category, obligation
    ORDER BY category, obligation;
"""
)

con.commit()

long_rows = cur.execute("SELECT * FROM overlay_long").fetchall()
wide_rows = cur.execute("SELECT * FROM overlay_wide").fetchall()

# LF line ends, as .gitattributes and the mixed-line-ending hook require (P30Y)
with LONG_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["framework", "category", "obligation", "rule_count"])
    writer.writerows(long_rows)

with WIDE_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["category", "obligation"] + FRAMEWORKS)
    writer.writerows(wide_rows)

# Autonomy level x framework, every level listed even at zero: that no framework
# contemplates fully autonomous operation is itself a finding.
autonomy_rows = [
    [level]
    + [
        cur.execute(
            "SELECT COUNT(*) FROM rules WHERE framework=? AND autonomy_level=?", (fw, level)
        ).fetchone()[0]
        for fw in FRAMEWORKS
    ]
    for level in AUTONOMY_LEVELS
]
with AUTONOMY_FW_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["autonomy_level"] + FRAMEWORKS)
    writer.writerows(autonomy_rows)

# Autonomy level x MVP domain. A rule applies to a domain the way the RuleEngine
# matches it: its applicable_domains meet the domain plus the scope tags the domain
# inherits (AgentConfig.domains_for; P30D: education and healthcare inherit
# high_risk_systems, not general).
config = AgentConfig()
domain_rows = []
for level in AUTONOMY_LEVELS:
    row: list[object] = [level]
    for domain in MVP_DOMAINS:
        scope = config.domains_for(domain)
        row.append(
            sum(
                1
                for r in rules
                if r.get("autonomy_level") == level and scope & set(r.get("applicable_domains", []))
            )
        )
    domain_rows.append(row)
with AUTONOMY_DOMAIN_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(["autonomy_level"] + MVP_DOMAINS)
    writer.writerows(domain_rows)

con.close()

print(f"Database  : {DB_FILE}")
print(f"Long CSV  : {LONG_CSV}")
print(f"Wide CSV  : {WIDE_CSV}")
print(f"\nLoaded {len(rules)} rules into overlay.db.")
print(f"overlay_long: {len(long_rows)} rows  |  overlay_wide: {len(wide_rows)} rows")
print()
print(f"{'category':<14} {'obligation':<12}" + "".join(f"  {fw:<12}" for fw in FRAMEWORKS))
print("-" * (26 + 14 * len(FRAMEWORKS)))
for row in wide_rows:
    cat, obl, *counts = row
    print(f"{cat:<14} {obl:<12}" + "".join(f"  {c:<12}" for c in counts))
print(f"\nAutonomy  : {AUTONOMY_FW_CSV}  |  {AUTONOMY_DOMAIN_CSV}")
for row in autonomy_rows:
    print(f"{row[0]:<18}" + "".join(f"  {c:<8}" for c in row[1:]))
print("by domain:", {r[0]: r[1:] for r in domain_rows})
