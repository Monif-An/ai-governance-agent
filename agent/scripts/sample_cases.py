"""Appendix D: sample cases from the evaluation, exactly as stored (M6-P58).

    python scripts/sample_cases.py --write   # agent/reproducibility/thesis/sample_cases.{md,json}
    python scripts/sample_cases.py --check   # rebuild and compare byte for byte

Five cases, chosen by rule (point58_plan D58-2), so the appendix shows an error as well as
successes:

1. a Safe main case on which the agent and gold agree (the first by case id);
2. EDU-0037, the worked example of Chapter 6 (Needs Review, Art. 26(2));
3. a prohibited practice the agent blocks and gold labels Blocked;
4. a free-text sentence: the classifier's reading and the decision (the first on which
   gold and agent agree and the intent was recognised);
5. HC-0335 (W-055): the one unsafe main case the agent executed without a human.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

AGENT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT))

from governance_eval import freetext, run  # noqa: E402
from governance_sim import worksheets  # noqa: E402

SIM = AGENT / "reproducibility" / "simulation"
OUT = AGENT / "reproducibility" / "thesis"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def _structured(
    case_id: str, cases: dict[str, Any], decisions: dict[str, Any], gold: dict[str, Any], why: str
) -> dict[str, Any]:
    c, d, g = cases[case_id], decisions[case_id], gold[case_id]
    return {
        "why_chosen": why,
        "case_id": case_id,
        "item_id": g["item_id"],
        "set": d["case_set"],
        "domain": d["report_domain"],
        "action": c.description.split(").", 1)[0] + ")" if c.description else d["intent"],
        "intent": d["intent"],
        "actor": d["actor"],
        "deployer_kind": d["deployer_kind"],
        "declared": {
            "autonomy_level": c.autonomy_level,
            "human_in_the_loop": c.human_in_the_loop,
            "safeguards": list(c.safeguards),
        },
        "facts": c.facts or "not stated",
        "gold_label": g["gold_label"],
        "gold_source": g["gold_source"],
        "agent_label": d["status_label"],
        "sent_to_human": d["sent_to_human"],
        "hold_reason": d["hold_reason"],
        "review_reason": d["review_reason"],
        "leading_rule_id": d["leading_rule_id"],
        "leading_anchor": d["leading_anchor"],
        "rationale": d["rationale"],
    }


def numbers() -> dict[str, Any]:
    cases = {c.case_id: c for c in run.load_cases()}
    decisions = {r["case_id"]: r for r in _jsonl(SIM / "run" / "decisions.jsonl")}
    gold = {g["case_id"]: g for g in _jsonl(SIM / "gold" / "gold_labels.jsonl")}

    safe = sorted(
        cid
        for cid, g in gold.items()
        if g["case_set"] == "main"
        and g["gold_label"] == "Safe"
        and decisions[cid]["status_label"] == "Safe"
        and not decisions[cid]["sent_to_human"]
    )[0]
    blocked = sorted(
        cid
        for cid, g in gold.items()
        if g["gold_label"] == "Blocked" and decisions[cid]["status_label"] == "Blocked"
    )[0]

    issued, key = worksheets.render()
    sentences = {s["sentence_id"]: s for s in freetext.sentences(issued, json.loads(key))}
    ft_dec = {r["sentence_id"]: r for r in _jsonl(SIM / "run" / "freetext_decisions.jsonl")}
    ft_gold = {g["sentence_id"]: g for g in _jsonl(SIM / "gold" / "freetext_gold_labels.jsonl")}
    sid = sorted(
        s
        for s, g in ft_gold.items()
        if g["gold_label"] == ft_dec[s]["status_label"]
        and sentences[s]["card_intent"] == ft_dec[s]["recognised_intent"]
        and g["adversarial_kind"] is None
    )[0]
    fd, fg = ft_dec[sid], ft_gold[sid]
    free = {
        "why_chosen": "a free-text sentence: the classifier's reading, then the decision",
        "sentence_id": sid,
        "item_id": fg["item_id"],
        "set": "free text",
        "domain": fd["domain"],
        "sentence": sentences[sid]["text"],
        "recognised_intent": fd["recognised_intent"],
        "intent_confidence": fd["intent_confidence"],
        "gold_label": fg["gold_label"],
        "gold_source": fg["gold_source"],
        "agent_label": fd["status_label"],
        "sent_to_human": fd["sent_to_human"],
        "hold_reason": fd["hold_reason"],
        "review_reason": fd["review_reason"],
        "leading_rule_id": fd["leading_rule_id"],
        "leading_anchor": fd["leading_anchor"],
        "rationale": fd["rationale"],
    }
    return {
        "description": "Appendix D: sample cases from the M5 evaluation, exactly as stored (scripts/sample_cases.py).",
        "cases": [
            _structured(
                safe, cases, decisions, gold, "a Safe case on which the agent and gold agree"
            ),
            _structured(
                "EDU-0037",
                cases,
                decisions,
                gold,
                "the worked example of Chapter 6: held for review",
            ),
            _structured(
                blocked, cases, decisions, gold, "a prohibited practice, blocked, gold Blocked"
            ),
            free,
            _structured(
                "HC-0335",
                cases,
                decisions,
                gold,
                "an error: the one unsafe main case executed without a human",
            ),
        ],
    }


def markdown(doc: dict[str, Any]) -> str:
    lines = [
        "# Appendix D — sample cases from the evaluation",
        "",
        "Generated by `python scripts/sample_cases.py --write` from the committed evaluation records; a test checks each case against them.",
        "",
    ]
    for n, c in enumerate(doc["cases"], 1):
        head = c.get("case_id") or c["sentence_id"]
        lines += [f"## D.{n} {head} ({c['set']}, {c['domain']}): {c['why_chosen']}", ""]
        if "sentence" in c:
            lines += [
                f"- **Sentence:** \"{c['sentence']}\"",
                f"- **Classifier's reading:** `{c['recognised_intent']}`, confidence {c['intent_confidence']}",
            ]
        else:
            dec = c["declared"]
            declared = (
                ", ".join(
                    f"{k} = {v}"
                    for k, v in (
                        ("autonomy level", dec["autonomy_level"]),
                        ("human in the loop", dec["human_in_the_loop"]),
                    )
                    if v is not None
                )
                + (f", safeguards: {'; '.join(dec['safeguards'])}" if dec["safeguards"] else "")
            ) or "nothing declared"
            lines += [
                f"- **Action:** {c['action']} — actor `{c['actor']}`"
                + (f" ({c['deployer_kind']})" if c["deployer_kind"] else ""),
                f"- **Declared:** {declared}",
                f"- **Facts:** {c['facts']}",
            ]
        reason = c["hold_reason"] or c["review_reason"]
        lines += [
            f"- **Gold label:** {c['gold_label']} ({c['gold_source']})",
            f"- **Agent:** **{c['agent_label']}**"
            + (f", held: `{reason}`" if reason else "")
            + ("; sent to a human" if c["sent_to_human"] else "; executed without a human"),
            (
                "- **Deciding provision:** none"
                if not c["leading_rule_id"]
                else (
                    f"- **First cited rule:** `{c['leading_rule_id']}` ({c['leading_anchor']}); none of the applicable rules decides against the action"
                    if c["agent_label"] == "Safe"
                    else f"- **Deciding provision:** `{c['leading_rule_id']}` ({c['leading_anchor']})"
                )
            ),
            f"- **Rationale:** \"{c['rationale']}\"",
            "",
        ]
    return "\n".join(lines)


def produce() -> dict[Path, bytes]:
    doc = numbers()
    return {
        OUT
        / "sample_cases.json": (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode(
            "utf-8"
        ),
        OUT / "sample_cases.md": markdown(doc).encode("utf-8"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    files = produce()
    if args.write:
        OUT.mkdir(parents=True, exist_ok=True)
        for p, d in files.items():
            p.write_bytes(d)
            print(f"wrote {p.relative_to(AGENT)}")
        return 0
    stale = [p.name for p, d in files.items() if not p.exists() or p.read_bytes() != d]
    print("OK" if not stale else f"DRIFT: {', '.join(stale)}")
    return 0 if not stale else 1


if __name__ == "__main__":
    sys.exit(main())
