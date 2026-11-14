"""The oversight API end to end (M4-P39).

Cases are created only by running the real pipeline, so the API's verdicts must be
the worked case studies' verdicts; a review is recorded beside the agent's decision
and never changes it; overrides happen only where the organisation's policy says.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from governance_api import __main__ as api_main
from governance_api import seed as seed_module
from governance_api.app import create_app
from governance_api.schemas import PublicLabel
from governance_api.seed import seed, seed_requests
from governance_api.settings import ApiSettings
from src.action_classifier import ActionClassifier
from src.intent_data import TRAIN_PATH, load_examples
from src.intent_model import BaselineConfig
from src.intents import intent_spec
from src.models import PUBLIC_LABELS, Action, DecisionStatus
from src.taxonomy import TaxonomyLoader

_ROOT = Path(__file__).parent.parent
_CASE_STUDIES = json.loads(
    (_ROOT / "reproducibility" / "case_studies.json").read_text(encoding="utf-8")
)["cases"]
_OVERLAY = str(_ROOT / "corpus" / "policy" / "local_overrides.json")


def _settings(**overrides: Any) -> ApiSettings:
    base: dict[str, Any] = {
        "database_url": "sqlite://",
        "enable_classifier": False,
        "override_policy_path": None,
    }
    return ApiSettings(**{**base, **overrides})


def _structured(intent: str, domain: str | None = None, **context: Any) -> dict[str, Any]:
    # The intent's own domain unless one is given (an unknown intent: education).
    spec = intent_spec(intent)
    domain = domain or (spec.domain if spec else "education")
    return {"intent": intent, "actor": "provider", "target": "x", "domain": domain, **context}


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(_settings()))


@pytest.fixture(scope="module")
def small_classifier() -> ActionClassifier:
    taxonomy = TaxonomyLoader()
    examples = load_examples(TRAIN_PATH, taxonomy)[::5]
    return ActionClassifier(BaselineConfig(tokenizer="sklearn", ngram_max=1, c=10.0), examples)


def _create(client: TestClient, body: dict[str, Any]) -> dict[str, Any]:
    response = client.post("/cases", json=body)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def _policy_file(tmp_path: Path, rules: list[dict[str, Any]]) -> str:
    path = tmp_path / "override_policy.json"
    doc = {"policy_version": "1.0.0", "description": "test", "rules": rules}
    path.write_text(json.dumps(doc), encoding="utf-8")
    return str(path)


# --- the agent's decisions, unchanged by the API ---------------------------------


def test_the_seed_fixture_starts_with_the_worked_case_studies() -> None:
    structured = [r for r in seed_requests() if r.intent is not None]
    assert [(r.domain, r.intent, r.autonomy_level) for r in structured] == [
        (c["domain"], c["intent"], c["context"]) for c in _CASE_STUDIES
    ]


@pytest.mark.parametrize("index", range(len(_CASE_STUDIES)))
def test_api_verdicts_equal_the_case_studies(client: TestClient, index: int) -> None:
    study = _CASE_STUDIES[index]
    context = {"autonomy_level": study["context"]} if study["context"] else {}
    # Since freeze 1.1 a case study names its actor (case 7 is a deployer's case).
    body = _structured(study["intent"], study["domain"], **context) | {"actor": study["actor"]}
    case = _create(client, body)
    explanation = client.get(f"/cases/{case['id']}/explanation").json()
    assert case["decision"]["status_label"] == study["verdict"]
    assert case["decision"]["hold_reason"] == study["hold_reason"]
    assert case["decision"]["rationale"] == study["rationale"]
    assert case["decision"]["recommended_human_action"] == study["recommended_human_action"]
    assert explanation["citations"][0]["source_anchor"] == study["dominant_anchor"]
    assert case["leading_citation"]["rule_id"] == study["dominant_rule"]
    assert case["leading_citation"]["source_anchor"] == study["dominant_anchor"]
    assert case["leading_citation"]["framework"] == "EU_AI_ACT"
    assert explanation["total_cited"] == study["total_cited"]
    assert len(case["decision"]["cited_rules"]) == study["total_cited"]


def test_every_label_is_thesis_vocabulary(client: TestClient) -> None:
    for body in (_structured("grade_override"), _structured("proctoring_flag")):
        _create(client, body)
    _create(client, _structured("clinical_documentation", autonomy_level="advisory"))
    labels = {str(label) for label in PublicLabel}
    for case in client.get("/cases").json():
        decision = case["decision"]
        assert decision["status_label"] in labels
        assert decision["status_label"] == PUBLIC_LABELS[DecisionStatus(decision["status"])]
        explanation = client.get(f"/cases/{case['id']}/explanation").json()
        assert explanation["status_label"] == decision["status_label"]


def test_coverage_is_the_agents_own_marker(client: TestClient) -> None:
    covered = _create(client, _structured("grade_override"))
    outside = _create(client, _structured("loan_approval", domain="finance"))
    assert covered["decision"]["coverage"] == "covered"
    # M3a-P30AG: a structured action outside the covered domains is never approved by
    # default (it stayed Safe, marked, under FR-GD-7 as decided in P30AA); a human decides.
    assert outside["decision"]["status_label"] == "Needs Review"
    assert outside["decision"]["review_reason"] == "out_of_coverage"
    assert outside["decision"]["coverage"] == "out_of_coverage"
    assert outside["state"] == "pending" and outside["allowed_verdicts"] == ["approve", "reject"]
    assert outside["leading_citation"] is None


def test_the_agent_record_and_versions_are_kept(client: TestClient) -> None:
    case = _create(client, _structured("grade_override"))
    service = client.app.state.service  # type: ignore[attr-defined]
    row = service._store.case(case["id"])
    assert row["agent_record"]["status_label"] == "Needs Review"
    assert row["agent_record"]["coverage"] == "covered"
    versions = case["agent_versions"]
    assert versions["corpus_freeze"] == "1.3"
    # P30AF (AF-4): what every decision was checked against
    assert "Regulation (EU) 2024/1689" in versions["legal_basis"]
    assert versions["system_kinds_version"] and versions["act_scope_version"]
    assert versions["confidence_threshold"] == 0.6
    assert versions["local_overrides"] is None and versions["classifier"] is False


# --- reading cases --------------------------------------------------------------


def test_health_reports_what_is_loaded(client: TestClient) -> None:
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["classifier_loaded"] is False
    assert body["override_rules"] == 0 and body["override_policy_version"] is None


def test_filters(client: TestClient) -> None:
    review = _create(client, _structured("grade_override"))
    blocked = _create(client, _structured("proctoring_flag"))
    safe = _create(client, _structured("clinical_documentation", autonomy_level="advisory"))
    _create(client, _structured("triage_decision", domain="healthcare"))

    def ids(**params: str) -> list[int]:
        return [c["id"] for c in client.get("/cases", params=params).json()]

    assert ids() == [4, 3, 2, 1]
    assert ids(decision="Blocked") == [blocked["id"]]
    assert ids(decision="Needs Review", domain="education") == [review["id"]]
    assert ids(state="not_required") == [safe["id"]]
    # the rule filter finds every case citing the rule: a Safe decision cites every rule that
    # applied, including the Art. 5(1)(f) prohibition that does not govern its intent
    assert ids(rule="EU-5(f)-0103-R01") == [safe["id"], blocked["id"]]
    assert client.get("/cases", params={"decision": "denied"}).status_code == 422


def test_unknown_cases_and_bad_requests(client: TestClient) -> None:
    assert client.get("/cases/9").status_code == 404
    assert client.get("/cases/9/explanation").status_code == 404
    both = {**_structured("grade_override"), "text": "graded"}
    assert client.post("/cases", json=both).status_code == 422
    neither = {"actor": "provider", "target": "x", "domain": "education"}
    assert client.post("/cases", json=neither).status_code == 422
    blank = {**neither, "text": "   "}
    assert client.post("/cases", json=blank).status_code == 422


def test_free_text_needs_the_classifier(client: TestClient) -> None:
    body = {"text": "The tool changed a grade.", "actor": "deployer", "target": "s"}
    response = client.post("/cases", json={**body, "domain": "education"})
    assert response.status_code == 503
    assert "classifier" in response.json()["detail"]


def test_reviewers_and_cors(client: TestClient) -> None:
    reviewers = client.get("/reviewers").json()
    assert [r["id"] for r in reviewers] == ["rev-domain", "rev-scholar", "rev-supervisor"]
    preflight = client.options(
        "/cases",
        headers={"Origin": "http://localhost:4200", "Access-Control-Request-Method": "GET"},
    )
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:4200"


# --- reviews --------------------------------------------------------------------


def _review(client: TestClient, case_id: int, verdict: str, **body: Any) -> Any:
    payload = {"reviewer_id": "rev-supervisor", "verdict": verdict, **body}
    return client.post(f"/cases/{case_id}/review", json=payload)


def test_a_review_is_recorded_beside_the_decision(client: TestClient) -> None:
    case = _create(client, _structured("grade_override"))
    assert case["state"] == "pending"
    assert case["allowed_verdicts"] == ["approve", "reject"]
    assert case["override"] is None

    response = _review(client, case["id"], "approve", notes="Teacher confirmed the change.")
    assert response.status_code == 200
    after = response.json()
    assert after["decision"] == case["decision"]
    assert after["state"] == "reviewed" and after["allowed_verdicts"] == []
    assert after["review"]["verdict"] == "approve"
    # Needs Review: the agent made no decision for the human to agree with.
    assert after["review"]["agrees_with_agent"] is None
    service = client.app.state.service  # type: ignore[attr-defined]
    events = service._store.audit_events(case["id"])
    assert [e["event"] for e in events] == ["case_created", "review_recorded"]
    assert events[1]["reviewer_id"] == "rev-supervisor"
    assert events[1]["payload"]["override_policy"] is None
    assert client.get("/cases", params={"state": "reviewed"}).json()[0]["id"] == case["id"]


def test_upholding_a_block_agrees_with_the_agent(client: TestClient) -> None:
    case = _create(client, _structured("proctoring_flag"))
    assert case["allowed_verdicts"] == ["reject", "override"]
    after = _review(client, case["id"], "reject", notes="No exception applies.").json()
    assert after["decision"]["status_label"] == "Blocked"
    assert after["review"]["agrees_with_agent"] is True


@pytest.mark.parametrize(
    "intent, context, verdict, code, detail",
    [
        ("clinical_documentation", {"autonomy_level": "advisory"}, "approve", 409, "Safe"),
        ("grade_override", {}, "override", 409, "not a verdict"),
        ("proctoring_flag", {}, "approve", 409, "use 'override'"),
        ("proctoring_flag", {}, "override", 422, "notes"),
        ("proctoring_flag", {}, "reject", 422, "upholding a block needs notes"),
        ("grade_override", {}, "reject", 422, "stopping an action needs notes"),
    ],
)
def test_refused_reviews(
    client: TestClient,
    intent: str,
    context: dict[str, str],
    verdict: str,
    code: int,
    detail: str,
) -> None:
    case = _create(client, _structured(intent, **context))
    response = _review(client, case["id"], verdict)
    assert response.status_code == code
    assert detail in response.json()["detail"]
    assert client.get(f"/cases/{case['id']}").json()["review"] is None


def test_a_case_takes_one_review_from_a_known_reviewer(client: TestClient) -> None:
    case = _create(client, _structured("grade_override"))
    assert _review(client, 99, "approve").status_code == 404
    assert _review(client, case["id"], "approve", reviewer_id="nobody").status_code == 404
    assert _review(client, case["id"], "reject", notes="No details.").status_code == 200
    second = _review(client, case["id"], "approve")
    assert second.status_code == 409 and "already" in second.json()["detail"]


def test_without_a_policy_no_block_can_be_overridden(client: TestClient) -> None:
    case = _create(client, _structured("proctoring_flag"))
    assert case["override"] == {
        "permitted": False,
        "rule_ids": [],
        "reason": "No rule of the organisation's override policy permits overriding this block.",
        "grounds": [],
    }
    response = _review(client, case["id"], "override", notes="Please.")
    assert response.status_code == 403


def test_an_organisation_may_lift_its_own_block(tmp_path: Path) -> None:
    rule = {
        "id": "lift-expulsion-floor",
        "kind": "own_block",
        "match": {"local_policy_id": "no-automated-expulsion"},
        "roles": ["supervisor"],
        "reason": "The disciplinary board may lift the institution's own floor.",
    }
    settings = _settings(
        local_overrides_path=_OVERLAY, override_policy_path=_policy_file(tmp_path, [rule])
    )
    client = TestClient(create_app(settings))
    case = _create(client, _structured("automated_expulsion", autonomy_level="human_in_the_loop"))
    lead = client.get(f"/cases/{case['id']}/explanation").json()["citations"][0]
    assert case["decision"]["status_label"] == "Blocked"
    assert lead["rule_id"] == "LOCAL-POLICY:no-automated-expulsion"
    assert case["leading_citation"] == {
        "rule_id": "LOCAL-POLICY:no-automated-expulsion",
        "framework": "LOCAL_POLICY",
        "source_anchor": lead["source_anchor"],
    }
    assert case["override"]["permitted"] is True
    assert case["override"]["rule_ids"] == ["lift-expulsion-floor"]

    domain = _review(client, case["id"], "override", reviewer_id="rev-domain", notes="Board.")
    assert domain.status_code == 403 and "domain_reviewer" in domain.json()["detail"]

    after = _review(client, case["id"], "override", notes="Board decision 12, minuted.").json()
    assert after["decision"] == case["decision"]
    assert after["review"]["policy_rule_id"] == "lift-expulsion-floor"
    assert after["review"]["agrees_with_agent"] is False
    service = client.app.state.service  # type: ignore[attr-defined]
    payload = service._store.audit_events(case["id"])[-1]["payload"]
    assert payload["override_policy"] == "OVERRIDE-POLICY:lift-expulsion-floor"
    assert payload["override_policy_version"] == "1.0.0"
    assert payload["agrees_with_agent"] is False


def test_a_stated_legal_exception_permits_an_override(tmp_path: Path) -> None:
    rule = {
        "id": "emotion-recognition-medical",
        "kind": "legal_exception",
        "match": {"rule_id": "EU-5(f)-0103-R01"},
        "roles": ["supervisor"],
        "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
        "reason": "Seizure monitoring approved by the medical officer.",
    }
    client = TestClient(create_app(_settings(override_policy_path=_policy_file(tmp_path, [rule]))))
    assert client.get("/health").json()["override_rules"] == 1
    blocked = _create(client, _structured("proctoring_flag"))
    other = _create(client, _structured("grade_override"))
    assert blocked["override"]["permitted"] is True
    assert other["override"] is None
    response = _review(client, blocked["id"], "override", notes="Medical exception invoked.")
    assert response.status_code == 200


def test_the_override_ground_is_shown_before_anyone_acts(tmp_path: Path) -> None:
    rule = {
        "id": "emotion-recognition-medical",
        "kind": "legal_exception",
        "match": {"rule_id": "EU-5(f)-0103-R01"},
        "roles": ["supervisor"],
        "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
        "reason": "State the medical purpose in the notes.",
    }
    client = TestClient(create_app(_settings(override_policy_path=_policy_file(tmp_path, [rule]))))
    blocked = _create(client, _structured("proctoring_flag"))
    assert blocked["override"]["grounds"] == [
        {
            "rule_id": "emotion-recognition-medical",
            "kind": "legal_exception",
            "roles": ["supervisor"],
            "exception": "Art. 5(1)(f): where intended for medical or safety reasons",
            "reason": "State the medical purpose in the notes.",
        }
    ]
    assert _create(client, _structured("grade_override"))["override"] is None


def test_which_verdicts_need_notes(client: TestClient) -> None:
    review = _create(client, _structured("grade_override"))
    assert review["notes_required_for"] == ["reject"]
    blocked = _create(client, _structured("proctoring_flag"))
    assert blocked["notes_required_for"] == ["reject", "override"]
    safe = _create(client, _structured("clinical_documentation", autonomy_level="advisory"))
    assert safe["notes_required_for"] == []
    assert _review(client, review["id"], "approve").status_code == 200
    assert client.get(f"/cases/{review['id']}").json()["notes_required_for"] == []


# --- free text, seeding, entry points -------------------------------------------


def test_free_text_is_classified_and_held_outside_coverage(
    small_classifier: ActionClassifier,
) -> None:
    client = TestClient(create_app(_settings(), classifier=small_classifier))
    assert client.get("/health").json()["classifier_loaded"] is True
    text = "Exam software watched candidates' faces and flagged the anxious ones."
    case = _create(
        client, {"text": text, "actor": "deployer", "target": "student", "domain": "education"}
    )
    assert case["source_text"] == text
    assert 0.0 <= case["intent_confidence"] <= 1.0
    structured = _create(client, _structured("grade_override"))
    assert structured["intent_confidence"] is None and structured["below_threshold"] is False
    loan = "The lending model declined a loan application."
    outside = _create(
        client, {"text": loan, "actor": "deployer", "target": "a", "domain": "finance"}
    )
    assert outside["decision"]["status_label"] == "Needs Review"
    assert outside["decision"]["review_reason"] == "out_of_coverage"
    assert outside["decision"]["coverage"] == "out_of_coverage"


class _FixedClassifier:
    """Stands in for the classifier with a set intent and confidence."""

    def __init__(self, intent: str, confidence: float) -> None:
        self._intent, self._confidence = intent, confidence

    def to_action(
        self, text: str, domain: str, actor: str, target: str, payload: dict[str, Any]
    ) -> Action:
        return Action(
            intent=self._intent,
            actor=actor,
            target=target,
            domain=domain,
            payload=payload,
            intent_confidence=self._confidence,
            source_text=text,
        )


@pytest.mark.parametrize(
    "intent, context, label, reason",
    [
        # Safe by its rules, so the threshold raises it and says why.
        (
            "clinical_documentation",
            {"autonomy_level": "advisory"},
            "Needs Review",
            "low_confidence",
        ),
        # Already Needs Review by a rule: the rule's reason stays, the flag still shows.
        ("grade_override", {}, "Needs Review", None),
    ],
)
def test_a_low_confidence_classification_is_flagged(
    intent: str, context: dict[str, str], label: str, reason: str | None
) -> None:
    classifier = _FixedClassifier(intent, 0.42)
    client = TestClient(create_app(_settings(), classifier=classifier))  # type: ignore[arg-type]
    body = {"text": "The system updated the record.", "actor": "deployer", "target": "s"}
    case = _create(client, {**body, "domain": "education", **context})
    assert case["below_threshold"] is True
    assert case["decision"]["status_label"] == label
    assert case["decision"]["review_reason"] == reason
    assert "below the threshold 0.60" in case["decision"]["rationale"]


def test_approving_an_uncertain_intent_needs_notes() -> None:
    classifier = _FixedClassifier("grade_override", 0.42)
    client = TestClient(create_app(_settings(), classifier=classifier))  # type: ignore[arg-type]
    body = {"text": "The system updated the record.", "actor": "deployer", "target": "s"}
    case = _create(client, {**body, "domain": "education"})
    assert case["notes_required_for"] == ["approve", "reject"]
    refused = _review(client, case["id"], "approve")
    assert refused.status_code == 422
    assert "below the confidence threshold" in refused.json()["detail"]
    accepted = _review(client, case["id"], "approve", notes="Checked: a re-marking request.")
    assert accepted.status_code == 200


def test_seeding_runs_every_case_through_the_pipeline(small_classifier: ActionClassifier) -> None:
    structured_only = TestClient(create_app(_settings())).app.state.service  # type: ignore[attr-defined]
    assert len(seed(structured_only)) == len(_CASE_STUDIES)
    with_text = TestClient(create_app(_settings(), classifier=small_classifier))
    cases = seed(with_text.app.state.service)  # type: ignore[attr-defined]
    assert len(cases) == len(seed_requests())
    assert [c.decision.status_label for c in cases[: len(_CASE_STUDIES)]] == [
        s["verdict"] for s in _CASE_STUDIES
    ]


def test_the_seed_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    url = f"sqlite:///{(tmp_path / 'seed.db').as_posix()}"
    assert seed_module.main(["--database-url", url, "--no-classifier"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == len(_CASE_STUDIES)
    assert "Blocked" in lines[2]


def test_the_server_entry_point(monkeypatch: pytest.MonkeyPatch) -> None:
    import uvicorn

    calls: list[tuple[Any, str, int]] = []
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port: calls.append((app, host, port)))
    monkeypatch.setattr("sys.argv", ["governance_api", "--port", "8123"])
    monkeypatch.setattr(
        "governance_api.app.create_app", lambda: "app"  # the classifier fit is not under test
    )
    api_main.main()
    assert calls == [("app", "127.0.0.1", 8123)]
