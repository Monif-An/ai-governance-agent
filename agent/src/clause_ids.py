"""Stable clause-ordinal assignment.

A clause identifier ends in a four-digit ordinal. Before this module the ordinal
was a running counter over the whole corpus, so inserting or removing one clause
in the first source renumbered every clause after it — in every other framework
too. That made any segmenter change renumber artefacts that cite rule ids by
name: the curated authorities, both gold files, the clause map, the overlay, the
test suite, and ids already published outside the repository.

The registry assigns an ordinal once and preserves it. A clause keeps its
ordinal while its text is unchanged, keeps it when only its text changes but its
position is unambiguous, and is given a fresh ordinal above every ordinal ever
issued when it is genuinely new. Retired keys stay in the file so that an
ordinal is never reissued for different text.

An empty registry reproduces the legacy numbering exactly, because every clause
then takes the mint path in document order.
"""

from __future__ import annotations

import hashlib
import json
import warnings
from pathlib import Path
from typing import Any

REGISTRY_VERSION = "1.0.0"
REGISTRY_DESCRIPTION = (
    "Clause ordinals are assigned once and preserved. Retired keys are kept so "
    "that an ordinal is never reissued for different text. Commit this file "
    "whenever the corpus is regenerated."
)

_KEY_SEP = "|"
_KEY_FIELDS = 4


def fingerprint(text: str) -> str:
    """Return the short content fingerprint of a clause body."""
    normalised = " ".join(text.split())
    return hashlib.sha256(normalised.encode("utf-8")).hexdigest()[:8]


def make_key(framework: str, stem: str, occurrence: int, text: str) -> str:
    """Build the registry key for one clause."""
    return _KEY_SEP.join((framework, stem, str(occurrence), fingerprint(text)))


class ClauseIdRegistry:
    """Assigns and preserves the four-digit ordinal of each clause."""

    def __init__(
        self,
        entries: dict[str, int] | None = None,
        next_ordinal: int = 1,
        seeded_from: str | None = None,
    ) -> None:
        self._loaded: dict[str, int] = dict(entries or {})
        self._next_ordinal = max(next_ordinal, 1)
        self.seeded_from = seeded_from

        self._by_natural: dict[tuple[str, str, int], tuple[str, int]] = {}
        for key, ordinal in self._loaded.items():
            natural = self._natural_of(key)
            if natural is not None and natural not in self._by_natural:
                self._by_natural[natural] = (key, ordinal)

        self._seen: dict[tuple[str, str], int] = {}
        self._assigned: dict[str, int] = {}
        self._consumed: set[str] = set()
        self._claimed_ordinals: set[int] = set()
        self.minted = 0
        self.preserved = 0

    @staticmethod
    def _natural_of(key: str) -> tuple[str, str, int] | None:
        parts = key.split(_KEY_SEP)
        if len(parts) != _KEY_FIELDS:
            warnings.warn(f"Malformed registry key skipped: {key!r}", UserWarning, stacklevel=2)
            return None
        framework, stem, occurrence, _ = parts
        try:
            return framework, stem, int(occurrence)
        except ValueError:
            warnings.warn(f"Malformed registry key skipped: {key!r}", UserWarning, stacklevel=2)
            return None

    @classmethod
    def load(cls, path: Path) -> ClauseIdRegistry:
        """Load a registry, warning and starting empty if it cannot be read."""
        if not path.exists():
            warnings.warn(
                f"Clause id registry not found at {path}; ordinals will be minted from 1",
                UserWarning,
                stacklevel=2,
            )
            return cls()

        try:
            raw: Any = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            warnings.warn(
                f"Clause id registry unreadable ({exc}); ordinals will be minted from 1",
                UserWarning,
                stacklevel=2,
            )
            return cls()

        if not isinstance(raw, dict):
            warnings.warn(
                "Clause id registry is not an object; ordinals will be minted from 1",
                UserWarning,
                stacklevel=2,
            )
            return cls()

        entries: dict[str, int] = {}
        for key, ordinal in (raw.get("entries") or {}).items():
            if isinstance(ordinal, int) and not isinstance(ordinal, bool) and ordinal >= 1:
                entries[key] = ordinal
            else:
                warnings.warn(
                    f"Registry entry {key!r} has a non-ordinal value and was skipped",
                    UserWarning,
                    stacklevel=2,
                )

        declared = raw.get("next_ordinal")
        floor = max(entries.values(), default=0) + 1
        next_ordinal = declared if isinstance(declared, int) and declared >= floor else floor

        seeded_from = raw.get("seeded_from")
        return cls(
            entries,
            next_ordinal,
            seeded_from if isinstance(seeded_from, str) else None,
        )

    def assign(self, framework: str, stem: str, text: str) -> int:
        """Return this clause's ordinal, preserving it wherever possible."""
        seen_key = (framework, stem)
        occurrence = self._seen.get(seen_key, 0) + 1
        self._seen[seen_key] = occurrence

        key = make_key(framework, stem, occurrence, text)
        ordinal = self._preserved_ordinal(key, (framework, stem, occurrence))

        if ordinal is None:
            ordinal = self._next_ordinal
            self._next_ordinal += 1
            self.minted += 1
        else:
            self.preserved += 1

        self._assigned[key] = ordinal
        self._claimed_ordinals.add(ordinal)
        return ordinal

    def _preserved_ordinal(self, key: str, natural: tuple[str, str, int]) -> int | None:
        exact = self._loaded.get(key)
        if exact is not None and exact not in self._claimed_ordinals:
            self._consumed.add(key)
            return exact

        candidate = self._by_natural.get(natural)
        if candidate is not None:
            stored_key, ordinal = candidate
            if stored_key not in self._consumed and ordinal not in self._claimed_ordinals:
                self._consumed.add(stored_key)
                return ordinal
        return None

    def entries(self) -> dict[str, int]:
        """Return the registry contents to persist: retained keys plus this run's."""
        retained = {k: v for k, v in self._loaded.items() if k not in self._consumed}
        return {**retained, **self._assigned}

    def save(self, path: Path, seeded_from: str | None = None) -> None:
        """Write the registry, sorted, so an unchanged corpus rewrites it unchanged."""
        entries = self.entries()
        document: dict[str, Any] = {
            "registry_version": REGISTRY_VERSION,
            "description": REGISTRY_DESCRIPTION,
        }

        # Provenance keeps its position as well as its value, so regenerating an
        # unchanged corpus rewrites this file byte for byte.
        provenance = seeded_from if seeded_from is not None else self.seeded_from
        if provenance is not None:
            document["seeded_from"] = provenance

        document["next_ordinal"] = max(self._next_ordinal, max(entries.values(), default=0) + 1)
        document["entries"] = {k: entries[k] for k in sorted(entries)}

        path.parent.mkdir(parents=True, exist_ok=True)
        # newline="\n" matches .gitattributes' LF-everywhere declaration, so a
        # regeneration cannot reintroduce the CRLF-versus-hook commit loop.
        with path.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
