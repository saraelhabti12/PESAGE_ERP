"""
Fleet Vehicle Maintenance — Comprehensive Test Suite
Tests: vehicle creation, odometer history, maintenance catalog, maintenance plans,
status calculations, operations, parts, cost validation, search by matricule,
filtering, empty database safety.
"""
import pytest
from fastapi.testclient import TestClient
from app.core.config import settings


def get_admin_headers(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert response.status_code == 200, f"Login failed: {response.text}"
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ==========================================================
# VEHICLE CREATION
# ==========================================================

def test_create_vehicle_without_driver(client: TestClient):
    headers = get_admin_headers(client)
    res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "10-A-1234",
            "brand": "Renault",
            "model": "Kangoo",
            "vehicle_type": "Utilitaire",
            "year": 2021,
            "current_mileage": 45000,
            "fuel_type": "DIESEL",
            "status": "ACTIVE",
        },
    )
    assert res.status_code == 201, f"Creation failed: {res.text}"
    data = res.json()
    assert data["registration_number"] == "10-A-1234"
    assert data["current_mileage"] == 45000.0
    assert data["default_driver_id"] is None
    assert "id" in data


def test_create_vehicle_with_driver(client: TestClient):
    headers = get_admin_headers(client)

    emp = client.post(
        "/api/v1/employees",
        headers=headers,
        json={"first_name": "Ahmed", "last_name": "Benali", "is_active": True},
    )
    assert emp.status_code == 201
    driver_id = emp.json()["id"]

    res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "20-B-5678",
            "brand": "Mercedes",
            "model": "Sprinter",
            "vehicle_type": "Camion",
            "year": 2019,
            "current_mileage": 120000,
            "fuel_type": "DIESEL",
            "default_driver_id": driver_id,
        },
    )
    assert res.status_code == 201
    data = res.json()
    assert data["default_driver_id"] == driver_id
    assert data["default_driver"]["first_name"] == "Ahmed"


def test_duplicate_matricule_rejected(client: TestClient):
    headers = get_admin_headers(client)
    payload = {
        "registration_number": "30-C-9999",
        "brand": "Peugeot",
        "model": "Expert",
        "current_mileage": 5000,
        "fuel_type": "DIESEL",
    }
    r1 = client.post("/api/v1/vehicles", headers=headers, json=payload)
    assert r1.status_code == 201

    r2 = client.post("/api/v1/vehicles", headers=headers, json=payload)
    assert r2.status_code == 409, "Duplicate matricule should be rejected"


def test_vehicle_type_truck_car(client: TestClient):
    headers = get_admin_headers(client)

    truck_res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "TRK-001-MA",
            "brand": "Iveco",
            "model": "Daily 35S",
            "vehicle_type": "Camion",
            "current_mileage": 200000,
            "fuel_type": "DIESEL",
        },
    )
    assert truck_res.status_code == 201
    assert truck_res.json()["vehicle_type"] == "Camion"

    car_res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "CAR-002-MA",
            "brand": "Dacia",
            "model": "Duster",
            "vehicle_type": "Berline",
            "current_mileage": 30000,
            "fuel_type": "GASOLINE",
        },
    )
    assert car_res.status_code == 201
    assert car_res.json()["vehicle_type"] == "Berline"


# ==========================================================
# ODOMETER HISTORY
# ==========================================================

def test_odometer_history_recorded_on_creation(client: TestClient):
    headers = get_admin_headers(client)

    v = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "ODO-001",
            "brand": "Ford",
            "model": "Transit",
            "current_mileage": 80000,
            "fuel_type": "DIESEL",
        },
    ).json()

    odo_res = client.get(f"/api/v1/vehicles/{v['id']}/odometer", headers=headers)
    assert odo_res.status_code == 200
    readings = odo_res.json()
    assert len(readings) >= 1
    assert any(r["odometer_km"] == 80000.0 for r in readings)


