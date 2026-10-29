"""The corpus is frozen (M3a-P30Y): any change to a frozen file fails here.

M5's case generator, P30N's case studies and the thesis tables cite one corpus. A
deliberate change is a new freeze: ``scripts/freeze_corpus.py`` with the next version,
``docs/CORPUS_FREEZE.md`` updated, and a new tag.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

_ROOT = Path(__file__).parent.parent
_MANIFEST = json.loads((_ROOT / "corpus" / "corpus_freeze.json").read_text(encoding="utf-8"))
_DOC = (_ROOT.parent / "docs" / "CORPUS_FREEZE.md").read_text(encoding="utf-8")
_FROZEN_DIRS = ("processed", "clauses", "rules", "glossary", "taxonomy")


def test_every_frozen_file_is_unchanged() -> None:
    changed = [
        path
        for path, digest in _MANIFEST["files"].items()
        if hashlib.sha256((_ROOT / path).read_bytes()).hexdigest() != digest
    ]
    assert not changed, f"frozen corpus files changed: {changed}"


def test_no_file_was_added_to_a_frozen_directory() -> None:
    present = {
        p.relative_to(_ROOT).as_posix()
        for d in _FROZEN_DIRS
        for p in (_ROOT / "corpus" / d).iterdir()
        if p.is_file()
    }
    assert present <= set(_MANIFEST["files"])


def test_the_freeze_record_lists_every_hash() -> None:
    assert f"corpus-freeze-{_MANIFEST['version']}" in _DOC
    for path, digest in _MANIFEST["files"].items():
        assert f"`{path}`" in _DOC and digest in _DOC, path
