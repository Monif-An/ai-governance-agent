import csv
import json
import sqlite3
from pathlib import Path

RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")
OVERLAY_DIR = Path("corpus/overlay")
DB_FILE = OVERLAY_DIR / "overlay.db"
LONG_CSV = OVERLAY_DIR / "overlay_long.csv"
WIDE_CSV = OVERLAY_DIR / "overlay_wide.csv"

FRAMEWORKS = ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]

OVERLAY_DIR.mkdir(exist_ok=True)

rules = []
with RULES_FILE.open(encoding="utf-8") as f:
    for line in f:
        rules.append(json.loads(line))

if DB_FILE.exists():
    DB_FILE.unlink()

con = sqlite3.connect(DB_FILE)
cur = con.cursor()

cur.executescript(
    """
CREATE TABLE rules (
    rule_id           TEXT NOT NULL,
    clause_id         TEXT NOT NULL,
    framework         TEXT NOT NULL,
    source_anchor     TEXT,
    actor             TEXT,
    obligation        TEXT NOT NULL,
    action            TEXT,
    condition         TEXT,
    sanction          TEXT,
    confidence        REAL,
    raw_sentence      TEXT,
    category          TEXT,
    severity          TEXT,
    action_class      TEXT,
    oversight_required INTEGER,
    affected_actors   TEXT,
    applicable_domains TEXT,
    ethical_principle TEXT
);
"""
)

cur.executemany(
    "INSERT INTO rules VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
    [
        (
            r["rule_id"],
            r["clause_id"],
            r["framework"],
            r.get("source_anchor"),
            r.get("actor"),
            r["obligation"],
            r.get("action"),
            r.get("condition"),
            r.get("sanction"),
            r.get("confidence"),
            r["raw_sentence"],
            r.get("category"),
            r["severity"],
            r["action_class"],
            int(r["oversight_required"]),
            json.dumps(r.get("affected_actors", [])),
            json.dumps(r.get("applicable_domains", [])),
            json.dumps(r.get("ethical_principle", [])),
        )
        for r in rules
    ],
)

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

with LONG_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["framework", "category", "obligation", "rule_count"])
    writer.writerows(long_rows)

with WIDE_CSV.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["category", "obligation"] + FRAMEWORKS)
    writer.writerows(wide_rows)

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
