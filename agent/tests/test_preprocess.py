"""Tests for the extraction settings the PDF sources need.

Added in M3a-P30R, when the NIST AI RMF's 904 "merged runs"
("OrganizationalIntegrationandManagementofRisk") turned out to be neither
damage in the source nor a curation problem: the document encodes 60 space
characters in 90,392, so word boundaries exist only as inter-glyph gaps, and
pdfplumber's default tolerance of 3 points is wider than that font's word gap.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from src.preprocess import _TEXT_SETTINGS, SOURCES, upright_only

_PROCESSED = Path(__file__).parent.parent / "corpus" / "processed"


@pytest.mark.parametrize("prefix", [prefix for _, _, prefix in SOURCES])
def test_extracted_text_is_committed_with_lf(prefix: str) -> None:
    # The PDFs are not in the repository, so a test reading an untracked extract
    # passes here and fails in CI (as 17 did until M3a-P30X).
    path = _PROCESSED / f"{prefix.lower()}.txt"
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", path.name],
        cwd=_PROCESSED,
        capture_output=True,
    )
    assert tracked.returncode == 0, f"{path.name} is not tracked by git"
    assert b"\r" not in path.read_bytes()


class _StubPage:
    """The slice of pdfplumber's page API that ``upright_only`` touches."""

    def __init__(self, objects: list[dict[str, Any]]) -> None:
        self.objects = objects

    def filter(self, predicate: Any) -> _StubPage:
        return _StubPage([o for o in self.objects if predicate(o)])


class TestUprightOnly:
    def test_rotated_glyphs_are_dropped(self):
        page = _StubPage(
            [
                {"text": "R", "upright": True},
                {"text": "e", "upright": False},
                {"text": "F", "upright": False},
            ]
        )
        assert [o["text"] for o in upright_only(page).objects] == ["R"]

    def test_an_object_without_the_flag_is_kept(self):
        # lines, rects and curves carry no "upright" key and are not text
        page = _StubPage([{"text": "a", "upright": True}, {"width": 2.0}])
        assert len(upright_only(page).objects) == 2


class TestTextSettings:
    def test_only_nist_overrides_the_word_tolerance(self):
        # The other sources encode ~12,800 space characters each, so their word
        # boundaries do not have to be inferred. Changing this set changes the
        # text of the corpus: re-run the space-glyph census first.
        assert _TEXT_SETTINGS == {"NIST_AI_RMF": {"x_tolerance": 1}}


class TestShippedNistText:
    def test_the_merged_runs_are_gone(self):
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        assert "OrganizationalIntegrationandManagementofRisk" not in text
        assert "Organizational Integration and Management of Risk" in text
        assert "andareresourcedaccordingtoorganizationalriskpriorities" not in text
        assert "are resourced according to organizational risk priorities" in text

    def test_the_rotated_figure_caption_is_gone(self):
        # "sksatrotcaIAfosnoitpircseddeliatedrofAxidneppAeeS" reversed is
        # "See Appendix A for detailed descriptions of AI actor tasks"
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        assert "sksatrotcaIA" not in text
        assert "noisnemidledoM" not in text

    def test_an_email_address_is_not_a_merged_run(self):
        # AIframework@nist.gov reads like one and must survive intact
        text = (_PROCESSED / "nist.txt").read_text(encoding="utf-8")
        assert "AIframework@nist.gov" in text


class TestNistGoldClauses:
    """The three NIST clauses of the 30-clause gold standard, which P30S
    re-annotates. Each was unreadable while its words were merged."""

    EXPECTED = {
        "NIST-GOVERN 1.6-0650": "and are resourced according to organizational risk priorities",
        "NIST-GOVERN 5-0659": "Processes are in",
        "NIST-MEASURE 4-0700": "Feedback about",
    }

    def test_each_reads_as_its_source_reads(self):
        import json

        root = Path(__file__).parent.parent
        clauses = {
            rec["clause_id"]: rec
            for rec in (
                json.loads(line)
                for line in (root / "corpus" / "clauses" / "clauses.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
                if line.strip()
            )
        }
        for clause_id, expected in self.EXPECTED.items():
            assert clause_id in clauses, clause_id
            assert expected in clauses[clause_id]["raw_text"], clause_id