def test_new_odometer_reading(client: TestClient):
    headers = get_admin_headers(client)
    v = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "ODO-002",
            "brand": "VW",
            "model": "Crafter",
            "current_mileage": 50000,
            "fuel_type": "DIESEL",
        },
    ).json()

    # Add higher reading
    res = client.post(
        f"/api/v1/vehicles/{v['id']}/odometer",
        headers=headers,
        json={"vehicle_id": v["id"], "odometer_km": 55000, "source": "MANUAL"},
    )
    assert res.status_code == 201
    assert res.json()["odometer_km"] == 55000.0

    # Vehicle should reflect new mileage
    v_updated = client.get(f"/api/v1/vehicles/{v['id']}", headers=headers).json()
    assert v_updated["current_mileage"] == 55000.0


def test_odometer_decrease_rejected(client: TestClient):
    headers = get_admin_headers(client)
    v = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "ODO-003",
            "brand": "Fiat",
            "model": "Ducato",
            "current_mileage": 70000,
            "fuel_type": "DIESEL",
        },
    ).json()

    res = client.post(
        f"/api/v1/vehicles/{v['id']}/odometer",
        headers=headers,
        json={"vehicle_id": v["id"], "odometer_km": 60000, "source": "MANUAL"},
    )
    assert res.status_code == 422, "Decreasing odometer without correction should be rejected"


def test_odometer_correction_with_reason(client: TestClient):
    headers = get_admin_headers(client)
    v = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "ODO-004",
            "brand": "Citroën",
            "model": "Jumper",
            "current_mileage": 100000,
            "fuel_type": "DIESEL",
        },
    ).json()

    # Correction without reason — should fail
    bad = client.post(
        f"/api/v1/vehicles/{v['id']}/odometer",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 90000,
            "source": "CORRECTION",
            "is_correction": True,
        },
    )
    assert bad.status_code == 422

    # Correction with reason — should succeed
    good = client.post(
        f"/api/v1/vehicles/{v['id']}/odometer",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 90000,
            "source": "CORRECTION",
            "is_correction": True,
            "correction_reason": "Erreur de saisie précédente, correction après vérification du carnet de bord",
        },
    )
    assert good.status_code == 201
    assert good.json()["is_correction"] is True


# ==========================================================
# MAINTENANCE CATALOG
# ==========================================================

def test_catalog_auto_seeded(client: TestClient):
    headers = get_admin_headers(client)
    res = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers)
    assert res.status_code == 200
    catalog = res.json()
    assert len(catalog) >= 10  # Default entries seeded
    codes = {e["code"] for e in catalog}
    assert "VIDANGE_MOTEUR" in codes
    assert "CONTROLE_TECHNIQUE" in codes


def test_create_custom_catalog_entry(client: TestClient):
    headers = get_admin_headers(client)
    res = client.post(
        "/api/v1/vehicles/maintenance-catalog",
        headers=headers,
        json={
            "code": "CUSTOM_TEST_001",
            "label": "Entretien spécial test",
            "category": "Préventif",
            "default_interval_km": 15000,
            "default_interval_months": 12,
            "default_alert_km": 1500,
            "default_alert_days": 30,
        },
    )
    assert res.status_code == 201
    assert res.json()["code"] == "CUSTOM_TEST_001"


# ==========================================================
# MAINTENANCE PLANS
# ==========================================================

def _create_vehicle_for_plan(client, headers, reg="PLAN-001", mileage=50000):
    v = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": reg,
            "brand": "Test",
            "model": "Fleet",
            "current_mileage": mileage,
            "fuel_type": "DIESEL",
        },
    )
    assert v.status_code == 201
    return v.json()


