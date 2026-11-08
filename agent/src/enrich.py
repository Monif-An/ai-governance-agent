"""Semantic enrichment pass — adds category, severity, action_class, oversight_required,
affected_actors, applicable_domains, ethical_principle to each rule."""

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

from src.parse import ACTOR_PATTERNS
from src.parties import canonical_party
from src.tag import load_glossary, phrase_pattern, tag_clause

ACTION_CLASS_MAP: dict[str, str] = {
    "prohibited": "prohibit",
    "mandatory": "mandate",
    "recommended": "recommend",
    "permitted": "permit",
}

# Ordered list so priority is enforced: safety > oversight > autonomy > transparency > ethics
_CATEGORY_ORDER = ["safety", "oversight", "autonomy", "transparency", "ethics"]
CATEGORY_TERM_MAP: dict[str, set[str]] = {
    "safety": {"safety", "robustness", "risk_management", "high_risk"},
    "oversight": {
        "human_oversight",
        "accountability",
        "conformity_assessment",
        "market_surveillance",
        "notified_body",
    },
    # M3a-P30H §4.1 — the degenerate `prohibited_practice -> autonomy` coupling is
    # removed (the deferred P30F Part 2). Coded Article 5 prohibitions are now matched
    # by the specific-practice key, not by category, so a shared `autonomy` bucket no
    # longer makes a predictive-policing rule relevant to a grade override. `autonomy`
    # has no rule-side trigger in v1 (revisit if a real human-agency term is warranted).
    "autonomy": set(),
    "transparency": {
        "transparency",
        "technical_documentation",
        "algorithmic_recommendation",
        "deep_synthesis",
    },
    "ethics": {"fairness", "bias", "privacy", "user_rights", "data_governance"},
}

HIGH_SEVERITY_TERMS: set[str] = {
    "human_oversight",
    "safety",
    "high_risk",
    "prohibited_practice",
    "robustness",
    "bias",
    "privacy",
}

OVERSIGHT_ACTORS: set[str] = {
    "supervisory authority",
    "supervisory authorities",
    "national authority",
    "national authorities",
    "notified body",
    "notified bodies",
    "the commission",
}
OVERSIGHT_TERMS: set[str] = {"human_oversight"}
OVERSIGHT_REGEX: re.Pattern = re.compile(
    r"\bhuman\s+(oversight|review|control|intervention)\b", re.IGNORECASE
)

DOMAIN_MAP: dict[str, list[str]] = {
    "EU_AI_ACT": ["general", "high_risk_systems"],
    "NIST_AI_RMF": ["general"],
    "NITI_PART1": ["general", "india"],
    # Sector tags are NOT framework-derived — see SECTOR_TERM_MAP / P30D.
    "NITI_PART2": ["general", "india"],
    "CAC_ALGO": ["algorithmic_recommendation", "internet_services"],
    "CAC_DEEP": ["deep_synthesis", "internet_services"],
}

# Tier 2 of the domain model (P30D): the MVP sector tags, derived from clause wording
# rather than from the source framework. Terms are matched as WORD PREFIXES (\b), not bare
# substrings — a manual audit of the first draft showed substring matching tagging
# "with other approaches" (OCR-joined) as healthcare via "therap".
#
# Terms are deliberately narrow. Three tempting ones are excluded because auditing showed
# them to be dominated by false positives:
#   "exam"      -> "examination procedure referred to in Article 98(2)" (EU comitology)
#   "health"    -> "health, safety and fundamental rights" (the EU AI Act's risk formula)
#   "treatment" -> "treatment of personal data"
# Their sector-bearing forms are kept explicitly ("healthcare", "health care", "examiner").
SECTOR_TERM_MAP: dict[str, tuple[str, ...]] = {
    "education": (
        "student",
        "pupil",
        "school",
        "teacher",
        "classroom",
        "curricul",
        "learner",
        "examiner",
        "coursework",
        "vocational training",
        "educational institution",
        "education and training",
        "higher education",
    ),
    "healthcare": (
        "healthcare",
        "health care",
        "patient",
        "clinical",
        "clinician",
        "medical",
        "diagnos",
        "hospital",
        "doctor",
        "physician",
        "nurse",
        "medicine",
        "therapy",
        "therapeutic",
        "disease",
    ),
}

