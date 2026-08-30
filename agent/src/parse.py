"""Baseline NLP rule-extraction pass over clauses_tagged.jsonl."""

import argparse
import json
import re
from pathlib import Path

import spacy

OBLIGATION_PATTERNS: list[tuple[str, str]] = [
    (r"\bshall not\b", "prohibited"),
    (r"\bmust not\b", "prohibited"),
    (r"\bnot\s+permitted\b", "prohibited"),
    (r"\bshall\b", "mandatory"),
    (r"\bmust\b", "mandatory"),
    (r"\bis required to\b", "mandatory"),
    (r"\bare required to\b", "mandatory"),
    (r"\bshould\b", "recommended"),
    (r"\bis recommended\b", "recommended"),
    (r"\bmay\b", "permitted"),
]

# Negated-verb phrases that are NOT prohibitions of conduct. A prohibition
# forbids a regulated actor from doing something; these instead limit scope,
# applicability, or a definition ("shall not affect / apply / be considered / …").
# The naive ``shall not`` pattern above fires on every one of them, turning
# grammatical negations into critical prohibitions. Any sentence matching one of
# these is reclassified to the next obligation label (``mandatory`` — it is still
# a binding statement) instead of ``prohibited``.
_CARVE_OUT_VERBS = [
    r"affect",
    r"apply",
    r"preclude",
    r"prevent",
    r"constitute",
    r"cover",
    r"include",
    r"be\s+covered",
    r"be\s+considered",
    r"be\s+construed",
    r"be\s+interpreted",
    r"be\s+regarded",
    r"be\s+deemed",
    r"be\s+understood",
    r"be\s+included",
    # M3a-P30F Part 4 — further non-conduct negations (each hand-audited):
    r"exceed",  # "shall not exceed {duration}" — a numeric/duration limit
    r"decrease",  # "shall not decrease the overall level of protection" — a non-regression floor
    r"be\s+provided",  # "shall not be provided for {systems}" — a documentation-format exception
    r"have\s+any\s+negative",  # "shall not have any negative effect …" — a testing safeguard
]
# ``shall/must not`` + an optional short adverbial ("shall not, in any event,
# affect …") + a carve-out verb, all within one sentence.
_NON_PROHIBITION_PATTERN = re.compile(
    r"\b(?:shall|must)\s+not\b(?:[^.;:\n]{0,30}?)\b(?:" + "|".join(_CARVE_OUT_VERBS) + r")\b",
    re.IGNORECASE,
)


def _is_scope_carve_out(text: str) -> bool:
    """True if a negated verb limits scope/applicability/definition, not conduct.

    A sentence that narrows its **own** prohibition — the prohibition is the
    *subject* of the negation ("this prohibition shall not apply to …") — keeps
    its prohibitive force and is never a carve-out. This is stricter than the
    P30E guard (any 'prohibit*' token): a sentence where 'prohibition' is only the
    *object* ("This Article shall not **affect** the prohibitions …") is a genuine
    scope carve-out and must reclassify (M3a-P30F Part 4).
    """
    if re.search(r"\bprohibition\b[^.;:\n]{0,25}\b(?:shall|must)\s+not\b", text, re.IGNORECASE):
        return False
    return bool(_NON_PROHIBITION_PATTERN.search(text))


ACTOR_PATTERNS: list[str] = [
    r"\b(algorithmic recommendation service providers?)\b",
    r"\b(deep synthesis service providers?)\b",
    r"\b(notified bod(?:y|ies))\b",
    r"\b(supervisory authorit(?:y|ies))\b",
    r"\b(national authorit(?:y|ies))\b",
    r"\b(member states?)\b",
    r"\b(the [Cc]ommission)\b",
    r"\b(providers?)\b",
    r"\b(deployers?)\b",
    r"\b(operators?)\b",
    # M3a-P30F Part 3 — the EU AI Act economic operators the extractor was missing,
    # so operator-specific conformity duties (e.g. importer/distributor "shall not
    # place on the market until conforming") scope to their actor instead of matching
    # every action. Ordered before the generic terms are irrelevant (all are scanned).
    r"\b(importers?)\b",
    r"\b(distributors?)\b",
    r"\b(authorised representatives?)\b",
]

CONDITION_PATTERNS: list[str] = [
    r"\b(if\s[^,;.]{3,80})",
    r"\b(where\s[^,;.]{3,80})",
    r"\b(unless\s[^,;.]{3,80})",
    r"\b(when\s[^,;.]{3,80})",
    r"\b(provided that\s[^,;.]{3,80})",
    r"\b(in so far as\s[^,;.]{3,80})",
    r"\b(to the extent\s[^,;.]{3,80})",
]

