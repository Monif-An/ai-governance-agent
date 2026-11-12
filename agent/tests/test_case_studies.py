"""The worked case studies are pinned (M3a-P30N).

The cases come from ``scripts/case_studies.py`` (imported, never retyped); the
expected outcomes below are the published table. A corpus, matrix or engine change
that moves a verdict, its dominant citation or its hold fails here, loudly, instead
of silently invalidating a table that has already been printed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).parent.parent

# (verdict, dominant anchor, hold reason, hold anchor), in CASES order. Since M3a-P30AD
# (freeze 1.1) a rule binds only its obligated party: the provider's cases are led by
# its own duty Art. 11(1) (the Art. 14(2) aim and the Art. 50(4) carve-out no longer
# decide), and case 7 is a deployer's case, held on the deployer's Art. 26(8) duty.
_EXPECTED: tuple[tuple[str, str, str | None, str | None], ...] = (
    ("Needs Review", "EU-Art11(1)", None, None),
    ("Needs Review", "EU-Art11(1)", None, None),
    ("Blocked", "EU-Art5(1)(f)", None, None),
    ("Blocked", "EU-Art5(1)(f)", None, None),
    ("Blocked", "EU-Art5(1)(f)", None, None),
    ("Needs Review", "EU-Art5(1)(c)", "practice_review", "EU-Art5(1)(c)"),
    ("Needs Review", "EU-Art26(8)", "condition", "EU-Art26(8)"),
    ("Safe", "EU-Art11(1)", None, None),
    ("Safe", "EU-Art11(1)", None, None),
)


@pytest.fixture(scope="module")
def script() -> Any:
    sys.path.insert(0, str(_ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "case_studies_under_test", _ROOT / "scripts" / "case_studies.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def artefact(script: Any) -> dict[str, Any]:
    return script.run()


def test_every_case_has_an_expected_outcome(script: Any) -> None:
    assert len(script.CASES) == len(_EXPECTED)


@pytest.mark.parametrize("index", range(len(_EXPECTED)))
def test_case_reproduces(artefact: dict[str, Any], index: int) -> None:
    case = artefact["cases"][index]
    verdict, anchor, hold, hold_anchor = _EXPECTED[index]
    assert case["verdict"] == verdict
    assert case["dominant_anchor"] == anchor
    assert case["hold_reason"] == hold
    assert case["hold_anchor"] == hold_anchor


def test_the_anti_loophole_holds_under_both_safeguards(artefact: dict[str, Any]) -> None:
    proctoring = [c for c in artefact["cases"] if c["intent"] == "proctoring_flag"]
    assert {c["context"] for c in proctoring} == {None, "human_in_the_loop", "advisory"}
    assert {c["verdict"] for c in proctoring} == {"Blocked"}


def test_measured_with_the_overlay_off_on_the_frozen_corpus(artefact: dict[str, Any]) -> None:
    assert artefact["local_overrides"] is None
    assert artefact["corpus_freeze"] == "1.2"
    assert artefact["corpus_rules"] == 1143 and artefact["corpus_skipped"] == 0


def test_the_committed_artefact_is_a_fresh_run(script: Any, artefact: dict[str, Any]) -> None:
    committed = json.loads((_ROOT / script.OUT).read_text(encoding="utf-8"))
    assert committed == artefact
