"""FastAPI app of the oversight dashboard (M4-P39).

Every decision label it returns is the thesis vocabulary (Safe / Needs Review /
Blocked), carried beside the engine's internal value, as at every other boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from governance_api.schemas import (
    ActionRequest,
    CaseOut,
    CaseState,
    PublicLabel,
    ReviewerOut,
    ReviewRequest,
    StatsOut,
)
from governance_api.service import (
    ConflictError,
    ForbiddenError,
    GovernanceService,
    InvalidReviewError,
    NotFoundError,
    UnavailableError,
)
from governance_api.settings import ApiSettings
from governance_api.store import CaseStore

if TYPE_CHECKING:
    from src.action_classifier import ActionClassifier

_STATUS: dict[type[Exception], int] = {
    NotFoundError: 404,
    ConflictError: 409,
    ForbiddenError: 403,
    InvalidReviewError: 422,
    UnavailableError: 503,
}


def create_app(
    settings: ApiSettings | None = None,
    classifier: ActionClassifier | None = None,
) -> FastAPI:
    """Build the app; the classifier is fitted here unless given or switched off."""
    settings = settings or ApiSettings()
    if classifier is None and settings.enable_classifier:
        from src.action_classifier import ActionClassifier

        classifier = ActionClassifier()
    service = GovernanceService(settings, CaseStore(settings.database_url), classifier)

    app = FastAPI(
        title="AI Governance Agent — oversight API",
        description="Cases decided by the governance agent, and the human reviews beside them.",
        version="0.1.0",
    )
    app.state.service = service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
    )

    for error, code in _STATUS.items():

        def handler(_request: Request, exc: Exception, code: int = code) -> JSONResponse:
            return JSONResponse(status_code=code, content={"detail": str(exc)})

        app.add_exception_handler(error, handler)

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "classifier_loaded": service.classifier_loaded,
            "override_policy_version": service.override_policy.policy_version or None,
            "override_rules": len(service.override_policy.rules()),
            "agent_versions": service.versions,
        }

    @app.post("/cases", status_code=201)
    def create_case(request: ActionRequest) -> CaseOut:
        return service.create_case(request)

    @app.get("/cases")
    def list_cases(
        decision: PublicLabel | None = None,
        domain: str | None = None,
        state: CaseState | None = None,
        rule: str | None = None,
    ) -> list[CaseOut]:
        return service.cases(decision=decision, domain=domain, state=state, rule=rule)

    @app.get("/cases/{case_id}")
    def get_case(case_id: int) -> CaseOut:
        return service.case(case_id)

    @app.get("/cases/{case_id}/explanation")
    def get_explanation(case_id: int) -> dict[str, Any]:
        return service.explanation(case_id)

    @app.post("/cases/{case_id}/review")
    def review_case(case_id: int, request: ReviewRequest) -> CaseOut:
        return service.review(case_id, request)

    @app.get("/stats")
    def stats(domain: str | None = None) -> StatsOut:
        return service.stats(domain=domain)

    @app.get("/reviewers")
    def list_reviewers() -> list[ReviewerOut]:
        return [ReviewerOut(**r) for r in service.reviewers()]

    return app
