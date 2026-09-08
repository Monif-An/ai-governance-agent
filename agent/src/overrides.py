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
(JSON Schema -> Pydantic), warn-and-skip on a bad record. A missing overlay file
yields an empty overlay (the overlay is simply inert).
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
_DEFAULT_OVERRIDES_PATH = _PKG_ROOT / "corpus" / "policy" / "local_overrides.json"
_DEFAULT_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "local_overrides_schema.json"

# Most-restrictive-wins strictness rank, reused as the override floor rank.
# `approved` sits at the bottom and is deliberately NOT a permitted floor — the
# overlay can only raise strictness. `deferred` (unused by the decision path)
# ranks below approved so it can never be silently strengthened past a real floor.
_STRICTNESS: dict[DecisionStatus, int] = {
    DecisionStatus.deferred: -1,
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
    mirroring :class:`~src.taxonomy.TaxonomyLoader`. A missing overlay file leaves
    the overlay empty (inert) rather than raising.
    """

    def __init__(
        self, path: Path | str | None = None, schema_path: Path | str | None = None
    ) -> None:
        self._path = Path(path) if path else _DEFAULT_OVERRIDES_PATH
        # An overlay asked for by name is a deliberate act; one merely defaulted to
        # is not. The distinction decides whether a missing file is worth a warning.
        self._path_was_configured = path is not None
        self._schema_path = Path(schema_path) if schema_path else _DEFAULT_SCHEMA_PATH
        self._overrides: list[PolicyOverride] = []
        self.policy_version: str = ""
        self._load()

    def _load(self) -> None:
        try:
            doc = json.loads(self._path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            # P30I follow-on — a *configured* overlay that is not there is a
            # configuration error, and silence would leave the organisation running
            # with its policy floors off while believing they are on. Defaulting to
            # an absent overlay stays silent: that is the documented OFF state.
            if self._path_was_configured:
                warnings.warn(
                    f"Local policy overlay '{self._path}' not found — the overlay is "
                    "OFF and no local policy floor will be applied.",
                    UserWarning,
                    stacklevel=2,
                )
            return
        self.policy_version = doc.get("policy_version", "")
        schema = json.loads(self._schema_path.read_text(encoding="utf-8"))
        # Validate per record (warn-and-skip), but carry the whole `$defs` so the
        # override sub-schema's internal ``$ref: #/$defs/match`` still resolves.
        override_schema = {**schema["$defs"]["override"], "$defs": schema["$defs"]}
        validator = Draft202012Validator(override_schema)
        seen: set[str] = set()

        for record in doc.get("overrides", []):
            oid = record.get("id", "<unknown>")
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
