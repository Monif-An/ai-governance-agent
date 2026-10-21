"""One-off: seed the clause id registry from the committed corpus.

Run once, from `agent/`, before the first regeneration that uses the registry:

    python scripts/seed_clause_registry.py

Every clause in the committed `clauses.jsonl` keeps the ordinal it already has,
so the next pipeline run reproduces the corpus byte for byte. Re-running this
script is safe but unnecessary: it rebuilds the same file from the same input.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

from src.clause_ids import REGISTRY_DESCRIPTION, REGISTRY_VERSION, make_key

_PKG_ROOT = Path(__file__).parent.parent
CLAUSES = _PKG_ROOT / "corpus" / "clauses" / "clauses.jsonl"
REGISTRY = _PKG_ROOT / "corpus" / "clauses" / "clause_id_registry.json"

_ORDINAL_SUFFIX = re.compile(r"-(\d{4})$")


def main() -> None:
    raw = CLAUSES.read_bytes()
    entries: dict[str, int] = {}
    seen: defaultdict[tuple[str, str], int] = defaultdict(int)
    highest = 0

    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        clause = json.loads(line)
        clause_id = clause["clause_id"]
        match = _ORDINAL_SUFFIX.search(clause_id)
        if match is None:
            raise SystemExit(f"Clause id without a four-digit ordinal: {clause_id}")

        ordinal = int(match.group(1))
        stem = clause_id[: match.start()]
        framework = clause["framework"]

        seen[(framework, stem)] += 1
        key = make_key(framework, stem, seen[(framework, stem)], clause["raw_text"])
        if key in entries:
            raise SystemExit(f"Duplicate registry key built from {clause_id}: {key}")

        entries[key] = ordinal
        highest = max(highest, ordinal)

    document = {
        "registry_version": REGISTRY_VERSION,
        "description": REGISTRY_DESCRIPTION,
        "seeded_from": (
            f"clauses.jsonl ({len(entries)} clauses, sha256 "
            f"{hashlib.sha256(raw).hexdigest()[:24]})"
        ),
        "next_ordinal": highest + 1,
        "entries": {k: entries[k] for k in sorted(entries)},
    }

    with REGISTRY.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {len(entries)} entries to {REGISTRY}")
    print(f"  highest ordinal {highest}; next_ordinal {highest + 1}")


if __name__ == "__main__":
    main()
