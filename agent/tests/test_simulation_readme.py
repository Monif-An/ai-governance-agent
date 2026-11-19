"""The M5 reproduction page names only files and commands that exist (M5-P51)."""

from __future__ import annotations

import re
from pathlib import Path

_AGENT = Path(__file__).parent.parent
_SIM = _AGENT / "reproducibility" / "simulation"
_README = _SIM / "README.md"


def _text() -> str:
    return _README.read_text(encoding="utf-8")


def test_every_file_in_its_tables_exists():
    names = set(re.findall(r"`([\w.\-]+\.(?:jsonl|json|md|png))`", _text()))
    found = {p.name for p in _SIM.rglob("*") if p.is_file()}
    docs = _AGENT.parent / "docs"
    missing = sorted(n for n in names if n not in found and not list(docs.rglob(n)))
    assert missing == []


def test_every_committed_output_is_described():
    text = _text()
    for p in _SIM.rglob("*"):
        if p.is_file() and p.name != "README.md":
            assert p.name in text, p.name


def test_named_paths_and_commands_exist():
    text = _text()
    assert (_AGENT / "scripts" / "plot_simulation.py").is_file()
    assert (_AGENT / "governance_eval" / "__main__.py").is_file()
    assert (_AGENT / "config" / "reproducibility.json").is_file()
    for d in ("Point47_Returned", "Point49_Returned", "Point50_Returned"):
        assert d in text and (_AGENT.parent / "docs" / "Supervisor Checks" / d).is_dir()
    for doc in ("SIMULATION_LABELLING_GUIDE.md", "Point47_M5_Decisions_Supervisor.md"):
        assert list((_AGENT.parent / "docs").rglob(doc)), doc
