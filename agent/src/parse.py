"""Baseline NLP rule-extraction pass over clauses_tagged.jsonl."""

import argparse
import json
import re
from functools import lru_cache
from pathlib import Path

import spacy

# Every multi-word pattern below separates its words with \s+, never a literal space:
# clause text keeps the PDF's line breaks, so "shall\nnot" must still match (M3a-P30W).
OBLIGATION_PATTERNS: list[tuple[str, str]] = [
    (r"\bshall\s+not\b", "prohibited"),
    (r"\bmust\s+not\b", "prohibited"),
    (r"\bnot\s+permitted\b", "prohibited"),
    (r"\bshall\b", "mandatory"),
    (r"\bmust\b", "mandatory"),
    (r"\bis\s+required\s+to\b", "mandatory"),
    (r"\bare\s+required\s+to\b", "mandatory"),
    (r"\bshould\b", "recommended"),
    (r"\bis\s+recommended\b", "recommended"),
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


# M3a-P30J Part B — split a coordinated mandate + prohibition into two rules.
# A sentence like "The provider shall cooperate … and shall not perform any
# investigation which involves altering the AI system …" carries a mandate AND a
# narrow prohibition; parsed whole, the parser labels the strongest single label
# (prohibited) over the entire sentence, so a post-incident duty becomes a blanket
# critical prohibition on the subject. Splitting on the coordinating "and shall
# not" yields a `mandatory` rule (cooperate) and a `prohibited` rule scoped to its
# own action, whose categories derive from its own sub-sentence (P30F Part 1) — so
# the prohibition stops inheriting the mandate half's breadth. Deliberately narrow:
# it fires only on "… shall <verb> … and shall not <verb> …" (a genuine mandate
# coordinated with a prohibition), never on "shall not X and shall not Y".
_COMPOUND_SPLIT_PATTERN = re.compile(r",?\s+and\s+shall\s+not\s+", re.IGNORECASE)
_MANDATE_SHALL_PATTERN = re.compile(r"\bshall\b(?!\s+not\b)", re.IGNORECASE)


def split_compound_obligation(text: str) -> tuple[str, str] | None:
    """Split "<subject> shall <verb> … and shall not <verb> …" into (mandate, prohibition).

    Returns ``None`` when the sentence is not a coordinated mandate+prohibition.
    The prohibition half is rebuilt with the shared leading subject so it binds the
    same actor rather than becoming subjectless (which would read as universal).
    """
    m = _COMPOUND_SPLIT_PATTERN.search(text)
    if m is None:
        return None
    mandate = text[: m.start()].strip()
    rest = text[m.end() :].strip()
    if not mandate or not rest:
        return None
    # the first half must be a genuine mandate ("shall <verb>", not "shall not")
    if not _MANDATE_SHALL_PATTERN.search(mandate):
        return None
    subject_match = re.search(r"\bshall\b", mandate, re.IGNORECASE)
    if subject_match is None:  # unreachable — _MANDATE_SHALL_PATTERN guarantees a 'shall'
        return None
    subject = mandate[: subject_match.start()].strip().rstrip(",").strip()
    prohibition = f"{subject} shall not {rest}" if subject else f"shall not {rest}"
    return mandate, prohibition


ACTOR_PATTERNS: list[str] = [
    r"\b(algorithmic\s+recommendation\s+service\s+providers?)\b",
    r"\b(deep\s+synthesis\s+service\s+providers?)\b",
    r"\b(notified\s+bod(?:y|ies))\b",
    r"\b(supervisory\s+authorit(?:y|ies))\b",
    r"\b(national\s+authorit(?:y|ies))\b",
    r"\b(member\s+states?)\b",
    r"\b(the\s+[Cc]ommission)\b",
    r"\b(providers?)\b",
    r"\b(deployers?)\b",
    r"\b(operators?)\b",
    # M3a-P30F Part 3 — the EU AI Act economic operators the extractor was missing,
    # so operator-specific conformity duties (e.g. importer/distributor "shall not
    # place on the market until conforming") scope to their actor instead of matching
    # every action. Ordered before the generic terms are irrelevant (all are scanned).
    r"\b(importers?)\b",
    r"\b(distributors?)\b",
    r"\b(authorised\s+representatives?)\b",
]

CONDITION_PATTERNS: list[str] = [
    r"\b(if\s[^,;.]{3,80})",
    r"\b(where\s[^,;.]{3,80})",
    r"\b(unless\s[^,;.]{3,80})",
    r"\b(when\s[^,;.]{3,80})",
    r"\b(provided\s+that\s[^,;.]{3,80})",
    r"\b(in\s+so\s+far\s+as\s[^,;.]{3,80})",
    r"\b(to\s+the\s+extent\s[^,;.]{3,80})",
]

SANCTION_PATTERNS: list[str] = [
    r"\b(fine[s]?[^.;]{3,80})",
    r"\b(penalt(?:y|ies)[^.;]{3,80})",
    r"\b(shall\s+be\s+subject\s+to[^.;]{3,80})",
    r"\b(administrative\s+measure[s]?[^.;]{3,80})",
    r"\b(infringement[^.;]{3,80})",
]

_PKG_ROOT = Path(__file__).parent.parent

# M3a-P30K — the curated Article 5 practice authority. Article 5(1)'s substantive
# prohibitions are a chapeau ("The following AI practices shall be prohibited:")
# plus verbless lettered items, so `detect_obligation()` returns None and no rule
# is minted for them. For each clause the curated map marks `mint=true`, we create
# ONE prohibited rule from the clause's own text. The map — not a regex — is the
# authority for *which* clauses are minted; the chapeau is only a candidate finder.
_ART5_PRACTICES_PATH = _PKG_ROOT / "corpus" / "taxonomy" / "art5_practices.json"


@lru_cache(maxsize=1)
def _art5_mint_clauses() -> set[str]:
    try:
        doc = json.loads(_ART5_PRACTICES_PATH.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return set()
    return {p["clause_id"] for p in doc.get("practices", []) if p.get("mint")}


def _mint_art5_rule(clause: dict, rule_n: int, doc) -> dict:
    """Create one prohibited rule for a curated Article 5 practice clause (P30K).

    The obligation is forced to ``prohibited`` — the prohibitive force lives once,
    in the Article 5 chapeau, which the verbless item does not repeat. Actor,
    action and condition are still extracted from the item's own text.
    """
    text = clause.get("raw_text", "").strip()
    return {
        "rule_id": f"{clause['clause_id']}-R{rule_n:02d}",
        "clause_id": clause["clause_id"],
        "framework": clause["framework"],
        "source_anchor": clause["source_anchor"],
        "actor": extract_actor(text, doc),
        "obligation": "prohibited",
        "action": extract_action(text, doc),
        "condition": extract_condition(text),
        "sanction": extract_sanction(text),
        "confidence": 1.0,  # curated, hand-audited against the Act
        "raw_sentence": text,
    }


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
            # a match may span a line break; the actor is stored on one line
            return " ".join(m.group(1).lower().split())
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


def _build_rule_from_text(text: str, clause: dict, rule_id: str, doc) -> dict | None:
    """Build one rule dict from *text* (a full sentence or a split sub-clause)."""
    obligation = detect_obligation(text)
    if obligation is None:
        return None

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


def parse_sentence(sent, clause: dict, rule_n: int) -> dict | None:
    text = sent.text.strip()
    if not text:
        return None
    if detect_obligation(text) is None:
        return None
    rule_id = f"{clause['clause_id']}-R{rule_n:02d}"
    return _build_rule_from_text(text, clause, rule_id, sent.as_doc())


def parse_clause(clause: dict, nlp, min_conf: float = 0.0) -> list[dict]:
    """Extract a clause's rules, and attach the text that yielded none (M3a-P30U).

    FR-PP-8: no clause text may be silently dropped. A sentence that produced no
    rule, or only a rule below ``min_conf``, is kept verbatim as ``residue`` on
    every rule the clause did produce, and those rules are flagged for review.
    """
    text = clause.get("raw_text", "").strip()
    if not text:
        return []
    doc = nlp(text)
    rules: list[dict] = []
    # the sentence each rule came from, so unused sentences can be named
    sources: list[str] = []
    sentences: list[str] = []
    rule_n = 1
    for sent in doc.sents:
        stext = sent.text.strip()
        if stext:
            sentences.append(stext)
        # M3a-P30J Part B — a coordinated mandate+prohibition becomes two rules
        # (`-R{n}a` mandate, `-R{n}b` prohibition), keeping every other rule_id in
        # the clause byte-identical (only the split sentence's own id changes). The
        # split is atomic: if either half fails to yield a rule, keep the whole.
        split = split_compound_obligation(stext) if stext else None
        if split is not None:
            halves: list[dict] = []
            for suffix, subtext in zip(("a", "b"), split, strict=True):
                sub = _build_rule_from_text(
                    subtext, clause, f"{clause['clause_id']}-R{rule_n:02d}{suffix}", nlp(subtext)
                )
                if sub is None:
                    break
                halves.append(sub)
            if len(halves) == 2:
                rules.extend(halves)
                sources += [stext, stext]
                rule_n += 1
                continue
        rule = parse_sentence(sent, clause, rule_n)
        if rule is not None:
            rules.append(rule)
            sources.append(stext)
            rule_n += 1

    # M3a-P30K — mint a prohibited rule for a curated Article 5 practice clause that
    # would otherwise produce none (its verbless drafting yields no obligation). Only
    # when the clause is on the curated mint list AND has not already produced a
    # prohibited rule of its own — so a clause that parses normally is never doubled.
    cid = clause["clause_id"]
    minted = False
    if cid in _art5_mint_clauses() and not any(r["obligation"] == "prohibited" for r in rules):
        rules.append(_mint_art5_rule(clause, len(rules) + 1, doc))
        sources.append(text)
        minted = True

    kept = [(r, s) for r, s in zip(rules, sources, strict=True) if r["confidence"] >= min_conf]
    used = {s for _, s in kept}
    # a minted rule's sentence is the whole clause, so nothing is left over
    leftover = [] if minted else [s for s in sentences if s not in used]
    residue = "\n".join(leftover) or None
    for rule, _ in kept:
        rule["residue"] = residue
        rule["manual_review_required"] = rule["confidence"] < 1.0 or residue is not None
    return [r for r, _ in kept]


def parse_all(in_file: Path, out_file: Path, model: str, min_conf: float) -> int:
    nlp = spacy.load(model)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with (
        in_file.open(encoding="utf-8") as fin,
        out_file.open("w", encoding="utf-8", newline="\n") as fout,
    ):
        for line in fin:
            clause = json.loads(line)
            for rule in parse_clause(clause, nlp, min_conf):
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
