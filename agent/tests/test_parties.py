"""Canonical parties for rule actors and action actors (M3a-P30AD)."""

from __future__ import annotations

import pytest

from src.parties import (
    AUTHORISED_REPRESENTATIVE,
    AUTHORITY,
    DEPLOYER,
    DISTRIBUTOR,
    IMPORTER,
    OPERATOR,
    PROVIDER,
    canonical_party,
)


@pytest.mark.parametrize(
    "text, party",
    [
        ("provider", PROVIDER),
        ("providers", PROVIDER),
        ("deep synthesis service providers", PROVIDER),
        ("algorithmic recommendation service providers", PROVIDER),
        ("provider (GPAI model with systemic risk)", PROVIDER),
        ("product manufacturer (deemed provider)", PROVIDER),
        ("deployers", DEPLOYER),
        ("Deployer", DEPLOYER),
        ("importers", IMPORTER),
        ("distributor", DISTRIBUTOR),
        ("authorised representative", AUTHORISED_REPRESENTATIVE),
        ("authorised_representative", AUTHORISED_REPRESENTATIVE),
        ("operators", OPERATOR),
        ("provider or other relevant operator", OPERATOR),
        ("distributor, importer, deployer or other third party (deemed provider)", OPERATOR),
        ("the commission", AUTHORITY),
        ("member states", AUTHORITY),
        ("notified bodies", AUTHORITY),
        ("market surveillance authority", AUTHORITY),
        ("national competent authority; Commission", AUTHORITY),
        ("AI Office", AUTHORITY),
        ("Board", AUTHORITY),
        ("government", AUTHORITY),
        ("cybersecurity and informatization departments", AUTHORITY),
    ],
)
def test_party_words_map_to_one_canonical_party(text: str, party: str) -> None:
    assert canonical_party(text) == party


@pytest.mark.parametrize(
    "text", [None, "", "  ", "it", "they", "information", "obligation", "teacher", "clinician"]
)
def test_words_that_name_no_party_give_none(text: str | None) -> None:
    assert canonical_party(text) is None