ETHICAL_TERMS: set[str] = {
    "fairness",
    "bias",
    "privacy",
    "accountability",
    "transparency",
    "human_oversight",
    "user_rights",
    "safety",
    "robustness",
    "prohibited_practice",
}

# M3a-P30U (gap G-15): procedural terms that imply a principle, applied only when a
# clause carries no ethical term of its own. Kept apart from ETHICAL_TERMS, and
# recorded on each rule as principle_source="derived", so the inference is visible
# and reversible. Role and scope vocabulary (provider, deployer, notified_body,
# high_risk, foundation_model, market_surveillance, deep_synthesis,
# algorithmic_recommendation) is deliberately absent: it implies no principle, and
# mapping it would invent one.
DERIVED_PRINCIPLE_MAP: dict[str, str] = {
    # documentation duties exist to make the system inspectable
    "technical_documentation": "transparency",
    # an assessment regime is an accountability mechanism
    "conformity_assessment": "accountability",
    "risk_management": "safety",
    "data_governance": "privacy",
}

_PKG_ROOT = Path(__file__).parent.parent

IN_RULES = _PKG_ROOT / "corpus" / "rules" / "rules.jsonl"
IN_CLAUSES = _PKG_ROOT / "corpus" / "clauses" / "clauses_tagged.jsonl"
OUT_PATH = _PKG_ROOT / "corpus" / "rules" / "rules_enriched.jsonl"


def derive_action_class(obligation: str) -> str:
    return ACTION_CLASS_MAP.get(obligation, "mandate")


_HITL_TERMS = ("prior approval", "sign-off", "sign off", "authoris", "consent", "approval before")
_HOTL_TERMS = ("monitor", "audit", "record-keeping", "logging", "post-market", "oversee", "traceab")


def derive_autonomy_level(
    obligation: str, oversight_required: bool, terms: list[str], raw_sentence: str
) -> str:
    """Derive the degree of independent action a rule permits before a human checkpoint.

    Conservative: anything not clearly signalled resolves to 'unspecified' (never guessed).
    """
    if obligation == "prohibited":
        return "human_in_the_loop"
    if oversight_required:
        return "human_in_the_loop"
    # one line, so "prior\napproval" still reads as "prior approval" (M3a-P30W)
    text = " ".join(raw_sentence.lower().split())
    if any(kw in text for kw in _HITL_TERMS):
        return "human_in_the_loop"
    if any(kw in text for kw in _HOTL_TERMS):
        return "human_on_the_loop"
    if obligation in ("recommended", "permitted"):
        return "advisory"
    return "unspecified"


def classify_categories(terms: list[str]) -> list[str]:
    """All governance dimensions a clause implicates, in priority order (v1.2.0).

    A rule commonly implicates more than one dimension; returning every match
    (rather than only the highest-priority one) prevents multi-dimensional rules
    from being collapsed into 'safety' and keeps intent scoping meaningful.
    """
    term_set = set(terms)
    return [cat for cat in _CATEGORY_ORDER if term_set & CATEGORY_TERM_MAP[cat]]


def classify_category(terms: list[str]) -> str | None:
    """Primary (highest-priority) category == classify_categories()[0] or None."""
    cats = classify_categories(terms)
    return cats[0] if cats else None


def classify_severity(obligation: str, terms: list[str]) -> str:
    if obligation == "prohibited":
        return "critical"
    if obligation == "mandatory" and any(t in HIGH_SEVERITY_TERMS for t in terms):
        return "high"
    if obligation == "mandatory":
        return "medium"
    return "low"


def derive_oversight_required(terms: list[str], actor: str | None, raw_sentence: str) -> bool:
    if any(t in OVERSIGHT_TERMS for t in terms):
        return True
    if actor and actor.lower() in OVERSIGHT_ACTORS:
        return True
    if OVERSIGHT_REGEX.search(raw_sentence):
        return True
    return False


def derive_affected_actors(raw_sentence: str) -> list[str]:
    found: set[str] = set()
    for pattern in ACTOR_PATTERNS:
        for m in re.finditer(pattern, raw_sentence, re.IGNORECASE):
            found.add(" ".join(m.group(1).lower().split()))
    return sorted(found)