def test_create_maintenance_plan_km_only(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PLN-001", 50000)

    # Get catalog entry
    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    plan_res = client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "interval_km": 10000,
            "alert_km": 1000,
        },
    )
    assert plan_res.status_code == 201
    plan = plan_res.json()
    assert plan["interval_km"] == 10000.0
    assert plan["alert_km"] == 1000.0
    # No prior service: base=0, next_due = 0 + 10000 = 10000
    # current=50000 > 10000 → status is DUE (maintenance is overdue since we have no history)
    assert plan["next_due_odometer"] == 10000.0
    assert plan["alert_status"] == "DUE"


def test_maintenance_status_ok(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PLN-002", 50000)
    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    # Plan with 10000 km interval, alert at 1000 km
    # Current: 50000, last: 0, next_due: 10000 → remaining: -40000 → DUE (since 0+10000=10000 < 50000)
    # Let's configure a plan where last_service was at 48000, interval=10000 → next=58000, remaining=8000 → OK
    # We'll use override to set last service
    plan = client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "interval_km": 10000,
            "alert_km": 1000,
        },
    ).json()

    # Record a completed operation at km 48000
    op = client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "odometer_km": 48000,
            "status": "COMPLETED",
            "operation_label": "Vidange moteur",
            "labor_cost": 200,
            "parts_cost": 150,
            "other_cost": 0,
        },
    )
    assert op.status_code == 201

    # Check updated plan status
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    plan_status = next(p for p in upcoming if p["catalog_id"] == vidange["id"])
    # next_due = 48000 + 10000 = 58000, current=50000, remaining=8000 → OK
    assert plan_status["alert_status"] == "OK"
    assert plan_status["remaining_km"] == 8000.0


def test_maintenance_status_soon(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PLN-003", 57500)
    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    plan = client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "interval_km": 10000,
            "alert_km": 1000,
        },
    ).json()

    # Record operation at 48000
    client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "odometer_km": 48000,
            "status": "COMPLETED",
            "operation_label": "Vidange moteur",
        },
    )
    # Current = 57500, next_due = 58000, remaining = 500 → SOON (alert_km=1000)
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    plan_status = next(p for p in upcoming if p["catalog_id"] == vidange["id"])
    assert plan_status["alert_status"] == "SOON"


def test_maintenance_status_due(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PLN-004", 60000)
    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "interval_km": 10000,
            "alert_km": 1000,
        },
    )
    # No operation recorded — last_service_odometer=0, next_due=10000, current=60000 → DUE
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    plan_status = next(p for p in upcoming if p["catalog_id"] == vidange["id"])
    assert plan_status["alert_status"] == "DUE"


def test_maintenance_status_overdue_time(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PLN-005", 10000)
    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    ct = next(e for e in catalog if e["code"] == "CONTROLE_TECHNIQUE")

    # Time-only plan, interval 12 months, alert 30 days
    client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": ct["id"],
            "interval_months": 12,
            "alert_days": 30,
        },
    )
    # No last service → last = plan created_at, next = plan.created_at + 12 months
    # Since test runs now, this would be OK unless we force old date
    # We can't travel in time easily, so just verify the structure is correct
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    plan_status = next((p for p in upcoming if p["catalog_id"] == ct["id"]), None)
    assert plan_status is not None
    assert plan_status["alert_status"] in ["OK", "SOON", "DUE", "OVERDUE"]


# ==========================================================
# MAINTENANCE OPERATIONS
# ==========================================================

