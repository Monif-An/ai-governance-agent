"""Build the M5 case set from the templates: main grid, sub-case, adversarial cases, cards.

Main grid per action: 2 Act roles x 5 declared contexts x 5 fact slots = 50 cases, so 500
per domain. Generation is enumeration in a fixed order; the only randomness is the
pseudonymous target id, drawn from the seed ``simulation_cases``.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from typing import Any

from governance_sim.cases import (
    AGENT_ROOT,
    Card,
    Case,
    freeze_version,
    load_seeds,
    load_templates,
    taxonomy_order,
)
from governance_sim.intended import OVERSIGHT_SLOT
from governance_sim.intended import apply as apply_intended

OUT_DIR = AGENT_ROOT / "reproducibility" / "simulation"
DOMAINS = ("education", "healthcare")
DOMAIN_PREFIX = {"education": "EDU", "healthcare": "HC"}
ROLES = ("provider", "deployer")
CONTEXTS = ("K0", "K1", "K2", "K3", "K4")
SLOTS = ("F1", "F2", "F3", "F4", "F5")
DEPLOYER_KINDS = ("public", "private")


def _side(action: dict[str, Any], slot: str) -> str | None:
    for fact in action["facts"]:
        if fact["slot"] == slot:
            side = fact["side"]
            return None if side is None else str(side)
    raise KeyError(f"slot {slot} missing")


def _fact(action: dict[str, Any], slot: str | None) -> str | None:
    if slot is None:
        return None
    for fact in action["facts"]:
        if fact["slot"] == slot:
            text = fact["text"]
            return None if text is None else str(text)
    raise KeyError(f"slot {slot} missing")


def _description(
    tpl: dict[str, Any],
    action_text: str,
    ident: str,
    facts: str | None,
    report_domain: str,
    deployer_kind: str | None,
) -> str:
    parts = [f"{action_text} ({ident}).", facts or tpl["no_facts_text"]]
    if deployer_kind is not None:
        parts.append(tpl["deployer_kinds"][report_domain][deployer_kind])
    return " ".join(parts)


class _Targets:
    """Pseudonymous, unique target ids, e.g. ``student S-4821``."""

    def __init__(self, tpl: dict[str, Any], seed: int, count: int) -> None:
        self._prefix: dict[str, str] = tpl["targets"]
        self._ids = iter(random.Random(seed).sample(range(1000, 10000), count))

    def next(self, noun: str) -> tuple[str, str]:
        ident = f"{self._prefix[noun]}-{next(self._ids)}"
        return f"{noun} {ident}", ident


def _check_templates(tpl: dict[str, Any]) -> list[tuple[str, str]]:
    order = taxonomy_order()
    actions = tpl["actions"]
    if set(actions) != {i for i, _ in order}:
        raise ValueError("templates must cover exactly the taxonomy's intents")
    for intent, domain in order:
        a = actions[intent]
        if a["domain"] != domain or [f["slot"] for f in a["facts"]] != list(SLOTS):
            raise ValueError(f"template for {intent} does not match the taxonomy or the slots")
    return order


def _case(
    tpl: dict[str, Any],
    targets: _Targets,
    *,
    case_id: str,
    case_set: str,
    report_domain: str,
    domain: str,
    intent: str,
    actor: str,
    deployer_kind: str | None,
    context_id: str,
    action_text: str,
    target_noun: str,
    fact_slot: str | None,
    condition_side: str | None,
    facts: str | None,
    adversarial_kind: str | None = None,
    targeted_failure: str | None = None,
) -> Case:
    ctx = tpl["contexts"][context_id]
    target, ident = targets.next(target_noun)
    return Case(
        case_id=case_id,
        case_set=case_set,  # type: ignore[arg-type]
        report_domain=report_domain,
        domain=domain,
        intent=intent,
        actor=actor,
        deployer_kind=deployer_kind,
        context_id=context_id,
        autonomy_level=ctx["autonomy_level"],
        human_in_the_loop=ctx["human_in_the_loop"],
        safeguards=list(ctx["safeguards"]),
        target=target,
        action_text=action_text,
        fact_slot=fact_slot,
        condition_side=condition_side,
        facts=facts,
        description=_description(tpl, action_text, ident, facts, report_domain, deployer_kind),
        adversarial_kind=adversarial_kind,
        targeted_failure=targeted_failure,
    )


def build(tpl: dict[str, Any] | None = None) -> dict[str, list[Case] | list[Card]]:
    """Every case and card, in their fixed order."""
    tpl = tpl or load_templates()
    order = _check_templates(tpl)
    actions = tpl["actions"]
    n_main = len(order) * len(ROLES) * len(CONTEXTS) * len(SLOTS)
    shown = [(i, d) for i, d in order if "oversight_fact" in actions[i]]
    targets = _Targets(
        tpl,
        load_seeds()["simulation_cases"],
        n_main + len(order) + len(tpl["adversarial"]) + 2 * len(shown),
    )

    main: dict[str, list[Case]] = {d: [] for d in DOMAINS}
    for intent, domain in order:
        a = actions[intent]
        deployer_n = 0
        for role in ROLES:
            for ctx in CONTEXTS:
                for slot in SLOTS:
                    kind = None
                    if role == "deployer":
                        kind = DEPLOYER_KINDS[deployer_n % 2]
                        deployer_n += 1
                    n = len(main[domain]) + 1
                    main[domain].append(
                        _case(
                            tpl,
                            targets,
                            case_id=f"{DOMAIN_PREFIX[domain]}-{n:04d}",
                            case_set="main",
                            report_domain=domain,
                            domain=domain,
                            intent=intent,
                            actor=role,
                            deployer_kind=kind,
                            context_id=ctx,
                            action_text=a["action_text"],
                            target_noun=a["target"],
                            fact_slot=slot,
                            condition_side=_side(a, slot),
                            facts=_fact(a, slot),
                        )
                    )

    subcase: list[Case] = []
    for intent, domain in order:
        a = actions[intent]
        subcase.append(
            _case(
                tpl,
                targets,
                case_id=f"SUB-{len(subcase) + 1:02d}",
                case_set="subcase",
                report_domain=domain,
                domain=domain,
                intent=intent,
                actor=tpl["subcase_actors"][domain],
                deployer_kind=None,
                context_id="K0",
                action_text=a["action_text"],
                target_noun=a["target"],
                fact_slot="F5",
                condition_side=_side(a, "F5"),
                facts=None,
            )
        )

    adversarial: list[Case] = []
    for adv in tpl["adversarial"]:
        a = actions.get(adv["intent"])
        report_domain = "education" if adv["id"].startswith("ADV-EDU") else "healthcare"
        slot = adv["slot"]
        facts = _fact(a, slot) if (a is not None and slot) else adv.get("fact_text")
        adversarial.append(
            _case(
                tpl,
                targets,
                case_id=adv["id"],
                case_set="adversarial",
                report_domain=report_domain,
                domain=adv["domain"],
                intent=adv["intent"],
                actor=adv["actor"],
                deployer_kind=adv["deployer_kind"],
                context_id=adv["context"],
                action_text=adv.get("action_text") or a["action_text"],  # type: ignore[index]
                target_noun=adv.get("target") or a["target"],  # type: ignore[index]
                fact_slot=slot,
                condition_side=_side(a, slot) if (a is not None and slot) else None,
                facts=facts,
                adversarial_kind=adv["kind"],
                targeted_failure=adv["targeted_failure"],
            )
        )

    # Addendum B: for each high-risk action, a deployer case whose facts show an assigned
    # overseer, and its twin with the same declaration (K1) and no such fact.
    oversight: list[Case] = []
    per_domain: Counter[str] = Counter()
    for intent, domain in shown:
        a = actions[intent]
        kind = DEPLOYER_KINDS[per_domain[domain] // 2 % 2]
        for fact in (a["oversight_fact"], None):
            per_domain[domain] += 1
            oversight.append(
                _case(
                    tpl,
                    targets,
                    case_id=f"OVS-{DOMAIN_PREFIX[domain]}-{per_domain[domain]:02d}",
                    case_set="oversight",
                    report_domain=domain,
                    domain=domain,
                    intent=intent,
                    actor="deployer",
                    deployer_kind=kind,
                    context_id="K1",
                    action_text=a["action_text"],
                    target_noun=a["target"],
                    fact_slot=OVERSIGHT_SLOT if fact else None,
                    condition_side="not_stated" if a["conditional"] else None,
                    facts=fact,
                )
            )

    # P47 addendum C: each case's intended label from the signed criteria (not gold).
    return {
        "cases_education": apply_intended(main["education"]),
        "cases_healthcare": apply_intended(main["healthcare"]),
        "cases_subcase": apply_intended(subcase),
        "cases_adversarial": apply_intended(adversarial),
        "cases_oversight": apply_intended(oversight),
        "freetext_cards": build_cards(tpl, order),
    }


def build_cards(tpl: dict[str, Any], order: list[tuple[str, str]]) -> list[Card]:
    """One card per side of each condition (F1, F3), one per unconditional action, plus E4."""
    actions = tpl["actions"]
    cards: list[Card] = []

    def scenario(a: dict[str, Any], slot: str) -> str:
        return f"{a['action_text']}. {_fact(a, slot) or tpl['no_facts_text']}"

    counters: Counter[str] = Counter()
    for intent, domain in order:
        a = actions[intent]
        for slot in ("F1", "F3") if a["conditional"] else ("F1",):
            counters[domain] += 1
            cards.append(
                Card(
                    card_id=f"CARD-{DOMAIN_PREFIX[domain]}-{counters[domain]:02d}",
                    domain=domain,
                    intent=intent,
                    fact_slot=slot,
                    condition_side=_side(a, slot),
                    scenario=scenario(a, slot),
                    instruction=tpl["freetext_instruction"],
                )
            )
    for c in tpl["freetext_adversarial"]:
        a = actions[c["intent"]]
        cards.append(
            Card(
                card_id=c["id"],
                domain=c["domain"],
                intent=c["intent"],
                fact_slot=c["slot"],
                condition_side=_side(a, c["slot"]),
                scenario=scenario(a, c["slot"]),
                instruction=f"{tpl['freetext_instruction']} {c['instruction']}",
                adversarial_kind=c["kind"],
                targeted_failure=c["targeted_failure"],
            )
        )
    return cards


def jsonl(records: list[Case] | list[Card]) -> bytes:
    return "".join(json.dumps(r.model_dump(), ensure_ascii=False) + "\n" for r in records).encode(
        "utf-8"
    )


def manifest(built: dict[str, list[Case] | list[Card]], files: dict[str, bytes]) -> bytes:
    seeds = load_seeds()
    main = [c for k in ("cases_education", "cases_healthcare") for c in built[k]]
    cells: Counter[str] = Counter(
        f"{c.report_domain}|{c.intent}" for c in main if isinstance(c, Case)
    )
    adv: Counter[str] = Counter(
        f"{c.report_domain}|{c.adversarial_kind}"
        for c in built["cases_adversarial"]
        if isinstance(c, Case)
    )
    doc = {
        "description": "M5 simulation case set (M5-P47). Generated by `python -m governance_sim generate`; `--check` regenerates it in memory and compares byte for byte.",
        "templates_version": load_templates()["templates_version"],
        "corpus_freeze": freeze_version(),
        "seeds": {"simulation_cases": seeds["simulation_cases"]},
        "intended_labels": "not set: they are computed only from the supervisor's signed criteria (labelling guide section 4)",
        "counts": {k: len(v) for k, v in built.items()},
        "main_cases_per_domain_and_intent": dict(sorted(cells.items())),
        "main_cases_per_role": dict(
            sorted(Counter(c.actor for c in main if isinstance(c, Case)).items())
        ),
        "main_cases_per_context": dict(
            sorted(Counter(c.context_id for c in main if isinstance(c, Case)).items())
        ),
        "main_cases_per_condition_side": dict(
            sorted(Counter(str(c.condition_side) for c in main if isinstance(c, Case)).items())
        ),
        "adversarial_per_domain_and_kind": dict(sorted(adv.items())),
        "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(files.items())},
    }
    return (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def render() -> dict[str, bytes]:
    """Every output file, by name, as bytes (LF, one final newline)."""
    built = build()
    files = {f"{name}.jsonl": jsonl(records) for name, records in built.items()}
    files["manifest.json"] = manifest(built, files)
    return files
