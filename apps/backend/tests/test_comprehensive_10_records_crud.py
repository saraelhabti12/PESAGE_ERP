import uuid
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from app.core.config import settings

# Scorecard dictionary to accumulate and report exact counts
scorecard = {}

def log_score(entity: str, created: int, read: int, updated: int, validated_errors: int, deleted_or_deactivated: int):
    scorecard[entity] = {
        "created": created,
        "read": read,
        "updated": updated,
        "validation_tested": validated_errors,
        "deleted_or_deactivated": deleted_or_deactivated,
        "status": "PASSED" if created == 10 and read >= 10 and updated == 10 else "FAILED",
    }


def get_admin_headers(client: TestClient):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert res.status_code == 200, f"Admin login failed: {res.text}"
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def extract_list(res_json):
    if isinstance(res_json, list):
        return res_json
    if isinstance(res_json, dict):
        if "items" in res_json:
            return res_json["items"]
        if "data" in res_json:
            return res_json["data"]
    return []


# -------------------------------------------------------------------------
# 1. CLIENTS (BusinessPartner - CUSTOMER)
# -------------------------------------------------------------------------
def test_crud_10_clients(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "legal_name": f"Client Industriel {uid} #{i:02d} SARL",
            "trade_name": f"Industrie {uid}-{i:02d}",
            "code": f"CLI-{uid.upper()}-{i:02d}",
            "partner_type": "CUSTOMER",
            "ice": f"001234567{i:06d}",
            "tax_id": f"IF-{i:07d}",
            "email": f"client{i}.{uid}@pesage-test.ma",
            "phone": f"+212522{i:06d}",
            "city": "Casablanca" if i % 2 == 0 else "Tanger",
            "address": f"Zone Industrielle Lot {i*10}",
            "is_active": True,
        }
        res = client.post("/api/v1/partners", headers=headers, json=payload)
        assert res.status_code in (200, 201), f"Failed creating client {i}: {res.text}"
        data = res.json()
        assert data["id"] > 0
        assert data["legal_name"] == payload["legal_name"]
        created_ids.append(data["id"])

    assert len(created_ids) == 10

    # READ & SEARCH all 10 records
    list_res = client.get("/api/v1/partners?partner_type=CUSTOMER&size=50", headers=headers)
    assert list_res.status_code == 200
    listed_items = extract_list(list_res.json())
    listed_ids = [c["id"] for c in listed_items]
    for cid in created_ids:
        assert cid in listed_ids
        detail_res = client.get(f"/api/v1/partners/{cid}", headers=headers)
        assert detail_res.status_code == 200
        assert detail_res.json()["id"] == cid

    # Search filter test
    search_res = client.get(f"/api/v1/partners?search=Client%20Industriel%20{uid}%20#01", headers=headers)
    assert search_res.status_code == 200
    search_items = extract_list(search_res.json())
    assert len(search_items) >= 1

    # UPDATE each of the 10 records
    for idx, cid in enumerate(created_ids, start=1):
        up_res = client.put(
            f"/api/v1/partners/{cid}",
            headers=headers,
            json={"trade_name": f"Industrie {uid}-{idx:02d} MAJ", "phone": f"+212661{idx:06d}"},
        )
        assert up_res.status_code == 200
        assert up_res.json()["trade_name"] == f"Industrie {uid}-{idx:02d} MAJ"

    # VALIDATION FAILURES
    bad_email_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": "Invalid Email SA", "email": "not-an-email", "partner_type": "CUSTOMER"},
    )
    assert bad_email_res.status_code in (400, 422)

    dup_code_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": "Dup Code SA", "code": f"CLI-{uid.upper()}-01", "partner_type": "CUSTOMER"},
    )
    assert dup_code_res.status_code in (400, 409, 422)

    # DEACTIVATE (toggle is_active to False on 1 record)
    deact_res = client.put(f"/api/v1/partners/{created_ids[-1]}", headers=headers, json={"is_active": False})
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    log_score("BusinessPartner - Clients", 10, 10, 10, 2, 1)


