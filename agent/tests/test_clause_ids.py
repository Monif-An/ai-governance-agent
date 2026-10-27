"""Tests for the M3a-P30P stable clause-ordinal registry.

Covers the preservation ladder (src/clause_ids.py), the loader's warn-and-continue
behaviour, and the property the registry exists for: under a re-segmentation, a
clause whose text is unchanged keeps its ordinal and only genuinely new clauses
take fresh ones.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.clause_ids import (
    REGISTRY_VERSION,
    ClauseIdRegistry,
    fingerprint,
    make_key,
)

_ROOT = Path(__file__).parent.parent
_SHIPPED = _ROOT / "corpus" / "clauses" / "clause_id_registry.json"
_CLAUSES = _ROOT / "corpus" / "clauses" / "clauses.jsonl"


def _write(tmp_path: Path, entries: dict[str, int], next_ordinal: int | None = None) -> Path:
    p = tmp_path / "registry.json"
    document: dict[str, object] = {"registry_version": REGISTRY_VERSION, "entries": entries}
    if next_ordinal is not None:
        document["next_ordinal"] = next_ordinal
    p.write_text(json.dumps(document), encoding="utf-8")
    return p


# A three-clause corpus: two share a stem, so occurrence disambiguates them.
_CORPUS = [
    ("EU_AI_ACT", "EU-5(a)", "a provider shall not deploy a prohibited practice"),
    ("EU_AI_ACT", "EU-113(a)", "first occurrence of the recurring letter paragraph"),
    ("EU_AI_ACT", "EU-113(a)", "second occurrence of the recurring letter paragraph"),
]


def _assign_all(registry: ClauseIdRegistry, corpus: list[tuple[str, str, str]]) -> list[int]:
    return [registry.assign(fw, stem, text) for fw, stem, text in corpus]


class TestKeys:
    def test_fingerprint_normalises_whitespace(self):
        assert fingerprint("a  b\n c") == fingerprint("a b c")

    def test_fingerprint_distinguishes_content(self):
        assert fingerprint("a b c") != fingerprint("a b d")

    def test_key_carries_all_four_fields(self):
        key = make_key("EU_AI_ACT", "EU-5(a)", 2, "text")
        assert key.split("|") == ["EU_AI_ACT", "EU-5(a)", "2", fingerprint("text")]


class TestEmptyRegistryReproducesLegacyNumbering:
    def test_mints_sequentially_from_one(self):
        registry = ClauseIdRegistry()
        assert _assign_all(registry, _CORPUS) == [1, 2, 3]

    def test_counts_are_reported(self):
        registry = ClauseIdRegistry()
        _assign_all(registry, _CORPUS)
        assert (registry.minted, registry.preserved) == (3, 0)

    def test_repeated_stem_gets_distinct_ordinals(self):
        registry = ClauseIdRegistry()
        ordinals = _assign_all(registry, _CORPUS)
        assert len(set(ordinals)) == len(ordinals)


class TestPreservation:
    def test_unchanged_corpus_preserves_every_ordinal(self, tmp_path):
        first = ClauseIdRegistry()
        expected = _assign_all(first, _CORPUS)
        path = _write(tmp_path, first.entries(), 4)

        second = ClauseIdRegistry.load(path)
        assert _assign_all(second, _CORPUS) == expected
        assert (second.preserved, second.minted) == (3, 0)

    def test_changed_text_at_unambiguous_position_keeps_its_ordinal(self, tmp_path):
        first = ClauseIdRegistry()
        expected = _assign_all(first, _CORPUS)
        path = _write(tmp_path, first.entries(), 4)

        # The clause is truncated, exactly as a segmentation fix would truncate it.
        truncated = list(_CORPUS)
        truncated[0] = (_CORPUS[0][0], _CORPUS[0][1], "a provider shall not deploy")

        second = ClauseIdRegistry.load(path)
        assert _assign_all(second, truncated) == expected
        assert (second.preserved, second.minted) == (3, 0)

    def test_new_clause_mints_above_every_ordinal_ever_issued(self, tmp_path):
        first = ClauseIdRegistry()
        _assign_all(first, _CORPUS)
        path = _write(tmp_path, first.entries(), 4)

        second = ClauseIdRegistry.load(path)
        _assign_all(second, _CORPUS)
        new_ordinal = second.assign("EU_AI_ACT", "EU-5(b)", "a clause the segmenter never saw")
        assert new_ordinal == 4
        assert second.minted == 1

    def test_ordinal_is_not_reissued_after_a_clause_disappears(self, tmp_path):
        first = ClauseIdRegistry()
        _assign_all(first, _CORPUS)
        path = _write(tmp_path, first.entries(), 4)

        # The second clause is gone; its ordinal must not be handed to a newcomer.
        shrunk = [_CORPUS[0], _CORPUS[2]]
        second = ClauseIdRegistry.load(path)
        _assign_all(second, shrunk)
        newcomer = second.assign("EU_AI_ACT", "EU-99", "a brand new clause")

        assert newcomer == 4
        assert newcomer not in {1, 2, 3}

    def test_retired_key_is_kept_so_its_ordinal_stays_reserved(self, tmp_path):
        first = ClauseIdRegistry()
        _assign_all(first, _CORPUS)
        path = _write(tmp_path, first.entries(), 4)

        second = ClauseIdRegistry.load(path)
        _assign_all(second, [_CORPUS[0]])
        retained = second.entries()

        assert len(retained) == 3
        assert sorted(retained.values()) == [1, 2, 3]


class TestSimulatedResegmentation:
    def test_only_genuinely_new_clauses_are_renumbered(self, tmp_path):
        before = ClauseIdRegistry()
        baseline = _assign_all(before, _CORPUS)
        path = _write(tmp_path, before.entries(), 4)

        # Principle 7 in miniature: the over-long clause is truncated and the appendix
        # it had swallowed becomes a clause of its own.
        after_corpus = [
            ("EU_AI_ACT", "EU-5(a)", "a provider shall not deploy"),
            ("EU_AI_ACT", "EU-113(a)", "first occurrence of the recurring letter paragraph"),
            ("EU_AI_ACT", "EU-113(a)", "second occurrence of the recurring letter paragraph"),
            ("EU_AI_ACT", "EU-Appendix1", "the appendix text that used to be swallowed"),
        ]

        after = ClauseIdRegistry.load(path)
        ordinals = _assign_all(after, after_corpus)

        assert ordinals[:3] == baseline
        assert ordinals[3] == 4
        assert (after.preserved, after.minted) == (3, 1)

    def test_a_truncated_clause_does_not_disturb_later_frameworks(self, tmp_path):
        corpus = [
            ("EU_AI_ACT", "EU-5(a)", "an eu clause that is about to be truncated"),
            ("NIST_AI_RMF", "NIST-GOVERN 1.6", "a nist clause that does not change"),
            ("CAC_DEEP", "CAC-DEEP-6", "a cac clause that does not change"),
        ]
        before = ClauseIdRegistry()
        expected = _assign_all(before, corpus)
        path = _write(tmp_path, before.entries(), 4)

        truncated = [(corpus[0][0], corpus[0][1], "an eu clause"), corpus[1], corpus[2]]
        after = ClauseIdRegistry.load(path)

        # The legacy counter would have shifted NIST and CAC here; it must not now.
        assert _assign_all(after, truncated) == expected


class TestTextIsMatchedBeforePosition:
    # Annex III in miniature: three points share the stem "(b)". A re-segmentation that
    # mis-reads the first one shifts the later two up a position. Matched by position
    # alone, each unchanged clause would inherit its predecessor's ordinal.
    _ANNEX = [
        ("EU_AI_ACT", "EU-AnnexIII(b)", "biometric categorisation"),
        ("EU_AI_ACT", "EU-AnnexIII(b)", "evaluate learning outcomes"),
        ("EU_AI_ACT", "EU-AnnexIII(b)", "terms of work-related relationships"),
    ]

    def _seeded(self, tmp_path: Path) -> tuple[Path, list[int]]:
        first = ClauseIdRegistry()
        expected = first.assign_all("EU_AI_ACT", [(s, t) for _, s, t in self._ANNEX])
        return _write(tmp_path, first.entries(), 4), expected

    def test_an_occurrence_shift_does_not_move_an_unchanged_clause(self, tmp_path):
        path, expected = self._seeded(tmp_path)
        shifted = [(s, t) for _, s, t in self._ANNEX[1:]]

        registry = ClauseIdRegistry.load(path)
        assert registry.assign_all("EU_AI_ACT", shifted) == expected[1:]

    def test_text_match_beats_a_position_match_made_earlier_in_the_list(self, tmp_path):
        path, expected = self._seeded(tmp_path)
        # occurrence 1 now carries new text; occurrence 2 carries what used to be 1
        reordered = [
            ("EU-AnnexIII(b)", "a point the old corpus never had"),
            ("EU-AnnexIII(b)", "biometric categorisation"),
        ]
        registry = ClauseIdRegistry.load(path)
        ordinals = registry.assign_all("EU_AI_ACT", reordered)

        assert ordinals[1] == expected[0]
        assert ordinals[0] != expected[0]

    def test_a_changed_clause_still_keeps_an_unclaimed_position(self, tmp_path):
        path, expected = self._seeded(tmp_path)
        truncated = [(s, t) for _, s, t in self._ANNEX]
        truncated[2] = ("EU-AnnexIII(b)", "terms of work")

        registry = ClauseIdRegistry.load(path)
        assert registry.assign_all("EU_AI_ACT", truncated) == expected
        assert registry.minted == 0

    def test_new_clauses_are_minted_in_document_order(self):
        registry = ClauseIdRegistry()
        assert registry.assign_all("EU_AI_ACT", [(s, t) for _, s, t in _CORPUS]) == [1, 2, 3]

    def test_batch_and_one_at_a_time_agree_on_an_unchanged_corpus(self, tmp_path):
        first = ClauseIdRegistry()
        expected = _assign_all(first, _CORPUS)
        path = _write(tmp_path, first.entries(), 4)

        registry = ClauseIdRegistry.load(path)
        assert registry.assign_all("EU_AI_ACT", [(s, t) for _, s, t in _CORPUS]) == expected


class TestLoaderIsForgiving:
    def test_missing_file_warns_and_mints_from_one(self, tmp_path):
        with pytest.warns(UserWarning):
            registry = ClauseIdRegistry.load(tmp_path / "absent.json")
        assert registry.assign("EU_AI_ACT", "EU-1", "text") == 1

    def test_malformed_json_warns_and_mints_from_one(self, tmp_path):
        p = tmp_path / "registry.json"
        p.write_text("{not json", encoding="utf-8")
        with pytest.warns(UserWarning):
            registry = ClauseIdRegistry.load(p)
        assert registry.assign("EU_AI_ACT", "EU-1", "text") == 1

    def test_non_object_document_warns(self, tmp_path):
        p = tmp_path / "registry.json"
        p.write_text("[]", encoding="utf-8")
        with pytest.warns(UserWarning):
            ClauseIdRegistry.load(p)

    def test_non_ordinal_entry_is_skipped_with_a_warning(self, tmp_path):
        p = _write(tmp_path, {"EU_AI_ACT|EU-1|1|deadbeef": "not an int"})  # type: ignore[dict-item]
        with pytest.warns(UserWarning):
            registry = ClauseIdRegistry.load(p)
        assert registry.entries() == {}

    def test_malformed_key_is_skipped_with_a_warning(self, tmp_path):
        p = _write(tmp_path, {"not|enough|fields": 7})
        with pytest.warns(UserWarning):
            ClauseIdRegistry.load(p)

    def test_key_with_a_non_integer_occurrence_is_skipped_with_a_warning(self, tmp_path):
        p = _write(tmp_path, {"EU_AI_ACT|EU-1|notanint|deadbeef": 7})
        with pytest.warns(UserWarning):
            registry = ClauseIdRegistry.load(p)
        # The entry is unusable as a natural key but still reserves its ordinal.
        assert registry.assign("EU_AI_ACT", "EU-1", "text") == 8

    def test_next_ordinal_below_the_high_water_mark_is_raised(self, tmp_path):
        key = make_key("EU_AI_ACT", "EU-1", 1, "text")
        p = _write(tmp_path, {key: 900}, next_ordinal=5)
        registry = ClauseIdRegistry.load(p)
        assert registry.assign("EU_AI_ACT", "EU-2", "other") == 901

    def test_save_round_trips_without_losing_provenance(self, tmp_path):
        source = json.loads(_SHIPPED.read_text(encoding="utf-8"))
        registry = ClauseIdRegistry.load(_SHIPPED)
        out = tmp_path / "out.json"
        registry.save(out)
        assert json.loads(out.read_text(encoding="utf-8"))["seeded_from"] == source["seeded_from"]


class TestShippedRegistry:
    def test_covers_every_committed_clause_exactly_once(self):
        # The registry is a superset of the live corpus: P30Q retired 87 clauses when
        # the EU annexes stopped being glued into Article 113, and their keys are kept
        # so their ordinals can never be reissued. So assert the invariant that matters
        # -- every live clause has its own ordinal -- not that the two sizes match.
        document = json.loads(_SHIPPED.read_text(encoding="utf-8"))
        entries = document["entries"]
        clauses = [
            json.loads(line)
            for line in _CLAUSES.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        live_ordinals = [int(c["clause_id"][-4:]) for c in clauses]
        assert len(set(live_ordinals)) == len(clauses), "two live clauses share an ordinal"
        assert set(live_ordinals) <= set(entries.values()), "a live ordinal is not registered"
        assert len(entries) >= len(clauses)

    def test_retired_ordinals_are_never_reissued_to_a_live_clause(self):
        document = json.loads(_SHIPPED.read_text(encoding="utf-8"))
        clauses = [
            json.loads(line)
            for line in _CLAUSES.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        live = {int(c["clause_id"][-4:]) for c in clauses}
        counts: dict[int, int] = {}
        for ordinal in document["entries"].values():
            counts[ordinal] = counts.get(ordinal, 0) + 1
        # an ordinal may appear twice only if neither copy is live, i.e. both are tombstones
        for ordinal, n in counts.items():
            if n > 1:
                assert ordinal not in live, ordinal

    def test_next_ordinal_is_above_every_assigned_ordinal(self):
        document = json.loads(_SHIPPED.read_text(encoding="utf-8"))
        assert document["next_ordinal"] > max(document["entries"].values())

    def test_reassigning_the_committed_corpus_preserves_every_ordinal(self):
        clauses = [
            json.loads(line)
            for line in _CLAUSES.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        registry = ClauseIdRegistry.load(_SHIPPED)
        for clause in clauses:
            stem = clause["clause_id"].rsplit("-", 1)[0]
            ordinal = registry.assign(clause["framework"], stem, clause["raw_text"])
            assert f"{stem}-{ordinal:04d}" == clause["clause_id"]
        assert registry.minted == 0


def _audit():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "audit_clause_ids_under_test", _ROOT / "scripts" / "audit_clause_ids.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestRuleIdAudit:
    """M3a-P30W: a regeneration must not hand an existing rule id to another sentence."""

    @staticmethod
    def _rules(**sentences: str) -> dict:
        return {rid: {"rule_id": rid, "raw_sentence": s} for rid, s in sentences.items()}

    def test_unchanged_rules_pass(self):
        rules = self._rules(R01="The provider shall act.")
        assert _audit().audit_rules(rules, dict(rules)) == ([], [])

    def test_an_appended_rule_is_listed_as_new(self):
        before = self._rules(R01="The provider shall act.")
        after = self._rules(
            R01="The provider shall act.", R02="Tribunals are required to give reasons."
        )
        assert _audit().audit_rules(before, after) == (["R02"], [])

    def test_whitespace_and_a_removed_title_are_not_a_change(self):
        before = self._rules(R01="Tasks of the Board The Board\nshall advise.")
        after = self._rules(R01="The Board shall advise.")
        assert _audit().audit_rules(before, after) == ([], [])

    def test_a_reused_id_with_another_sentence_fails(self):
        before = self._rules(R01="The provider shall act.", R02="The deployer shall log.")
        after = self._rules(
            R01="The product is required to be assessed.", R02="The provider shall act."
        )
        assert _audit().audit_rules(before, after) == ([], ["R01", "R02"])
