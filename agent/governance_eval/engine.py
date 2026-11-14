from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from governance_api.schemas import ActionRequest
from src.config import AgentConfig, PrecedencePolicy
from src.decision_engine import DecisionEngine
from src.explainer import ExplainerModule
from src.logger import AUDIT_LOGGER, get_logger
from src.models import Action
from src.policy_loader import PolicyLoader
from src.rule_engine import RuleEngine


class Engine:
    """The agent in-process, as the case store's service builds it, under one precedence policy."""

    def __init__(
        self,
        policy: PrecedencePolicy = PrecedencePolicy.most_restrictive_wins,
        loader: PolicyLoader | None = None,
    ) -> None:
        self.policy = policy
        config = AgentConfig(precedence_policy=policy)
        loader = loader or PolicyLoader()
        self.decider = DecisionEngine(RuleEngine(loader, config), config)
        self.explainer = ExplainerModule(loader, config)


def to_action(request: ActionRequest) -> Action:
    """A structured request as the service turns it into an ``Action``."""
    assert request.intent is not None
    return Action(
        intent=request.intent,
        actor=request.actor,
        target=request.target,
        domain=request.domain,
        payload=request.payload(),
    )


@contextmanager
def quiet_audit() -> Iterator[None]:
    """Keep the audit logger's stderr records out of a batch run."""
    logger = get_logger(AUDIT_LOGGER)
    levels = [(h, h.level) for h in logger.handlers]
    for handler, _ in levels:
        handler.setLevel(logging.CRITICAL)
    try:
        yield
    finally:
        for handler, level in levels:
            handler.setLevel(level)
