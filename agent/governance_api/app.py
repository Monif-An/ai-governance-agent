"""FastAPI app of the oversight dashboard (M4-P39).

Every decision label it returns is the thesis vocabulary (Safe / Needs Review /
Blocked), carried beside the engine's internal value, as at every other boundary.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response

from governance_api.audit_export import export_stamp, to_csv, to_json
from governance_api.schemas import (
    ActionRequest,
    AuditEventKind,
    AuditEventOut,
    CaseOut,
    CaseState,
    ExportFormat,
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
from governance_api.store import CaseStore, now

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
            # Refused attempts whose audit event could not be written, since start-up.
            "audit_write_failures": service.audit_write_failures,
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

    @app.get("/audit-events")
    def audit_events(
        event: AuditEventKind | None = None,
        case_id: int | None = None,
        reviewer_id: str | None = None,
        domain: str | None = None,
    ) -> list[AuditEventOut]:
        return service.audit_trail(event, case_id, reviewer_id, domain)

    @app.get("/audit-events/export")
    def export_audit_events(
        export_format: Annotated[ExportFormat, Query(alias="format")] = ExportFormat.json,
        event: AuditEventKind | None = None,
        case_id: int | None = None,
        reviewer_id: str | None = None,
        domain: str | None = None,
    ) -> Response:
        rows = service.audit_trail(event, case_id, reviewer_id, domain)
        stamp = export_stamp()
        disposition = {
            "Content-Disposition": f'attachment; filename="audit-events-{stamp}.{export_format}"'
        }
        if export_format == ExportFormat.csv:
            return Response(to_csv(rows), media_type="text/csv; charset=utf-8", headers=disposition)
        filters = {"event": event, "case_id": case_id, "reviewer_id": reviewer_id, "domain": domain}
        return JSONResponse(to_json(rows, filters, now()), headers=disposition)

    @app.get("/stats")
    def stats(domain: str | None = None) -> StatsOut:
        return service.stats(domain=domain)

    @app.get("/reviewers")
    def list_reviewers() -> list[ReviewerOut]:
        return [ReviewerOut(**r) for r in service.reviewers()]

    return app
