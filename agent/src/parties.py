"""The party a rule binds, in canonical form (M3a-P30AD).

A rule's ``actor`` is the extractor's reading of the sentence's subject, in the text's
own words ("providers", "deep synthesis service providers", "the commission"). The
engine needs a role it can compare with an action's actor, so this module maps those
words to one of a few canonical parties:

- the operators of the EU AI Act and their CAC counterparts: ``provider``,
  ``deployer``, ``importer``, ``distributor``, ``authorised_representative``;
- ``operator``: a duty of any operator (e.g. "operators", "provider or other
  relevant operator", a deeming provision that makes a distributor, importer or
  deployer the provider);
- ``authority``: a public body or a body acting for one (the Commission, a Member
  State, market surveillance or competent authorities, notified bodies, the AI
  Office, the Board, ...). Its duties never decide an operator's action;
- ``None``: not a party ("it", "they", "information", ...), so the rule keeps the
  matching it had before.

Plurals are folded ("deployers" is ``deployer``).
"""

from __future__ import annotations

import re

PROVIDER = "provider"
DEPLOYER = "deployer"
IMPORTER = "importer"
DISTRIBUTOR = "distributor"
AUTHORISED_REPRESENTATIVE = "authorised_representative"
OPERATOR = "operator"
AUTHORITY = "authority"

OPERATOR_ROLES = (PROVIDER, DEPLOYER, IMPORTER, DISTRIBUTOR, AUTHORISED_REPRESENTATIVE)
PARTIES = (*OPERATOR_ROLES, OPERATOR, AUTHORITY)

# Checked in order: the first pattern that matches decides.
_RULES: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pattern), party)
    for pattern, party in (
        # A product manufacturer is deemed the provider (Art. 25(3)): the provider.
        (r"\bproduct manufacturers?\b", PROVIDER),
        # A deeming provision naming several operators, or a duty of any operator.
        (r"\bdeemed provider\b|\bother (relevant )?operators?\b|\boperators?\b", OPERATOR),
        (r"\bauthorised representatives?\b", AUTHORISED_REPRESENTATIVE),
        (r"\bdeployers?\b", DEPLOYER),
        (r"\bimporters?\b", IMPORTER),
        (r"\bdistributors?\b", DISTRIBUTOR),
        (
            r"\bauthorit(y|ies)\b|\bcommission\b|\bmember states?\b|\bnotified bod(y|ies)\b|"
            r"\bnotifying\b|\boffice\b|\bboard\b|\bforum\b|\bpanel\b|\bgovernment\b|"
            r"\bconformity assessment bod(y|ies)\b|\bsupervisor\b|\bcourt\b|"
            r"\bdepartments?\b|\bsupport structures\b|\bbod(y|ies)\b",
            AUTHORITY,
        ),
        (r"\bproviders?\b", PROVIDER),
    )
)


def canonical_party(text: str | None) -> str | None:
    """The canonical party *text* names, or ``None`` when it names no party."""
    words = " ".join((text or "").lower().replace("_", " ").split())
    if not words:
        return None
    for pattern, party in _RULES:
        if pattern.search(words):
            return party
    return None
