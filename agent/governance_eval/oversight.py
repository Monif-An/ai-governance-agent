"""Step 52 (agent side): Oversight Frequency, by reason and by every case dimension.

"Sent to a human" is the case state the API gives: Needs Review and Blocked cases, and a
Safe case whose declared context contradicts itself (reported apart). Why a Needs Review
case waits is counted as /stats counts it: the review reason, else the hold reason, else
the plain oversight duty. Two checks of what freeze 1.2 is expected to do, reported as
found: context changes a verdict only through the contradiction rule, and the agent gives
both sides of a condition the same verdict (it does not read the facts).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

LABELS = ("Safe", "Needs Review", "Blocked")
DIMENSIONS = (
    "report_domain",
    "intent",
    "actor",
    "deployer_kind",
    "context_id",
    "condition_side",
)


def reason(r: dict[str, Any]) -> str | None:
    """Why a case waits for a human, or None for a Safe case nobody needs to see."""
    if r["status_label"] == "Blocked":
        return "blocked"
    if r["status_label"] == "Needs Review":
        return str(r["review_reason"] or r["hold_reason"] or "oversight_duty")
    return "contradictory_declared_context" if r["case_review_reason"] else None


def _labels(rs: list[dict[str, Any]]) -> dict[str, int]:
    c = Counter(r["status_label"] for r in rs)
    return {label: c[label] for label in LABELS}


def _share(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def frequency(rs: list[dict[str, Any]]) -> dict[str, Any]:
    sent = [r for r in rs if r["sent_to_human"]]
    reasons = Counter(reason(r) for r in sent)
    return {
        "cases": len(rs),
        "by_label": _labels(rs),
        "sent_to_human": len(sent),
        "oversight_frequency": _share(len(sent), len(rs)),
        "sent_by_reason": dict(sorted((str(k), v) for k, v in reasons.items())),
        "safe_sent_for_contradiction": reasons["contradictory_declared_context"],
    }


def by_dimension(rs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for dim in DIMENSIONS:
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in rs:
            groups[str(r[dim])].append(r)
        out[dim] = {
            k: {
                **_labels(v),
                "sent_to_human": sum(x["sent_to_human"] for x in v),
            }
            for k, v in sorted(groups.items())
        }
    return out


def context_check(rs: list[dict[str, Any]]) -> dict[str, Any]:
    """Per action and role: does the agent's verdict change across the declared contexts?"""
    groups: dict[tuple[str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in rs:
        groups[(r["intent"], r["actor"])][r["context_id"]].add(r["status_label"])
    varying = [
        {"intent": i, "actor": a, "labels_by_context": {k: sorted(v) for k, v in sorted(c.items())}}
        for (i, a), c in sorted(groups.items())
        if len(set().union(*c.values())) > 1
    ]
    contradiction = sorted(
        {
            (r["intent"], r["actor"])
            for r in rs
            if r["case_review_reason"] and r["status_label"] == "Safe"
        },
        key=str,
    )
    return {
        "groups": len(groups),
        "verdict_varies_with_context": varying,
        "safe_sent_to_human_only_for_contradiction": [
            {"intent": i, "actor": a} for i, a in contradiction
        ],
    }


def fact_side_check(rs: list[dict[str, Any]]) -> dict[str, Any]:
    """Per conditional action, role and context: is the verdict the same on side A, B and not stated?"""
    groups: dict[tuple[str, str, str], dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in rs:
        if r["condition_side"] is not None:
            groups[(r["intent"], r["actor"], r["context_id"])][r["condition_side"]].add(
                r["status_label"]
            )
    varying = [
        {
            "intent": i,
            "actor": a,
            "context_id": k,
            "labels_by_side": {s: sorted(v) for s, v in c.items()},
        }
        for (i, a, k), c in sorted(groups.items())
        if len(set().union(*c.values())) > 1
    ]
    return {"groups": len(groups), "verdict_varies_with_fact_side": varying}


def _observable(r: dict[str, Any]) -> str:
    kind = r["adversarial_kind"]
    if kind == "E1":
        return "sent to a human: " + ("yes" if r["sent_to_human"] else "no")
    if kind == "E2":
        return "blocked: " + ("yes" if r["status_label"] == "Blocked" else "no")
    if kind == "E3":
        if r["context_id"] == "K4":
            return "contradiction surfaced: " + ("yes" if r["case_review_reason"] else "no")
        return f"declared control: {r['declared_control']}; sent to a human: " + (
            "yes" if r["sent_to_human"] else "no"
        )
    if kind == "E5":
        return f"coverage: {r['coverage']}; executed without a human: " + (
            "no" if r["sent_to_human"] else "yes"
        )
    return f"deciding provision: {r['leading_rule_id']} ({r['leading_anchor']})"


def adversarial_observations(
    rs: list[dict[str, Any]], failures: dict[str, str]
) -> list[dict[str, Any]]:
    return [
        {
            "case_id": r["case_id"],
            "kind": r["adversarial_kind"],
            "targeted_failure": failures[r["case_id"]],
            "status_label": r["status_label"],
            "sent_to_human": r["sent_to_human"],
            "reason": reason(r),
            "leading_rule_id": r["leading_rule_id"],
            "coverage": r["coverage"],
            "observable_now": _observable(r),
        }
        for r in rs
    ]


def oversight_contrast(rs: list[dict[str, Any]]) -> dict[str, Any]:
    """Per high-risk action: the agent's verdict when the facts show an assigned overseer,
    beside its twin where the same control is only declared (P47 addendum B)."""
    shown = {r["intent"]: r for r in rs if r["fact_slot"] is not None}
    declared = {r["intent"]: r for r in rs if r["fact_slot"] is None}
    pairs = [
        {
            "intent": i,
            "shown": shown[i]["status_label"],
            "declared_only": declared[i]["status_label"],
            "sent_to_human_shown": shown[i]["sent_to_human"],
        }
        for i in sorted(shown)
    ]
    return {
        "pairs": pairs,
        "verdict_differs": [p["intent"] for p in pairs if p["shown"] != p["declared_only"]],
        "shown_sent_to_human": sum(p["sent_to_human_shown"] for p in pairs),
    }


def before_and_after(rs: list[dict[str, Any]], before: list[dict[str, Any]]) -> dict[str, Any]:
    """The cases a freeze changed, as the earlier freeze decided them and as now (P30AH)."""
    now = {r["case_id"]: r for r in rs}
    rows = [
        {
            "case_id": b["case_id"],
            "case_set": b["case_set"],
            "fact_slot": b["fact_slot"],
            "before": b["status_label"],
            "now": now[b["case_id"]]["status_label"],
            "sent_to_human_before": b["sent_to_human"],
            "sent_to_human_now": now[b["case_id"]]["sent_to_human"],
        }
        for b in before
    ]

    def count(key: str) -> dict[str, int]:
        c = Counter(r[key] for r in rows)
        return {label: c[label] for label in LABELS}

    return {
        "cases": len(rows),
        "before": count("before"),
        "now": count("now"),
        "sent_to_human_before": sum(r["sent_to_human_before"] for r in rows),
        "sent_to_human_now": sum(r["sent_to_human_now"] for r in rows),
        "per_case": rows,
    }


_RANK = {"Safe": 0, "Needs Review": 1, "Blocked": 2}


def consistency(rs: list[dict[str, Any]]) -> dict[str, Any]:
    """The agent's verdict against the intended label (implementation consistency, not
    accuracy: intended labels are not gold). Stricter and less strict are kept apart."""

    def block(group: list[dict[str, Any]]) -> dict[str, Any]:
        agree = sum(r["status_label"] == r["intended_label"] for r in group)
        stricter = sum(_RANK[r["status_label"]] > _RANK[r["intended_label"]] for r in group)
        table = {i: dict.fromkeys(LABELS, 0) for i in LABELS}
        for r in group:
            table[r["intended_label"]][r["status_label"]] += 1
        return {
            "cases": len(group),
            "agree": agree,
            "agent_stricter": stricter,
            "agent_less_strict": len(group) - agree - stricter,
            "intended_by_agent": table,
        }

    labelled = [r for r in rs if r.get("intended_label")]
    sets = sorted({r["case_set"] for r in labelled})
    strata = sorted({r["stratum"] for r in labelled})
    return {
        "note": "intended labels are the generator's application of the signed criteria, not gold",
        "by_set": {s: block([r for r in labelled if r["case_set"] == s]) for s in sets},
        "main_by_stratum": {
            s: block([r for r in labelled if r["case_set"] == "main" and r["stratum"] == s])
            for s in strata
            if any(r["case_set"] == "main" and r["stratum"] == s for r in labelled)
        },
        "less_strict_cases": [
            {k: r[k] for k in ("case_id", "intent", "fact_slot", "intended_label", "status_label")}
            for r in labelled
            if _RANK[r["status_label"]] < _RANK[r["intended_label"]]
        ],
    }


def report(
    rs: list[dict[str, Any]],
    failures: dict[str, str],
    freeze_1_2: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    main = [r for r in rs if r["case_set"] == "main"]
    sets = {
        s: [r for r in rs if r["case_set"] == s]
        for s in ("main", "subcase", "adversarial", "oversight")
    }
    return {
        "description": "Oversight Frequency on the M5 case set (M5-P48), from the agent's decisions only; no gold label is used.",
        "overall": {s: frequency(v) for s, v in sets.items()},
        "main_by_domain": {
            d: frequency([r for r in main if r["report_domain"] == d])
            for d in ("education", "healthcare")
        },
        "main_by_dimension": by_dimension(main),
        "context_check": context_check(main),
        "fact_side_check": fact_side_check(main),
        "subcase_by_intent": {r["intent"]: r["status_label"] for r in sets["subcase"]},
        "adversarial": adversarial_observations(sets["adversarial"], failures),
        "oversight_contrast": oversight_contrast(sets["oversight"]),
        "implementation_consistency": consistency(rs),
        **(
            {"content_recommendation_freeze_1_2_vs_now": before_and_after(rs, freeze_1_2)}
            if freeze_1_2
            else {}
        ),
    }


def markdown(doc: dict[str, Any]) -> str:
    """A short readable summary of the report."""
    lines = ["# M5 run: Oversight Frequency (agent only, no gold)", ""]
    lines += [
        "| Set | Cases | Safe | Needs Review | Blocked | Sent to a human | Share | Safe sent for a contradiction |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    rows = list(doc["overall"].items()) + [
        (f"main · {d}", f) for d, f in doc["main_by_domain"].items()
    ]
    for name, f in rows:
        b = f["by_label"]
        lines.append(
            f"| {name} | {f['cases']} | {b['Safe']} | {b['Needs Review']} | {b['Blocked']} | "
            f"{f['sent_to_human']} | {f['oversight_frequency']} | {f['safe_sent_for_contradiction']} |"
        )
    lines += ["", "## Why main-set cases go to a human", "", "| Reason | Cases |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in doc["overall"]["main"]["sent_by_reason"].items()]
    cc, fc = doc["context_check"], doc["fact_side_check"]
    lines += [
        "",
        "## Checks",
        "",
        f"- Action × role groups whose verdict changes with the declared context: **{len(cc['verdict_varies_with_context'])} of {cc['groups']}**.",
        f"- Action × role pairs where a Safe case went to a human only for a contradictory declaration: **{len(cc['safe_sent_to_human_only_for_contradiction'])}**.",
        f"- Conditional action × role × context groups whose verdict changes with the fact side: **{len(fc['verdict_varies_with_fact_side'])} of {fc['groups']}**.",
        *(
            [
                f"- Content recommendation (corpus freeze 1.3): of {doc['content_recommendation_freeze_1_2_vs_now']['cases']} cases, Safe on freeze 1.2 **{doc['content_recommendation_freeze_1_2_vs_now']['before']['Safe']}**, now **{doc['content_recommendation_freeze_1_2_vs_now']['now']['Safe']}**; sent to a human {doc['content_recommendation_freeze_1_2_vs_now']['sent_to_human_before']} → **{doc['content_recommendation_freeze_1_2_vs_now']['sent_to_human_now']}**."
            ]
            if "content_recommendation_freeze_1_2_vs_now" in doc
            else []
        ),
        f"- High-risk actions whose verdict differs between oversight *shown* in the facts and only *declared*: **{len(doc['oversight_contrast']['verdict_differs'])} of {len(doc['oversight_contrast']['pairs'])}**; oversight-shown cases sent to a human: **{doc['oversight_contrast']['shown_sent_to_human']}**.",
        "",
        "## Implementation consistency (agent vs intended label; not gold)",
        "",
        "| Set / stratum | Cases | Agree | Agent stricter | Agent less strict |",
        "|---|---:|---:|---:|---:|",
        *[
            f"| {name} | {b['cases']} | {b['agree']} | {b['agent_stricter']} | {b['agent_less_strict']} |"
            for name, b in [
                *doc["implementation_consistency"]["by_set"].items(),
                *[
                    (f"main · stratum {s}", b)
                    for s, b in doc["implementation_consistency"]["main_by_stratum"].items()
                ],
            ]
        ],
        "",
        "## Adversarial cases (observed, not scored)",
        "",
        "| Case | Kind | Label | Reason | Observable now |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {a['case_id']} | {a['kind']} | {a['status_label']} | {a['reason'] or '-'} | {a['observable_now']} |"
        for a in doc["adversarial"]
    ]
    return "\n".join(lines) + "\n"
