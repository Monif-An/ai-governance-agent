"""Hermetic clause-map schema validation tests using Draft202012Validator."""

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA = json.loads(
    (Path("corpus/schema/clause_map_schema.json")).read_text(encoding="utf-8")
)
VALIDATOR = Draft202012Validator(SCHEMA)

MAPPED = {
    "clause_id":      "EU-14(1)-0045",
    "framework":      "EU_AI_ACT",
    "source_anchor":  "EU-Art14(1)",
    "rule_count":     3,
    "mapping_status": "mapped",
    "flag_reason":    None,
    "rule_ids":       ["EU-14(1)-0045-R01", "EU-14(1)-0045-R02", "EU-14(1)-0045-R03"],
}

NO_OBL = {
    "clause_id":      "EU-1-0001",
    "framework":      "EU_AI_ACT",
    "source_anchor":  "EU-Art1",
    "rule_count":     0,
    "mapping_status": "no_obligation",
    "flag_reason":    "no_modal_verbs",
    "rule_ids":       [],
}


def test_mapped_record_passes():
    assert VALIDATOR.is_valid(MAPPED)


def test_no_obligation_record_passes():
    assert VALIDATOR.is_valid(NO_OBL)


def test_missing_required_field_fails():
    rec = copy.deepcopy(MAPPED)
    del rec["clause_id"]
    assert not VALIDATOR.is_valid(rec)


def test_invalid_mapping_status_fails():
    rec = copy.deepcopy(MAPPED)
    rec["mapping_status"] = "unknown"
    assert not VALIDATOR.is_valid(rec)


def test_negative_rule_count_fails():
    rec = copy.deepcopy(MAPPED)
    rec["rule_count"] = -1
    assert not VALIDATOR.is_valid(rec)


def test_null_flag_reason_for_mapped():
    rec = copy.deepcopy(MAPPED)
    rec["flag_reason"] = None
    assert VALIDATOR.is_valid(rec)
