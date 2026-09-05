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
        doc = json.loads((_ROOT / "corpus/taxonomy/intent_practices.json").read_text())
        schema = json.loads((_ROOT / "corpus/schema/intent_practices_schema.json").read_text())
        Draft202012Validator(schema).validate(doc)

    def test_every_matrix_practice_code_is_defined_in_art5(self):
        matrix = json.loads((_ROOT / "corpus/taxonomy/intent_practices.json").read_text())
        art5 = json.loads((_ROOT / "corpus/taxonomy/art5_practices.json").read_text())
        known = {p["practice_code"] for p in art5["practices"]}
        for row in matrix["intents"]:
            for cell in row["practices"]:
                assert cell["practice_code"] in known