def derive_applicable_domains(framework: str, raw_sentence: str = "") -> list[str]:
    """Framework-derived base domains plus any MVP sector the clause text signals (P30D).

    Sector tags are content-derived, not framework-derived: tagging every rule of a
    framework with both MVP sectors made `education` and `healthcare` identical.
    """
    # LIMITATION (carry to thesis, Threats to Validity): this tier is high-precision but
    # low-recall by choice. Terms were narrowed after a manual audit of every tagged rule
    # (see SECTOR_TERM_MAP), which cut the tagged set from 65 to 10 by removing systematic
    # false positives. So 1,175 of 1,185 rules carry no sector tag and reach the MVP domains
    # only through the cross-sector base RuleEngine inherits (AgentConfig.domain_inheritance).
    # The corpus genuinely holds few sector-specific rules; that thinness is real, not a bug.
    domains = list(DOMAIN_MAP.get(framework, ["general"]))
    text = raw_sentence.lower()
    for sector, terms in SECTOR_TERM_MAP.items():
        if any(re.search(rf"\b{phrase_pattern(t)}", text) for t in terms) and sector not in domains:
            domains.append(sector)
    return domains


def derive_ethical_principle(terms: list[str]) -> list[str]:
    return sorted(t for t in terms if t in ETHICAL_TERMS)


def derive_principles(terms: list[str]) -> tuple[list[str], str]:
    """A rule's ethical principles and where they came from: direct, derived or none."""
    direct = derive_ethical_principle(terms)
    if direct:
        return direct, "direct"
    derived = sorted({DERIVED_PRINCIPLE_MAP[t] for t in terms if t in DERIVED_PRINCIPLE_MAP})
    return derived, "derived" if derived else "none"


@lru_cache(maxsize=1)
def _glossary() -> dict:
    """Compiled glossary, loaded once — for sentence-level category tagging (P30F Part 1)."""
    return load_glossary(_PKG_ROOT / "corpus" / "glossary" / "glossary.json")


@lru_cache(maxsize=1)
def _actor_resolution() -> dict[str, str]:
    """M3a-P30J Part A — curated {rule_id: resolved_actor} for pronoun-subject prohibitions.

    Loaded once. Applied in enrich to bind the rule to the actor its clause context
    establishes, so it no longer matches universally. A pronoun-subject prohibition
    NOT in this map keeps its empty affected_actors and is handled by the
    DecisionEngine escalate-default (Needs Review), never a universal block.
    """
    path = _PKG_ROOT / "corpus" / "taxonomy" / "actor_resolution.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {e["rule_id"]: e["resolved_actor"] for e in doc.get("resolutions", [])}


@lru_cache(maxsize=1)
def _rule_corrections() -> dict[str, dict]:
    """M3a-P30AD — the supervisor's curated corrections, keyed by rule id.

    Built from the pre-freeze memo by ``scripts/build_rule_corrections.py``: the party a
    rule binds, carve-outs marked as exceptions, corrected obligations, and sentences
    that are not rules (``retire``).
    """
    path = _PKG_ROOT / "corpus" / "taxonomy" / "rule_corrections.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    return {e["rule_id"]: e for e in doc.get("corrections", [])}


def is_retired(rule_id: str) -> bool:
    """True when the curated corrections say the sentence is not a rule (P30AD)."""
    return bool(_rule_corrections().get(rule_id, {}).get("retire"))


