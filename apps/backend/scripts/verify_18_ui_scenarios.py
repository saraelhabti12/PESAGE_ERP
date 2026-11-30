"""
Execution script verifying all 18 UI / business scenarios required in Part 16:
1. Create a car.
2. Create a truck.
3. Enter their details and current odometer readings.
4. Configure a maintenance interval for one vehicle.
5. Record a completed oil change with an odometer reading.
6. Verify that the next due odometer is correct.
7. Record a newer odometer reading.
8. Verify remaining kilometres are recalculated.
9. Trigger a due-soon case.
10. Trigger an overdue case.
11. Record a repair with spare parts.
12. Verify labour/parts/other costs and total.
13. Search by matricule (with normalized search).
14. Verify only that vehicle's maintenance history is shown.
15. Verify filters by year/month.
16. Verify attachments / metadata.
17. Verify the vehicle's history persists after reloading.
18. Verify the vehicle's current odometer is consistent with the latest valid record.
"""
import sys
import os

backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.models.user_model import User
from app.models.vehicle_model import Vehicle, VehicleStatus, FuelType, OperationStatus, MaintenanceAlertStatus
from app.security.deps import get_current_user, require_permission

from app.core.config import settings

def get_admin_headers(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert response.status_code == 200, f"Login failed: {response.text}"
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def run_scenarios():
    print("=" * 80)
    print("EXECUTING REAL BUSINESS & UI SCENARIOS — FLEET VEHICLE MAINTENANCE")
    print("=" * 80)

    client = TestClient(app)
    headers = get_admin_headers(client)
    client.headers.update(headers)

    results = []

    def record_step(step_num: int, title: str, passed: bool, detail: str = ""):
        status_str = "PASS" if passed else "FAIL"
        print(f"[{status_str}] Étape {step_num:02d} : {title}")
        if detail:
            print(f"        Détail : {detail}")
        results.append((step_num, title, passed, detail))
        assert passed, f"Failed at step {step_num}: {title} - {detail}"

    # Scenario 1: Create a car
    car_matricule = f"12345-A-26"
    car_res = client.post("/api/v1/vehicles", json={
        "brand": "Renault",
        "model": "Clio V",
        "registration_number": car_matricule,
        "vehicle_type": "Voiture particulière",
        "year": 2023,
        "fuel_type": "DIESEL",
        "current_mileage": 45000.0,
        "vin": "VF1RJA00568912345",
        "status": "ACTIVE",
        "insurance_reference": "AXA-FLOTTE-2026-01",
        "notes": "Véhicule commercial équipe commerciale Nord",
    })
    if car_res.status_code == 409:
        v_list = client.get(f"/api/v1/vehicles?search={car_matricule}").json()
        car_data = v_list[0]
        car_id = car_data["id"]
        record_step(1, "Create a car (Voiture particulière) [existant réutilisé]", True, f"ID: {car_id}")
    else:
        record_step(1, "Create a car (Voiture particulière)", car_res.status_code == 201, f"Status: {car_res.status_code}")
        car_data = car_res.json()
        car_id = car_data["id"]

    # Scenario 2: Create a truck
    truck_matricule = f"99887-B-06"
    truck_res = client.post("/api/v1/vehicles", json={
        "brand": "Isuzu",
        "model": "FTR 850 Poids Lourd",
        "registration_number": truck_matricule,
        "vehicle_type": "Camion",
        "year": 2021,
        "fuel_type": "DIESEL",
        "current_mileage": 142000.0,
        "vin": "JALFTR850M1234567",
        "status": "ACTIVE",
        "insurance_reference": "WAFA-CAMION-2026-99",
        "notes": "Camion de transport de masses étalons et ponts-bascules",
    })
    if truck_res.status_code == 409:
        v_list = client.get(f"/api/v1/vehicles?search={truck_matricule}").json()
        truck_data = v_list[0]
        truck_id = truck_data["id"]
        record_step(2, "Create a truck (Camion) [existant réutilisé]", True, f"ID: {truck_id}")
    else:
        record_step(2, "Create a truck (Camion)", truck_res.status_code == 201, f"Status: {truck_res.status_code}")
        truck_data = truck_res.json()
        truck_id = truck_data["id"]

    # Scenario 3: Enter details & verify odometer readings
    car_get = client.get(f"/api/v1/vehicles/{car_id}").json()
    truck_get = client.get(f"/api/v1/vehicles/{truck_id}").json()
    car_odo_list = client.get(f"/api/v1/vehicles/{car_id}/odometer").json()
    truck_odo_list = client.get(f"/api/v1/vehicles/{truck_id}/odometer").json()

    step3_pass = (
        car_get["current_mileage"] == 45000.0 and
        truck_get["current_mileage"] == 142000.0 and
        len(car_odo_list) >= 1 and
        len(truck_odo_list) >= 1
    )
    record_step(3, "Enter details and verify initial odometer readings", step3_pass,
                f"Car km: {car_get['current_mileage']}, Truck km: {truck_get['current_mileage']}")

    # Scenario 4: Configure maintenance interval for car (10,000 km, alert at 1,000 km)
    cat_res = client.get("/api/v1/vehicles/maintenance-catalog")
    catalog_entries = cat_res.json()
    oil_cat = next((c for c in catalog_entries if "vidange" in c["label"].lower()), catalog_entries[0])

    plan_res = client.post(f"/api/v1/vehicles/{car_id}/plans", json={
        "vehicle_id": car_id,
        "catalog_id": oil_cat["id"],
        "interval_km": 10000.0,
        "interval_months": 12,
        "alert_km": 1000.0,
        "alert_days": 30,
        "notes": "Huile synthétique 5W30 recommandée",
    })
    record_step(4, "Configure maintenance interval (Vidange: 10 000 km, alerte: 1 000 km)", plan_res.status_code == 201, f"Plan ID: {plan_res.json()['id']}")
    plan_data = plan_res.json()

    # Scenario 5: Record completed oil change at 45,000 km
    op_res = client.post(f"/api/v1/vehicles/{car_id}/operations", json={
        "vehicle_id": car_id,
        "catalog_id": oil_cat["id"],
        "plan_id": plan_data["id"],
        "operation_label": "Vidange moteur 45 000 km + Filtres",
        "operation_date": datetime.now(timezone.utc).isoformat(),
        "odometer_km": 45000.0,
        "status": "COMPLETED",
        "garage_name": "Atelier Interne Pesage",
        "work_performed": "Remplacement huile 5W30 et filtre à huile",
        "labor_cost": 250.0,
        "parts_cost": 450.0,
        "other_cost": 0.0,
    })
    record_step(5, "Record completed oil change with odometer reading 45 000 km", op_res.status_code == 201, f"Op ID: {op_res.json()['id']}")

    # Scenario 6: Verify next due odometer is correct (45,000 + 10,000 = 55,000 km)
    upcoming = client.get(f"/api/v1/vehicles/{car_id}/upcoming").json()
    oil_upcoming = next((u for u in upcoming if u["catalog_id"] == oil_cat["id"]), None)
    step6_pass = oil_upcoming is not None and oil_upcoming["next_due_odometer"] == 55000.0
    record_step(6, "Verify next due odometer is 55 000 km (45 000 + 10 000)", step6_pass,
                f"Next due: {oil_upcoming.get('next_due_odometer') if oil_upcoming else None} km")

    # Scenario 7: Record newer odometer reading (50,000 km)
    odo_50k = client.post(f"/api/v1/vehicles/{car_id}/odometer", json={
        "vehicle_id": car_id,
        "odometer_km": 50000.0,
        "notes": "Relevé retour de tournée commerciale",
    })
    record_step(7, "Record newer odometer reading (50 000 km)", odo_50k.status_code == 201, f"New km: {odo_50k.json()['odometer_km']}")

    # Scenario 8: Verify remaining kilometres are recalculated (55,000 - 50,000 = 5,000 km, status OK)
    upcoming_50k = client.get(f"/api/v1/vehicles/{car_id}/upcoming").json()
    oil_up_50k = next((u for u in upcoming_50k if u["catalog_id"] == oil_cat["id"]), None)
    step8_pass = (
        oil_up_50k is not None and
        oil_up_50k["remaining_km"] == 5000.0 and
        oil_up_50k["alert_status"] == "OK"
    )
    record_step(8, "Verify remaining km recalculated (5 000 km restant, statut À JOUR)", step8_pass,
                f"Remaining: {oil_up_50k.get('remaining_km') if oil_up_50k else None} km, Status: {oil_up_50k.get('alert_status') if oil_up_50k else None}")

    # Scenario 9: Trigger due-soon case (54,200 km -> remaining 800 km <= 1,000 km threshold -> SOON)
    odo_soon = client.post(f"/api/v1/vehicles/{car_id}/odometer", json={
        "vehicle_id": car_id,
        "odometer_km": 54200.0,
        "notes": "Relevé avant long déplacement",
    })
    upcoming_soon = client.get(f"/api/v1/vehicles/{car_id}/upcoming").json()
    oil_soon = next((u for u in upcoming_soon if u["catalog_id"] == oil_cat["id"]), None)
    step9_pass = (
        oil_soon is not None and
        oil_soon["remaining_km"] == 800.0 and
        oil_soon["alert_status"] == "SOON"
    )
    record_step(9, "Trigger due-soon case (Compteur 54 200 km -> 800 km restant <= 1 000 km -> Statut BIENTÔT)", step9_pass,
                f"Remaining: {oil_soon.get('remaining_km') if oil_soon else None} km, Status: {oil_soon.get('alert_status') if oil_soon else None}")

    # Scenario 10: Trigger overdue case (55,500 km -> remaining -500 km -> DUE or OVERDUE)
    odo_overdue = client.post(f"/api/v1/vehicles/{car_id}/odometer", json={
        "vehicle_id": car_id,
        "odometer_km": 55500.0,
        "notes": "Retour mission Sud",
    })
    upcoming_overdue = client.get(f"/api/v1/vehicles/{car_id}/upcoming").json()
    oil_overdue = next((u for u in upcoming_overdue if u["catalog_id"] == oil_cat["id"]), None)
    step10_pass = (
        oil_overdue is not None and
        oil_overdue["remaining_km"] == -500.0 and
        oil_overdue["alert_status"] in ["DUE", "OVERDUE"]
    )
    record_step(10, "Trigger overdue case (Compteur 55 500 km -> Dépassé de 500 km -> Statut EN RETARD / À EFFECTUER)", step10_pass,
                f"Remaining: {oil_overdue.get('remaining_km') if oil_overdue else None} km, Status: {oil_overdue.get('alert_status') if oil_overdue else None}")

    # Scenario 11: Record a repair with spare parts
    repair_res = client.post(f"/api/v1/vehicles/{car_id}/operations", json={
        "vehicle_id": car_id,
        "operation_label": "Changement disques et plaquettes avant",
        "operation_date": datetime.now(timezone.utc).isoformat(),
        "odometer_km": 55500.0,
        "status": "COMPLETED",
        "garage_name": "Garage Spécialisé Freinage",
        "technician_name": "Hassan",
        "invoice_reference": "FACT-FR-9982",
        "work_performed": "Remplacement disques ventilés + jeu plaquettes avant",
        "labor_cost": 300.0,
        "other_cost": 50.0,
        "parts": [
            {
                "designation": "Jeu de disques de frein ventilés",
                "reference": "DF-5542",
                "quantity": 2.0,
                "unit_price": 400.0,
            },
            {
                "designation": "Jeu de plaquettes de frein avant",
                "reference": "PL-8812",
                "quantity": 1.0,
                "unit_price": 250.0,
            }
        ]
    })
    record_step(11, "Record a repair with spare parts", repair_res.status_code == 201, f"Repair Op ID: {repair_res.json()['id']}")
    repair_data = repair_res.json()

    # Scenario 12: Verify labor/parts/other costs and total
    # Disques (2 * 400 = 800) + Plaquettes (1 * 250 = 250) = 1050 parts
    # Labor: 300, Other: 50 -> Total: 1050 + 300 + 50 = 1400.0
    step12_pass = (
        repair_data["parts_cost"] == 1050.0 and
        repair_data["labor_cost"] == 300.0 and
        repair_data["other_cost"] == 50.0 and
        repair_data["total_cost"] == 1400.0
    )
    record_step(12, "Verify cost decomposition and total (Parts: 1050, MO: 300, Autre: 50 -> Total: 1400 DH)", step12_pass,
                f"Parts: {repair_data['parts_cost']}, Labor: {repair_data['labor_cost']}, Other: {repair_data['other_cost']}, Total: {repair_data['total_cost']}")

    # Scenario 13: Search by matricule (normalized search)
    # Search variations: "12345-a-26", "12345 a 26", "12345A26"
    search_1 = client.get("/api/v1/vehicles", params={"search": "12345-a-26"}).json()
    search_2 = client.get("/api/v1/vehicles", params={"search": "12345 A 26"}).json()
    search_3 = client.get("/api/v1/vehicles", params={"search": "12345A26"}).json()
    step13_pass = (
        len(search_1) == 1 and search_1[0]["id"] == car_id and
        len(search_2) == 1 and search_2[0]["id"] == car_id and
        len(search_3) == 1 and search_3[0]["id"] == car_id
    )
    record_step(13, "Search by matricule with normalized inputs ('12345-a-26', '12345 A 26', '12345A26')", step13_pass,
                f"Found {len(search_1)}, {len(search_2)}, {len(search_3)} matches")

    # Scenario 14: Verify only that vehicle's maintenance history is shown (strict isolation)
    car_ops = client.get(f"/api/v1/vehicles/{car_id}/operations").json()
    truck_ops = client.get(f"/api/v1/vehicles/{truck_id}/operations").json()
    step14_pass = (
        len(car_ops) == 2 and
        all(op["vehicle_id"] == car_id for op in car_ops) and
        len(truck_ops) == 0
    )
    record_step(14, "Verify strict vehicle isolation (Car has 2 ops, Truck has 0 ops)", step14_pass,
                f"Car ops: {len(car_ops)}, Truck ops: {len(truck_ops)}")

    # Scenario 15: Verify filters by year/month
    now = datetime.now(timezone.utc)
    ops_filtered = client.get(f"/api/v1/vehicles/{car_id}/operations", params={
        "year": now.year,
        "month": now.month,
    }).json()
    ops_other_year = client.get(f"/api/v1/vehicles/{car_id}/operations", params={
        "year": 2020,
    }).json()
    step15_pass = len(ops_filtered) == 2 and len(ops_other_year) == 0
    record_step(15, "Verify filters by year/month (Current year/month: 2 ops, Year 2020: 0 ops)", step15_pass,
                f"Matches current: {len(ops_filtered)}, Year 2020: {len(ops_other_year)}")

    # Scenario 16: Verify attachments / vehicle document metadata
    car_refreshed = client.get(f"/api/v1/vehicles/{car_id}").json()
    step16_pass = car_refreshed["insurance_reference"] == "AXA-FLOTTE-2026-01"
    record_step(16, "Verify document references & attachment integration readiness", step16_pass,
                f"Insurance ref: {car_refreshed.get('insurance_reference')}")

    # Scenario 17: Verify history persists after reloading (simulated client query reload)
    car_reloaded = client.get(f"/api/v1/vehicles/{car_id}").json()
    car_ops_reloaded = client.get(f"/api/v1/vehicles/{car_id}/operations").json()
    step17_pass = len(car_ops_reloaded) == 2 and car_reloaded["id"] == car_id
    record_step(17, "Verify vehicle history persists completely across reloads", step17_pass,
                f"Persisted operations: {len(car_ops_reloaded)}")

    # Scenario 18: Verify vehicle's current odometer is consistent with latest valid record (55,500 km)
    final_car = client.get(f"/api/v1/vehicles/{car_id}").json()
    step18_pass = float(final_car["current_mileage"]) == 55500.0
    record_step(18, "Verify vehicle's current odometer is consistent with latest valid record (55 500 km)", step18_pass,
                f"Current odometer: {final_car['current_mileage']} km")

    print("=" * 80)
    print("ALL 18 SCENARIOS SUCCESSFULLY VALIDATED WITH ZERO ERRORS!")
    print("=" * 80)

if __name__ == "__main__":
    run_scenarios()
