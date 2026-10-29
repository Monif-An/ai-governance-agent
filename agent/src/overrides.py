"""Local-policy overlay (M3a-P30I): configurable, tighten-only verdict floors.

An organisation layers its own policy on top of the regulation-derived verdict.
Each override says *"if the action looks like THIS, force the verdict to at least
this strict."* The overlay is applied as the final pass in
:meth:`DecisionEngine.classify`, using the engine's own most-restrictive-wins
ordering (``denied > escalated > approved``), so it can **raise** strictness
(Safe -> Needs Review -> Blocked) but **never lower** it:

* ``force`` is restricted to ``denied|escalated`` at the schema level (``approved``
  is not a permitted floor), and
* application is a floor — ``max`` by strictness — so a floor weaker than the
  regulation verdict is a no-op.

Tighten-only is therefore enforced twice over. The overlay is **OFF by default**:
an :class:`~src.config.AgentConfig` with no ``local_overrides_path`` loads nothing,
and the decision path is byte-for-byte the historical behaviour. The regulation
logic and corpus are untouched; a forced verdict is always labelled as local
policy (cited id ``LOCAL-POLICY:<id>``), never attributed to a framework.

The loader mirrors :class:`~src.taxonomy.TaxonomyLoader`: two-stage validation
(JSON Schema -> Pydantic), warn-and-skip on a bad record. Since M3a-P30Z it follows
the package convention end to end: a structural failure (unreadable or malformed
file, missing schema, ``overrides`` not a list) warns and leaves the overlay empty,
never raises; the document root is validated too, and a root error warns while the
valid records still load. A loader given no path loads nothing: the shipped
``corpus/policy/local_overrides.json`` is an illustrative example, applied only when
named.
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path

from jsonschema import Draft202012Validator
from jsonschema import ValidationError as JSValidationError
from pydantic import BaseModel, ConfigDict
from pydantic import ValidationError as PydanticValidationError

from src.models import Action, ActionContext, AutonomyLevel, DecisionStatus

_PKG_ROOT = Path(__file__).parent.parent
_DEFAULT_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "local_overrides_schema.json"

# Most-restrictive-wins strictness rank, reused as the override floor rank.
# `approved` sits at the bottom and is deliberately NOT a permitted floor — the
# overlay can only raise strictness.
_STRICTNESS: dict[DecisionStatus, int] = {
    DecisionStatus.approved: 0,
    DecisionStatus.escalated: 1,
    DecisionStatus.denied: 2,
}

# The tighten-only floors an override may force (defence-in-depth beside the schema).
_TIGHTEN_ONLY: frozenset[DecisionStatus] = frozenset(
    {DecisionStatus.escalated, DecisionStatus.denied}
)

# Prefix marking a synthetic citation as organisational policy, never a regulation.
CITATION_PREFIX = "LOCAL-POLICY"


def strictness(status: DecisionStatus) -> int:
    """Most-restrictive-wins rank of a verdict (higher = stricter)."""
    return _STRICTNESS.get(status, -1)


class OverrideMatch(BaseModel):
    """Exact-field equality match (M3a-P30I Q1). All stated fields must match (AND).

    A field left as ``None`` is a wildcard; at least one must be set (the schema's
    ``minProperties:1`` keeps the floor selective — a global match is forbidden).
    """

    model_config = ConfigDict(frozen=True)

    intent: str | None = None
    actor: str | None = None
    domain: str | None = None
    autonomy_level: AutonomyLevel | None = None

    def matches(self, action: Action, context: ActionContext) -> bool:
        """True iff every stated field equals the action's / resolved context's value."""
        if self.intent is not None and action.intent != self.intent:
            return False
        if self.actor is not None and action.actor != self.actor:
            return False
        if self.domain is not None and action.domain != self.domain:
            return False
        if self.autonomy_level is not None and context.autonomy_level != self.autonomy_level:
            return False
        return True


class PolicyOverride(BaseModel):
    """One tighten-only local-policy floor."""

    model_config = ConfigDict(frozen=True)

    id: str
    match: OverrideMatch
    force: DecisionStatus  # constrained to denied|escalated by schema + loader
    reason: str
    enabled: bool = True

    @property
    def floor_rank(self) -> int:
        """Strictness rank this override floors a matching action to."""
        return strictness(self.force)


class LocalPolicyLoader:
    """In-memory store of the tighten-only local-policy overlay.

    Two-stage validation (JSON Schema -> Pydantic), warn-and-skip on a bad record,
    mirroring :class:`~src.taxonomy.TaxonomyLoader`. Every failure warns and leaves
    the overlay empty (inert) rather than raising; no path means no overlay.
    """

    def __init__(
        self, path: Path | str | None = None, schema_path: Path | str | None = None
    ) -> None:
        self._path = Path(path) if path else None
        self._schema_path = Path(schema_path) if schema_path else _DEFAULT_SCHEMA_PATH
        self._overrides: list[PolicyOverride] = []
        self.policy_version: str = ""
        if self._path is not None:
            self._load(self._path)

    def _off(self, problem: str) -> None:
        # A refusal must never be silent (the organisation would believe its floors
        # are on) and never a raise (the package convention for library errors).
        warnings.warn(
            f"Local policy overlay '{self._path}' {problem} — the overlay is OFF and no "
            "local policy floor will be applied.",
            UserWarning,
            stacklevel=3,
        )

    def _load(self, path: Path) -> None:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            # P30I follow-on — a configured overlay that is not there is a
            # configuration error, not the documented OFF state.
            self._off("not found")
            return
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._off(f"could not be read ({exc})")
            return
        try:
            schema = json.loads(self._schema_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._off(f"cannot be validated: schema '{self._schema_path}' unreadable ({exc})")
            return
        if not isinstance(doc, dict) or not isinstance(doc.get("overrides", []), list):
            self._off("is malformed: 'overrides' must be a list inside a JSON object")
            return

        # Whole-document validation (P30Z, F-7). Errors inside a record are left to the
        # per-record pass below; a root error (bad policy_version, unknown key) warns
        # and the valid records still load, so a typo cannot disarm the floors.
        for error in Draft202012Validator(schema).iter_errors(doc):
            where = list(error.absolute_path)
            if len(where) > 1 and where[0] == "overrides":
                continue
            warnings.warn(
                f"Local policy overlay '{path}' invalid (schema, document): {error.message}",
                UserWarning,
                stacklevel=2,
            )
        version = doc.get("policy_version", "")
        self.policy_version = version if isinstance(version, str) else ""

        # Validate per record (warn-and-skip), but carry the whole `$defs` so the
        # override sub-schema's internal ``$ref: #/$defs/match`` still resolves.
        override_schema = {**schema["$defs"]["override"], "$defs": schema["$defs"]}
        validator = Draft202012Validator(override_schema)
        seen: set[str] = set()

        for record in doc.get("overrides", []):
            oid = record.get("id", "<unknown>") if isinstance(record, dict) else "<not an object>"
            # Stage 1 — JSON Schema structural validation (per record)
            try:
                validator.validate(record)
            except JSValidationError as exc:
                warnings.warn(
                    f"Local override '{oid}' invalid (schema): {exc.message}",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            # Stage 2 — Pydantic typed construction
            try:
                override = PolicyOverride.model_validate(record)
            except PydanticValidationError as exc:
                warnings.warn(
                    f"Local override '{oid}' invalid (pydantic): {exc}",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            # Tighten-only, defence in depth: even if this loader is ever pointed at
            # a laxer schema, a floor that could lower a verdict is refused here.
            if override.force not in _TIGHTEN_ONLY:
                warnings.warn(
                    f"Local override '{oid}' skipped: force '{override.force}' is not "
                    "tighten-only (only 'denied' / 'escalated' may be forced).",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            if override.id in seen:
                warnings.warn(
                    f"Duplicate override id '{override.id}' — keeping the first.",
                    UserWarning,
                    stacklevel=2,
                )
                continue
            seen.add(override.id)
            self._overrides.append(override)

    def overrides(self) -> list[PolicyOverride]:
        """All loaded overrides in file order (including disabled ones)."""
        return list(self._overrides)

    def enabled_overrides(self) -> list[PolicyOverride]:
        """The subset an active overlay applies — ``enabled: true`` (the default)."""
        return [o for o in self._overrides if o.enabled]
