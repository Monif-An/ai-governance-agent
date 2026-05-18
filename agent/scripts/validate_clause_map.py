import json
from pathlib import Path
from jsonschema import Draft202012Validator

SCHEMA_FILE = Path("corpus/schema/clause_map_schema.json")
MAP_FILE    = Path("corpus/clauses/clause_map.jsonl")

schema    = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
validator = Draft202012Validator(schema)

total = valid = invalid = 0
errors: list[tuple[str, str]] = []

with MAP_FILE.open(encoding="utf-8") as f:
    for line in f:
        rec = json.loads(line)
        total += 1
        errs = list(validator.iter_errors(rec))
        if errs:
            invalid += 1
            errors.append((rec.get("clause_id", "?"), errs[0].message))
        else:
            valid += 1

print(f"Schema : {SCHEMA_FILE}")
print(f"Map    : {MAP_FILE}")
print(f"\nResults: {valid}/{total} valid  |  {invalid} invalid")
if errors:
    print("\nFirst 10 violations:")
    for clause_id, msg in errors[:10]:
        print(f"  {clause_id}: {msg}")
    if len(errors) > 10:
        print(f"  ... and {len(errors) - 10} more")
else:
    print("All clause map records conform to clause_map_schema v1.")