SANCTION_PATTERNS: list[str] = [
    r"\b(fine[s]?[^.;]{3,80})",
    r"\b(penalt(?:y|ies)[^.;]{3,80})",
    r"\b(shall be subject to[^.;]{3,80})",
    r"\b(administrative measure[s]?[^.;]{3,80})",
    r"\b(infringement[^.;]{3,80})",
]

_PKG_ROOT = Path(__file__).parent.parent

IN_PATH = _PKG_ROOT / "corpus" / "clauses" / "clauses_tagged.jsonl"
OUT_PATH = _PKG_ROOT / "corpus" / "rules" / "rules.jsonl"
MODEL = "en_core_web_sm"
MIN_CONF = 0.4


def detect_obligation(text: str) -> str | None:
    for pattern, label in OBLIGATION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            if label == "prohibited" and _is_scope_carve_out(text):
                # A scope/applicability carve-out, not a prohibition of conduct.
                # Skip the ``prohibited`` label and fall through to ``mandatory``.
                continue
            return label
    return None


def extract_actor(text: str, doc) -> str | None:
    for pattern in ACTOR_PATTERNS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return m.group(1).lower()
    if doc is None:
        return None
    # spaCy nsubj fallback
    for token in doc:
        if token.dep_ == "nsubj" and token.head.dep_ == "ROOT":
            return token.text.lower()
    return None


def extract_action(text: str, doc) -> str | None:
    root = None
    for token in doc:
        if token.dep_ == "ROOT" and token.pos_ == "VERB":
            root = token
            break
    if root is None:
        return None
    parts = [root.lemma_]
    for child in root.children:
        if child.dep_ in ("dobj", "attr", "xcomp", "prt"):
            subtree_text = " ".join(t.text for t in child.subtree)
            parts.append(subtree_text)
            break
    return " ".join(parts) if len(parts) > 1 else root.text


def extract_condition(text: str) -> str | None:
    for pattern in CONDITION_PATTERNS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None


def extract_sanction(text: str) -> str | None:
    for pattern in SANCTION_PATTERNS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None


def parse_sentence(sent, clause: dict, rule_n: int) -> dict | None:
    text = sent.text.strip()
    if not text:
        return None

    obligation = detect_obligation(text)
    if obligation is None:
        return None

    doc = sent.as_doc()
    actor = extract_actor(text, doc)
    action = extract_action(text, doc)
    condition = extract_condition(text)
    sanction = extract_sanction(text)

    if actor and action:
        confidence = 1.0
    elif action:
        confidence = 0.8
    else:
        confidence = 0.6

    rule_id = f"{clause['clause_id']}-R{rule_n:02d}"

    return {
        "rule_id": rule_id,
        "clause_id": clause["clause_id"],
        "framework": clause["framework"],
        "source_anchor": clause["source_anchor"],
        "actor": actor,
        "obligation": obligation,
        "action": action,
        "condition": condition,
        "sanction": sanction,
        "confidence": confidence,
        "raw_sentence": text,
    }


def parse_clause(clause: dict, nlp) -> list[dict]:
    text = clause.get("raw_text", "").strip()
    if not text:
        return []
    doc = nlp(text)
    rules: list[dict] = []
    rule_n = 1
    for sent in doc.sents:
        rule = parse_sentence(sent, clause, rule_n)
        if rule is not None:
            rules.append(rule)
            rule_n += 1
    return rules


def parse_all(in_file: Path, out_file: Path, model: str, min_conf: float) -> int:
    nlp = spacy.load(model)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with in_file.open(encoding="utf-8") as fin, out_file.open("w", encoding="utf-8") as fout:
        for line in fin:
            clause = json.loads(line)
            for rule in parse_clause(clause, nlp):
                if rule["confidence"] >= min_conf:
                    fout.write(json.dumps(rule, ensure_ascii=False) + "\n")
                    count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract governance rules from tagged clauses.")
    parser.add_argument("--in", dest="in_file", default=str(IN_PATH))
    parser.add_argument("--out", dest="out_file", default=str(OUT_PATH))
    parser.add_argument("--model", default=MODEL)
    parser.add_argument("--min-confidence", type=float, default=MIN_CONF)
    args = parser.parse_args()

    in_path = Path(args.in_file)
    out_path = Path(args.out_file)
    n = parse_all(in_path, out_path, args.model, args.min_confidence)
    print(f"Extracted {n} rules from {in_path} -> {out_path}")


if __name__ == "__main__":
    main()
