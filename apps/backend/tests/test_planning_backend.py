from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.models.invoice_model import Invoice, InvoiceStatus, InvoiceType
from app.models.maintenance_model import ExecutionStatus, Intervention
from app.models.planning_model import PlanningCategory, PlanningEvent, PlanningPriority, PlanningStatus
from app.models.quote_model import Quote, QuoteStatus


@pytest.fixture
def client():
    return TestClient(app, base_url="http://127.0.0.1:8000")


@pytest.fixture
def auth_headers(client):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_planning_sync_and_stats(client, auth_headers):
    # 1. Trigger live sync
    sync_res = client.post("/api/v1/planning/sync", headers=auth_headers)
    assert sync_res.status_code == 200
    sync_data = sync_res.json()
    assert sync_data["success"] is True
    assert "total_active_events" in sync_data

    # 2. Get stats
    stats_res = client.get("/api/v1/planning/stats", headers=auth_headers)
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert stats["total_events"] >= 0
    assert "by_category" in stats
    assert "by_priority" in stats


def test_planning_event_crud_lifecycle(client, auth_headers):
    now = datetime.now(timezone.utc)
    start_time = now + timedelta(days=2, hours=10)
    end_time = now + timedelta(days=2, hours=12)

    # 1. Create manual event
    create_payload = {
        "title": "Inspection métrologique Pont-Bascule Atlas BTP",
        "description": "Contrôle périodique avant audit ISO 9001",
        "category": "MAINTENANCE",
        "priority": "HIGH",
        "status": "TODO",
        "start_date": start_time.isoformat(),
        "end_date": end_time.isoformat(),
        "is_all_day": False,
        "reminder_minutes": 60,
        "notes": "Prévoir étalons de 20 kg classe M1",
    }
    create_res = client.post("/api/v1/planning/events", json=create_payload, headers=auth_headers)
    assert create_res.status_code == 201
    created_event = create_res.json()
    event_id = created_event["id"]
    assert created_event["title"] == create_payload["title"]
    assert created_event["is_automatic"] is False
    assert created_event["reminder_at"] is not None

    # 2. Read single event
    get_res = client.get(f"/api/v1/planning/events/{event_id}", headers=auth_headers)
    assert get_res.status_code == 200
    assert get_res.json()["id"] == event_id

    # 3. Update event
    update_res = client.put(
        f"/api/v1/planning/events/{event_id}",
        json={"priority": "URGENT", "notes": "Urgent suite à demande DG"},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["priority"] == "URGENT"

    # 4. Reschedule event (+1 day)
    new_start = start_time + timedelta(days=1)
    new_end = end_time + timedelta(days=1)
    resched_res = client.post(
        f"/api/v1/planning/events/{event_id}/reschedule",
        json={"start_date": new_start.isoformat(), "end_date": new_end.isoformat()},
        headers=auth_headers,
    )
    assert resched_res.status_code == 200
    resched_data = resched_res.json()
    assert resched_data["start_date"].startswith(new_start.strftime("%Y-%m-%d"))

    # 5. Complete event
    comp_res = client.post(f"/api/v1/planning/events/{event_id}/complete", headers=auth_headers)
    assert comp_res.status_code == 200
    assert comp_res.json()["status"] == "COMPLETED"
    assert comp_res.json()["completed_at"] is not None

    # 6. Delete event
    del_res = client.delete(f"/api/v1/planning/events/{event_id}", headers=auth_headers)
    assert del_res.status_code == 200

    # 7. Confirm 404 after deletion
    get_after_del = client.get(f"/api/v1/planning/events/{event_id}", headers=auth_headers)
    assert get_after_del.status_code == 404


def test_planning_rules_configuration(client, auth_headers):
    # 1. Fetch rules
    rules_res = client.get("/api/v1/planning/rules", headers=auth_headers)
    assert rules_res.status_code == 200
    rules = rules_res.json()
    assert len(rules) >= 5

    # 2. Update a rule
    rule_id = rules[0]["id"]
    orig_lead_days = rules[0]["lead_days"]
    new_lead_days = 12 if orig_lead_days != 12 else 8

    update_res = client.put(
        f"/api/v1/planning/rules/{rule_id}",
        json={"lead_days": new_lead_days, "is_enabled": True},
        headers=auth_headers,
    )
    assert update_res.status_code == 200
    assert update_res.json()["lead_days"] == new_lead_days


def test_intelligent_synchronization_invariants(client, auth_headers):
    # 0. Setup product
    cat_res = client.post(
        "/api/v1/categories",
        headers=auth_headers,
        json={"name": "Planning Test Cat", "code": "PLAN-CAT"},
    )
    cat_id = cat_res.json()["id"]

    type_res = client.post(
        "/api/v1/product-types",
        headers=auth_headers,
        json={"name": "Planning Test Type", "code": "PLAN-TYP"},
    )
    type_id = type_res.json()["id"]

    unit_res = client.post(
        "/api/v1/units",
        headers=auth_headers,
        json={"name": "Unité Planning", "abbreviation": "UPL"},
    )
    unit_id = unit_res.json()["id"]

    prod_res = client.post(
        "/api/v1/products",
        headers=auth_headers,
        json={
            "sku": "PLAN-PROD-001",
            "designation": "Indicateur Test Planning",
            "category_id": cat_id,
            "product_type_id": type_id,
            "unit_id": unit_id,
            "purchase_price": 500.0,
            "sale_price": 1200.0,
            "tax_rate": 20.0,
            "track_stock": False,
        },
    )
    assert prod_res.status_code == 201
    prod_id = prod_res.json()["id"]

    # 1. Create a customer
    cust_res = client.post(
        "/api/v1/partners",
        headers=auth_headers,
        json={
            "legal_name": "Atlas BTP Planning Test SA",
            "trade_name": "Atlas BTP",
            "partner_type": "CUSTOMER",
            "phone": "+212 5 22 11 22 33",
            "email": "contact@atlasbtp-test.ma",
        },
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.json()["id"]

    # 2. Create a quote with items
    now = datetime.now(timezone.utc)
    quote_res = client.post(
        "/api/v1/quotes",
        headers=auth_headers,
        json={
            "customer_id": cust_id,
            "quote_date": now.isoformat(),
            "valid_until": (now + timedelta(days=15)).isoformat(),
            "notes": "Devis test pour synchronisation planning",
            "items": [
                {
                    "product_id": prod_id,
                    "quantity": 1.0,
                    "unit_price_ht": 1200.0,
                    "tax_rate": 20.0,
                    "discount_rate": 0.0,
                }
            ],
        },
    )
    assert quote_res.status_code == 201
    quote_id = quote_res.json()["id"]
    quote_ref = quote_res.json()["reference"]

    # 3. Synchronize ERP
    sync_res = client.post("/api/v1/planning/sync", headers=auth_headers)
    assert sync_res.status_code == 200
    sync_data = sync_res.json()
    assert sync_data["created_count"] >= 1

    # 4. Check that event was generated and linked to quote
    events_res = client.get(f"/api/v1/planning/events?search={quote_ref}", headers=auth_headers)
    assert events_res.status_code == 200
    events = events_res.json()
    assert len(events) >= 1
    quote_event = events[0]
    assert quote_event["is_automatic"] is True
    assert quote_event["source_type"] == "quote"
    assert quote_event["source_id"] == quote_id
    assert quote_event["source_ref"] == quote_ref
    assert quote_event["event_rule_code"] == "COMMERCIAL_QUOTE_FOLLOWUP"

    # 5. Accept the quote and verify sync updates event to COMPLETED without duplicate
    accept_res = client.post(f"/api/v1/quotes/{quote_id}/accept", headers=auth_headers)
    assert accept_res.status_code == 200

    sync_res2 = client.post("/api/v1/planning/sync", headers=auth_headers)
    assert sync_res2.status_code == 200

    events_res2 = client.get(f"/api/v1/planning/events?search={quote_ref}", headers=auth_headers)
    assert events_res2.status_code == 200
    events2 = events_res2.json()
    assert len(events2) == 1  # STRICT IDEMPOTENCE: NO DUPLICATE!
    assert events2[0]["status"] == "COMPLETED"


def test_planning_check_reminders(client, auth_headers):
    # Reminders dispatcher
    res = client.post("/api/v1/planning/check-reminders", headers=auth_headers)
    assert res.status_code == 200
    assert "dispatched_count" in res.json()