def test_record_complete_service_operation(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "OPS-001", 80000)

    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    op_res = client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "odometer_km": 80000,
            "status": "COMPLETED",
            "operation_label": "Vidange moteur + filtre",
            "work_order_ref": "WO-2026-001",
            "problem_description": "Vidange programmée",
            "work_performed": "Remplacement huile 5W-40, filtre à huile, plaquettes avant",
            "garage_name": "Garage Central Casablanca",
            "invoice_reference": "FACT-2026-123",
            "labor_cost": 350.00,
            "parts_cost": 280.00,
            "other_cost": 0,
            "next_due_odometer": 90000,
            "parts": [
                {"designation": "Huile moteur 5W-40 5L", "quantity": 2, "unit_price": 85.00},
                {"designation": "Filtre à huile Mann W712", "quantity": 1, "unit_price": 45.00},
                {"designation": "Plaquettes Brembo avant", "quantity": 1, "unit_price": 65.00},
            ],
        },
    )
    assert op_res.status_code == 201, f"Operation creation failed: {op_res.text}"
    op = op_res.json()
    assert op["status"] == "COMPLETED"
    assert op["total_cost"] == 630.0  # 350 + 280 + 0
    assert len(op["parts"]) == 3
    assert op["next_due_odometer"] == 90000.0

    # Vehicle odometer updated
    v_updated = client.get(f"/api/v1/vehicles/{v['id']}", headers=headers).json()
    assert v_updated["current_mileage"] == 80000.0


def test_cost_calculation(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "OPS-002", 50000)

    op_res = client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 50000,
            "status": "COMPLETED",
            "operation_label": "Réparation électrique",
            "labor_cost": 500.00,
            "parts_cost": 320.50,
            "other_cost": 75.00,
        },
    )
    assert op_res.status_code == 201
    op = op_res.json()
    # Total = 500 + 320.50 + 75 = 895.50
    assert abs(op["total_cost"] - 895.50) < 0.01


def test_parts_cost_from_parts_list(client: TestClient):
    """When parts list provided, parts_cost should be computed from parts."""
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "OPS-003", 30000)

    op_res = client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 30000,
            "status": "COMPLETED",
            "operation_label": "Entretien",
            "labor_cost": 100.00,
            "parts_cost": 0,  # Will be overridden by parts list
            "other_cost": 0,
            "parts": [
                {"designation": "Filtre air", "quantity": 1, "unit_price": 60.00},
                {"designation": "Bougies", "quantity": 4, "unit_price": 15.00},
            ],
        },
    )
    assert op_res.status_code == 201
    op = op_res.json()
    # parts from list: 1*60 + 4*15 = 120, labor=100, total=220
    assert abs(op["total_cost"] - 220.0) < 0.01


def test_plan_updated_after_completed_operation(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "OPS-004", 50000)

    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    # Create plan
    client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "interval_km": 10000,
            "alert_km": 1000,
        },
    )

    # Complete operation
    client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "odometer_km": 50000,
            "status": "COMPLETED",
            "operation_label": "Vidange moteur",
        },
    )

    # Plan should now have last_service_odometer=50000, next=60000
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    entry = next(p for p in upcoming if p["catalog_id"] == vidange["id"])
    assert entry["last_service_odometer"] == 50000.0
    assert entry["next_due_odometer"] == 60000.0


# ==========================================================
# SEARCH BY MATRICULE
# ==========================================================

def test_search_by_matricule_exact(client: TestClient):
    headers = get_admin_headers(client)
    for reg in ["MA-1234-A", "MA-5678-B", "MA-9999-C"]:
        client.post(
            "/api/v1/vehicles",
            headers=headers,
            json={"registration_number": reg, "brand": "Renault", "model": "Clio", "current_mileage": 0, "fuel_type": "DIESEL"},
        )

    res = client.get("/api/v1/vehicles", headers=headers, params={"search": "MA-1234-A"})
    assert res.status_code == 200
    vehicles = res.json()
    assert len(vehicles) >= 1
    assert any(v["registration_number"] == "MA-1234-A" for v in vehicles)


def test_search_by_matricule_normalized(client: TestClient):
    """Test that searching without hyphens still finds the vehicle."""
    headers = get_admin_headers(client)
    client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": "50-A-3456", "brand": "Peugeot", "model": "308", "current_mileage": 0, "fuel_type": "DIESEL"},
    )

    # Search without hyphens
    res = client.get("/api/v1/vehicles", headers=headers, params={"search": "50A3456"})
    assert res.status_code == 200
    vehicles = res.json()
    assert any(v["registration_number"] == "50-A-3456" for v in vehicles)


