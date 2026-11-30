"""
Explicit route classification for the ERP (R2 design §11, "HTTP verb fallacy").

First matching rule wins; any route not listed is MUTATION (SDK default, fail closed).

Audit performed for this integration (apps/backend/app/api/v1):
  * Exports (`/api/v1/exports/*`) build the file in memory (io.BytesIO) -> READ_ONLY.
  * `GET /api/v1/invoices` and `GET /api/v1/invoices/{id}` recompute the derived
    overdue status and commit it (existing business behaviour, not changed). They are
    kept READ_ONLY so invoices remain consultable in read-only mode; this is a
    documented exception (see LICENSING_INTEGRATION_REPORT.md, "Decisions to review").
  * Every other GET handler only reads.
  * `POST /api/v1/auth/register` and `PUT /api/v1/auth/me` write -> MUTATION.
  * `POST /api/v1/planning/check-reminders` creates notifications -> MUTATION (default).
"""
from app.licensing.sdk.pesage_license_client import ActionClass, RoutePolicy

LICENSE_ROUTES = r"/api/v1/license(/.*)?"

ERP_ROUTE_RULES = [
    # --- always available: CORS preflight, health, documentation -------------
    ("OPTIONS", r".*", ActionClass.EXEMPT_LIFECYCLE),
    ("GET", r"/", ActionClass.EXEMPT_LIFECYCLE),
    ("GET", r"/health(/.*)?", ActionClass.EXEMPT_LIFECYCLE),
    ("GET", r"/api/v1/health(/.*)?", ActionClass.EXEMPT_LIFECYCLE),
    ("GET", r"/(docs|redoc)(/.*)?", ActionClass.EXEMPT_LIFECYCLE),
    ("GET", r"/openapi\.json", ActionClass.EXEMPT_LIFECYCLE),
    # --- authentication: users must be able to sign in and secure their account --
    ("POST", r"/api/v1/auth/login", ActionClass.EXEMPT_LIFECYCLE),
    ("POST", r"/api/v1/auth/refresh", ActionClass.EXEMPT_LIFECYCLE),
    ("POST", r"/api/v1/auth/logout", ActionClass.EXEMPT_LIFECYCLE),
    ("GET", r"/api/v1/auth/me", ActionClass.EXEMPT_LIFECYCLE),
    ("POST", r"/api/v1/auth/change-password", ActionClass.EXEMPT_LIFECYCLE),
    # --- licensing: status, activation, validation, offline bundle (recovery) ---
    ("*", LICENSE_ROUTES, ActionClass.EXEMPT_LIFECYCLE),
    # --- side-effect-free reads and in-memory exports --------------------------
    ("GET", r"/api/v1/.*", ActionClass.READ_ONLY),
    # everything else (POST/PUT/PATCH/DELETE, /auth/register, PUT /auth/me, ...) -> MUTATION
]


def build_route_policy() -> RoutePolicy:
    return RoutePolicy(ERP_ROUTE_RULES)
