"""Unit tests for src/practices.py — the M3a-P30H specific-practice key loaders."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from src.practices import practice_for_clause, practice_level

_ROOT = Path(__file__).parent.parent


class TestRuleToPractice:
    def test_eu5d_maps_to_predictive_policing(self):
        assert practice_for_clause("EU-5(d)-0101") == "predictive_policing"

    def test_minted_practice_clause_maps(self):
        assert practice_for_clause("EU-5(f)-0103") == "emotion_recognition"
        assert practice_for_clause("EU-5(c)-0099") == "social_scoring"

    def test_non_practice_clause_is_none(self):
        assert practice_for_clause("EU-14(1)-0045") is None


class TestIntentToPractice:
    def test_proctoring_flag_is_emotion_recognition_block(self):
        assert practice_level("proctoring_flag", "emotion_recognition") == "block"

    def test_social_scoring_intents_are_review(self):
        for intent in (
            "student_risk_prediction",
            "admission_screening",
            "automated_expulsion",
            "eligibility_determination",
        ):
            assert practice_level(intent, "social_scoring") == "review"

    def test_grade_override_constitutes_no_practice(self):
        assert practice_level("grade_override", "predictive_policing") is None
        assert practice_level("grade_override", "social_scoring") is None

    def test_no_mvp_intent_is_predictive_policing(self):
        # EU-5(d) predictive policing is criminal-offence prediction; no education/
        # healthcare intent constitutes it — the reason EU-5(d) blocks nothing here.
        import src.practices as pr

        assert all("predictive_policing" not in cells for cells in pr._intent_matrix().values())


class TestMatrixSchema:
    def test_intent_practices_is_schema_valid(self):
        doc = json.loads(
            (_ROOT / "corpus/taxonomy/intent_practices.json").read_text(encoding="utf-8")
        )
        schema = json.loads(
            (_ROOT / "corpus/schema/intent_practices_schema.json").read_text(encoding="utf-8")
        )
        Draft202012Validator(schema).validate(doc)

    def test_every_matrix_practice_code_is_defined_in_art5(self):
        matrix = json.loads(
            (_ROOT / "corpus/taxonomy/intent_practices.json").read_text(encoding="utf-8")
        )
        art5 = json.loads(
            (_ROOT / "corpus/taxonomy/art5_practices.json").read_text(encoding="utf-8")
        )
        known = {p["practice_code"] for p in art5["practices"]}
        for row in matrix["intents"]:
            for cell in row["practices"]:
                assert cell["practice_code"] in known


class TestMatrixClosure:
    """M3a-P30L — the matrix explicitly accounts for every taxonomy intent, and the
    closure records what it was audited against so it cannot rot silently."""

    def _matrix(self):
        return json.loads(
            (_ROOT / "corpus/taxonomy/intent_practices.json").read_text(encoding="utf-8")
        )

    def test_every_taxonomy_intent_is_accounted_for(self):
        from src.taxonomy import TaxonomyLoader

        m = self._matrix()
        active = {row["intent"] for row in m["intents"]}
        reviewed_none = {row["intent"] for row in m["reviewed_no_practice"]}
        labels = set(TaxonomyLoader().labels())
        # every intent is either an active cell or an explicit "constitutes none"
        assert active | reviewed_none == labels, (
            f"Unaccounted intents: {sorted(labels - active - reviewed_none)}; "
            f"unknown names: {sorted((active | reviewed_none) - labels)}"
        )
        # and the two sets are disjoint (no intent is both)
        assert not (active & reviewed_none)

    def test_no_practice_rows_have_per_intent_rationale(self):
        for row in self._matrix()["reviewed_no_practice"]:
            assert row["rationale"].strip()

    def test_reviewed_against_practices_matches_art5(self):
        # Staleness guard: adding a 9th Article 5 practice must fail this test, so the
        # 15 "constitutes none" intents get re-reviewed rather than silently decaying.
        m = self._matrix()
        art5 = json.loads(
            (_ROOT / "corpus/taxonomy/art5_practices.json").read_text(encoding="utf-8")
        )
        assert set(m["reviewed_against_practices"]) == {
            p["practice_code"] for p in art5["practices"]
        }

    def test_practice_axis_is_closed(self):
        # F-1/§3′ — every Article 5 practice is either used in an active cell OR
        # explicitly rationalised in reviewed_no_intent (closes the PRACTICE axis of
        # the intent x practice grid, not just the intent axis).
        m = self._matrix()
        celled = {c["practice_code"] for row in m["intents"] for c in row["practices"]}
        rationalised = {row["practice_code"] for row in m["reviewed_no_intent"]}
        against = set(m["reviewed_against_practices"])
        assert (
            celled | rationalised == against
        ), f"Practices neither celled nor rationalised: {sorted(against - celled - rationalised)}"
        assert not (celled & rationalised)  # a practice is not both used and 'no intent'

    def test_active_rows_declare_grid_closure(self):
        # Each active intent asserts it constitutes NO practice beyond those listed,
        # closing the 35 (active-intent x other-practice) pairs the intent axis left open.
        for row in self._matrix()["intents"]:
            assert row.get("constitutes_only_listed") is True

    def test_no_duplicate_intents_or_practices(self):
        # F-6 — field-level uniqueness the schema's uniqueItems cannot enforce.
        m = self._matrix()
        active = [row["intent"] for row in m["intents"]]
        none_ = [row["intent"] for row in m["reviewed_no_practice"]]
        no_intent = [row["practice_code"] for row in m["reviewed_no_intent"]]
        assert len(active) == len(set(active))
        assert len(none_) == len(set(none_))
        assert len(no_intent) == len(set(no_intent))
