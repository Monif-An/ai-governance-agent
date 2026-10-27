from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_PKG_ROOT = Path(__file__).parent.parent

GLOSSARY_PATH = _PKG_ROOT / "corpus" / "glossary" / "glossary.json"
IN_PATH = _PKG_ROOT / "corpus" / "clauses" / "clauses.jsonl"
OUT_PATH = _PKG_ROOT / "corpus" / "clauses" / "clauses_tagged.jsonl"


def phrase_pattern(phrase: str) -> str:
    """A literal phrase as a regex whose spaces also match a line break (M3a-P30W).

    Clause text keeps the PDF's line breaks, so "market surveillance authority" is
    often stored as "market\\nsurveillance authority".
    """
    return r"\s+".join(re.escape(word) for word in phrase.split())


def load_glossary(path: Path) -> dict[str, list[re.Pattern]]:
    """Return {canonical_term: [compiled alias patterns]}."""
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    result: dict[str, list[re.Pattern]] = {}
    for entry in data["terms"]:
        patterns = [
            re.compile(r"\b" + phrase_pattern(alias) + r"\b", re.IGNORECASE)
            for alias in entry["aliases"]
        ]
        result[entry["term"]] = patterns
    return result


def tag_clause(raw_text: str, glossary: dict[str, list[re.Pattern]]) -> list[str]:
    """Return sorted list of canonical terms found in raw_text."""
    matched: set[str] = set()
    for term, patterns in glossary.items():
        for pat in patterns:
            if pat.search(raw_text):
                matched.add(term)
                break  # one alias match is enough per term
    return sorted(matched)


def tag_all(in_file: Path, out_file: Path, glossary_file: Path) -> int:
    """Tag every clause; return clause count written."""
    glossary = load_glossary(glossary_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with (
        in_file.open(encoding="utf-8") as fin,
        out_file.open("w", encoding="utf-8", newline="\n") as fout,
    ):
        for line in fin:
            line = line.strip()
            if not line:
                continue
            clause = json.loads(line)
            clause["terms"] = tag_clause(clause["raw_text"], glossary)
            fout.write(json.dumps(clause, ensure_ascii=False) + "\n")
            count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Tag clauses with controlled glossary terms.")
    parser.add_argument("--in", dest="in_file", default=str(IN_PATH))
    parser.add_argument("--out", dest="out_file", default=str(OUT_PATH))
    parser.add_argument("--glossary", default=str(GLOSSARY_PATH))
    args = parser.parse_args()

    in_file = Path(args.in_file)
    out_file = Path(args.out_file)
    glossary_file = Path(args.glossary)

    if not in_file.exists():
        sys.exit(f"Input file not found: {in_file}")
    if not glossary_file.exists():
        sys.exit(f"Glossary file not found: {glossary_file}")

    count = tag_all(in_file, out_file, glossary_file)
    print(f"Tagged {count} clauses -> {out_file}")


if __name__ == "__main__":
    main()
