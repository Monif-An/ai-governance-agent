"""Hermetic unit tests for src/enrich.py — no file I/O, no spaCy model."""

from src.enrich import (
    classify_severity,
    derive_action_class,
    derive_ethical_principle,
    derive_oversight_required,
)


def test_derive_action_class():
    assert derive_action_class("mandatory")   == "mandate"
    assert derive_action_class("prohibited")  == "prohibit"
    assert derive_action_class("recommended") == "recommend"
    assert derive_action_class("permitted")   == "permit"


def test_classify_severity_critical():
    assert classify_severity("prohibited", []) == "critical"


def test_classify_severity_high():
    assert classify_severity("mandatory", ["human_oversight"]) == "high"
    assert classify_severity("mandatory", ["safety", "bias"])  == "high"


def test_classify_severity_low():
    assert classify_severity("recommended", []) == "low"
    assert classify_severity("permitted",   []) == "low"


def test_derive_oversight_required_true():
    assert derive_oversight_required(["human_oversight"], None, "") is True
    assert derive_oversight_required([], "notified body", "") is True
    assert derive_oversight_required([], None, "shall require human oversight") is True


def test_derive_ethical_principle():
    result = derive_ethical_principle(["fairness", "high_risk", "bias"])
    assert result == ["bias", "fairness"]
    assert derive_ethical_principle([]) == []
    assert derive_ethical_principle(["high_risk", "provider"]) == []
