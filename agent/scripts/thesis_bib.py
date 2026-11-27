"""The thesis bibliography in BibTeX, held true to the thesis's own reference list (M6-P61).

    python scripts/thesis_bib.py                    # check docs/thesis/references.bib
    python scripts/thesis_bib.py --from-docx PATH   # compare it with a thesis draft's references

``docs/thesis/references.bib`` holds one entry per thesis reference, in the thesis's order.
The comment line above each entry, ``% (n) <text>``, is that reference as the thesis prints it.
The check fails when:
- the entries are not numbered 1..N in order, or a key does not carry its number (``ref07_…``);
- a key repeats;
- an entry lacks a field its type requires;
- a field value is not found in its own thesis line. The fields come from the thesis and
  nothing else (no DOI, page range or detail added from outside).

``--from-docx`` (local; the thesis is not in the repository) lists every reference whose text in
the draft no longer equals its line in the .bib, and any reference added or removed.
"""

from __future__ import annotations

import argparse
import html
import re
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
BIB = REPO / "docs" / "thesis" / "references.bib"
REQUIRED = {
    "article": ("author", "title", "journal", "year"),
    "book": ("author", "title", "publisher", "year"),
    "inproceedings": ("author", "title", "booktitle", "year"),
    "techreport": ("author", "title", "institution", "year"),
    "misc": ("author", "title", "year"),
}
LINE = re.compile(r"^% \((\d+)\) (.+)$")
HEAD = re.compile(r"^@(\w+)\{([^,\s]+),\s*$")
FIELD = re.compile(r"^\s*(\w+)\s*=\s*\{", re.MULTILINE)


@dataclass
class Entry:
    number: int
    thesis_text: str
    kind: str
    key: str
    fields: dict[str, str] = field(default_factory=dict)


def _braced(text: str, start: int) -> tuple[str, int]:
    """The content of the brace group opening at ``text[start]``, and the index after it."""
    depth, i = 0, start
    while i < len(text):
        if text[i] == "{" and (i == 0 or text[i - 1] != "\\"):
            depth += 1
        elif text[i] == "}" and text[i - 1] != "\\":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i], i + 1
        i += 1
    raise ValueError(f"unbalanced braces from offset {start}")


def parse(text: str) -> list[Entry]:
    entries: list[Entry] = []
    lines = text.splitlines()
    pending: tuple[int, str] | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if m := LINE.match(line):
            pending = (int(m.group(1)), m.group(2))
        elif m := HEAD.match(line):
            if pending is None:
                raise ValueError(f"entry {m.group(2)} has no thesis line above it")
            entry = Entry(pending[0], pending[1], m.group(1).lower(), m.group(2))
            pending = None
            body: list[str] = []
            i += 1
            while i < len(lines) and lines[i].strip() != "}":
                body.append(lines[i])
                i += 1
            joined = "\n".join(body)
            pos = 0
            while fm := FIELD.search(joined, pos):
                value, pos = _braced(joined, fm.end() - 1)
                entry.fields[fm.group(1).lower()] = value
            entries.append(entry)
        i += 1
    return entries


def _plain(value: str) -> str:
    """A field value as the thesis would print it: no grouping braces, no TeX escapes."""
    value = value.replace("\\&", "&").replace("\\#", "#").replace("--", "–")
    return re.sub(r"\s+", " ", value.replace("{", "").replace("}", "")).strip()


def _pieces(name: str, value: str) -> list[str]:
    """The parts of a field that must each appear in the thesis line."""
    if name == "author":
        return [p for p in (_plain(a) for a in value.split(" and ")) if p != "others"]
    if name == "note":
        return [_plain(p) for p in value.split("; ")]
    return [_plain(value)]


def problems(entries: list[Entry]) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for expected, entry in enumerate(entries, 1):
        where = f"({entry.number}) {entry.key}"
        if entry.number != expected:
            found.append(f"{where}: numbered {entry.number}, expected {expected}")
        if not entry.key.startswith(f"ref{entry.number:02d}_"):
            found.append(f"{where}: key does not carry its number")
        if entry.key in seen:
            found.append(f"{where}: key repeats")
        seen.add(entry.key)
        required = REQUIRED.get(entry.kind)
        if required is None:
            found.append(f"{where}: unknown type @{entry.kind}")
            continue
        for name in required:
            if not entry.fields.get(name):
                found.append(f"{where}: @{entry.kind} lacks {name}")
        line = entry.thesis_text
        if "others" in entry.fields.get("author", "").split(" and ") and "et al." not in line:
            found.append(f"{where}: author ends in 'others' but the thesis line has no 'et al.'")
        for name, value in entry.fields.items():
            for piece in _pieces(name, value):
                if piece not in line:
                    found.append(f"{where}: {name} '{piece}' is not in the thesis line")
    return found


def docx_references(path: Path) -> list[tuple[int, str]]:
    """The numbered references after the REFERENCES heading of a thesis .docx."""
    xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8")
    paragraphs = []
    for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S):
        p = re.sub(r"<w:tab/>", "\t", p)
        paragraphs.append(html.unescape(re.sub(r"<[^>]+>", "", p)).strip())
    heads = [i for i, p in enumerate(paragraphs) if p == "REFERENCES"]
    if not heads:
        return []
    refs = []
    for p in paragraphs[heads[-1] + 1 :]:
        if m := re.match(r"^\((\d+)\)\s+(.+)$", p):
            refs.append((int(m.group(1)), m.group(2)))
        elif refs and p.isupper():
            break
    return refs


def compare(entries: list[Entry], refs: list[tuple[int, str]]) -> list[str]:
    found: list[str] = []
    bib = {e.number: e.thesis_text for e in entries}
    draft = dict(refs)
    for n in sorted(set(bib) | set(draft)):
        if n not in draft:
            found.append(f"({n}) in the .bib but not in the draft")
        elif n not in bib:
            found.append(f"({n}) in the draft but not in the .bib: {draft[n][:80]}")
        elif bib[n] != draft[n]:
            found.append(f"({n}) changed in the draft: {draft[n][:80]}")
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--from-docx", type=Path)
    args = parser.parse_args(argv)
    entries = parse(BIB.read_text(encoding="utf-8"))
    found = problems(entries)
    if args.from_docx:
        found += compare(entries, docx_references(args.from_docx))
    for line in found:
        print(line)
    if not found:
        print(f"OK: {len(entries)} references")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