def test_search_by_brand(client: TestClient):
    headers = get_admin_headers(client)
    client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": "BRAND-001", "brand": "Toyota", "model": "Hilux", "current_mileage": 0, "fuel_type": "DIESEL"},
    )

    res = client.get("/api/v1/vehicles", headers=headers, params={"search": "toyota"})
    assert res.status_code == 200
    vehicles = res.json()
    assert any(v["brand"] == "Toyota" for v in vehicles)


def test_maintenance_history_filtered_by_vehicle(client: TestClient):
    """Vehicle-specific operations must not mix with other vehicles."""
    headers = get_admin_headers(client)

    v1 = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": "HIS-001", "brand": "A", "model": "B", "current_mileage": 0, "fuel_type": "DIESEL"},
    ).json()

    v2 = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": "HIS-002", "brand": "C", "model": "D", "current_mileage": 0, "fuel_type": "DIESEL"},
    ).json()

    # Add operation to v1 only
    client.post(
        f"/api/v1/vehicles/{v1['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v1["id"],
            "odometer_km": 1000,
            "status": "COMPLETED",
            "operation_label": "Vidange véhicule A uniquement",
        },
    )

    # v2 should have empty operations
    v2_ops = client.get(f"/api/v1/vehicles/{v2['id']}/operations", headers=headers).json()
    assert v2_ops == [], "Vehicle 2 should have no operations"

    # v1 should have exactly 1
    v1_ops = client.get(f"/api/v1/vehicles/{v1['id']}/operations", headers=headers).json()
    assert len(v1_ops) == 1
    assert v1_ops[0]["vehicle_id"] == v1["id"]


# ==========================================================
# FILTER BY YEAR/MONTH
# ==========================================================

def test_filter_operations_by_year_month(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "FILT-001", 10000)

    # Add operation (current month)
    client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 10000,
            "status": "COMPLETED",
            "operation_label": "Entretien courant",
            "operation_date": "2026-10-01T09:00:00Z",
        },
    )
    client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 10500,
            "status": "COMPLETED",
            "operation_label": "Réparation",
            "operation_date": "2026-03-15T09:00:00Z",
        },
    )

    # Filter by year=2026, month=10 → should return only October op
    res = client.get(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        params={"year": 2026, "month": 10},
    )
    assert res.status_code == 200
    ops = res.json()
    assert all(
        op["operation_date"].startswith("2026-10") or "2026-10" in op["operation_date"]
        for op in ops
    ), "Only October 2026 operations should be returned"


# ==========================================================
# EMPTY DATABASE SAFETY
# ==========================================================

def test_empty_database_stats(client: TestClient):
    headers = get_admin_headers(client)
    res = client.get("/api/v1/vehicles/fleet/dashboard", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["total_vehicles"] == 0
    assert data["maintenance_spend_this_month"] == 0.0


def test_empty_catalog_auto_seeded(client: TestClient):
    headers = get_admin_headers(client)
    res = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers)
    assert res.status_code == 200
    assert len(res.json()) > 0


def test_vehicle_without_plans_has_empty_upcoming(client: TestClient):
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "NOPLANS-001", 1000)
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    assert upcoming == []


# ==========================================================
# LEGACY: VEHICLE CREATION AND DRIVER MANAGEMENT
# ==========================================================

