import json
import random
from pathlib import Path

random.seed(14)

TARGETS = {
    "EU_AI_ACT":   8,
    "NIST_AI_RMF": 4,
    "NITI_PART1":  2,
    "NITI_PART2":  2,
    "CAC_ALGO":    2,
    "CAC_DEEP":    2,
}

IN_FILE  = Path("corpus/rules/rules.jsonl")
OUT_FILE = Path("corpus/gold/gold_rules.jsonl")
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

by_fw: dict[str, list] = {}
with IN_FILE.open(encoding="utf-8") as f:
    for line in f:
        r = json.loads(line)
        by_fw.setdefault(r["framework"], []).append(r)

sample = []
for fw, n in TARGETS.items():
    pool = by_fw.get(fw, [])
    sample.extend(random.sample(pool, min(n, len(pool))))

with OUT_FILE.open("w", encoding="utf-8") as f:
    for r in sample:
        r["spot_check"] = {
            "sentence_in_source": None,
            "obligation_correct": None,
            "actor_correct":      None,
            "action_correct":     None,
            "missed_rules":       0,
            "notes":              "",
        }
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

print(f"Written {len(sample)} rules to {OUT_FILE}")
for fw, n in TARGETS.items():
    print(f"  {fw}: {min(n, len(by_fw.get(fw, [])))} rules")
