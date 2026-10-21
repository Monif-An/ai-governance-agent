import json
from collections import defaultdict
from pathlib import Path

GOLD = Path("corpus/gold/gold_rules.jsonl")

# Spot-check extraction precision over the 20-rule sample of step 14 — of the rules the
# pipeline extracted, how many are faithful to their source clause.
#
# This is NOT the Policy Parsing Accuracy acceptance criterion of FS §7 (>= 90% over the
# 30-clause gold standard); that one lives in eval_gold.py. The two measure different
# things over different samples, and their thresholds are deliberately not equal.
TARGET_SPOTCHECK_PRECISION = 70.0

total = correct = 0
total_missed = 0
errors = []
skipped = []
by_fw: dict[str, list[bool]] = defaultdict(list)

with GOLD.open(encoding="utf-8") as f:
    for line in f:
        r = json.loads(line)
        sc = r["spot_check"]
        if sc["sentence_in_source"] is None:
            skipped.append(r["rule_id"])
            continue
        total += 1
        total_missed += sc.get("missed_rules", 0)
        passed = (
            sc["sentence_in_source"]
            and sc["obligation_correct"]
            and sc["actor_correct"]
            and sc["action_correct"]
        )
        by_fw[r["framework"]].append(passed)
        if passed:
            correct += 1
        else:
            errors.append(r["rule_id"])

if skipped:
    print(f"WARNING: {len(skipped)} rule(s) not yet annotated — skipped")

if total == 0:
    print("No annotated rules found.")
else:
    precision = correct / total * 100
    recall_denom = total + total_missed
    recall = total / recall_denom * 100 if recall_denom else 100.0
    print(f"\nPrecision: {correct}/{total} = {precision:.1f}%")
    verdict = "PASS" if precision >= TARGET_SPOTCHECK_PRECISION else "FAIL"
    print(f"Spot-check precision target >= {TARGET_SPOTCHECK_PRECISION:.0f}%  ->  {verdict}")
    print(f"Recall (estimated): {total}/{recall_denom} = {recall:.1f}%")

    print("\nPer-framework breakdown:")
    for fw in ["EU_AI_ACT", "NIST_AI_RMF", "NITI_PART1", "NITI_PART2", "CAC_ALGO", "CAC_DEEP"]:
        results = by_fw.get(fw, [])
        if results:
            fw_c = sum(results)
            fw_t = len(results)
            print(f"  {fw:<16} {fw_c}/{fw_t} = {fw_c/fw_t*100:5.1f}%")

    if errors:
        print(f"\nFailed rules ({len(errors)}):")
        for e in errors:
            print(f"  {e}")
