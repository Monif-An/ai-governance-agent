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
_ROUND2 = _ROOT / "corpus" / "gold" / "gold_standard_round2.jsonl"
_ROUND3 = _ROOT / "corpus" / "gold" / "gold_standard_round3.jsonl"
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


def _script(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(
        f"{name}_under_test", _ROOT / "scripts" / f"{name}.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _eval_gold() -> Any:
    return _script("eval_gold")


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

    def test_round_two_is_preserved_and_still_scores_24_of_30(self):
        # M3a-P30T froze the supervisor-checked round 2 before the EU re-split.
        round2 = _load(_ROUND2)
        assert len(round2) == 30
        assert all(r["annotation_round"] == 2 for r in round2)
        assert sum(1 for r in round2 if all(r["gold"][f] for f in _VERDICTS)) == 24

    def test_round_three_is_preserved_and_still_scores_28_of_30(self):
        # M3a-P30U froze round 3 (the RQ1 pass) before moving titles out of clauses.
        round3 = _load(_ROUND3)
        assert len(round3) == 30
        assert all(r["annotation_round"] == 3 for r in round3)
        assert sum(1 for r in round3 if all(r["gold"][f] for f in _VERDICTS)) == 28

    def test_a_verdict_is_carried_only_for_byte_identical_text_and_anchor(self):
        # against the round just before the current one, whichever that is
        gold = _load(_GOLD)
        current = max(r["annotation_round"] for r in gold)
        previous = _ROOT / "corpus" / "gold" / f"gold_standard_round{current - 1}.jsonl"
        before = {r["clause_id"]: r for r in _load(previous)}
        for record in gold:
            old = before[record["clause_id"]]
            same = (record["raw_text"], record["source_anchor"]) == (
                old["raw_text"],
                old["source_anchor"],
            )
            if record.get("verdict_round", record["annotation_round"]) < record["annotation_round"]:
                assert same, record["clause_id"]
                assert record["gold"] == old["gold"], record["clause_id"]
            elif record["gold"]["text_correct"] is None:
                assert not same, record["clause_id"]


def _record(clause_id: str, text: str, anchor: str, round_no: int, ok: bool | None) -> dict:
    verdict = {field: ok for field in _VERDICTS} | {"reason": "" if ok is None else "checked"}
    return {
        "clause_id": clause_id,
        "framework": "EU_AI_ACT",
        "source_anchor": anchor,
        "raw_text": text,
        "manual_review_required": False,
        "terms": [],
        "annotation_round": round_no,
        "gold": verdict,
    }


def _clause(clause_id: str, text: str, anchor: str) -> dict:
    return {
        "clause_id": clause_id,
        "framework": "EU_AI_ACT",
        "source_anchor": anchor,
        "raw_text": text,
        "manual_review_required": False,
    }


class TestOpeningTheNextRound:
    """M3a-P30T: a later round re-annotates only what the corpus changed."""

    def test_an_unchanged_clause_keeps_its_verdict_and_the_round_that_made_it(self):
        refresh = _script("refresh_gold")
        gold = [_record("EU-3(9)-0026", "a definition", "EU-Art3(9)", 2, True)]
        out, problems = refresh.next_round(
            gold, {"EU-3(9)-0026": _clause("EU-3(9)-0026", "a definition", "EU-Art3(9)")}
        )
        assert problems == []
        assert out[0]["annotation_round"] == 3
        assert out[0]["gold"]["text_correct"] is True
        assert out[0]["verdict_round"] == 2

    def test_a_changed_anchor_clears_the_verdict(self):
        refresh = _script("refresh_gold")
        gold = [_record("EU-10(a)-0143", "the relevant design choices;", "EU-Art10(a)", 2, False)]
        live = {
            "EU-10(a)-0143": _clause(
                "EU-10(a)-0143", "the relevant design choices;", "EU-Art10(2)(a)"
            )
        }
        out, _ = refresh.next_round(gold, live)
        assert out[0]["gold"]["text_correct"] is None
        assert out[0]["gold"]["reason"] == ""
        assert out[0]["source_anchor"] == "EU-Art10(2)(a)"
        assert "verdict_round" not in out[0]

    def test_changed_text_clears_the_verdict(self):
        refresh = _script("refresh_gold")
        gold = [_record("EU-6(d)-0115", "point d and paragraphs 4 to 8", "EU-Art6(d)", 2, False)]
        live = {"EU-6(d)-0115": _clause("EU-6(d)-0115", "point d", "EU-Art6(d)")}
        out, _ = refresh.next_round(gold, live)
        assert out[0]["gold"]["text_correct"] is None
        assert out[0]["raw_text"] == "point d"

    def test_round_one_to_two_cleared_everything(self):
        # P12's verdicts were frozen against text that had since changed, so the
        # first refresh re-annotated all 30 -- unchanged ones included.
        refresh = _script("refresh_gold")
        gold = [_record("EU-3(9)-0026", "a definition", "EU-Art3(9)", 1, True)]
        out, _ = refresh.next_round(
            gold, {"EU-3(9)-0026": _clause("EU-3(9)-0026", "a definition", "EU-Art3(9)")}
        )
        assert out[0]["gold"]["text_correct"] is None

    def test_an_unfinished_round_is_never_reopened(self):
        refresh = _script("refresh_gold")
        gold = [_record("EU-3(9)-0026", "a definition", "EU-Art3(9)", 3, None)]
        out, problems = refresh.next_round(
            gold, {"EU-3(9)-0026": _clause("EU-3(9)-0026", "a definition", "EU-Art3(9)")}
        )
        assert out == []
        assert problems and "not finished" in problems[0]

    def test_a_clause_missing_from_the_corpus_blocks_the_whole_round(self):
        refresh = _script("refresh_gold")
        gold = [
            _record("EU-3(9)-0026", "a definition", "EU-Art3(9)", 2, True),
            _record("EU-99(z)-9999", "gone", "EU-Art99(z)", 2, True),
        ]
        out, problems = refresh.next_round(
            gold, {"EU-3(9)-0026": _clause("EU-3(9)-0026", "a definition", "EU-Art3(9)")}
        )
        assert out == []
        assert "EU-99(z)-9999" in problems[0]

    def test_a_recorded_substitution_is_kept(self):
        refresh = _script("refresh_gold")
        record = _record(
            "EU-AnnexIII(b)-0889", "biometric categorisation", "EU-AnnexIII(b)", 2, False
        )
        record["substituted_for"] = {
            "clause_id": "EU-113(b)-0559",
            "source_anchor": "EU-Art113(b)",
            "reason": "r",
        }
        live = {
            "EU-AnnexIII(b)-0889": _clause(
                "EU-AnnexIII(b)-0889", "biometric categorisation", "EU-AnnexIII(1)(b)"
            )
        }
        out, _ = refresh.next_round([record], live)
        assert out[0]["substituted_for"]["clause_id"] == "EU-113(b)-0559"

    def test_a_retired_clause_is_substituted_and_recorded(self):
        refresh = _script("refresh_gold")
        gold = [_record("EU-113(b)-0605", "a written declaration", "EU-Art113(b)", 1, True)]
        live = {
            "EU-AnnexVII(b)-0939": _clause(
                "EU-AnnexVII(b)-0939", "a written declaration", "EU-AnnexVII(b)"
            )
        }
        out, _ = refresh.next_round(gold, live)
        assert out[0]["clause_id"] == "EU-AnnexVII(b)-0939"
        assert out[0]["substituted_for"]["clause_id"] == "EU-113(b)-0605"

    def test_the_worksheet_for_round_three_carries_the_anchor_precedent(self):
        worksheet = _script("make_gold_worksheet")
        assert "resolves to exactly one" in worksheet.criteria(3)
        assert "resolves to exactly one" not in worksheet.criteria(2)
        assert "gold_round3_worksheet.csv" in worksheet.criteria(3)