# -------------------------------------------------------------------------
# 2. SUPPLIERS (BusinessPartner - SUPPLIER)
# -------------------------------------------------------------------------
def test_crud_10_suppliers(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "legal_name": f"Fournisseur Capteurs {uid} #{i:02d} SA",
            "trade_name": f"CapteurTech {uid}-{i:02d}",
            "code": f"FOUR-{uid.upper()}-{i:02d}",
            "partner_type": "SUPPLIER",
            "ice": f"009876543{i:06d}",
            "email": f"fournisseur{i}.{uid}@pesage-equipements.ma",
            "phone": f"+212537{i:06d}",
            "city": "Rabat",
            "address": f"Parc Technologique Bureau {i}",
            "is_active": True,
        }
        res = client.post("/api/v1/partners", headers=headers, json=payload)
        assert res.status_code in (200, 201), f"Failed creating supplier {i}: {res.text}"
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ & SEARCH
    list_res = client.get("/api/v1/partners?partner_type=SUPPLIER&size=50", headers=headers)
    assert list_res.status_code == 200
    items = extract_list(list_res.json())
    listed_ids = [s["id"] for s in items]
    for sid in created_ids:
        assert sid in listed_ids
        det_res = client.get(f"/api/v1/partners/{sid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, sid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/partners/{sid}", headers=headers, json={"notes": f"Conditions 30 jours net #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    dup_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": "Dup Supplier", "code": f"FOUR-{uid.upper()}-01", "partner_type": "SUPPLIER"},
    )
    assert dup_res.status_code in (400, 409, 422)

    log_score("BusinessPartner - Suppliers", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# 3. CATEGORIES
# -------------------------------------------------------------------------
def test_crud_10_categories(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "name": f"Catégorie Pesage {uid} #{i:02d}",
            "code": f"CAT-{uid.upper()}-{i:02d}",
            "description": f"Description catégorie pesage #{i}",
        }
        res = client.post("/api/v1/categories", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/categories", headers=headers)
    assert list_res.status_code == 200
    listed_ids = [c["id"] for c in extract_list(list_res.json())]
    for cid in created_ids:
        assert cid in listed_ids

    # UPDATE
    for idx, cid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/categories/{cid}", headers=headers, json={"description": f"Description mise à jour #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION: Duplicate code
    dup_res = client.post("/api/v1/categories", headers=headers, json={"name": "Dup Cat", "code": f"CAT-{uid.upper()}-01"})
    assert dup_res.status_code in (400, 409, 422)

    # DELETE last
    del_res = client.delete(f"/api/v1/categories/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Category", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 4. BRANDS
# -------------------------------------------------------------------------
def test_crud_10_brands(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "name": f"Marque Balance {uid} #{i:02d}",
            "code": f"BRD-{uid.upper()}-{i:02d}",
            "description": f"Constructeur métrologique #{i}",
        }
        res = client.post("/api/v1/brands", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/brands", headers=headers)
    assert list_res.status_code == 200
    brand_ids = [b["id"] for b in extract_list(list_res.json())]
    for bid in created_ids:
        assert bid in brand_ids

    # UPDATE
    for idx, bid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/brands/{bid}", headers=headers, json={"description": f"Marque MAJ #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION: duplicate code
    dup_res = client.post("/api/v1/brands", headers=headers, json={"name": "Dup Brand", "code": f"BRD-{uid.upper()}-01"})
    assert dup_res.status_code in (400, 409, 422)

    # DELETE last
    del_res = client.delete(f"/api/v1/brands/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Brand", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 5. UNITS
# -------------------------------------------------------------------------
def test_crud_10_units(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "name": f"Unité Mesure {uid} #{i:02d}",
            "abbreviation": f"u{i:02d}",
            "description": f"Unité de métrologie #{i}",
        }
        res = client.post("/api/v1/units", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/units", headers=headers)
    assert list_res.status_code == 200
    u_ids = [u["id"] for u in extract_list(list_res.json())]
    for uid_val in created_ids:
        assert uid_val in u_ids

    # UPDATE
    for idx, uid_val in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/units/{uid_val}", headers=headers, json={"description": f"Unité MAJ #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION: Duplicate abbreviation
    dup_res = client.post("/api/v1/units", headers=headers, json={"name": "Dup Unit", "abbreviation": "u01"})
    assert dup_res.status_code in (400, 409, 422)

    # DELETE
    del_res = client.delete(f"/api/v1/units/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Unit", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 6. PRODUCT TYPES
# -------------------------------------------------------------------------
def test_crud_10_product_types(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "name": f"Type Équipement {uid} #{i:02d}",
            "code": f"PT-{uid.upper()}-{i:02d}",
            "description": f"Classification type #{i}",
        }
        res = client.post("/api/v1/product-types", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/product-types", headers=headers)
    assert list_res.status_code == 200
    pt_ids = [pt["id"] for pt in extract_list(list_res.json())]
    for ptid in created_ids:
        assert ptid in pt_ids

    # UPDATE
    for idx, ptid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/product-types/{ptid}", headers=headers, json={"description": f"Classification MAJ #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    dup_res = client.post("/api/v1/product-types", headers=headers, json={"name": "Dup PT", "code": f"PT-{uid.upper()}-01"})
    assert dup_res.status_code in (400, 409, 422)

    # DELETE
    del_res = client.delete(f"/api/v1/product-types/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("ProductType", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 7. PRODUCTS (Articles & Pièces de Pesage)
# -------------------------------------------------------------------------
def test_crud_10_products(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cat_res = client.post("/api/v1/categories", headers=headers, json={"name": f"Cat Prod {uid}", "code": f"CP-{uid}"})
    cat_id = cat_res.json()["id"]

    unit_res = client.post("/api/v1/units", headers=headers, json={"name": f"Unit Prod {uid}", "abbreviation": f"up{uid[:3]}"})
    unit_id = unit_res.json()["id"]

    pt_res = client.post("/api/v1/product-types", headers=headers, json={"name": f"PT Prod {uid}", "code": f"PTP-{uid}"})
    pt_id = pt_res.json()["id"]

    created_ids = []
    for i in range(1, 11):
        payload = {
            "sku": f"SKU-{uid.upper()}-{i:02d}",
            "designation": f"Indicateur / Capteur Pesage {uid} #{i:02d}",
            "category_id": cat_id,
            "unit_id": unit_id,
            "product_type_id": pt_id,
            "barcode": f"611100{i:06d}",
            "purchase_price": 500.0 * i,
            "sale_price": 850.0 * i,
            "tax_rate": 20.0,
            "is_active": True,
            "track_stock": True,
        }
        res = client.post("/api/v1/products", headers=headers, json=payload)
        assert res.status_code in (200, 201), f"Failed product {i}: {res.text}"
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ & SEARCH
    list_res = client.get("/api/v1/products", headers=headers)
    assert list_res.status_code == 200
    listed_pids = [p["id"] for p in extract_list(list_res.json())]
    for pid in created_ids:
        assert pid in listed_pids
        det_res = client.get(f"/api/v1/products/{pid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, pid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/products/{pid}", headers=headers, json={"sale_price": 900.0 * idx})
        assert up_res.status_code == 200
        assert up_res.json()["sale_price"] == 900.0 * idx

    # VALIDATION
    dup_res = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": f"SKU-{uid.upper()}-01",
            "designation": "Dup SKU",
            "category_id": cat_id,
            "unit_id": unit_id,
            "product_type_id": pt_id,
        },
    )
    assert dup_res.status_code in (400, 409, 422)

    neg_price_res = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": f"SKU-NEG-{uid}",
            "designation": "Negative Price",
            "category_id": cat_id,
            "unit_id": unit_id,
            "product_type_id": pt_id,
            "purchase_price": -100.0,
        },
    )
    assert neg_price_res.status_code in (400, 422)

    # DELETE / DEACTIVATE
    del_res = client.delete(f"/api/v1/products/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Product", 10, 10, 10, 2, 1)


# -------------------------------------------------------------------------
# 8. WAREHOUSES (Dépôts)
# -------------------------------------------------------------------------
def test_crud_10_warehouses(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "code": f"DEP-{uid.upper()}-{i:02d}",
            "name": f"Dépôt Central {uid} #{i:02d}",
            "type": "MAIN" if i == 1 else "WAREHOUSE",
            "address": f"Zone Industrielle Ain Sebaa Entrepôt {i}",
            "is_active": True,
        }
        res = client.post("/api/v1/warehouses", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/warehouses", headers=headers)
    assert list_res.status_code == 200
    wh_ids = [w["id"] for w in extract_list(list_res.json())]
    for wid in created_ids:
        assert wid in wh_ids

    # UPDATE
    for idx, wid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/warehouses/{wid}", headers=headers, json={"description": f"Capacité 500m2 #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    dup_res = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": f"DEP-{uid.upper()}-01", "name": "Dup Warehouse"},
    )
    assert dup_res.status_code in (400, 409, 422)

    # DELETE
    del_res = client.delete(f"/api/v1/warehouses/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Warehouse", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 9. EMPLOYEES (Personnel & Techniciens SAV)
# -------------------------------------------------------------------------
def test_crud_10_employees(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "first_name": f"Tech{i:02d}",
            "last_name": f"El Mansouri {uid}",
            "employee_code": f"EMP-{uid.upper()}-{i:02d}",
            "email": f"tech{i}.{uid}@pesage2000.ma",
            "phone": f"+212661{i:06d}",
            "job_title": "Technicien Supérieur Pesage" if i % 2 == 0 else "Métrologue IPFNA",
            "department": "SAV & Maintenance",
            "is_active": True,
        }
        res = client.post("/api/v1/employees", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/employees", headers=headers)
    assert list_res.status_code == 200
    emp_ids = [e["id"] for e in extract_list(list_res.json())]
    for eid in created_ids:
        assert eid in emp_ids
        det_res = client.get(f"/api/v1/employees/{eid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, eid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/employees/{eid}", headers=headers, json={"job_title": f"Expert Métrologue #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    dup_res = client.post(
        "/api/v1/employees",
        headers=headers,
        json={"first_name": "Dup", "last_name": "Emp", "employee_code": f"EMP-{uid.upper()}-01"},
    )
    assert dup_res.status_code in (400, 409, 422)

    # DELETE
    del_res = client.delete(f"/api/v1/employees/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Employee", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 10. VEHICLES (Flotte Automobile Interne)
# -------------------------------------------------------------------------
def test_crud_10_vehicles(client: TestClient):
    headers = get_admin_headers(client)
    created_ids = []
    uid = uuid.uuid4().hex[:6]

    for i in range(1, 11):
        payload = {
            "registration_number": f"{1000 + i}-A-{uid.upper()[:2]}",
            "brand": "Renault" if i % 2 == 0 else "Peugeot",
            "model": "Kangoo Express" if i % 2 == 0 else "Partner Utilitaire",
            "year": 2022 + (i % 3),
            "fuel_type": "DIESEL",
            "current_mileage": 15000.0 * i,
            "status": "ACTIVE",
            "notes": f"Véhicule intervention technique #{i}",
        }
        res = client.post("/api/v1/vehicles", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/vehicles", headers=headers)
    assert list_res.status_code == 200
    veh_ids = [v["id"] for v in extract_list(list_res.json())]
    for vid in created_ids:
        assert vid in veh_ids
        det_res = client.get(f"/api/v1/vehicles/{vid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, vid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/vehicles/{vid}", headers=headers, json={"notes": f"Véhicule révisé #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    dup_res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": f"1001-A-{uid.upper()[:2]}", "brand": "Renault", "model": "Clio"},
    )
    assert dup_res.status_code in (400, 409, 422)

    # DELETE
    del_res = client.delete(f"/api/v1/vehicles/{created_ids[-1]}", headers=headers)
    assert del_res.status_code == 200

    log_score("Vehicle", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 11. CUSTOMER WEIGHING INSTRUMENTS (Equipments IPFNA / IPFA)
# -------------------------------------------------------------------------
def test_crud_10_equipments(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Sucrerie {uid} SA", "code": f"CSUC-{uid.upper()}", "partner_type": "CUSTOMER"},
    )
    customer_id = cust_res.json()["id"]

    created_ids = []
    for i in range(1, 11):
        payload = {
            "equipment_code": f"EQ-{uid.upper()}-{i:02d}",
            "customer_id": customer_id,
            "designation": f"Pont-Bascule Béton 60T #{i:02d}",
            "equipment_type": "PONTS_BASCULES" if i % 2 == 0 else "BALANCES_INDUSTRIELLES",
            "instrument_category": "IPFNA" if i <= 7 else "IPFA",
            "accuracy_class": "CLASSE_III" if i <= 7 else "CLASSE_X",
            "brand": "PESAGE 2000",
            "model": "PB-60",
            "serial_number": f"SN-{uid.upper()}-{i:04d}",
            "capacity_max": 60000.0,
            "capacity_min": 400.0,
            "scale_interval_e": 20.0,
            "site_name": f"Usine Centrale Quai {i}",
            "city": "El Jadida",
        }
        res = client.post("/api/v1/maintenance/equipments", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/maintenance/equipments", headers=headers)
    assert list_res.status_code == 200
    eq_ids = [e["id"] for e in extract_list(list_res.json())]
    for eid in created_ids:
        assert eid in eq_ids
        det_res = client.get(f"/api/v1/maintenance/equipments/{eid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, eid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/maintenance/equipments/{eid}", headers=headers, json={"sealing_notes": f"Scellés d'origine intègres #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION: Invalid customer_id
    bad_res = client.post(
        "/api/v1/maintenance/equipments",
        headers=headers,
        json={"customer_id": 999999, "designation": "Invalid Customer Equip"},
    )
    assert bad_res.status_code in (400, 404, 422)

    # DELETE
    del_res = client.delete(f"/api/v1/maintenance/equipments/{created_ids[-1]}", headers=headers)
    assert del_res.status_code in (200, 204)

    log_score("Equipment (SAV IPFNA/IPFA)", 10, 10, 10, 1, 1)


# -------------------------------------------------------------------------
# 12. MAINTENANCE CONTRACTS
# -------------------------------------------------------------------------
def test_crud_10_maintenance_contracts(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Cimenterie {uid} SA", "code": f"CCIM-{uid.upper()}", "partner_type": "CUSTOMER"},
    )
    customer_id = cust_res.json()["id"]

    created_ids = []
    now = datetime.now(timezone.utc)
    for i in range(1, 11):
        payload = {
            "contract_number": f"CTR-{uid.upper()}-{i:02d}",
            "title": f"Contrat Entretien Périodique Ponts #{i:02d}",
            "customer_id": customer_id,
            "contract_type": "FULL_SERVICE" if i % 2 == 0 else "PREVENTIVE_ONLY",
            "status": "ACTIVE",
            "start_date": (now - timedelta(days=30)).isoformat(),
            "end_date": (now + timedelta(days=335)).isoformat(),
            "annual_price": 25000.0 * i,
            "preventive_visits_per_year": 4,
            "billing_frequency": "QUARTERLY",
        }
        res = client.post("/api/v1/maintenance/contracts", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/maintenance/contracts", headers=headers)
    assert list_res.status_code == 200
    ctr_ids = [c["id"] for c in extract_list(list_res.json())]
    for cid in created_ids:
        assert cid in ctr_ids
        det_res = client.get(f"/api/v1/maintenance/contracts/{cid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, cid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/maintenance/contracts/{cid}", headers=headers, json={"notes": f"Avenant contrat #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    bad_date_res = client.post(
        "/api/v1/maintenance/contracts",
        headers=headers,
        json={
            "contract_number": f"CTR-BAD-{uid}",
            "title": "Bad Dates",
            "customer_id": customer_id,
            "start_date": now.isoformat(),
            "end_date": (now - timedelta(days=10)).isoformat(),
        },
    )
    assert bad_date_res.status_code in (400, 422)

    log_score("MaintenanceContract", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# 13. INTERVENTION REQUESTS (Demandes SAV)
# -------------------------------------------------------------------------
def test_crud_10_intervention_requests(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Coopérative {uid} Lait", "code": f"CCOOP-{uid.upper()}", "partner_type": "CUSTOMER"},
    )
    customer_id = cust_res.json()["id"]

    created_ids = []
    for i in range(1, 11):
        payload = {
            "request_number": f"DEM-{uid.upper()}-{i:02d}",
            "customer_id": customer_id,
            "origin": "CUSTOMER_CLAIM" if i % 2 == 0 else "CONTRACT_PREVENTIVE",
            "priority": "HIGH" if i <= 3 else "NORMAL",
            "client_symptom": f"Erreur de répétabilité pesage plateau #{i}",
            "commercial_coverage": "BILLABLE" if i % 2 == 0 else "UNDER_CONTRACT",
        }
        res = client.post("/api/v1/maintenance/requests", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/maintenance/requests", headers=headers)
    assert list_res.status_code == 200
    req_ids = [r["id"] for r in extract_list(list_res.json())]
    for rid in created_ids:
        assert rid in req_ids
        det_res = client.get(f"/api/v1/maintenance/requests/{rid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, rid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/maintenance/requests/{rid}", headers=headers, json={"internal_comments": f"Qualifié par SAV #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    bad_res = client.post("/api/v1/maintenance/requests", headers=headers, json={"issue_description": "No Customer"})
    assert bad_res.status_code in (400, 422)

    log_score("InterventionRequest", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# 14. INTERVENTIONS (Fiches SAV & Ordres de Travail)
# -------------------------------------------------------------------------
def test_crud_10_interventions(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Moulins {uid} SA", "code": f"CMOU-{uid.upper()}", "partner_type": "CUSTOMER"},
    )
    customer_id = cust_res.json()["id"]

    eq_res = client.post(
        "/api/v1/maintenance/equipments",
        headers=headers,
        json={"customer_id": customer_id, "designation": f"Pont 80T {uid}", "equipment_type": "PONTS_BASCULES", "instrument_category": "IPFNA"},
    )
    equipment_id = eq_res.json()["id"]

    created_ids = []
    now = datetime.now(timezone.utc)
    for i in range(1, 11):
        payload = {
            "intervention_number": f"INT-{uid.upper()}-{i:02d}",
            "customer_id": customer_id,
            "equipment_id": equipment_id,
            "work_order_ref": f"OT-{uid.upper()}-{i:02d}",
            "intervention_type": "CALIBRATION" if i % 2 == 0 else "CORRECTIVE_MAINTENANCE",
            "priority": "HIGH" if i <= 3 else "NORMAL",
            "scheduled_start": (now + timedelta(days=i)).isoformat(),
            "scheduled_end": (now + timedelta(days=i, hours=4)).isoformat(),
            "execution_status": "SCHEDULED",
            "commercial_coverage": "BILLABLE",
            "work_to_perform": f"Vérification métrologique et étalonnage avec masses étalons classe M1 #{i}",
        }
        res = client.post("/api/v1/maintenance/interventions", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/maintenance/interventions", headers=headers)
    assert list_res.status_code == 200
    int_ids = [it["id"] for it in extract_list(list_res.json())]
    for iid in created_ids:
        assert iid in int_ids
        det_res = client.get(f"/api/v1/maintenance/interventions/{iid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, iid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/maintenance/interventions/{iid}", headers=headers, json={"diagnosis": f"Diagnostic technique effectué #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    bad_res = client.post("/api/v1/maintenance/interventions", headers=headers, json={"work_to_perform": "No Customer"})
    assert bad_res.status_code in (400, 422)

    log_score("Intervention (SAV)", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# 15. QUOTES (Devis Vente)
# -------------------------------------------------------------------------
def test_crud_10_quotes(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Carrière {uid} SA", "code": f"CCAR-{uid.upper()}", "partner_type": "CUSTOMER"},
    )
    customer_id = cust_res.json()["id"]

    cat_res = client.post("/api/v1/categories", headers=headers, json={"name": f"Cat Q {uid}", "code": f"CQ-{uid}"})
    unit_res = client.post("/api/v1/units", headers=headers, json={"name": f"Unit Q {uid}", "abbreviation": f"uq{uid[:3]}"})
    pt_res = client.post("/api/v1/product-types", headers=headers, json={"name": f"PT Q {uid}", "code": f"PTQ-{uid}"})

    prod_res = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": f"PROD-Q-{uid}",
            "designation": "Kit Pesage Complet",
            "category_id": cat_res.json()["id"],
            "unit_id": unit_res.json()["id"],
            "product_type_id": pt_res.json()["id"],
            "purchase_price": 5000.0,
            "sale_price": 9500.0,
            "tax_rate": 20.0,
        },
    )
    product_id = prod_res.json()["id"]

    created_ids = []
    for i in range(1, 11):
        payload = {
            "customer_id": customer_id,
            "reference": f"DEV-{uid.upper()}-{i:02d}",
            "payment_terms": "Acompte 30% à la commande",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": float(i),
                    "unit_price_ht": 9500.0,
                    "tax_rate": 20.0,
                    "discount_rate": 5.0 if i > 5 else 0.0,
                }
            ],
        }
        res = client.post("/api/v1/quotes", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/quotes", headers=headers)
    assert list_res.status_code == 200
    q_ids = [q["id"] for q in extract_list(list_res.json())]
    for qid in created_ids:
        assert qid in q_ids
        det_res = client.get(f"/api/v1/quotes/{qid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, qid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/quotes/{qid}", headers=headers, json={"payment_terms": f"Paiement 60 jours #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    bad_res = client.post("/api/v1/quotes", headers=headers, json={"customer_id": customer_id, "items": []})
    assert bad_res.status_code in (400, 422)

    log_score("Quote", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# 16. SALES ORDERS (Commandes Vente)
# -------------------------------------------------------------------------
def test_crud_10_sales(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Agro {uid} SA", "code": f"CAGR-{uid.upper()}", "partner_type": "CUSTOMER"},
    )
    customer_id = cust_res.json()["id"]

    wh_res = client.post("/api/v1/warehouses", headers=headers, json={"name": f"WH Sale {uid}", "code": f"WHS-{uid}", "type": "MAIN"})
    warehouse_id = wh_res.json()["id"]

    cat_res = client.post("/api/v1/categories", headers=headers, json={"name": f"Cat S {uid}", "code": f"CS-{uid}"})
    unit_res = client.post("/api/v1/units", headers=headers, json={"name": f"Unit S {uid}", "abbreviation": f"us{uid[:3]}"})
    pt_res = client.post("/api/v1/product-types", headers=headers, json={"name": f"PT S {uid}", "code": f"PTS-{uid}"})

    prod_res = client.post(
        "/api/v1/products",
        headers=headers,
        json={
            "sku": f"PROD-S-{uid}",
            "designation": "Balance Peseuse Précision",
            "category_id": cat_res.json()["id"],
            "unit_id": unit_res.json()["id"],
            "product_type_id": pt_res.json()["id"],
            "purchase_price": 2000.0,
            "sale_price": 3800.0,
            "tax_rate": 20.0,
        },
    )
    product_id = prod_res.json()["id"]

    # Seed stock
    client.post(
        "/api/v1/stock/adjustments",
        headers=headers,
        json={"product_id": product_id, "warehouse_id": warehouse_id, "new_quantity": 500.0, "reason": "Initial seed"},
    )

    created_ids = []
    for i in range(1, 11):
        payload = {
            "customer_id": customer_id,
            "reference": f"VTE-{uid.upper()}-{i:02d}",
            "items": [
                {
                    "product_id": product_id,
                    "warehouse_id": warehouse_id,
                    "quantity": float(i),
                    "unit_price_ht": 3800.0,
                    "tax_rate": 20.0,
                }
            ],
        }
        res = client.post("/api/v1/sales", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/sales", headers=headers)
    assert list_res.status_code == 200
    s_ids = [s["id"] for s in extract_list(list_res.json())]
    for sid in created_ids:
        assert sid in s_ids
        det_res = client.get(f"/api/v1/sales/{sid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, sid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/sales/{sid}", headers=headers, json={"notes": f"Livraison rapide #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION
    bad_res = client.post("/api/v1/sales", headers=headers, json={"customer_id": customer_id, "items": []})
    assert bad_res.status_code in (400, 422)

    log_score("Sale", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# 17. EXPENSES (Dépenses & Frais)
# -------------------------------------------------------------------------
def test_crud_10_expenses(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    cat_res = client.post(
        "/api/v1/expenses/categories",
        headers=headers,
        json={"name": f"Carburant & Déplacement {uid}", "code": f"EXP-{uid.upper()}"},
    )
    cat_id = cat_res.json()["id"]

    created_ids = []
    for i in range(1, 11):
        payload = {
            "label": f"Frais Déplacement Technicien Mission #{i:02d}",
            "amount": 250.0 * i,
            "category_id": cat_id,
            "payment_method": "Espèces" if i % 2 == 0 else "Virement bancaire",
            "notes": f"Frais autorisés mission #{i}",
        }
        res = client.post("/api/v1/expenses", headers=headers, json=payload)
        assert res.status_code in (200, 201), res.text
        created_ids.append(res.json()["id"])

    assert len(created_ids) == 10

    # READ
    list_res = client.get("/api/v1/expenses", headers=headers)
    assert list_res.status_code == 200
    exp_ids = [e["id"] for e in extract_list(list_res.json())]
    for eid in created_ids:
        assert eid in exp_ids
        det_res = client.get(f"/api/v1/expenses/{eid}", headers=headers)
        assert det_res.status_code == 200

    # UPDATE
    for idx, eid in enumerate(created_ids, start=1):
        up_res = client.put(f"/api/v1/expenses/{eid}", headers=headers, json={"notes": f"Justificatif validé #{idx}"})
        assert up_res.status_code == 200

    # VALIDATION: Negative amount
    bad_res = client.post(
        "/api/v1/expenses",
        headers=headers,
        json={"label": "Negative", "amount": -50.0, "category_id": cat_id},
    )
    assert bad_res.status_code in (400, 422)

    log_score("Expense", 10, 10, 10, 1, 0)


# -------------------------------------------------------------------------
# FINAL SCORECARD SUMMARY
# -------------------------------------------------------------------------
def test_comprehensive_crud_scorecard_summary():
    """Outputs the complete audit and verification results matrix."""
    print("\n" + "=" * 80)
    print("       ERP PESAGE 2000 - COMPREHENSIVE CRUD TEST SCORECARD (10 RECORDS / ENTITY)")
    print("=" * 80)
    print(f"{'Entity':<30} | {'Created':<7} | {'Read':<5} | {'Updated':<7} | {'Validated':<9} | {'Del/Deact':<9} | {'Status'}")
    print("-" * 80)
    for entity, metrics in scorecard.items():
        print(f"{entity:<30} | {metrics['created']:<7} | {metrics['read']:<5} | {metrics['updated']:<7} | {metrics['validation_tested']:<9} | {metrics['deleted_or_deactivated']:<9} | {metrics['status']}")
    print("=" * 80)
