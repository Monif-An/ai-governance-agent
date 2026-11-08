"""Hermetic schema validation tests using Draft202012Validator."""

import copy
import json
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA = json.loads((Path("corpus/schema/v1.0.0.json")).read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)

VALID_RULE = {
    "rule_id": "EU-14(1)-0045-R01",
    "clause_id": "EU-14(1)-0045",
    "framework": "EU_AI_ACT",
    "source_anchor": "EU-Art14(1)",
    "actor": "provider",
    "obligation": "mandatory",
    "action": "ensure human oversight",
    "condition": None,
    "sanction": None,
    "confidence": 1.0,
    "raw_sentence": "The provider shall ensure human oversight.",
    "category": "oversight",
    "severity": "high",
    "action_class": "mandate",
    "oversight_required": True,
    "affected_actors": ["provider"],
    "applicable_domains": ["general", "high_risk_systems"],
    "ethical_principle": ["human_oversight"],
}


def test_valid_rule_passes():
    assert VALIDATOR.is_valid(VALID_RULE)


def test_missing_required_field_fails():
    rule = copy.deepcopy(VALID_RULE)
    del rule["rule_id"]
    assert not VALIDATOR.is_valid(rule)


def test_invalid_obligation_enum_fails():
    rule = copy.deepcopy(VALID_RULE)
    rule["obligation"] = "optional"
    assert not VALIDATOR.is_valid(rule)


def test_invalid_severity_enum_fails():
    rule = copy.deepcopy(VALID_RULE)
    rule["severity"] = "extreme"
    assert not VALIDATOR.is_valid(rule)


def test_null_actor_passes():
    rule = copy.deepcopy(VALID_RULE)
    rule["actor"] = None
    assert VALIDATOR.is_valid(rule)


def test_null_category_passes():
    rule = copy.deepcopy(VALID_RULE)
    rule["category"] = None
    assert VALIDATOR.is_valid(rule)


# --- v1.1 schema (rule_schema.json): autonomy_level (P30A) ---
SCHEMA_V11 = json.loads((Path("corpus/schema/rule_schema.json")).read_text(encoding="utf-8"))
VALIDATOR_V11 = Draft202012Validator(SCHEMA_V11)


def test_v11_autonomy_level_accepted():
    rule = copy.deepcopy(VALID_RULE)
    rule["autonomy_level"] = "human_in_the_loop"
    assert VALIDATOR_V11.is_valid(rule)


def test_v11_autonomy_level_optional():
    rule = copy.deepcopy(VALID_RULE)  # no autonomy_level
    assert VALIDATOR_V11.is_valid(rule)


def test_v11_autonomy_level_bad_enum_rejected():
    rule = copy.deepcopy(VALID_RULE)
    rule["autonomy_level"] = "sometimes"
    assert not VALIDATOR_V11.is_valid(rule)


# --- v1.2 schema (rule_schema.json): multi-label categories (15B) ---
SCHEMA_V12 = json.loads((Path("corpus/schema/rule_schema.json")).read_text(encoding="utf-8"))
VALIDATOR_V12 = Draft202012Validator(SCHEMA_V12)


def test_v12_categories_accepted():
    rule = copy.deepcopy(VALID_RULE)
    rule["categories"] = ["safety", "oversight"]
    assert VALIDATOR_V12.is_valid(rule)


def test_v12_categories_optional():
    rule = copy.deepcopy(VALID_RULE)  # no categories
    assert VALIDATOR_V12.is_valid(rule)


def test_v12_categories_bad_enum_rejected():
    rule = copy.deepcopy(VALID_RULE)
    rule["categories"] = ["safety", "bogus"]
    assert not VALIDATOR_V12.is_valid(rule)


# --- v1.3.0 (M3a-P30U): residue, manual review, principle source ---
SCHEMA_V13 = json.loads((Path("corpus/schema/v1.3.0.json")).read_text(encoding="utf-8"))
VALIDATOR_V13 = Draft202012Validator(SCHEMA_V13)
# --- v1.4.0 (M3a-P30AD): obligated party, rule kind ---
SCHEMA_V14 = json.loads((Path("corpus/schema/v1.4.0.json")).read_text(encoding="utf-8"))
VALIDATOR_V14 = Draft202012Validator(SCHEMA_V14)


def test_v13_snapshot_is_locked_and_v14_is_the_current_schema():
    # P30AD: v1.3.0 is a locked baseline; v1.4.0 adds two optional fields to it
    current = json.loads((Path("corpus/schema/rule_schema.json")).read_text("utf-8"))
    assert SCHEMA_V14 == current
    assert set(current["properties"]) - set(SCHEMA_V13["properties"]) == {
        "obligated_party",
        "rule_kind",
    }
    assert current["required"] == SCHEMA_V13["required"]


def test_v13_new_fields_accepted():
    rule = copy.deepcopy(VALID_RULE)
    rule |= {
        "residue": "Unused sentence.",
        "manual_review_required": True,
        "principle_source": "derived",
    }
    assert VALIDATOR_V13.is_valid(rule)


def test_v13_residue_may_be_null():
    rule = copy.deepcopy(VALID_RULE) | {"residue": None}
    assert VALIDATOR_V13.is_valid(rule)


def test_v13_fields_are_optional_so_v12_records_stay_valid():
    assert VALIDATOR_V13.is_valid(copy.deepcopy(VALID_RULE))


def test_v13_bad_principle_source_rejected():
    rule = copy.deepcopy(VALID_RULE) | {"principle_source": "guessed"}
    assert not VALIDATOR_V13.is_valid(rule)


def test_v14_new_fields_accepted_and_bounded():
    rule = copy.deepcopy(VALID_RULE)
    for party in ("provider", "deployer", "authority", "operator", None):
        assert VALIDATOR_V14.is_valid(rule | {"obligated_party": party, "rule_kind": "duty"})
    assert VALIDATOR_V14.is_valid(rule | {"rule_kind": "exception"})
    assert not VALIDATOR_V14.is_valid(rule | {"obligated_party": "teacher"})
    assert not VALIDATOR_V14.is_valid(rule | {"rule_kind": "carve-out"})
    assert VALIDATOR_V14.is_valid(rule)  # a v1.3.0 record stays valid
