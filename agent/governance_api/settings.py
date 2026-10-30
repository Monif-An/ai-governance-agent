from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

_PKG_ROOT = Path(__file__).parent.parent
DEFAULT_DATABASE_URL = f"sqlite:///{(_PKG_ROOT / 'var' / 'cases.db').as_posix()}"
DEFAULT_OVERRIDE_POLICY = _PKG_ROOT / "config" / "override_policy.json"


class ApiSettings(BaseModel):
    """How the API server is wired; one instance per app (M4-P39)."""

    model_config = ConfigDict(frozen=True)

    # SQLite for the MVP; a PostgreSQL URL switches the store (TS db_backend).
    database_url: str = DEFAULT_DATABASE_URL
    # The agent's tighten-only overlay (P30I), passed to AgentConfig unchanged.
    local_overrides_path: str | None = None
    # Which humans may override which blocks; missing or malformed = no overrides.
    override_policy_path: str | None = str(DEFAULT_OVERRIDE_POLICY)
    # Free text needs the classifier, fitted once at start-up (about 7 s).
    enable_classifier: bool = True
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:4200"])