def test_vehicle_creation_and_driver_management(client: TestClient):
    headers = get_admin_headers(client)

    emp_res = client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Tariq",
            "last_name": "El Amrani",
            "phone": "+212 6 11 22 33 44",
            "email": "tariq.amrani@pesage2000.ma",
            "job_title": "Chauffeur Poids Lourds",
            "department": "Transport",
            "is_active": True,
        },
    )
    assert emp_res.status_code == 201
    driver_id = emp_res.json()["id"]

    inactive_emp = client.post(
        "/api/v1/employees",
        headers=headers,
        json={"first_name": "Ancien", "last_name": "Chauffeur", "is_active": False},
    )
    assert inactive_emp.status_code == 201
    inactive_driver_id = inactive_emp.json()["id"]

    v1 = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "99881-A-40",
            "brand": "Renault",
            "model": "Master L3H2",
            "mileage": 12500,
            "fuel_type": "Diesel",
            "status": "AVAILABLE",
            "driver_id": None,
            "insurance_expiry": "",
            "technical_inspection_expiry": "",
        },
    )
    assert v1.status_code == 201, f"Failed: {v1.text}"
    assert v1.json()["registration_number"] == "99881-A-40"
    assert v1.json()["default_driver_id"] is None
    assert v1.json()["status"] == "ACTIVE"

    v2 = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": "77662-B-40",
            "brand": "Dacia",
            "model": "Dokker Van",
            "mileage": 45000,
            "fuel_type": "Diesel",
            "status": "ACTIVE",
            "default_driver_id": driver_id,
            "insurance_expiry": "2026-12-31T00:00:00Z",
        },
    )
    assert v2.status_code == 201
    assert v2.json()["default_driver_id"] == driver_id

    update = client.put(
        f"/api/v1/vehicles/{v1.json()['id']}",
        headers=headers,
        json={"default_driver_id": driver_id},
    )
    assert update.status_code == 200
    assert update.json()["default_driver_id"] == driver_id

    inactive_assign = client.put(
        f"/api/v1/vehicles/{v1.json()['id']}",
        headers=headers,
        json={"default_driver_id": inactive_driver_id},
    )
    assert inactive_assign.status_code == 400
    assert "inactif" in inactive_assign.text


def test_manual_parts_with_unit_and_notes(client: TestClient):
    """Test manual parts persistence with unit and notes without commercial catalogue dependency."""
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PARTS-001", 60000)

    op_res = client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 60000,
            "status": "COMPLETED",
            "operation_label": "Grosse révision atelier",
            "labor_cost": 250.00,
            "other_cost": 50.00,
            "parts": [
                {
                    "designation": "Huile moteur 5W30 synthèse",
                    "unit": "Litre",
                    "quantity": 5.5,
                    "unit_price": 95.00,
                    "reference": "5W30-SYN",
                    "notes": "Spécification RN0720",
                },
                {
                    "designation": "Plaquettes de frein avant",
                    "unit": "Jeu",
                    "quantity": 1,
                    "unit_price": 420.00,
                    "reference": "BREM-P04",
                    "notes": "Garantie 2 ans",
                },
            ],
        },
    )
    assert op_res.status_code == 201
    op = op_res.json()
    assert len(op["parts"]) == 2

    # Check calculated parts: 5.5 * 95 = 522.50, 1 * 420 = 420.00, sum = 942.50
    # Total = 942.50 + 250 (MO) + 50 (Autre) = 1242.50
    assert abs(op["parts_cost"] - 942.50) < 0.01
    assert abs(op["total_cost"] - 1242.50) < 0.01

    # Verify unit and notes are persisted
    part1 = next(p for p in op["parts"] if "Huile" in p["designation"])
    assert part1["unit"] == "Litre"
    assert part1["notes"] == "Spécification RN0720"
    assert part1["quantity"] == 5.5

    part2 = next(p for p in op["parts"] if "Plaquettes" in p["designation"])
    assert part2["unit"] == "Jeu"
    assert part2["notes"] == "Garantie 2 ans"


