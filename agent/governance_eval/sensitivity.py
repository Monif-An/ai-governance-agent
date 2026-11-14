"""Step 52A: the same cases under each conflict-resolution policy, in-process.

Under the default policy the in-process engine must give every case the label, reasons
and deciding provision the service run gave (a test). The change in oversight frequency
under the other two policies is reported, with every changed case listed.
"""

from __future__ import annotations

from typing import Any

from governance_eval.engine import Engine, quiet_audit, to_action
from governance_sim.cases import Case
from src.config import PrecedencePolicy
from src.models import PUBLIC_LABELS

POLICIES = tuple(PrecedencePolicy)


def decide(cases: list[Case], engine: Engine) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    with quiet_audit():
        for c in cases:
            action = to_action(c.to_request())
            d = engine.decider.classify(action)
            e = engine.explainer.explain(d, action)
            out.append(
                {
                    "case_id": c.case_id,
                    "status_label": str(PUBLIC_LABELS[d.status]),
                    "review_reason": d.review_reason,
                    "hold_reason": d.hold_reason,
                    "leading_rule_id": e.citations[0].rule_id if e.citations else None,
                    # Order only: the policy ranks the matched rules (kept out of the file).
                    "cited_rules": list(d.cited_rules),
                }
            )
    return out


def _held(rs: list[dict[str, Any]]) -> int:
    return sum(r["status_label"] != "Safe" for r in rs)


def report(cases: list[Case]) -> dict[str, Any]:
    per_policy = {str(p): decide(cases, Engine(p)) for p in POLICIES}
    base = per_policy[str(PrecedencePolicy.most_restrictive_wins)]
    n = len(cases)
    policies: dict[str, Any] = {}
    for name, rs in per_policy.items():
        changed = [
            {
                "case_id": b["case_id"],
                "default": b["status_label"],
                "this_policy": r["status_label"],
            }
            for b, r in zip(base, rs, strict=True)
            if b["status_label"] != r["status_label"]
        ]
        lead_changed = sum(
            b["leading_rule_id"] != r["leading_rule_id"] for b, r in zip(base, rs, strict=True)
        )
        reordered = sum(b["cited_rules"] != r["cited_rules"] for b, r in zip(base, rs, strict=True))
        labels = {
            k: sum(r["status_label"] == k for r in rs) for k in ("Safe", "Needs Review", "Blocked")
        }
        policies[name] = {
            "by_label": labels,
            "held_by_agent": _held(rs),
            "held_share": round(_held(rs) / n, 4),
            "change_in_held_vs_default": _held(rs) - _held(base),
            "label_changes_vs_default": len(changed),
            "deciding_provision_changes_vs_default": lead_changed,
            # Evidence the policy reaches the engine: it reorders the cited rules.
            "cited_rule_order_changes_vs_default": reordered,
            "changed_cases": changed,
        }
    return {
        "description": "Precedence-policy sensitivity on the M5 case set (M5-P48, step 52A): the agent's own verdict (a contradictory declaration's route to a human is the API's and is not re-counted here). The policy orders the matched rules; the verdict depends only on which rules match and the explanation ranks its citations itself, so a policy can change the order of cited rules without changing a label, a reason or the deciding provision.",
        "cases": n,
        "policies": policies,
        "per_case": {
            name: [{k: v for k, v in r.items() if k != "cited_rules"} for r in rs]
            for name, rs in per_policy.items()
        },
    }
