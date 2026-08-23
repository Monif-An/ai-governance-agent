import json
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_FILE = Path("corpus/schema/rule_schema.json")  # current (v1.1.0); v1.0.0.json is frozen
RULES_FILE = Path("corpus/rules/rules_enriched.jsonl")

schema = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
validator = Draft202012Validator(schema)

total = valid = invalid = 0
errors: list[tuple[str, str]] = []

with RULES_FILE.open(encoding="utf-8") as f:
    for line in f:
        rule = json.loads(line)
        total += 1
        errs = list(validator.iter_errors(rule))
        if errs:
            invalid += 1
            errors.append((rule.get("rule_id", "?"), errs[0].message))
        else:
            valid += 1

print(f"Schema : {SCHEMA_FILE}")
print(f"Rules  : {RULES_FILE}")
print(f"\nResults: {valid}/{total} valid  |  {invalid} invalid")
if errors:
    print("\nFirst 10 violations:")
    for rule_id, msg in errors[:10]:
        print(f"  {rule_id}: {msg}")
    if len(errors) > 10:
        print(f"  ... and {len(errors) - 10} more")
else:
    print(f"All rules conform to {SCHEMA_FILE.name}.")
