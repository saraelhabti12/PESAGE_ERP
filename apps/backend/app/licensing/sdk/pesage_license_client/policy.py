"""
Read-only enforcement policy for the ERP backend (design section 11).

Routes are classified EXPLICITLY - never by HTTP verb:
  EXEMPT_LIFECYCLE  health, login, license status/activation/bundle upload
  READ_ONLY         genuinely side-effect-free reads and in-memory exports
  MUTATION          direct writes, indirect writes (audit rows, export records,
                    tokens), queued background jobs

Any route that is not classified is treated as MUTATION (fail closed).

Decisions:
  EXEMPT_LIFECYCLE -> always allowed
  READ_ONLY        -> allowed in FULL and READ_ONLY modes; 403 when UNLICENSED
  MUTATION         -> allowed only in FULL mode; 402 LICENSE_READ_ONLY_LOCKOUT
                      when read-only; 403 when UNLICENSED
"""
import enum
import json
import re
from dataclasses import dataclass
from typing import Callable, Iterable, List, Optional, Pattern, Tuple

from .state import LicenseMode, LicenseState


class ActionClass(str, enum.Enum):
    EXEMPT_LIFECYCLE = "EXEMPT_LIFECYCLE"
    READ_ONLY = "READ_ONLY"
    MUTATION = "MUTATION"


@dataclass(frozen=True)
class Decision:
    allowed: bool
    http_status: int = 200
    error: Optional[str] = None
    message: Optional[str] = None


READ_ONLY_LOCKOUT = Decision(
    False,
    402,
    "LICENSE_READ_ONLY_LOCKOUT",
    "License expired or not valid. Creation, edits, and indirect writes are disabled.",
)
UNLICENSED = Decision(False, 403, "LICENSE_REQUIRED", "This server is not licensed.")


def decide(action: ActionClass, state: LicenseState) -> Decision:
    if action == ActionClass.EXEMPT_LIFECYCLE:
        return Decision(True)
    if state.mode == LicenseMode.UNLICENSED:
        return UNLICENSED
    if action == ActionClass.READ_ONLY:
        return Decision(True)
    return Decision(True) if state.mode == LicenseMode.FULL else READ_ONLY_LOCKOUT


def background_job_allowed(state: LicenseState) -> bool:
    """Scheduled mutation jobs (invoicing, depreciation, retries) pause unless FULL."""
    return state.mode == LicenseMode.FULL


class RoutePolicy:
    """Ordered (method, path-regex) -> ActionClass rules. First match wins; default MUTATION."""

    def __init__(self, rules: Iterable[Tuple[str, str, ActionClass]] = ()) -> None:
        self._rules: List[Tuple[str, Pattern[str], ActionClass]] = []
        for method, pattern, action in rules:
            self.add(method, pattern, action)

    def add(self, method: str, path_regex: str, action: ActionClass) -> None:
        self._rules.append((method.upper(), re.compile(f"^{path_regex}$"), action))

    def classify(self, method: str, path: str) -> ActionClass:
        method = method.upper()
        for rule_method, regex, action in self._rules:
            if rule_method in ("*", method) and regex.match(path):
                return action
        return ActionClass.MUTATION


class LicensingMiddleware:
    """
    Minimal pure-ASGI middleware (works with FastAPI/Starlette). `state_provider`
    must be cheap: back it with CachedStateReader + evaluate_state.
    """

    def __init__(self, app, policy: RoutePolicy, state_provider: Callable[[], LicenseState]) -> None:
        self.app = app
        self.policy = policy
        self.state_provider = state_provider

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        action = self.policy.classify(scope.get("method", "GET"), scope.get("path", "/"))
        decision = decide(action, self.state_provider())
        if decision.allowed:
            return await self.app(scope, receive, send)
        body = json.dumps({"error": decision.error, "message": decision.message}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": decision.http_status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
            }
        )
        await send({"type": "http.response.body", "body": body})