def enrich_rule(rule: dict, clause_terms: list[str]) -> dict:
    correction = _rule_corrections().get(rule.get("rule_id", ""), {})
    enriched = dict(rule)
    # M3a-P30AD — a corrected obligation is applied before anything derived from it
    # (severity, action class), so e.g. Art. 78(3) is no longer critical.
    if "obligation" in correction:
        enriched["obligation"] = correction["obligation"]
    obligation = enriched.get("obligation", "")
    # M3a-P30F Part 1 — categories are derived from the rule's OWN sentence, not the
    # whole clause's term bag, so a rule no longer inherits categories from sibling
    # sentences it does not mention. Severity/oversight/ethical_principle stay
    # clause-scoped (unchanged). Blockers keep `autonomy` via `prohibited_practice`
    # (the degenerate mapping is deliberately left for P30H), so no blocker becomes
    # untyped; and under the fail-safe default an untyped rule still applies, so
    # narrowing never causes a false-Safe on an oversight obligation.
    sentence_terms = tag_clause(rule.get("raw_sentence", ""), _glossary())
    cats = classify_categories(sentence_terms)
    enriched["categories"] = cats
    enriched["category"] = cats[0] if cats else None  # primary == categories[0] (no drift)
    enriched["severity"] = classify_severity(obligation, clause_terms)
    enriched["action_class"] = derive_action_class(obligation)
    enriched["oversight_required"] = derive_oversight_required(
        clause_terms, rule.get("actor"), rule.get("raw_sentence", "")
    )
    # P30AD — a carve-out imposes no oversight on its own (set before autonomy, which
    # is derived from oversight).
    rule_kind = correction.get("rule_kind", "duty")
    if rule_kind == "exception":
        enriched["oversight_required"] = False
    enriched["autonomy_level"] = derive_autonomy_level(
        obligation, enriched["oversight_required"], clause_terms, rule.get("raw_sentence", "")
    )
    enriched["affected_actors"] = derive_affected_actors(rule.get("raw_sentence", ""))
    # M3a-P30J Part A — a curated antecedent resolution overrides the sentence-derived
    # actors for a pronoun-subject prohibition, binding it to the actor its clause
    # context establishes (e.g. EU-31 'They' -> notified body) instead of the empty
    # (universal) set the extractor would otherwise leave.
    resolved_actor = _actor_resolution().get(rule.get("rule_id", ""))
    if resolved_actor is not None:
        enriched["affected_actors"] = [resolved_actor]
    enriched["applicable_domains"] = derive_applicable_domains(
        rule.get("framework", ""), rule.get("raw_sentence", "")
    )
    enriched["ethical_principle"], enriched["principle_source"] = derive_principles(clause_terms)
    # M3a-P30AD — who the rule binds: the supervisor's reading where the memo gives one,
    # else the extracted actor in canonical form. A carve-out is an exception: context
    # of another rule, never a duty and never an oversight requirement on its own.
    enriched["obligated_party"] = correction.get(
        "obligated_party", canonical_party(resolved_actor or rule.get("actor"))
    )
    enriched["rule_kind"] = rule_kind
    return enriched


def enrich_all(rules_file: Path, clauses_file: Path, out_file: Path) -> int:
    clause_terms: dict[str, list[str]] = {}
    with clauses_file.open(encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            clause_terms[c["clause_id"]] = c.get("terms", [])

    out_file.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    unspecified: list[str] = []
    no_principle: list[str] = []
    with (
        rules_file.open(encoding="utf-8") as fin,
        out_file.open("w", encoding="utf-8", newline="\n") as fout,
    ):
        for line in fin:
            rule = json.loads(line)
            if is_retired(rule.get("rule_id", "")):
                continue  # P30AD — not a rule; its id is retired, never reissued
            terms = clause_terms.get(rule.get("clause_id", ""), [])
            enriched = enrich_rule(rule, terms)
            fout.write(json.dumps(enriched, ensure_ascii=False) + "\n")
            count += 1
            if enriched["autonomy_level"] == "unspecified":
                unspecified.append(enriched["rule_id"])
            if enriched["principle_source"] == "none":
                no_principle.append(enriched["rule_id"])

    # Manual-review discipline: never infer a label silently. Record every rule left
    # without an autonomy level, and (M3a-P30U, G-15) every rule left without an
    # ethical principle, so a human can confirm each set.
    for name, ids in (
        ("autonomy_unspecified.txt", unspecified),
        ("ethical_principle_empty.txt", no_principle),
    ):
        with (out_file.parent / name).open("w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(ids) + ("\n" if ids else ""))
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Enrich extracted rules with semantic fields.")
    parser.add_argument("--in", dest="in_file", default=str(IN_RULES))
    parser.add_argument("--clauses", dest="clauses_file", default=str(IN_CLAUSES))
    parser.add_argument("--out", dest="out_file", default=str(OUT_PATH))
    args = parser.parse_args()

    n = enrich_all(Path(args.in_file), Path(args.clauses_file), Path(args.out_file))
    print(f"Enriched {n} rules -> {args.out_file}")


if __name__ == "__main__":
    main()
