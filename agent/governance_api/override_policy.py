"""The organisation's override policy (M4-P39): which humans may override which blocks.

This is the review layer, not the agent. The agent's verdict is never changed here;
the policy only decides whether a reviewer may record an ``override`` on a Blocked
case. It is the counterpart of the agent's tighten-only overlay (P30I): that one may
make the agent stricter automatically, this one lets a named, justified human
depart from a block, and only where a rule says so.

It fails closed. No path, a missing or malformed file, or an invalid rule all mean
fewer permissions, never more: the loader warns and the affected rules (or the whole
file) are dropped. A rule is one of two kinds:

* ``own_block`` lifts a block the organisation's own local policy forced (matched by
  ``local_policy_id`` against the case's leading ``LOCAL-POLICY:<id>`` citation);
* ``legal_exception`` invokes an exception written into the provision itself, and
  must state it (``exception``).
"""

from __future__ import annotations

import json
import warnings
from enum import StrEnum
from pathlib import Path

from jsonschema import Draft202012Validator
from pydantic import BaseModel, ConfigDict
from pydantic import ValidationError as PydanticValidationError

from src.overrides import CITATION_PREFIX

_PKG_ROOT = Path(__file__).parent.parent
_DEFAULT_SCHEMA_PATH = _PKG_ROOT / "config" / "override_policy_schema.json"


class ReviewerRole(StrEnum):
    supervisor = "supervisor"
    domain_reviewer = "domain_reviewer"


class OverrideKind(StrEnum):
    own_block = "own_block"
    legal_exception = "legal_exception"


class BlockedCase(BaseModel):
    """The facts of a Blocked case an override rule can match on."""

    model_config = ConfigDict(frozen=True)

    intent: str
    domain: str
    # The explanation's leading (most restrictive) citation: the block's cause.
    leading_rule_id: str | None
    leading_framework: str | None


class OverrideMatch(BaseModel):
    """Exact-field equality; every stated field must match, at least one is stated."""

    model_config = ConfigDict(frozen=True)

    rule_id: str | None = None
    framework: str | None = None
    intent: str | None = None
    domain: str | None = None
    local_policy_id: str | None = None

    def matches(self, case: BlockedCase) -> bool:
        """True iff every stated field equals the case's value."""
        if self.rule_id is not None and case.leading_rule_id != self.rule_id:
            return False
        if self.framework is not None and case.leading_framework != self.framework:
            return False
        if self.intent is not None and case.intent != self.intent:
            return False
        if self.domain is not None and case.domain != self.domain:
            return False
        if self.local_policy_id is not None:
            return case.leading_rule_id == f"{CITATION_PREFIX}:{self.local_policy_id}"
        return True


class OverrideRule(BaseModel):
    """One permission to override a kind of block."""

    model_config = ConfigDict(frozen=True)

    id: str
    kind: OverrideKind
    match: OverrideMatch
    roles: list[ReviewerRole]
    reason: str
    exception: str | None = None
    enabled: bool = True


class OverridePermission(BaseModel):
    """Whether a reviewer role may override a case, and which rules say so."""

    model_config = ConfigDict(frozen=True)

    permitted: bool
    rule_ids: list[str]
    reason: str


class OverridePolicy:
    """The loaded override policy; empty (nothing overridable) unless a file grants."""

    def __init__(self, path: Path | str | None = None, schema_path: Path | str | None = None):
        self._path = Path(path) if path else None
        self._schema_path = Path(schema_path) if schema_path else _DEFAULT_SCHEMA_PATH
        self._rules: list[OverrideRule] = []
        self.policy_version = ""
        if self._path is not None:
            self._load(self._path)

    def _refuse(self, problem: str) -> None:
        warnings.warn(
            f"Override policy '{self._path}' {problem}; no block can be overridden.",
            UserWarning,
            stacklevel=3,
        )

    def _load(self, path: Path) -> None:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            schema = json.loads(self._schema_path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            self._refuse(f"not found ({exc.filename})")
            return
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._refuse(f"could not be read ({exc})")
            return
        # Unlike the agent overlay, any document error drops the whole file: a policy
        # that grants permissions must be read exactly as written, or not at all.
        errors = list(Draft202012Validator(schema).iter_errors(doc))
        if errors:
            self._refuse(f"is invalid: {errors[0].message}")
            return
        rules: list[OverrideRule] = []
        try:
            for record in doc["rules"]:
                rules.append(OverrideRule.model_validate(record))
        except PydanticValidationError as exc:
            self._refuse(f"is invalid: {exc}")
            return
        ids = [r.id for r in rules]
        if len(ids) != len(set(ids)):
            self._refuse("repeats a rule id")
            return
        self._rules = rules
        self.policy_version = doc["policy_version"]

    def rules(self) -> list[OverrideRule]:
        """The enabled rules, in file order."""
        return [r for r in self._rules if r.enabled]

    def matching(self, case: BlockedCase) -> list[OverrideRule]:
        """The enabled rules whose match fits *case*, whatever the reviewer's role."""
        return [r for r in self.rules() if r.match.matches(case)]

    def permission(self, case: BlockedCase, role: ReviewerRole | None) -> OverridePermission:
        """May *role* override *case*? With no role: may anyone, and under which rules."""
        matching = self.matching(case)
        if not matching:
            return OverridePermission(
                permitted=False,
                rule_ids=[],
                reason="No rule of the organisation's override policy permits overriding this block.",
            )
        if role is None:
            return OverridePermission(
                permitted=True,
                rule_ids=[r.id for r in matching],
                reason="Overridable by: "
                + ", ".join(sorted({str(x) for r in matching for x in r.roles})),
            )
        allowed = [r for r in matching if role in r.roles]
        if not allowed:
            return OverridePermission(
                permitted=False,
                rule_ids=[],
                reason=f"The override policy does not let the role '{role}' override this block.",
            )
        return OverridePermission(
            permitted=True,
            rule_ids=[r.id for r in allowed],
            reason=f"Permitted by override policy rule '{allowed[0].id}'.",
        )
