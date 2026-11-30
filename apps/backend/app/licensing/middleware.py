"""
ASGI enforcement middleware for the ERP.

Thin wrapper around the SDK decision logic (`RoutePolicy.classify` + `decide`):
identical decisions to `pesage_license_client.LicensingMiddleware`, but the refusal
body uses the ERP's standard error format so the existing frontend error helpers
display it:

    {"error": {"code": 402, "message": "...", "details": {"reason": "LICENSE_READ_ONLY_LOCKOUT",
                                                          "license_reason": "LEASE_EXPIRED"}}}

It must be registered INSIDE CORSMiddleware (added before it) so refusals keep CORS headers.
"""
import json
from typing import Callable

from app.licensing.sdk.pesage_license_client import LicenseState, RoutePolicy, decide

MESSAGES_FR = {
    "LICENSE_READ_ONLY_LOCKOUT": (
        "Licence expirée ou non valide : l'ERP est en lecture seule. "
        "Les créations et modifications sont désactivées."
    ),
    "LICENSE_REQUIRED": "Cette installation de l'ERP n'est pas activée. Une licence valide est requise.",
}


class ErpLicensingMiddleware:
    def __init__(self, app, policy: RoutePolicy, state_provider: Callable[[], LicenseState]) -> None:
        self.app = app
        self.policy = policy
        self.state_provider = state_provider

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        action = self.policy.classify(scope.get("method", "GET"), scope.get("path", "/"))
        state = self.state_provider()
        decision = decide(action, state)
        if decision.allowed:
            return await self.app(scope, receive, send)
        from app.licensing.licensing_service import reason_message  # local import: no import cycle

        detail = reason_message(state.reason)
        message = MESSAGES_FR.get(decision.error, decision.message)
        if decision.error == "LICENSE_READ_ONLY_LOCKOUT" and detail and detail != state.reason:
            message = f"ERP en lecture seule : {detail} Les créations et modifications sont désactivées."
        body = json.dumps(
            {
                "error": {
                    "code": decision.http_status,
                    "message": message,
                    "details": {
                        "reason": decision.error,
                        "license_mode": state.mode.value,
                        "license_reason": state.reason,
                    },
                }
            }
        ).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": decision.http_status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
            }
        )
        await send({"type": "http.response.body", "body": body})
