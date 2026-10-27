import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

# Audit a regeneration for clause ids that now name different text (M3a-P30T).
#
# The registry keeps an ordinal when the text is unchanged, and also when only the
# text changed at an unambiguous position -- which is how a boundary fix truncates
# a clause without renaming it. But "position" is the n-th clause with a stem, and a
# trial EU re-split shifted those positions and handed 12 ordinals to other clauses,
# the gold clause EU-AnnexIII(b)-0889 among them. Nothing downstream would notice:
# the id is still valid, it just names a different provision.
#
# So every regeneration is compared with the committed corpus. A surviving id whose
# text is identical, a truncation of its old text, or an extension of it is the
# registry working as designed; anything else is a hijack and fails the audit.
# M3a-P30U adds "narrowed": the new text is a contiguous part of the old, which is
# what moving an article title out of paragraph 1's text produces (a suffix), or an
# annex's title and point 1 out of its lead-in (a middle).
#
# M3a-P30W adds the same guard for rules. A rule id is its clause id plus a running
# number, so a new rule found early in a clause would renumber the rules after it.
# A surviving rule id must keep its sentence, or a truncation, extension or part of
# it (P30V's titles left their rules' sentences); new ids are listed.

CLAUSES = Path("corpus/clauses/clauses.jsonl")
RULES = Path("corpus/rules/rules.jsonl")


def load(lines: list[str]) -> dict[str, dict]:
    return {c["clause_id"]: c for c in (json.loads(line) for line in lines if line.strip())}


def load_rules(lines: list[str]) -> dict[str, dict]:
    return {r["rule_id"]: r for r in (json.loads(line) for line in lines if line.strip())}


def audit_rules(before: dict[str, dict], after: dict[str, dict]) -> tuple[list[str], list[str]]:
    """Return (new rule ids, surviving rule ids that now name a different sentence)."""
    new = sorted(set(after) - set(before))
    changed = sorted(
        rule_id
        for rule_id in set(before) & set(after)
        if classify(before[rule_id]["raw_sentence"], after[rule_id]["raw_sentence"]) == "CHANGED"
    )
    return new, changed


def committed(rev: str, path: Path = CLAUSES) -> list[str]:
    out = subprocess.run(
        ["git", "show", f"{rev}:agent/{path.as_posix()}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return out.stdout.splitlines()


def norm(text: str) -> str:
    return " ".join(text.split())


def classify(old: str, new: str) -> str:
    if old == new:
        return "identical"
    a, b = norm(old), norm(new)
    if a.startswith(b):
        return "truncated"
    if b.startswith(a):
        return "extended"
    if b and b in a:
        return "narrowed"
    return "CHANGED"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--before", default="HEAD", help="git revision of the corpus to compare against"
    )
    args = parser.parse_args()

    before = load(committed(args.before))
    after = load(CLAUSES.read_text(encoding="utf-8").splitlines())

    counts: dict[str, Counter[str]] = {}
    hijacked: list[str] = []
    for clause_id, old in before.items():
        tally = counts.setdefault(old["framework"], Counter())
        new = after.get(clause_id)
        if new is None:
            tally["retired"] += 1
            continue
        kind = classify(old["raw_text"], new["raw_text"])
        tally[kind] += 1
        if kind == "CHANGED":
            hijacked.append(clause_id)
    for clause_id, new in after.items():
        if clause_id not in before:
            counts.setdefault(new["framework"], Counter())["minted"] += 1

    columns = ("identical", "truncated", "extended", "narrowed", "CHANGED", "retired", "minted")
    print(f"Clause ids: {args.before} -> working tree ({len(before)} -> {len(after)} clauses)")
    print(f"  {'framework':14s}" + "".join(f"{c:>11s}" for c in columns))
    for framework, tally in counts.items():
        print(f"  {framework:14s}" + "".join(f"{tally[c]:11d}" for c in columns))

    rules_before = load_rules(committed(args.before, RULES))
    rules_after = load_rules(RULES.read_text(encoding="utf-8").splitlines())
    new_rules, moved = audit_rules(rules_before, rules_after)
    retired = sorted(set(rules_before) - set(rules_after))
    print(
        f"\nRule ids: {len(rules_before)} -> {len(rules_after)} rules; "
        f"{len(new_rules)} new, {len(retired)} retired, {len(moved)} CHANGED"
    )
    for rule_id in new_rules:
        print(f"  new:     {rule_id}")
    for rule_id in retired:
        print(f"  retired: {rule_id}")

    if hijacked:
        print(f"\nFAIL: {len(hijacked)} id(s) now name different text:", file=sys.stderr)
        for clause_id in hijacked:
            print(f"  {clause_id}", file=sys.stderr)
            print(f"    was: {norm(before[clause_id]['raw_text'])[:100]}", file=sys.stderr)
            print(f"    now: {norm(after[clause_id]['raw_text'])[:100]}", file=sys.stderr)
    if moved:
        print(f"\nFAIL: {len(moved)} rule id(s) now name a different sentence:", file=sys.stderr)
        for rule_id in moved:
            print(f"  {rule_id}", file=sys.stderr)
            print(f"    was: {norm(rules_before[rule_id]['raw_sentence'])[:100]}", file=sys.stderr)
            print(f"    now: {norm(rules_after[rule_id]['raw_sentence'])[:100]}", file=sys.stderr)
    if hijacked or moved:
        return 1
    print(
        "\nOK: every surviving clause and rule id names the same text, "
        "or a truncation, extension or part of it."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
