"""Write the corpus-freeze manifest (M3a-P30Y, step 47 of the implementation plan).

    python scripts/freeze_corpus.py --version 1.0 --corpus-commit <sha>   # from agent/

Records the sha256 of every file the decision chain and the case generator read, so
that ``tests/test_corpus_freeze.py`` fails loudly if any of them changes. A deliberate
change to the corpus is a new freeze: re-run this with the next version, update
``docs/CORPUS_FREEZE.md`` and tag the commit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

MANIFEST = Path("corpus/corpus_freeze.json")
FROZEN_DIRS = (
    "corpus/processed",
    "corpus/clauses",
    "corpus/rules",
    "corpus/glossary",
    "corpus/taxonomy",
)
FROZEN_FILES = ("corpus/schema/rule_schema.json", "corpus/schema/clause_map_schema.json")


def frozen_paths() -> list[Path]:
    """Every frozen file, in a stable order."""
    paths = [p for d in FROZEN_DIRS for p in Path(d).iterdir() if p.is_file()]
    return sorted(paths + [Path(f) for f in FROZEN_FILES], key=lambda p: p.as_posix())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--corpus-commit", required=True)
    args = parser.parse_args()

    manifest = {
        "version": args.version,
        "date": date.today().isoformat(),
        "corpus_commit": args.corpus_commit,
        "files": {p.as_posix(): sha256(p) for p in frozen_paths()},
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(manifest['files'])} files frozen -> {MANIFEST}")


if __name__ == "__main__":
    main()
