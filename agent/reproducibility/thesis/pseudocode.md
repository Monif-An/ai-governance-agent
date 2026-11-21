# Appendix C — pseudocode for the governance agent

The agent's logic in the order the code applies it (`agent/src/decision_engine.py`, `classify`), from a submitted action to a stored case and a human review. Each step names the function that implements it as `` `file::function` ``; `tests/test_pseudocode.py` fails if any named function no longer exists. It omits logging and boilerplate.

```
function submit(request):                                  # governance_api/service.py::create_case
    if request is free text:
        action = classifier.to_action(text, domain)         # src/action_classifier.py::to_action (intent + confidence)
    else:
        action = structured action (intent, actor, target, domain, declared context)
    decision    = decide(action)
    explanation = explainer.explain(decision, action)       # src/explainer.py::explain
    contradicted = declared context contradicts itself      # governance_api/service.py::_context_notes
    store the case, the explanation and an audit event      # governance_api/store.py::add_event
    case is pending (sent to a human) unless decision is Safe and not contradicted

function decide(action):                                    # src/decision_engine.py::classify
    matched  = rule_engine.evaluate(action)                 # src/rule_engine.py::evaluate (domain, actor, framework)
    relevant = rules in matched that govern this action:
        a coded Art. 5 prohibition only if the intent could be that practice   # src/practices.py::practice_level
        a duty of a high-risk system if the action is one                       # src/system_kinds.py::is_high_risk, ::is_high_risk_duty
        otherwise by the intent's governance categories
    block_worthy = relevant rules that are prohibited or critical              # src/decision_engine.py::_block_worthy
    split block_worthy into
        hard blocks, and
        holds: practice only arguable, condition not established,
               or subject unresolved                                           # src/decision_engine.py::_held_review_reason

    if nothing matched:          decision = Safe ("no applicable rule")
    elif any hard block:         decision = Blocked (all hard blocks cited; a declaration never clears one)
    elif any hold:               decision = Needs Review (hold_reason)
    elif a relevant oversight duty:
        if the declared human control meets what the intent expects
           and the intent only advises and is not a high-risk system:
                                 decision = Safe (declaration recorded, not verified)
        else:                    decision = Needs Review (a declaration is recorded, not accepted)
    else:                        decision = Safe (no duty requires a human)

    # Floors, applied last; each can only raise the decision, never lower it.
    if the domain is not covered:                           # src/decision_engine.py::_apply_out_of_coverage, ::_apply_uncovered_domain
        decision = at least Needs Review
    if free text and confidence < tau:                      # src/decision_engine.py::_apply_low_confidence
        decision = at least Needs Review
    if free text read as an action that is not high-risk
       and decision is Safe:                                # src/decision_engine.py::_apply_unconfirmed_low_risk
        decision = Needs Review (a person confirms the reading)
    decision = local policy overlay (tighten-only)          # src/decision_engine.py::_apply_local_overrides
    return decision

function review(case, reviewer, verdict, notes):            # governance_api/service.py::review
    allowed = the verdicts the decision admits:
        Needs Review: approve | reject;  Blocked: reject | override
    if verdict == override:
        require the override policy to permit it for this case and role,
        and notes                                           # governance_api/override_policy.py::permission
    record the review beside the decision (the decision is never changed)
    record an audit event (a refused attempt is recorded too)   # governance_api/store.py::add_event
    case becomes resolved
```
