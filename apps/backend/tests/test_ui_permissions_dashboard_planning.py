"""
Regression tests for the role-based dashboard / planning / notification behaviour
(PESAGE ERP UI/UX improvements).

Accounts are created exactly like the administrator does it in the application:
a role carrying the chosen permissions, then a user carrying that role.
"""
import uuid
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.notification_model import Notification
from app.models.planning_model import PlanningCategory, PlanningEvent
from app.models.user_model import User

SECTIONS = [
    "catalog", "partners", "purchases", "sales", "quotes", "invoices",
    "payments", "stock", "expenses", "vehicles", "maintenance",
]

# "Produits" + "Gestion Commerciale" (commercial-cycle read permissions)
COMPTABLE_PERMS = [
    "products.view",
    "customers.view", "quotes.view", "sales.view", "delivery_notes.view", "invoices.view", "payments.view",
]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _admin_headers(client):
    res = client.post("/api/v1/auth/login", json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_account(client, admin_headers, permission_codes, first_name="Test", last_name="User"):
    perms = client.get("/api/v1/permissions", headers=admin_headers).json()
    by_code = {p["code"]: p["id"] for p in perms}
    missing = [c for c in permission_codes if c not in by_code]
    assert not missing, f"unknown permission codes: {missing}"

    role_ids = []
    if permission_codes:
        role = client.post(
            "/api/v1/roles",
            json={"name": f"UI_TEST_{uuid.uuid4().hex[:8]}", "permission_ids": [by_code[c] for c in permission_codes]},
            headers=admin_headers,
        )
        assert role.status_code in (200, 201), role.text
        role_ids = [role.json()["id"]]

    email = f"ui_{uuid.uuid4().hex[:8]}@example.com"
    password = "Password123!"
    user = client.post(
        "/api/v1/users",
        json={"email": email, "password": password, "first_name": first_name, "last_name": last_name, "role_ids": role_ids},
        headers=admin_headers,
    )
    assert user.status_code in (200, 201), user.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return user.json()["id"], {"Authorization": f"Bearer {login.json()['access_token']}"}


def _admin_id():
    db = SessionLocal()
    try:
        return db.query(User).filter(User.email == settings.ADMIN_EMAIL).first().id
    finally:
        db.close()


def _add_event(title, category, assigned_to=None, created_by=None, days=1):
    db = SessionLocal()
    try:
        evt = PlanningEvent(
            title=title,
            category=category,
            start_date=datetime.now(timezone.utc) + timedelta(days=days),
            assigned_to_id=assigned_to,
            created_by_id=created_by,
        )
        db.add(evt)
        db.commit()
        return evt.id
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
def test_admin_dashboard_keeps_every_section(client):
    headers = _admin_headers(client)
    data = client.get("/api/v1/dashboard/stats", headers=headers).json()
    for section in SECTIONS:
        assert data[section] is not None, f"admin lost section {section}"


def test_comptable_dashboard_only_receives_authorized_sections(client):
    admin = _admin_headers(client)
    _, headers = _create_account(client, admin, COMPTABLE_PERMS, first_name="Karim", last_name="Comptable")

    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert me["first_name"] == "Karim" and all(r["name"] != "ADMIN" for r in me["roles"])

    data = client.get("/api/v1/dashboard/stats", headers=headers).json()
    for section in ("catalog", "partners", "sales", "quotes", "invoices", "payments"):
        assert data[section] is not None, f"comptable should see {section}"
    # not assigned: stock, purchases, fleet, maintenance (global/admin statistics)
    for section in ("stock", "purchases", "vehicles", "maintenance"):
        assert data[section] is None, f"comptable must not receive {section}"
    # also through the alias route
    assert client.get("/api/v1/dashboard/statistics", headers=headers).json()["stock"] is None


def test_limited_user_dashboard_is_limited(client):
    admin = _admin_headers(client)
    _, headers = _create_account(client, admin, ["products.view"])
    data = client.get("/api/v1/dashboard/stats", headers=headers).json()
    assert data["catalog"] is not None
    for section in SECTIONS:
        if section != "catalog":
            assert data[section] is None, section
    assert data["recent_activity"] == []


def test_user_without_permissions_gets_no_company_data(client):
    admin = _admin_headers(client)
    _, headers = _create_account(client, admin, [])
    res = client.get("/api/v1/dashboard/stats", headers=headers)
    assert res.status_code == 200
    data = res.json()
    for section in SECTIONS:
        assert data[section] is None, section
    assert data["recent_activity"] == []


def test_recent_activity_filtered_by_document_type(client):
    from app.api.v1.dashboard_router import _scope_stats_to_user
    from app.schemas.dashboard_schemas import DashboardStatsResponse, RecentActivityItem

    now = datetime.now(timezone.utc)
    stats = DashboardStatsResponse(
        recent_activity=[
            RecentActivityItem(id="sale_1", type="sale", title="Vente", created_at=now),
            RecentActivityItem(id="po_1", type="purchase_order", title="Achat", created_at=now),
            RecentActivityItem(id="pay_1", type="payment", title="Paiement", created_at=now),
        ]
    )

    class _P:  # minimal stand-ins for ORM objects
        def __init__(self, code): self.code = code

    class _R:
        def __init__(self, name, codes): self.name, self.permissions = name, [_P(c) for c in codes]

    class _U:
        def __init__(self, roles): self.roles = roles

    scoped = _scope_stats_to_user(stats, _U([_R("CUSTOM", ["sales.view"])]))
    assert [i.type for i in scoped.recent_activity] == ["sale"]
    full = _scope_stats_to_user(stats, _U([_R("ADMIN", [])]))
    assert len(full.recent_activity) == 3


# ---------------------------------------------------------------------------
# Planning
# ---------------------------------------------------------------------------
def test_planning_requires_planning_permission(client):
    admin = _admin_headers(client)
    _, headers = _create_account(client, admin, ["products.view"])
    assert client.get("/api/v1/planning/events", headers=headers).status_code == 403
    assert client.get("/api/v1/planning/stats", headers=headers).status_code == 403


def test_planning_view_user_only_sees_own_authorized_events(client):
    admin = _admin_headers(client)
    admin_id = _admin_id()
    user_id, headers = _create_account(client, admin, ["planning.view", "sales.view"])

    admin_evt = _add_event("Réunion direction", PlanningCategory.ADMINISTRATIF, assigned_to=admin_id, created_by=admin_id)
    unassigned = _add_event("Relance globale", PlanningCategory.COMMERCIAL)
    mine_admin = _add_event("Ma tâche", PlanningCategory.ADMINISTRATIF, assigned_to=user_id, created_by=admin_id)
    mine_sales = _add_event("Relance devis client", PlanningCategory.COMMERCIAL, assigned_to=user_id)
    mine_stock = _add_event("Alerte stock", PlanningCategory.STOCK, assigned_to=user_id)          # no stock.view
    mine_maint = _add_event("Intervention SAV", PlanningCategory.MAINTENANCE, assigned_to=user_id)  # no interventions.view

    res = client.get("/api/v1/planning/events", headers=headers)
    assert res.status_code == 200
    ids = {e["id"] for e in res.json()}
    assert ids == {mine_admin, mine_sales}
    assert admin_evt not in ids and unassigned not in ids and mine_stock not in ids and mine_maint not in ids

    # direct access to an event of the administrator is refused like a missing event
    assert client.get(f"/api/v1/planning/events/{admin_evt}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/planning/events/{mine_sales}", headers=headers).status_code == 200

    stats = client.get("/api/v1/planning/stats", headers=headers).json()
    assert stats["total_events"] == 2

    # administrator keeps the global planning
    admin_ids = {e["id"] for e in client.get("/api/v1/planning/events", headers=admin).json()}
    assert {admin_evt, unassigned, mine_admin, mine_sales, mine_stock, mine_maint} <= admin_ids
    assert client.get("/api/v1/planning/stats", headers=admin).json()["total_events"] >= 6


def test_planning_view_user_without_events_gets_empty_planning(client):
    admin = _admin_headers(client)
    admin_id = _admin_id()
    _add_event("Réunion direction", PlanningCategory.ADMINISTRATIF, assigned_to=admin_id, created_by=admin_id)
    _, headers = _create_account(client, admin, ["planning.view"])
    assert client.get("/api/v1/planning/events", headers=headers).json() == []
    assert client.get("/api/v1/planning/stats", headers=headers).json()["total_events"] == 0


def test_planning_manager_keeps_global_planning(client):
    admin = _admin_headers(client)
    admin_id = _admin_id()
    evt = _add_event("Réunion direction", PlanningCategory.ADMINISTRATIF, assigned_to=admin_id, created_by=admin_id)
    _, headers = _create_account(client, admin, ["planning.view", "planning.manage"])
    ids = {e["id"] for e in client.get("/api/v1/planning/events", headers=headers).json()}
    assert evt in ids


# ---------------------------------------------------------------------------
# Notifications (existing persistent API)
# ---------------------------------------------------------------------------
def test_notification_read_state_is_persistent_and_history_kept(client):
    admin = _admin_headers(client)
    user_id, headers = _create_account(client, admin, ["products.view"])
    db = SessionLocal()
    try:
        ids = []
        for i in range(12):
            n = Notification(user_id=user_id, title=f"Notif {i}", message="m", is_read=False)
            db.add(n)
            db.flush()
            ids.append(n.id)
        db.commit()
    finally:
        db.close()

    def unread():
        return client.get("/api/v1/notifications/unread-count", headers=headers).json()["unread_count"]

    # actual count (not capped at "9+") and stable across repeated polls
    assert unread() == 12 and unread() == 12

    # listing (opening the panel) does not mark anything as read
    listed = client.get("/api/v1/notifications?limit=5", headers=headers).json()
    assert len(listed) == 5 and all(not n["is_read"] for n in listed)
    assert unread() == 12

    # opening one notification marks only that one as read
    assert client.post(f"/api/v1/notifications/{ids[0]}/read", headers=headers).status_code == 200
    assert unread() == 11

    # persists across a new session (logout/login)
    me = client.get("/api/v1/auth/me", headers=headers).json()
    login = client.post("/api/v1/auth/login", json={"email": me["email"], "password": "Password123!"})
    headers2 = {"Authorization": f"Bearer {login.json()['access_token']}"}
    all_notifs = client.get("/api/v1/notifications?limit=50", headers=headers2).json()
    assert len(all_notifs) == 12  # history preserved, nothing deleted
    assert {n["id"]: n["is_read"] for n in all_notifs}[ids[0]] is True
    assert client.get("/api/v1/notifications/unread-count", headers=headers2).json()["unread_count"] == 11

    # other users cannot read / mark this user's notifications
    _, other = _create_account(client, admin, [])
    assert client.post(f"/api/v1/notifications/{ids[1]}/read", headers=other).status_code == 404
