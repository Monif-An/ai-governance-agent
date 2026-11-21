"""The thesis numbers sheet stays true to the artefacts (M6-P54)."""

from __future__ import annotations

import copy
import importlib.util
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "thesis_numbers_under_test", _AGENT / "scripts" / "thesis_numbers.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_registered_number_matches_its_artefact(script):
    entries = script.load()
    assert len(entries) >= 40
    assert script.problems(entries) == []
    assert script.main(["--check"]) == 0


def test_the_check_bites(script):
    entries = copy.deepcopy(script.load())
    entries[0]["as_written"] = "29/30"
    entries[1]["field"] = "targets.no_such_field"
    entries[2]["file"] = "Improvements/somewhere.json"
    found = script.problems(entries)
    assert any("the thesis says '29/30'" in p for p in found)
    assert any("cannot read" in p for p in found)
    assert any("not a committed artefact" in p for p in found)


def test_the_sheet_is_generated_from_the_registry(script):
    assert script.SHEET.read_bytes() == script.sheet(script.load()).encode("utf-8")


def test_chapter_7_is_found_after_the_table_of_contents(script):
    paragraphs = ["7.1 Metrics42", "8.1 Summary47", "7.1 Metrics", "body 0.988", "8.1 Summary", "x"]
    assert script.chapter7(paragraphs) == ["7.1 Metrics", "body 0.988"]
