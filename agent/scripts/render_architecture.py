"""Render the architecture diagram from its text source (M6-P53, step 56).

    python scripts/render_architecture.py           # SVG + 300-dpi PNG into reproducibility/figures/

The source is ``agent/figures/architecture.dot``; ``{FREEZE}`` is filled in from
``agent/corpus/corpus_freeze.json`` so the label cannot go stale. Needs Graphviz ``dot``
(on PATH, in ``$DOT``, or in the default Windows install folder). The rendered files are
committed, so CI never needs Graphviz; the tests check the source's paths and the
committed SVG's freeze label.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

AGENT = Path(__file__).resolve().parent.parent
SOURCE = AGENT / "figures" / "architecture.dot"
OUT = AGENT / "reproducibility" / "figures"
FREEZE = AGENT / "corpus" / "corpus_freeze.json"


def freeze_version() -> str:
    return str(json.loads(FREEZE.read_text(encoding="utf-8"))["version"])


def source() -> str:
    return SOURCE.read_text(encoding="utf-8").replace("{FREEZE}", freeze_version())


def dot_binary() -> str:
    for candidate in (
        os.environ.get("DOT"),
        shutil.which("dot"),
        r"C:\Program Files\Graphviz\bin\dot.exe",
    ):
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Graphviz 'dot' not found: install Graphviz or set $DOT")


def render() -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    text = source().encode("utf-8")
    dot = dot_binary()
    paths = [OUT / "architecture.svg", OUT / "architecture.png"]
    for path, args in ((paths[0], ["-Tsvg"]), (paths[1], ["-Tpng", "-Gdpi=300"])):
        result = subprocess.run([dot, *args], input=text, capture_output=True, check=True)
        data = result.stdout
        if path.suffix == ".svg":
            data = data.replace(b"\r\n", b"\n")
        path.write_bytes(data)
    return paths


if __name__ == "__main__":
    for p in render():
        print(f"wrote {p.relative_to(AGENT)}")
    sys.exit(0)
