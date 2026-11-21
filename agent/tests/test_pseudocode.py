"""Appendix C's pseudocode names only functions that exist (M6-P58)."""

from __future__ import annotations

import re
from pathlib import Path

_AGENT = Path(__file__).parent.parent
_DOC = _AGENT / "reproducibility" / "thesis" / "pseudocode.md"


def _references() -> list[tuple[str, str]]:
    """(file, function) for every `file::function` and every continued `::function`."""
    refs: list[tuple[str, str]] = []
    for line in _DOC.read_text(encoding="utf-8").splitlines():
        m = re.search(r"#\s*(\S+\.py)::(\w+)((?:,\s*::\w+)*)", line)
        if m:
            refs.append((m.group(1), m.group(2)))
            refs += [(m.group(1), f) for f in re.findall(r"::(\w+)", m.group(3))]
    return refs


def test_every_named_function_exists():
    refs = _references()
    assert len(refs) >= 15
    missing = []
    for file, func in refs:
        source = (_AGENT / file).read_text(encoding="utf-8")
        if not re.search(rf"^\s*def {func}\(", source, re.M):
            missing.append(f"{file}::{func}")
    assert missing == []


def test_the_floors_come_after_the_decision_in_the_code():
    # The pseudocode says the floors are applied last; the code must agree.
    code = (_AGENT / "src" / "decision_engine.py").read_text(encoding="utf-8")
    body = code[code.index("    def classify(") :]
    order = [
        body.index("elif hard_blocks:"),
        body.index("elif held_reviews:"),
        body.index("self._apply_out_of_coverage(action, decision)"),
        body.index("self._apply_low_confidence(action, decision)"),
        body.index("self._apply_unconfirmed_low_risk(action, decision)"),
        body.index("self._apply_local_overrides(action, context, decision)"),
    ]
    assert order == sorted(order)
