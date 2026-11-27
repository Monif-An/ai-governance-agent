"""The thesis bibliography in BibTeX stays true to the thesis's reference list (M6-P61)."""

from __future__ import annotations

import importlib.util
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest

_AGENT = Path(__file__).parent.parent


@pytest.fixture(scope="module")
def script() -> Any:
    spec = importlib.util.spec_from_file_location(
        "thesis_bib_under_test", _AGENT / "scripts" / "thesis_bib.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module


SAMPLE = """\
% (1) Doe, J.; Roe, R. A Braced Title & More. J. Test. 2020, 5 (2), 10–20.
@article{ref01_doe2020,
  author  = {Doe, J. and Roe, R.},
  title   = {A {Braced} Title \\& More},
  journal = {J. Test.},
  year    = {2020},
  volume  = {5},
  number  = {2},
  pages   = {10--20},
}

% (2) Poe, E.; et al. Another Work; Press: City, 2021.
@book{ref02_poe2021,
  author    = {Poe, E. and others},
  title     = {Another Work},
  publisher = {Press},
  address   = {City},
  year      = {2021},
}
"""


def test_the_committed_bibliography_passes(script):
    entries = script.parse(script.BIB.read_text(encoding="utf-8"))
    assert len(entries) == 43
    assert [e.number for e in entries] == list(range(1, 44))
    assert script.problems(entries) == []
    assert script.main([]) == 0


def test_parse_reads_every_field_with_nested_braces(script):
    entries = script.parse(SAMPLE)
    assert [e.key for e in entries] == ["ref01_doe2020", "ref02_poe2021"]
    assert entries[0].fields["title"] == "A {Braced} Title \\& More"
    assert set(entries[0].fields) == {
        "author",
        "title",
        "journal",
        "year",
        "volume",
        "number",
        "pages",
    }
    assert script.problems(entries) == []


def test_the_check_bites(script):
    entries = script.parse(SAMPLE)
    entries[0].fields["pages"] = "10--21"  # a detail the thesis does not give
    entries[0].fields["doi"] = "10.1000/added-from-outside"
    del entries[1].fields["publisher"]
    entries[1].thesis_text = entries[1].thesis_text.replace("; et al.", "")
    entries[1].key = "ref01_doe2020"
    found = "\n".join(script.problems(entries))
    assert "pages '10–21' is not in the thesis line" in found
    assert "doi '10.1000/added-from-outside' is not in the thesis line" in found
    assert "@book lacks publisher" in found
    assert "'others' but the thesis line has no 'et al.'" in found
    assert "key does not carry its number" in found
    assert "key repeats" in found


def test_numbering_must_follow_the_thesis_order(script):
    entries = list(reversed(script.parse(SAMPLE)))
    found = "\n".join(script.problems(entries))
    assert "numbered 2, expected 1" in found


def _docx(path: Path, paragraphs: list[str]) -> Path:
    """A minimal .docx: one Word paragraph per string, a tab after the number, text escaped."""

    def para(p: str) -> str:
        head, _, tail = p.partition("\t")
        tail = tail.replace("&", "&amp;")
        if not tail:
            return f"<w:p><w:r><w:t>{head.replace('&', '&amp;')}</w:t></w:r></w:p>"
        return f"<w:p><w:r><w:t>{head}</w:t><w:tab/><w:t>{tail}</w:t></w:r></w:p>"

    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(para(p) for p in paragraphs)}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)
    return path


def test_from_docx_reports_changed_added_and_missing_references(script, tmp_path):
    entries = script.parse(SAMPLE)
    same = _docx(
        tmp_path / "same.docx",
        [
            "REFERENCES",
            "(1)\tDoe, J.; Roe, R. A Braced Title & More. J. Test. 2020, 5 (2), 10–20.",
            "(2)\tPoe, E.; et al. Another Work; Press: City, 2021.",
            "LIST OF PUBLICATIONS",
        ],
    )
    assert script.compare(entries, script.docx_references(same)) == []
    changed = _docx(
        tmp_path / "changed.docx",
        [
            "REFERENCES",
            "(1)\tDoe, J.; Roe, R. A Braced Title & More. J. Test. 2020, 5 (2), 10–22.",
            "(3)\tNew, N. A Reference Added Later. J. Test. 2022, 1, 1–2.",
        ],
    )
    found = "\n".join(script.compare(entries, script.docx_references(changed)))
    assert "(1) changed in the draft" in found
    assert "(2) in the .bib but not in the draft" in found
    assert "(3) in the draft but not in the .bib" in found
