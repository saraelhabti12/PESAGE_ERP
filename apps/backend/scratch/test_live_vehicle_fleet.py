import httpx
import sys

from app.core.config import settings

BASE_URL = "http://127.0.0.1:8000"

def run_live_qa():
    client = httpx.Client(base_url=BASE_URL, timeout=15.0)

    print("--- 1. Authenticating as Admin ---")
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    
    if login_res.status_code != 200:
        print(f"Failed to log in: {login_res.status_code} {login_res.text}")
        return False
    
    token = login_res.json().get("access_token")
    client.headers.update({"Authorization": f"Bearer {token}"})
    print("Logged in successfully.")

    print("\n--- 2. Fetching Vehicles List ---")
    v_res = client.get("/api/v1/vehicles")
    assert v_res.status_code == 200
    vehicles = v_res.json()
    print(f"Total vehicles: {len(vehicles)}")

    # Pick or create a test vehicle
    target_v = None
    for v in vehicles:
        if v.get("registration_number") == "QA-LIVE-2026":
            target_v = v
            break
    
    if not target_v:
        print("Creating dedicated test vehicle QA-LIVE-2026...")
        c_res = client.post(
            "/api/v1/vehicles",
            json={
                "registration_number": "QA-LIVE-2026",
                "brand": "Renault",
                "model": "Master III",
                "vehicle_type": "Utilitaire grand volume",
                "mileage": 120000,
                "fuel_type": "Diesel",
                "fuel_capacity": 80,
                "status": "ACTIVE"
            }
        )
        assert c_res.status_code == 201, f"Failed: {c_res.text}"
        target_v = c_res.json()
    
    v_id = target_v["id"]
    print(f"Working on vehicle #{v_id} ({target_v['brand']} {target_v['model']} - {target_v['registration_number']})")

    print("\n--- 3. Testing Odometer Recording & Validation ---")
    current_km = target_v["current_mileage"]
    new_km = current_km + 1500
    odo_res = client.post(
        f"/api/v1/vehicles/{v_id}/odometer",
        json={
            "vehicle_id": v_id,
            "odometer_km": new_km,
            "reading_date": "2026-10-16T10:00:00Z",
            "source": "MANUAL",
            "notes": "Relevé hebdomadaire tournée Casablanca"
        }
    )
    assert odo_res.status_code == 201, f"Failed: {odo_res.text}"
    print(f"Odometer reading recorded: {new_km} km")

    # Verify vehicle mileage updated
    v_refresh = client.get(f"/api/v1/vehicles/{v_id}").json()
    assert v_refresh["current_mileage"] == new_km
    print(f"Vehicle current_mileage refreshed: {v_refresh['current_mileage']} km")

    # Verify lower reading without correction is rejected
    lower_res = client.post(
        f"/api/v1/vehicles/{v_id}/odometer",
        json={
            "vehicle_id": v_id,
            "odometer_km": new_km - 500,
            "reading_date": "2026-10-16T11:00:00Z",
            "source": "MANUAL"
        }
    )
    assert lower_res.status_code in (400, 422), "Lower odometer reading must be rejected"
    print("Lower odometer reading without correction was properly rejected.")

    print("\n--- 4. Testing Preventive Maintenance Plan ---")
    cat_res = client.get("/api/v1/vehicles/maintenance-catalog")
    catalog = cat_res.json()
    vidange_cat = next((c for c in catalog if "VIDANGE" in c["code"]), catalog[0])
    
    # Check if plan already exists
    plans_res = client.get(f"/api/v1/vehicles/{v_id}/plans").json()
    vidange_plan = next((p for p in plans_res if p["catalog_id"] == vidange_cat["id"]), None)

    if not vidange_plan:
        plan_create = client.post(
            f"/api/v1/vehicles/{v_id}/plans",
            json={
                "vehicle_id": v_id,
                "catalog_id": vidange_cat["id"],
                "interval_km": 10000,
                "interval_months": 12,
                "alert_km": 1000,
                "alert_days": 30,
                "notes": "Règle préventive vidange synthèse"
            }
        )
        assert plan_create.status_code == 201, f"Failed: {plan_create.text}"
        vidange_plan = plan_create.json()
        print(f"Configured preventive rule for {vidange_cat['label']} (Interval: 10,000 km / 12 months)")
    else:
        print(f"Preventive rule already configured for {vidange_cat['label']}")

    # Check upcoming item
    up_res = client.get(f"/api/v1/vehicles/{v_id}/upcoming").json()
    up_item = next(u for u in up_res if u["catalog_id"] == vidange_cat["id"])
    print(f"Upcoming deadline for {up_item['catalog_label']}: Status={up_item['alert_status_label']}, Next due km={up_item['next_due_odometer']}, Remaining km={up_item['remaining_km']}")

    print("\n--- 5. Testing Manual Parts & Maintenance Operation Recording ---")
    op_km = new_km + 200
    op_res = client.post(
        f"/api/v1/vehicles/{v_id}/operations",
        json={
            "vehicle_id": v_id,
            "catalog_id": vidange_cat["id"],
            "operation_label": "Vidange complète & remplacement filtres",
            "operation_date": "2026-10-16T14:00:00Z",
            "odometer_km": op_km,
            "status": "COMPLETED",
            "garage_name": "Atelier Central Pesage",
            "technician_name": "Mustapha El Amrani",
            "invoice_reference": "FAC-2026-8841",
            "work_order_ref": "OT-2026-092",
            "work_performed": "Vidange huile 5W30, remplacement filtre huile, filtre à air et contrôle des niveaux",
            "labor_cost": 300.00,
            "other_cost": 40.00,
            "notes": "Véhicule en excellent état général.",
            "parts": [
                {
                    "designation": "Huile moteur 5W30 synthèse",
                    "unit": "Litre",
                    "quantity": 6.5,
                    "unit_price": 85.00,
                    "reference": "ELF-5W30",
                    "notes": "Norme RN0720"
                },
                {
                    "designation": "Filtre à huile",
                    "unit": "Pièce",
                    "quantity": 1,
                    "unit_price": 75.00,
                    "reference": "PUR-LS932",
                    "notes": "Joint torique remplacé"
                },
                {
                    "designation": "Filtre à air",
                    "unit": "Pièce",
                    "quantity": 1,
                    "unit_price": 120.00,
                    "reference": "PUR-A1420",
                    "notes": ""
                }
            ]
        }
    )
    assert op_res.status_code == 201, f"Failed: {op_res.text}"
    op_data = op_res.json()
    op_id = op_data["id"]
    print(f"Created operation #{op_id}: '{op_data['operation_label']}'")

    # Calculations verification
    # Parts total = 6.5 * 85 + 1 * 75 + 1 * 120 = 552.50 + 75 + 120 = 747.50
    # Grand total = 747.50 + 300 (MO) + 40 (Autre) = 1087.50
    expected_parts = 747.50
    expected_total = 1087.50
    print(f"Parts cost: {op_data['parts_cost']} (Expected: {expected_parts})")
    print(f"Total cost: {op_data['total_cost']} (Expected: {expected_total})")
    assert abs(op_data["parts_cost"] - expected_parts) < 0.01
    assert abs(op_data["total_cost"] - expected_total) < 0.01

    # Verify manual parts persistence with unit and notes
    assert len(op_data["parts"]) == 3
    p1 = next(p for p in op_data["parts"] if "Huile" in p["designation"])
    assert p1["unit"] == "Litre"
    assert p1["notes"] == "Norme RN0720"
    assert p1["quantity"] == 6.5
    print("Parts unit and notes successfully verified.")

    print("\n--- 6. Verifying Plan Advanced after Completed Operation ---")
    up_after = client.get(f"/api/v1/vehicles/{v_id}/upcoming").json()
    up_item_after = next(u for u in up_after if u["catalog_id"] == vidange_cat["id"])
    assert up_item_after["last_service_odometer"] == float(op_km)
    assert up_item_after["next_due_odometer"] == float(op_km + 10000)
    print(f"Plan advanced successfully: last_service={up_item_after['last_service_odometer']} km, next_due={up_item_after['next_due_odometer']} km, remaining={up_item_after['remaining_km']} km")

    print("\n--- 7. Testing Operation Update with Parts Replacement ---")
    update_res = client.put(
        f"/api/v1/vehicles/{v_id}/operations/{op_id}",
        json={
            "labor_cost": 350.00,
            "other_cost": 50.00,
            "parts": [
                {
                    "designation": "Huile moteur 5W30 synthèse",
                    "unit": "Litre",
                    "quantity": 7.0,
                    "unit_price": 85.00,
                    "reference": "ELF-5W30",
                    "notes": "Norme RN0720"
                },
                {
                    "designation": "Filtre à huile",
                    "unit": "Pièce",
                    "quantity": 1,
                    "unit_price": 75.00,
                    "reference": "PUR-LS932"
                }
            ]
        }
    )
    assert update_res.status_code == 200, f"Failed: {update_res.text}"
    op_updated = update_res.json()
    # New parts = 7.0 * 85 + 75 = 595 + 75 = 670.00
    # New total = 670 + 350 + 50 = 1070.00
    assert abs(op_updated["parts_cost"] - 670.00) < 0.01
    assert abs(op_updated["total_cost"] - 1070.00) < 0.01
    assert len(op_updated["parts"]) == 2
    print(f"Operation #{op_id} updated: new parts_cost={op_updated['parts_cost']}, new total={op_updated['total_cost']}")

    print("\n--- 8. Testing Fuel Log Creation & Persistence ---")
    fuel_res = client.post(
        "/api/v1/vehicles/fuel-logs",
        json={
            "vehicle_id": v_id,
            "date": "2026-10-16T16:00:00Z",
            "quantity_liters": 72.5,
            "price_per_liter": 13.80,
            "mileage": op_km + 150,
            "station_name": "Afriquia Autoroute Rabat-Casa",
            "notes": "Ticket N° 458921 - Carte Carburant"
        }
    )
    assert fuel_res.status_code == 201, f"Failed: {fuel_res.text}"
    fuel_data = fuel_res.json()
    liters_val = fuel_data.get('quantity_liters') or fuel_data.get('liters')
    print(f"Fuel log created: {liters_val} L @ {fuel_data['price_per_liter']} DH/L = {fuel_data['total_cost']} DH")

    # Fetch vehicle fuel logs
    v_fuel = client.get(f"/api/v1/vehicles/fuel-logs?vehicle_id={v_id}").json()
    assert any(f["id"] == fuel_data["id"] for f in v_fuel)
    print(f"Vehicle #{v_id} fuel history confirmed: {len(v_fuel)} log(s) retrieved.")

    print("\n--- 9. Testing Vehicle-Specific Filtering ---")
    # All operations for this vehicle
    v_ops = client.get(f"/api/v1/vehicles/{v_id}/operations").json()
    for op in v_ops:
        assert op["vehicle_id"] == v_id, "History contains mixed vehicles!"
    print(f"Confirmed operations filter: all {len(v_ops)} operations strictly belong to vehicle #{v_id}.")

    print("\n=======================================================")
    print("ALL LIVE QA VALIDATION TESTS PASSED SUCCESSFULLY!")
    print("=======================================================")
    return True

if __name__ == "__main__":
    success = run_live_qa()
    sys.exit(0 if success else 1)
