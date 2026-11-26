"""The thesis numbers sheet stays true to the artefacts (M6-P54)."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import zipfile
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


def _docx(path: Path, paragraphs: list[str]) -> Path:
    """A minimal .docx: one Word paragraph per string, text split over two runs."""
    body = "".join(
        f'<w:p><w:r><w:t>{p[: len(p) // 2]}</w:t></w:r><w:r><w:t xml:space="preserve">'
        f"{p[len(p) // 2 :]}</w:t></w:r></w:p>"
        for p in paragraphs
    )
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)
    return path


def test_presend_finds_markers_ids_and_tool_names(script, tmp_path):
    entries = [{"id": "KAPPA_STRUCTURED", "as_written": "0.960", "where": "7.4"}]
    draft = _docx(
        tmp_path / "draft.docx",
        [
            "**[REVISED C-41]** Cohen's kappa was 0.960.",
            "[KAPPA_STRUCTURED, FT_HELDOUT_N]",
            "Date: [DATE]",
            "Status [as at submission]",
            "[KEEP] text kept as it was",
            "Assistant Professor, reference [12]",
        ],
    )
    report = script.docx_report(draft, entries)
    markers = [r for r in report if r.startswith("draft marker left")]
    assert [m.split("'")[1] for m in markers] == [
        "[REVISED C-41]",
        "[DATE]",
        "[as at submission]",
        "[KEEP]",
    ]
    assert sum(r.startswith("registry id list left") for r in report) == 1
    tools = [r.split("'")[1] for r in report if r.startswith("tool name to review")]
    assert tools == ["Assistant"]
    assert not any("not found in the draft" in r for r in report)
    assert not any("[12]" in r for r in report if not r.startswith("tool name"))


def test_presend_on_a_clean_draft_reports_only_missing_numbers(script, tmp_path):
    entries = [{"id": "UAR", "as_written": "0.988", "where": "7.5"}]
    draft = _docx(tmp_path / "clean.docx", ["The reduction was 0.95 [3]."])
    assert script.docx_report(draft, entries) == [
        "registered, not found in the draft: UAR ('0.988', 7.5)"
    ]


def test_presend_prints_the_fingerprint(script, tmp_path, capsys, monkeypatch):
    draft = _docx(tmp_path / "v1.docx", ["Nothing to report."])
    monkeypatch.setattr(script, "load", lambda: [])
    assert script.main(["--docx", str(draft)]) == 0
    out = capsys.readouterr().out
    assert f"v1.docx sha256 {hashlib.sha256(draft.read_bytes()).hexdigest()}" in out
    assert "0 item(s) to look at" in out
