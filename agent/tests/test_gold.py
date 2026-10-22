"""Tests for the 30-clause gold standard and the RQ1 instrument.

Added in M3a-P30S. The defect being guarded: ``eval_gold.py`` scores the gold
file's own snapshot of each clause, so between P12 and P30R it reported 22/30 for
a corpus that no longer existed, and nothing anywhere detected the divergence.
The gold set and the corpus are now structurally inseparable.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).parent.parent
_GOLD = _ROOT / "corpus" / "gold" / "gold_standard.jsonl"
_ROUND1 = _ROOT / "corpus" / "gold" / "gold_standard_round1.jsonl"
_CLAUSES = _ROOT / "corpus" / "clauses" / "clauses.jsonl"

_STRATA = {
    "EU_AI_ACT": 10,
    "NIST_AI_RMF": 6,
    "NITI_PART1": 4,
    "NITI_PART2": 4,
    "CAC_ALGO": 3,
    "CAC_DEEP": 3,
}
_VERDICTS = ("text_correct", "anchor_correct", "segmentation_correct")


def _load(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _eval_gold() -> Any:
    spec = importlib.util.spec_from_file_location(
        "eval_gold_under_test", _ROOT / "scripts" / "eval_gold.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTheSample:
    def test_thirty_clauses_in_the_recorded_strata(self):
        gold = _load(_GOLD)
        assert len(gold) == 30
        counts: dict[str, int] = {}
        for record in gold:
            counts[record["framework"]] = counts.get(record["framework"], 0) + 1
        assert counts == _STRATA

    def test_no_clause_is_sampled_twice(self):
        ids = [record["clause_id"] for record in _load(_GOLD)]
        assert len(set(ids)) == len(ids)

    def test_the_two_substitutions_are_recorded(self):
        # P30Q retired two Article-113-anchored clauses whose text belonged to an
        # annex. Their replacements carry the identical sampled sentences, and the
        # substitution is recorded so the sample's history stays auditable.
        subs = {
            record["clause_id"]: record["substituted_for"]
            for record in _load(_GOLD)
            if "substituted_for" in record
        }
        assert set(subs) == {"EU-AnnexIII(b)-0889", "EU-AnnexVII(b)-0939"}
        assert subs["EU-AnnexIII(b)-0889"]["clause_id"] == "EU-113(b)-0559"
        assert subs["EU-AnnexVII(b)-0939"]["clause_id"] == "EU-113(b)-0605"
        for sub in subs.values():
            assert sub["reason"].strip()


class TestGoldMatchesTheCorpus:
    """The drift guard, in the suite as well as in the script."""

    def test_every_gold_clause_is_in_the_corpus(self):
        live = {record["clause_id"] for record in _load(_CLAUSES)}
        missing = [r["clause_id"] for r in _load(_GOLD) if r["clause_id"] not in live]
        assert not missing, missing

    def test_every_snapshot_matches_the_corpus_exactly(self):
        live = {record["clause_id"]: record for record in _load(_CLAUSES)}
        for record in _load(_GOLD):
            clause = live[record["clause_id"]]
            assert record["raw_text"] == clause["raw_text"], record["clause_id"]
            assert record["source_anchor"] == clause["source_anchor"], record["clause_id"]

    def test_the_script_reports_no_drift(self):
        module = _eval_gold()
        live = {record["clause_id"]: record for record in _load(_CLAUSES)}
        assert module.check_drift(_load(_GOLD), live) == []

    def test_the_guard_bites_on_changed_text(self):
        module = _eval_gold()
        live = {record["clause_id"]: record for record in _load(_CLAUSES)}
        tampered = _load(_GOLD)
        tampered[0]["raw_text"] = tampered[0]["raw_text"] + " and one more clause"
        drift = module.check_drift(tampered, live)
        assert len(drift) == 1
        assert tampered[0]["clause_id"] in drift[0]

    def test_the_guard_bites_on_a_changed_anchor(self):
        module = _eval_gold()
        live = {record["clause_id"]: record for record in _load(_CLAUSES)}
        tampered = _load(_GOLD)
        tampered[0]["source_anchor"] = "EU-ArtNonsense"
        drift = module.check_drift(tampered, live)
        assert len(drift) == 1
        assert "source_anchor" in drift[0]

    def test_the_guard_bites_on_a_retired_clause(self):
        module = _eval_gold()
        live = {record["clause_id"]: record for record in _load(_CLAUSES)}
        tampered = _load(_GOLD)
        tampered[0]["clause_id"] = "EU-113(b)-0559"  # retired by P30Q
        drift = module.check_drift(tampered, live)
        assert len(drift) == 1
        assert "no longer in the corpus" in drift[0]


class TestTheAnnotation:
    def test_a_verdict_is_all_three_fields_or_none_of_them(self):
        for record in _load(_GOLD):
            present = [record["gold"][field] is not None for field in _VERDICTS]
            assert all(present) or not any(present), record["clause_id"]

    def test_every_annotated_clause_gives_a_reason(self):
        # point30R.md §7 asked for the reason per clause, not just the verdict: it
        # is what the supervisor spot-check reads. Vacuous until the round is
        # annotated, and load-bearing from then on.
        for record in _load(_GOLD):
            if record["gold"]["text_correct"] is None:
                continue
            assert record["gold"].get("reason", "").strip(), record["clause_id"]


class TestTheFrozenBaseline:
    def test_round_one_is_preserved_and_still_scores_22_of_30(self):
        # The thesis reports both rounds, so the P12 figure has to stay
        # reproducible rather than being remembered.
        round1 = _load(_ROUND1)
        assert len(round1) == 30
        annotated = [r for r in round1 if r["gold"]["text_correct"] is not None]
        assert len(annotated) == 30
        passes = sum(1 for r in annotated if all(r["gold"][f] for f in _VERDICTS))
        assert passes == 22

    def test_round_one_still_holds_the_two_retired_clauses(self):
        ids = {record["clause_id"] for record in _load(_ROUND1)}
        assert {"EU-113(b)-0559", "EU-113(b)-0605"} <= ids
