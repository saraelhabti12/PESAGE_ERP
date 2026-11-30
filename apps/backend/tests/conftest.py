import os
import sys
from pathlib import Path

# Add app parent directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Enforce isolated test database for all pytest runs to guarantee production/client DB safety
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", "postgresql://erp_user:erp_password@localhost:5432/erp_test_db")

# PESAGE Licensing R2: this legacy suite exercises the business modules with licensing enforcement OFF.
# Licensing itself is covered by tests/test_licensing_*.py. To run this whole suite WITH enforcement ON
# (a valid license must already be installed in the test database), set ERP_TESTS_WITH_LICENSING=1.
if os.getenv("ERP_TESTS_WITH_LICENSING") != "1":
    os.environ["LICENSING_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.core.config import settings
from app.db.database import SessionLocal, engine
from app.main import app
from app.core.bootstrap import bootstrap_system

# Strict Safety Assertion: Tests must NEVER run against production or non-test databases
assert "test" in str(engine.url).lower(), f"CRITICAL DATA SAFETY ERROR: Tests must run against an isolated test database, but detected: {engine.url}"



@pytest.fixture(autouse=True)
def db_clean_and_bootstrap():
    """Ensure clean test environment before each test while keeping system roles and Admin."""
    db = SessionLocal()
    try:
        # Delete planning events
        db.execute(text("DELETE FROM planning_events;"))

        # Delete notification data and audit logs
        db.execute(text("DELETE FROM notifications;"))
        db.execute(text("DELETE FROM audit_logs;"))

        # Delete maintenance module tables
        db.execute(text("DELETE FROM intervention_tasks;"))
        db.execute(text("DELETE FROM intervention_parts;"))
        db.execute(text("DELETE FROM interventions;"))
        db.execute(text("DELETE FROM intervention_requests;"))
        db.execute(text("DELETE FROM contract_equipments;"))
        db.execute(text("DELETE FROM maintenance_contracts;"))
        db.execute(text("DELETE FROM equipments;"))

        # Delete new finalization modules data
        db.execute(text("DELETE FROM credit_note_items;"))
        db.execute(text("DELETE FROM credit_notes;"))

        # Delete new fleet maintenance data (order matters for FK constraints)
        db.execute(text("DELETE FROM vehicle_maintenance_parts;"))
        db.execute(text("DELETE FROM vehicle_maintenance_operations;"))
        db.execute(text("DELETE FROM vehicle_maintenance_plans;"))
        db.execute(text("DELETE FROM vehicle_maintenance_catalog;"))
        db.execute(text("DELETE FROM odometer_readings;"))
        db.execute(text("DELETE FROM fuel_logs;"))
        db.execute(text("DELETE FROM vehicle_maintenances;"))
        db.execute(text("DELETE FROM vehicles;"))
        db.execute(text("DELETE FROM expenses;"))
        db.execute(text("DELETE FROM recurring_expenses;"))
        db.execute(text("DELETE FROM employees;"))

        # Delete commercial cycle tables
        db.execute(text("DELETE FROM payments;"))
        db.execute(text("DELETE FROM invoice_items;"))
        db.execute(text("DELETE FROM invoices;"))
        db.execute(text("DELETE FROM delivery_note_items;"))
        db.execute(text("DELETE FROM delivery_notes;"))
        db.execute(text("DELETE FROM sale_items;"))
        db.execute(text("DELETE FROM sales;"))
        db.execute(text("DELETE FROM quote_items;"))
        db.execute(text("DELETE FROM quotes;"))

        # Delete purchase data
        db.execute(text("DELETE FROM purchase_receipt_items;"))
        db.execute(text("DELETE FROM purchase_receipts;"))
        db.execute(text("DELETE FROM purchase_order_items;"))
        db.execute(text("DELETE FROM purchase_orders;"))

        # Delete partner data
        db.execute(text("DELETE FROM partner_contacts;"))
        db.execute(text("DELETE FROM partner_addresses;"))
        db.execute(text("DELETE FROM business_partners;"))

        # Delete stock data
        db.execute(text("DELETE FROM inventory_items;"))
        db.execute(text("DELETE FROM inventory_sessions;"))
        db.execute(text("DELETE FROM stock_reservations;"))
        db.execute(text("DELETE FROM stock_movements;"))
        db.execute(text("DELETE FROM stock_balances;"))
        db.execute(text("DELETE FROM warehouses;"))

        # Delete catalog data
        db.execute(text("DELETE FROM products;"))
        db.execute(text("DELETE FROM categories;"))
        db.execute(text("DELETE FROM product_types;"))
        db.execute(text("DELETE FROM brands;"))
        db.execute(text("DELETE FROM units;"))
        
        # Delete non-admin test users and their sessions
        db.execute(
            text("DELETE FROM user_sessions WHERE user_id IN (SELECT id FROM users WHERE email != :admin_email);"),
            {"admin_email": settings.ADMIN_EMAIL},
        )
        db.execute(
            text("DELETE FROM user_roles WHERE user_id IN (SELECT id FROM users WHERE email != :admin_email);"),
            {"admin_email": settings.ADMIN_EMAIL},
        )
        db.execute(
            text("DELETE FROM users WHERE email != :admin_email;"),
            {"admin_email": settings.ADMIN_EMAIL},
        )
        db.commit()
    finally:
        db.close()

    # Re-run bootstrap idempotently to ensure admin user and all RBAC permissions exist
    bootstrap_system()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def admin_token_headers(client: TestClient):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert res.status_code == 200, f"Admin login failed: {res.text}"
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

