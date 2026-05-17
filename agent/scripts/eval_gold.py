import json
from collections import defaultdict
from pathlib import Path

GOLD = Path("corpus/gold/gold_standard.jsonl")

total = 0
correct = 0
errors = []
skipped = []
by_fw: dict[str, list[bool]] = defaultdict(list)

with GOLD.open(encoding="utf-8") as f:
    for line in f:
        c = json.loads(line)
        g = c["gold"]
        if g["text_correct"] is None:
            skipped.append(c["clause_id"])
            continue
        total += 1
        passed = g["text_correct"] and g["anchor_correct"] and g["segmentation_correct"]
        by_fw[c["framework"]].append(passed)
        if passed:
            correct += 1
        else:
            errors.append(c["clause_id"])

if skipped:
    print(f"WARNING: {len(skipped)} clause(s) not yet annotated - skipped:")
    for s in skipped:
        print(f"  {s}")

if total == 0:
    print("No annotated clauses found.")
else:
    acc = correct / total * 100
    print(f"\nParsing accuracy: {correct}/{total} = {acc:.1f}%")
    print(f"Target >= 90.0%  ->  {'PASS' if acc >= 90 else 'FAIL'}")

    print("\nPer-framework breakdown:")
    for fw in ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]:
        results = by_fw.get(fw, [])
        if results:
            fw_correct = sum(results)
            fw_total = len(results)
            fw_acc = fw_correct / fw_total * 100
            status = "PASS" if fw_acc >= 90 else "FAIL"
            print(f"  {fw:<16} {fw_correct}/{fw_total} = {fw_acc:5.1f}%  {status}")

    if errors:
        print(f"\nFailed extraction ({len(errors)}):")
        for e in errors:
            print(f"  {e}")
