from __future__ import annotations

import json
import warnings
from collections import defaultdict
from pathlib import Path
from typing import TypedDict

from jsonschema import Draft202012Validator
from jsonschema import ValidationError as JSValidationError
from pydantic import ValidationError as PydanticValidationError

from src.models import ActionClass, Category, Framework, Obligation, Rule

_PKG_ROOT = Path(__file__).parent.parent
_DEFAULT_RULES_PATH = _PKG_ROOT / "corpus" / "rules" / "rules_enriched.jsonl"
_DEFAULT_SCHEMA_PATH = _PKG_ROOT / "corpus" / "schema" / "rule_schema.json"


class LoadStats(TypedDict):
    total_lines: int
    loaded: int
    skipped_schema: int
    skipped_pydantic: int


class PolicyLoader:
    """In-memory rule store ingested from the enriched JSONL corpus.

    Validates each record in two stages (JSON Schema then Pydantic) and exposes
    O(1) indexes by category and domain for the rule engine to query.
    """

    def __init__(
        self,
        rules_path: Path | None = None,
        schema_path: Path | None = None,
    ) -> None:
        self._rules_path = rules_path or _DEFAULT_RULES_PATH
        self._schema_path = schema_path or _DEFAULT_SCHEMA_PATH
        self._rules: list[Rule] = []
        self._by_category: defaultdict[Category, list[Rule]] = defaultdict(list)
        self._by_domain: defaultdict[str, list[Rule]] = defaultdict(list)
        self._stats: LoadStats = {
            "total_lines": 0,
            "loaded": 0,
            "skipped_schema": 0,
            "skipped_pydantic": 0,
        }
        self._validator = self._build_validator()
        self.load(self._rules_path)

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def load(self, path: Path) -> None:
        """(Re-)load the corpus from *path*, replacing any previously loaded rules.

        Emits a UserWarning for every skipped record so callers can suppress them
        with warnings.filterwarnings without losing the successfully loaded data.
        """
        self._clear()
        with path.open(encoding="utf-8") as fh:
            for lineno, raw in enumerate(fh, 1):
                line = raw.strip()
                if not line:
                    continue
                self._stats["total_lines"] += 1

                # Stage 1 — JSON parse
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    warnings.warn(
                        f"[line {lineno}] JSON parse error: {exc}",
                        UserWarning,
                        stacklevel=2,
                    )
                    self._stats["skipped_schema"] += 1
                    continue

                # Stage 2 — JSON Schema structural validation
                try:
                    self._validator.validate(record)
                except JSValidationError as exc:
                    rule_id = record.get("rule_id", "<unknown>")
                    warnings.warn(
                        f"[line {lineno}] Schema invalid ({rule_id}): {exc.message}",
                        UserWarning,
                        stacklevel=2,
                    )
                    self._stats["skipped_schema"] += 1
                    continue

                # Stage 3 — Pydantic typed construction
                try:
                    rule = Rule.model_validate(record)
                except PydanticValidationError as exc:
                    rule_id = record.get("rule_id", "<unknown>")
                    warnings.warn(
                        f"[line {lineno}] Pydantic invalid ({rule_id}): {exc}",
                        UserWarning,
                        stacklevel=2,
                    )
                    self._stats["skipped_pydantic"] += 1
                    continue

                self._rules.append(rule)
                self._index_rule(rule)
                self._stats["loaded"] += 1

    def query_by_category(self, category: Category) -> list[Rule]:
        """Return all rules whose category matches *category*."""
        return list(self._by_category.get(category, []))

    def query_by_domain(self, domain: str) -> list[Rule]:
        """Return all rules that list *domain* in applicable_domains."""
        return list(self._by_domain.get(domain, []))

    def query_for_domains(self, domains: set[str]) -> list[Rule]:
        """Return the union of rules for *domains*, deduplicated, in corpus order.

        Backs the P30D domain-inheritance tier: an action's own domain plus the scope
        tags it inherits. A single-element set is equivalent to query_by_domain().
        Corpus order is used rather than domain-iteration order because set iteration
        is not stable across processes, and RuleEngine's sort is stable — ties would
        otherwise reorder between runs.
        """
        wanted = {rule.rule_id for domain in domains for rule in self._by_domain.get(domain, [])}
        return [rule for rule in self._rules if rule.rule_id in wanted]

    def query(
        self,
        *,
        category: Category | None = None,
        domain: str | None = None,
        framework: Framework | None = None,
        obligation: Obligation | None = None,
        actor: str | None = None,
        action_class: ActionClass | None = None,
    ) -> list[Rule]:
        """Combinable filter query; all supplied arguments are ANDed.

        Category and domain use the O(1) indexes. Framework, obligation, actor and
        action_class are applied as linear filters on the candidate set produced by
        the index stage. An empty rule.affected_actors is treated as universal, so an
        actor filter keeps universal rules. Passing no arguments equals all_rules().
        """
        # Index phase
        if category is not None and domain is not None:
            candidates = [
                r for r in self._by_category.get(category, []) if domain in r.applicable_domains
            ]
        elif category is not None:
            candidates = list(self._by_category.get(category, []))
        elif domain is not None:
            candidates = list(self._by_domain.get(domain, []))
        else:
            candidates = list(self._rules)

        # Linear filter phase
        if framework is not None:
            candidates = [r for r in candidates if r.framework == framework]
        if obligation is not None:
            candidates = [r for r in candidates if r.obligation == obligation]
        if actor is not None:
            candidates = [
                r for r in candidates if not r.affected_actors or actor in r.affected_actors
            ]
        if action_class is not None:
            candidates = [r for r in candidates if r.action_class == action_class]

        return candidates

    def all_rules(self) -> list[Rule]:
        """Return a copy of the full loaded rule list."""
        return list(self._rules)

    def categories(self) -> set[Category]:
        """Return the set of Category values present in the loaded corpus."""
        return set(self._by_category.keys())

    def domains(self) -> set[str]:
        """Return the set of domain strings present in the loaded corpus."""
        return set(self._by_domain.keys())

    def stats(self) -> LoadStats:
        """Return a copy of the load statistics."""
        return dict(self._stats)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _build_validator(self) -> Draft202012Validator:
        schema_text = self._schema_path.read_text(encoding="utf-8")
        schema = json.loads(schema_text)
        return Draft202012Validator(schema)

    def _clear(self) -> None:
        self._rules = []
        self._by_category = defaultdict(list)
        self._by_domain = defaultdict(list)
        self._stats = {
            "total_lines": 0,
            "loaded": 0,
            "skipped_schema": 0,
            "skipped_pydantic": 0,
        }

    def _index_rule(self, rule: Rule) -> None:
        if rule.category is not None:
            self._by_category[rule.category].append(rule)
        for domain in rule.applicable_domains:
            self._by_domain[domain].append(rule)