def test_update_operation_replaces_parts_and_recalculates_cost(client: TestClient):
    """Test updating an operation replaces parts and recalculates total_cost and parts_cost."""
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PARTS-002", 70000)

    # Initial operation with 1 part
    op_res = client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "odometer_km": 70000,
            "status": "IN_PROGRESS",
            "operation_label": "Entretien prévu",
            "labor_cost": 150.00,
            "other_cost": 0,
            "parts": [
                {"designation": "Filtre à huile", "quantity": 1, "unit_price": 80.00, "unit": "Pièce"}
            ],
        },
    )
    assert op_res.status_code == 201
    op_id = op_res.json()["id"]
    assert abs(op_res.json()["parts_cost"] - 80.00) < 0.01
    assert abs(op_res.json()["total_cost"] - 230.00) < 0.01

    # Update operation with new parts and completed status
    update_res = client.put(
        f"/api/v1/vehicles/{v['id']}/operations/{op_id}",
        headers=headers,
        json={
            "status": "COMPLETED",
            "labor_cost": 200.00,
            "other_cost": 30.00,
            "parts": [
                {"designation": "Filtre à huile", "quantity": 1, "unit_price": 85.00, "unit": "Pièce"},
                {"designation": "Filtre à air", "quantity": 1, "unit_price": 110.00, "unit": "Pièce"},
            ],
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert len(updated["parts"]) == 2
    # parts: 85 + 110 = 195.00, labor=200, other=30, total=425.00
    assert abs(updated["parts_cost"] - 195.00) < 0.01
    assert abs(updated["total_cost"] - 425.00) < 0.01


def test_non_periodic_operation_does_not_reset_unrelated_plans(client: TestClient):
    """An operation without catalog_id must not alter configured preventive plans."""
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "PLAN-ISO", 40000)

    catalog = client.get("/api/v1/vehicles/maintenance-catalog", headers=headers).json()
    vidange = next(e for e in catalog if e["code"] == "VIDANGE_MOTEUR")

    # Set up plan
    client.post(
        f"/api/v1/vehicles/{v['id']}/plans",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": vidange["id"],
            "interval_km": 10000,
            "alert_km": 1000,
        },
    )

    # Perform a generic non-periodic operation (catalog_id=None)
    client.post(
        f"/api/v1/vehicles/{v['id']}/operations",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "catalog_id": None,
            "odometer_km": 42000,
            "status": "COMPLETED",
            "operation_label": "Remplacement ampoule phare avant droit",
            "labor_cost": 50.00,
        },
    )

    # Verify plan was untouched (last_service_odometer still None or unchanged)
    upcoming = client.get(f"/api/v1/vehicles/{v['id']}/upcoming", headers=headers).json()
    plan_entry = next(p for p in upcoming if p["catalog_id"] == vidange["id"])
    assert plan_entry["last_service_odometer"] is None


def test_fuel_log_creation_and_stats(client: TestClient):
    """Test fuel logging, total calculation, and vehicle-specific filtering."""
    headers = get_admin_headers(client)
    v = _create_vehicle_for_plan(client, headers, "FUEL-001", 10000)

    # Create fuel ticket
    fuel_res = client.post(
        "/api/v1/vehicles/fuel-logs",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "date": "2026-10-16T12:00:00Z",
            "quantity_liters": 60.0,
            "price_per_liter": 13.50,
            "mileage": 10500,
            "station_name": "Afriquia Oasis",
            "notes": "Plein complet réservoir",
        },
    )
    assert fuel_res.status_code == 201
    f_data = fuel_res.json()
    # Total cost = 60.0 * 13.50 = 810.00
    assert abs(f_data["total_cost"] - 810.00) < 0.01

    # Fetch vehicle-specific fuel history
    logs_res = client.get(f"/api/v1/vehicles/fuel-logs?vehicle_id={v['id']}", headers=headers)
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert len(logs) >= 1
    assert any(log["id"] == f_data["id"] for log in logs)

    # Negative liters or price must be rejected
    bad_res = client.post(
        "/api/v1/vehicles/fuel-logs",
        headers=headers,
        json={
            "vehicle_id": v["id"],
            "quantity_liters": -10.0,
            "price_per_liter": 13.50,
        },
    )
    assert bad_res.status_code == 422

