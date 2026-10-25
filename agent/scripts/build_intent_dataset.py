"""Build the action-intent training set from the grammar (M3b-P32).

Writes corpus/intents/train.jsonl and manifest.json. The seed comes from
config/reproducibility.json and nowhere else, so the same grammar and seed give a
byte-identical training set. Refuses to build from a grammar with problems.

    python scripts/build_intent_dataset.py
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.intent_data import (  # noqa: E402
    GRAMMAR_PATH,
    INTENTS_DIR,
    PER_INTENT,
    TRAIN_PATH,
    generate,
    grammar_problems,
    load_grammar,
    load_seed,
    write_examples,
)
from src.taxonomy import TaxonomyLoader  # noqa: E402

MANIFEST = INTENTS_DIR / "manifest.json"


def main() -> int:
    taxonomy = TaxonomyLoader()
    grammar = load_grammar()
    problems = grammar_problems(grammar, taxonomy)
    if problems:
        print(f"ERROR: the grammar has {len(problems)} problem(s):", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        return 1

    seed = load_seed("intent_dataset")
    examples = generate(grammar, seed, taxonomy)
    write_examples(examples, TRAIN_PATH)

    manifest = {
        "description": "Provenance of corpus/intents/train.jsonl; rebuild and compare.",
        "taxonomy_version": taxonomy.taxonomy_version,
        "grammar_version": grammar["grammar_version"],
        "grammar_sha256": hashlib.sha256(GRAMMAR_PATH.read_bytes()).hexdigest(),
        "seed": seed,
        "per_intent_target": PER_INTENT,
        "records": len(examples),
        "train_sha256": hashlib.sha256(TRAIN_PATH.read_bytes()).hexdigest(),
        "per_intent": dict(sorted(Counter(str(e.intent) for e in examples).items())),
        "per_register": dict(sorted(Counter(e.text_register.value for e in examples).items())),
        "per_source": dict(sorted(Counter(e.source.value for e in examples).items())),
        "frames": len({e.frame_id for e in examples}),
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    short = {k: v for k, v in manifest["per_intent"].items() if v < PER_INTENT}
    print(f"Wrote {len(examples)} records to {TRAIN_PATH} (seed {seed})")
    print(f"  per register: {manifest['per_register']}")
    if short:
        print(f"  below the {PER_INTENT} target: {short}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
