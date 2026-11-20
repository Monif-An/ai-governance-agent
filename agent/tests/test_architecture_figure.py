"""The architecture diagram cannot drift from the code (M6-P53).

Every box in the text source names the repository path it stands for; each must exist.
The committed SVG carries the corpus freeze version from the manifest.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent
_REPO = _AGENT.parent


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "render_architecture_under_test", _AGENT / "scripts" / "render_architecture.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _nodes(text: str) -> dict[str, str]:
    """node id -> its attribute list, for every node statement (not edges, not defaults)."""
    out = {}
    for m in re.finditer(r"^\s*(\w+)\s*\[(.*?)\];", text, re.M | re.S):
        if m.group(1) not in ("graph", "node", "edge"):
            out[m.group(1)] = m.group(2)
    return out


def test_every_box_names_a_path_that_exists(script):
    nodes = _nodes(script.SOURCE.read_text(encoding="utf-8"))
    assert len(nodes) >= 20
    missing = {}
    for name, attrs in nodes.items():
        m = re.search(r'path="([^"]+)"', attrs)
        assert m, f"{name} has no path"
        if not (_REPO / m.group(1)).exists():
            missing[name] = m.group(1)
    assert missing == {}


def test_the_human_review_loop_and_the_audit_trail_are_drawn(script):
    nodes = _nodes(script.SOURCE.read_text(encoding="utf-8"))
    for name in ("queue", "reviewer", "trail", "store", "export", "policy"):
        assert name in nodes


def test_the_rendered_figure_carries_the_freeze_version(script):
    svg = (script.OUT / "architecture.svg").read_text(encoding="utf-8")
    assert f"freeze {script.freeze_version()}" in svg
    assert "{FREEZE}" not in svg
    assert (script.OUT / "architecture.png").stat().st_size > 10_000


@pytest.mark.skipif(
    not (shutil.which("dot") or Path(r"C:\Program Files\Graphviz\bin\dot.exe").exists()),
    reason="Graphviz is not installed here (the rendered files are committed)",
)
def test_the_committed_svg_is_what_the_source_renders(script, tmp_path, monkeypatch):
    committed = (script.OUT / "architecture.svg").read_bytes()
    monkeypatch.setattr(script, "OUT", tmp_path)
    script.render()
    assert (tmp_path / "architecture.svg").read_bytes() == committed
