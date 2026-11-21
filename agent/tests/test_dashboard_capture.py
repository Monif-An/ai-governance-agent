"""The committed dashboard capture for Figure 6.3 (M6-P59).

Screenshots vary with fonts and the machine, so they are not byte-tested: the record
(``dashboard_capture.json``) must name every screen, every named screen must be a real
PNG of the recorded size, and none may be a blank page.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

FIGURES = Path(__file__).resolve().parent.parent / "reproducibility" / "figures"
RECORD = FIGURES / "dashboard_capture.json"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _record() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def _png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    assert head[:8] == PNG_SIGNATURE, f"{path.name} is not a PNG"
    assert head[12:16] == b"IHDR"
    return struct.unpack(">II", head[16:24])


def test_record_names_the_capture():
    r = _record()
    for key in ("date", "browser", "window", "cases", "review_recorded", "screens"):
        assert key in r
    assert r["review_recorded"]["reviewer_id"] == "rev-supervisor"
    assert r["review_recorded"]["case"] == r["cases"]["blocked_reviewed"]
    assert r["cases"]["blocked_unreviewed"] != r["cases"]["blocked_reviewed"]


def test_every_screen_is_a_png_of_the_recorded_size():
    r = _record()
    assert {"dashboard_queue.png", "dashboard_case_blocked.png", "dashboard_audit.png"} <= set(
        r["screens"]
    )
    for name, screen in r["screens"].items():
        path = FIGURES / name
        assert path.exists(), name
        assert _png_size(path) == (r["window"]["width"], screen["height"]), name


def test_no_screen_is_blank():
    # A page captured before Angular rendered is a near-uniform image of a few kilobytes.
    for name in _record()["screens"]:
        assert (FIGURES / name).stat().st_size > 50_000, name


def test_no_screen_left_unrecorded():
    on_disk = {p.name for p in FIGURES.glob("dashboard_*.png")}
    assert on_disk == set(_record()["screens"])
