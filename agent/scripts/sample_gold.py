import json
import random
from pathlib import Path

random.seed(42)

TARGETS = {
    "EU_AI_ACT": 10,
    "NIST_AI_RMF": 6,
    "NITI_PART1": 4,
    "NITI_PART2": 4,
    "CAC_ALGO": 3,
    "CAC_DEEP": 3,
}
IN_FILE = Path("corpus/clauses/clauses_tagged.jsonl")
OUT_FILE = Path("corpus/gold/gold_standard.jsonl")
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)

by_fw: dict[str, list] = {}
with IN_FILE.open(encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        by_fw.setdefault(c["framework"], []).append(c)

sample = []
for fw, n in TARGETS.items():
    sample.extend(random.sample(by_fw[fw], n))

with OUT_FILE.open("w", encoding="utf-8") as f:
    for c in sample:
        c["gold"] = {
            "text_correct": None,
            "anchor_correct": None,
            "segmentation_correct": None,
            "notes": "",
        }
        f.write(json.dumps(c, ensure_ascii=False) + "\n")

print(f"Wrote {len(sample)} clauses to {OUT_FILE}")
for fw, n in TARGETS.items():
    print(f"  {fw}: {n}")
