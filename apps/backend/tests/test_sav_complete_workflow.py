import uuid
import pytest
from datetime import datetime, timedelta, timezone
from fastapi import status
from fastapi.testclient import TestClient

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.user_model import User
from app.models.role_model import Role
from app.security.passwords import hash_password


def get_admin_headers(client: TestClient):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert response.status_code == 200, f"Login failed: {response.text}"
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def get_regular_user_headers(client: TestClient):
    """Create or login a standard user without SAV admin/validator permissions"""
    uid = uuid.uuid4().hex[:6]
    reg_email = f"junior.{uid}@pesage2000.ma"
    reg_password = "Password123!"

    res_reg = client.post(
        "/api/v1/auth/register",
        json={"email": reg_email, "password": reg_password, "first_name": "Junior", "last_name": "Tech"},
    )
    assert res_reg.status_code in (200, 201), res_reg.text
    res = client.post("/api/v1/auth/login", json={"email": reg_email, "password": reg_password})
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# --------------------------------------------------------------------------
# SCENARIOS 1 to 6: REQUESTS, QUOTES, ORDERS & PLANNING
# --------------------------------------------------------------------------
def test_sav_scenarios_1_to_6_requests_quotes_orders_and_planning(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    # 1. Setup Customer
    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={
            "legal_name": f"Minoteries Maghreb {uid} SA",
            "trade_name": f"Minoteries {uid}",
            "partner_type": "CUSTOMER",
            "email": f"sav-{uid}@minoteries-maghreb.ma",
            "phone": "+212522001122",
            "city": "Mohammedia",
            "address": "Zone Portuaire",
        },
    )
    assert cust_res.status_code in (200, 201), cust_res.text
    customer_id = cust_res.json()["id"]

    # 2. Setup Technician
    tech_res = client.post(
        "/api/v1/employees",
        headers=headers,
        json={
            "first_name": "Yassine",
            "last_name": "Metrologue",
            "email": f"yassine.{uid}@pesage2000.ma",
            "phone": "+212661998877",
            "position": "Métrologue Habilité IPFNA",
            "is_active": True,
        },
    )
    assert tech_res.status_code in (200, 201), tech_res.text
    technician_id = tech_res.json()["id"]

    # 3. Setup Fleet Vehicle
    veh_res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={
            "registration_number": f"{uid[:4]}-D-26",
            "brand": "Renault",
            "model": "Master Fourgon Étalonnage",
            "mileage": 32000,
            "fuel_type": "Diesel",
            "status": "AVAILABLE",
        },
    )
    assert veh_res.status_code in (200, 201), veh_res.text
    vehicle_id = veh_res.json()["id"]

    # 4. Create Weighing Instrument (IPFNA)
    eq_res = client.post(
        "/api/v1/maintenance/equipments",
        headers=headers,
        json={
            "customer_id": customer_id,
            "designation": "Pont-Bascule Métallique 80T IPFNA",
            "equipment_type": "PONTS_BASCULES",
            "instrument_category": "IPFNA",
            "accuracy_class": "CLASSE_III",
            "brand": "Precia Molen",
            "model": "VS300-CS",
            "serial_number": f"SN-PM-80T-{uid}",
            "client_asset_number": f"PB-PORT-{uid[:3]}",
            "capacity_max": 80000.0,
            "capacity_min": 400.0,
            "scale_interval_e": 20.0,
            "scale_interval_d": 10.0,
            "model_approval_number": "LMDM-2023-PB-042",
            "sealing_notes": f"PLOMB-{uid}",
            "site_name": "Silo Principal Quai A",
            "site_address": "Port de Mohammedia",
            "city": "Mohammedia",
        },
    )
    assert eq_res.status_code == 201, eq_res.text
    equipment = eq_res.json()
    equipment_id = equipment["id"]
    assert equipment["instrument_category"] == "IPFNA"
    assert equipment["model_approval_number"] == "LMDM-2023-PB-042"

    # 5. Acceptance Test 1 & 2: Create Service Request & verify unique code DEM-YYYY-XXXX
    req_payload = {
        "customer_id": customer_id,
        "equipment_id": equipment_id,
        "site_location": "Silo Principal Quai A",
        "contact_name": "M. Bennani - Resp Maintenance",
        "contact_phone": "+212661002233",
        "intervention_type": "REPAIR",
        "urgency_level": "HIGH",
        "request_origin": "CUSTOMER_CLAIM",
        "client_symptom": "Dérive importante de zéro (+120kg) lors du pesage des camions de blé.",
        "problem_details": "Dépannage urgent suite à blocage du pont-bascule entrée usine.",
        "commercial_coverage": "BILLABLE",
    }
    req_res = client.post("/api/v1/maintenance/requests", headers=headers, json=req_payload)
    assert req_res.status_code == 201, req_res.text
    req_data = req_res.json()
    request_id = req_data["id"]
    assert req_data["request_number"].startswith("DEM-")
    assert req_data["commercial_coverage"] == "BILLABLE"
    assert req_data["is_authorized"] is False

    # Verify second request generates distinct code
    req_res2 = client.post("/api/v1/maintenance/requests", headers=headers, json=req_payload)
    assert req_res2.status_code == 201
    assert req_res2.json()["request_number"] != req_data["request_number"]

    # 6. Acceptance Test 3 & 4: Commercial qualification & quote rejection gating
    # Update request to REJECTED
    patch_rej = client.patch(
        f"/api/v1/maintenance/requests/{request_id}",
        headers=headers,
        json={
            "status": "REJECTED",
            "internal_comments": "Le client a refusé le devis initial DEVIS-2026-081 en raison du coût des capteurs.",
        },
    )
    assert patch_rej.status_code == 200
    assert patch_rej.json()["status"] == "REJECTED"

    # Attempt to convert to Work Order when request is rejected -> Must be rejected with 400!
    blocked_wo = client.post(
        f"/api/v1/maintenance/requests/{request_id}/convert-to-work-order",
        headers=headers,
    )
    assert blocked_wo.status_code == 400
    assert any(term in blocked_wo.text.lower() for term in ("refus", "rejet", "bloqu", "autoris"))

    # Client now negotiates and accepts with customer PO
    patch_acc = client.patch(
        f"/api/v1/maintenance/requests/{request_id}",
        headers=headers,
        json={
            "status": "QUALIFIED",
            "is_authorized": True,
            "customer_po_number": "BC-CLIENT-2026-MINOTERIE-99",
            "internal_comments": "Bon de commande reçu et vérifié par la comptabilité.",
        },
    )
    assert patch_acc.status_code == 200
    assert patch_acc.json()["is_authorized"] is True

    # 7. Acceptance Test 5: Convert authorized request to Work Order
    convert_res = client.post(
        f"/api/v1/maintenance/requests/{request_id}/convert-to-work-order",
        headers=headers,
    )
    assert convert_res.status_code == 201, convert_res.text
    intervention = convert_res.json()
    intervention_id = intervention["id"]
    assert intervention["work_order_code"].startswith("OT-")
    assert intervention["request_id"] == request_id
    assert intervention["administrative_status"] == "AUTHORIZED"
    assert intervention["execution_status"] == "UNSCHEDULED"

    # 8. Acceptance Test 6: Plan intervention with technician, fleet vehicle and dates
    now = datetime.now(timezone.utc)
    plan_payload = {
        "assigned_technician_id": technician_id,
        "vehicle_id": vehicle_id,
        "scheduled_start": (now + timedelta(days=1)).isoformat(),
        "scheduled_end": (now + timedelta(days=1, hours=6)).isoformat(),
        "instructions": "Départ dépôt à 07h00 avec masses étalons de 20T dans le Master Fourgon.",
    }
    plan_res = client.post(
        f"/api/v1/maintenance/{intervention_id}/plan",
        headers=headers,
        json=plan_payload,
    )
    assert plan_res.status_code == 200, plan_res.text
    planned = plan_res.json()
    assert planned["execution_status"] == "SCHEDULED"
    assert planned["assigned_technician_id"] == technician_id
    assert planned["vehicle_id"] == vehicle_id


# --------------------------------------------------------------------------
# SCENARIOS 7 to 13: EXECUTION, VALIDATION, CLOSURE & HISTORY
# --------------------------------------------------------------------------
def test_sav_scenarios_7_to_13_execution_validation_closure_and_history(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    # 1. Setup Customer & Equipment
    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Laiterie Centrale {uid}", "partner_type": "CUSTOMER", "city": "Beni Mellal"},
    )
    assert cust_res.status_code in (200, 201), cust_res.text
    cust_id = cust_res.json()["id"]

    eq_res = client.post(
        "/api/v1/maintenance/equipments",
        headers=headers,
        json={
            "customer_id": cust_id,
            "designation": "Balance Plateforme Inox 1500kg",
            "equipment_type": "BALANCES_INDUSTRIELLES",
            "instrument_category": "IPFNA",
            "accuracy_class": "CLASSE_III",
            "brand": "Sartorius",
            "model": "Combics 3",
            "serial_number": f"SN-SART-{uid}",
            "capacity_max": 1500.0,
            "capacity_min": 10.0,
            "scale_interval_e": 0.5,
            "scale_interval_d": 0.1,
            "model_approval_number": "LMDM-2022-BAL-101",
        },
    )
    assert eq_res.status_code == 201, eq_res.text
    eq_id = eq_res.json()["id"]

    # 2. Setup Technician & Fleet Vehicle
    tech_res = client.post(
        "/api/v1/employees",
        headers=headers,
        json={"first_name": "Mehdi", "last_name": "Technicien", "email": f"mehdi.{uid}@pesage.ma", "position": "Technicien SAV", "is_active": True},
    )
    assert tech_res.status_code in (200, 201), tech_res.text
    tech_id = tech_res.json()["id"]

    veh_res = client.post(
        "/api/v1/vehicles",
        headers=headers,
        json={"registration_number": f"{uid[:4]}-A-26", "brand": "Dacia", "model": "Dokker", "mileage": 10000},
    )
    assert veh_res.status_code in (200, 201), veh_res.text
    veh_id = veh_res.json()["id"]

    # 3. Create Work Order directly
    ot_payload = {
        "customer_id": cust_id,
        "equipment_id": eq_id,
        "site": "Atelier Conditionnement Beurre",
        "assigned_technician_id": tech_id,
        "vehicle_id": veh_id,
        "intervention_type": "REPAIR",
        "priority": "HIGH",
        "administrative_status": "AUTHORIZED",
        "execution_status": "SCHEDULED",
        "problem_description": "Erreur ERR-02 sur l'afficheur suite à choc chariot élévateur.",
    }
    ot_res = client.post("/api/v1/maintenance/interventions", headers=headers, json=ot_payload)
    assert ot_res.status_code == 201, ot_res.text
    intervention_id = ot_res.json()["id"]

    # 4. Acceptance Test 7 & 8: Phased execution (Phases A to E), Partial result & Waiting parts
    # Start execution
    client.patch(
        f"/api/v1/maintenance/{intervention_id}/status",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    )

    # Technician fills Phase A, B, C, D, E with PARTIALLY_RESOLVED and WAITING_PARTS
    tech_measurements = {
        "tests": [
            {"test_name": "Essai de Répétabilité charge 500kg", "charge": 500.0, "indication": 500.0, "error": 0.0, "tolerance": 0.5, "is_conform": True},
            {"test_name": "Essai d'Excentration coins", "charge": 500.0, "indication": 500.8, "error": 0.8, "tolerance": 0.5, "is_conform": False},
        ]
    }

    exec_payload = {
        # Phase A
        "initial_visual_condition": "Afficheur clignotant, capteur numéro 3 faussé mécaniquement.",
        "initial_sealings_condition": "Scellement LMDM rompu pour inspection d'urgence.",
        # Phase B
        "diagnosis": "Capteur de charge d'angle déformé, résistance d'isolement inférieure à 10 MOhm.",
        "root_cause_identified": "Surcharge dynamique lors du déchargement d'une palette.",
        "unverified_hypotheses": "Boîte de jonction intacte mais câble capteur pincé.",
        # Phase C
        "work_performed": "Démontage du tablier inox, dépose du capteur défectueux, nettoyage de la fosse.",
        "work_hours": 4.5,
        "labor_cost": 900.0,
        "travel_cost": 250.0,
        # Phase D
        "metrological_test_conditions": "Température 18°C, sol stable, masses étalons M1 certifiées.",
        "tools_and_standards_used": "Jeu de masses étalons 500kg M1 Pesage2000 (Certificat MET-2026-04)",
        "metrological_tests_data": tech_measurements,
        # Phase E: Partial resolution & waiting parts
        "technical_result": "WAITING_PARTS",
        "commissioning_decision": "REFUSED",
        "next_steps": "Commande d'un capteur de remplacement 500kg inox C3 référence CAP-SART-500.",
        "subsequent_actions_required": "Nouvelle visite d'installation et réglage requise.",
        "client_signatory_name": "K. Bennouna (Chef d'équipe)",
    }

    exec_res = client.patch(
        f"/api/v1/maintenance/{intervention_id}",
        headers=headers,
        json=exec_payload,
    )
    assert exec_res.status_code == 200, exec_res.text
    exec_data = exec_res.json()
    assert exec_data["technical_result"] == "WAITING_PARTS"
    assert exec_data["commissioning_decision"] == "REFUSED"
    assert exec_data["metrological_tests_data"]["tests"] is not None

    # 5. Acceptance Test 9: Premature closure blocked
    # Attempt to close while report is not validated -> Must fail with 400!
    close_res1 = client.post(
        f"/api/v1/maintenance/{intervention_id}/close",
        headers=headers,
        json={"financial_status": "TO_INVOICE", "closure_notes": "Clôture anticipée"},
    )
    assert close_res1.status_code == 400
    assert "valid" in close_res1.text.lower()

    # 6. Now parts arrive, technician completes repair and commissions equipment
    final_measurements = {
        "tests": [
            {"test_name": "Essai de Répétabilité 500kg", "charge": 500.0, "indication": 500.0, "error": 0.0, "tolerance": 0.5, "is_conform": True},
            {"test_name": "Essai de Linéarité 1000kg", "charge": 1000.0, "indication": 1000.0, "error": 0.0, "tolerance": 1.0, "is_conform": True},
            {"test_name": "Essai d'Excentration 500kg", "charge": 500.0, "indication": 500.0, "error": 0.0, "tolerance": 0.5, "is_conform": True},
        ]
    }
    client.patch(
        f"/api/v1/maintenance/{intervention_id}",
        headers=headers,
        json={
            "work_performed": "Installation nouveau capteur, réglage d'excentration par potentiomètres, étalonnage complet.",
            "technical_result": "REPAIRED_TESTED",
            "commissioning_decision": "AUTHORIZED",
            "next_steps": "Pose vignette verte Pesage 2000, réapposition du scellement de protection.",
            "metrological_tests_data": final_measurements,
            "report_status": "PENDING_VALIDATION",
        },
    )

    # 7. Acceptance Test 10: Validation by authorized vs unauthorized user
    # Unauthorized / regular user attempts validation -> 403 Forbidden!
    unauth_headers = get_regular_user_headers(client)
    val_unauth = client.post(
        f"/api/v1/maintenance/{intervention_id}/validate",
        headers=unauth_headers,
        json={"approved": True, "validation_notes": "Tentative non autorisée"},
    )
    assert val_unauth.status_code == 403

    # Authorized admin validates report
    val_res = client.post(
        f"/api/v1/maintenance/{intervention_id}/validate",
        headers=headers,
        json={
            "approved": True,
            "validation_notes": "Rapport technique et essais métrologiques conformes. Remise en service autorisée.",
        },
    )
    assert val_res.status_code == 200, val_res.text
    val_data = val_res.json()
    assert val_data["report_status"] == "VALIDATED"
    assert val_data["is_locked"] is True
    assert val_data["validated_at"] is not None

    # Locked report rejects subsequent edits -> 400 Bad Request!
    locked_edit = client.patch(
        f"/api/v1/maintenance/{intervention_id}",
        headers=headers,
        json={"work_performed": "Modification frauduleuse post-validation"},
    )
    assert locked_edit.status_code == 400
    assert "verrouill" in locked_edit.text.lower()

    # 8. Acceptance Test 11: Closure & Invoicing
    # Attempting to close with PENDING financial status -> 400 Bad Request!
    close_pending = client.post(
        f"/api/v1/maintenance/{intervention_id}/close",
        headers=headers,
        json={"financial_status": "PENDING", "closure_notes": "Statut financier en attente"},
    )
    assert close_pending.status_code == 400
    assert "financier" in close_pending.text.lower()

    # Properly close administratively and set financial status to TO_INVOICE
    close_res = client.post(
        f"/api/v1/maintenance/{intervention_id}/close",
        headers=headers,
        json={
            "financial_status": "TO_INVOICE",
            "closure_notes": "Dossier SAV complet validé, transmis au service facturation.",
        },
    )
    assert close_res.status_code == 200, close_res.text
    closed = close_res.json()
    assert closed["administrative_status"] == "CLOSED"
    assert closed["status"] == "COMPLETED"
    assert closed["financial_status"] == "TO_INVOICE"
    assert closed["closed_at"] is not None

    # 9. Acceptance Test 12 & 13: History inspection
    hist_res = client.get(f"/api/v1/maintenance/equipments/{eq_id}/history", headers=headers)
    assert hist_res.status_code == 200
    history = hist_res.json()
    assert len(history) >= 1
    hist_entry = history[0]
    assert hist_entry["id"] == intervention_id
    assert hist_entry["technical_result"] == "REPAIRED_TESTED"
    assert hist_entry["commissioning_decision"] == "AUTHORIZED"


# --------------------------------------------------------------------------
# SCENARIOS 14 to 16: IPFA, CONTRACTS & FLEET SEPARATION
# --------------------------------------------------------------------------
def test_sav_scenarios_14_to_16_ipfa_contracts_and_fleet_separation(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    # 1. Setup Customer
    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={"legal_name": f"Sucreries du Gharb {uid}", "partner_type": "CUSTOMER", "city": "Sidi Slimane"},
    )
    assert cust_res.status_code in (200, 201), cust_res.text
    cust_id = cust_res.json()["id"]

    # 2. Acceptance Test 14: IPFA instrument creation with specific metrology fields
    ipfa_payload = {
        "customer_id": cust_id,
        "designation": "Ensacheuse Pondeuse Automatique 50kg IPFA",
        "equipment_type": "BALANCES_INDUSTRIELLES",
        "instrument_category": "IPFA",
        "accuracy_class": "CLASSE_X",
        "brand": "Chrono-Pesage",
        "model": "AUTO-BAG-50",
        "serial_number": f"SN-IPFA-{uid}",
        "capacity_max": 50.0,
        "capacity_min": 1.0,
        "scale_interval_e": 0.05,
        "scale_interval_d": 0.01,
        "model_approval_number": "LMDM-IPFA-2025-088",
        "site_name": "Ligne de Conditionnement Sucre N°2",
    }
    ipfa_res = client.post("/api/v1/maintenance/equipments", headers=headers, json=ipfa_payload)
    assert ipfa_res.status_code == 201, ipfa_res.text
    ipfa = ipfa_res.json()
    assert ipfa["instrument_category"] == "IPFA"
    assert ipfa["accuracy_class"] == "CLASSE_X"
    assert ipfa["model_approval_number"] == "LMDM-IPFA-2025-088"
    ipfa_id = ipfa["id"]

    # 3. Acceptance Test 15: Maintenance Contract creation and auto-qualification
    now = datetime.now(timezone.utc)
    contract_payload = {
        "customer_id": cust_id,
        "title": "Contrat Maintenance Préventive 4 Visites/An",
        "contract_type": "PREVENTIVE_ONLY",
        "start_date": now.isoformat(),
        "end_date": (now + timedelta(days=365)).isoformat(),
        "periodicity_months": 3,
        "included_visits": 4,
        "amount_ht": 24000.0,
        "equipment_ids": [ipfa_id],
        "notes": "Inclut 4 visites métrologiques et étalonnage complet annuel.",
    }
    contract_res = client.post("/api/v1/maintenance/contracts", headers=headers, json=contract_payload)
    assert contract_res.status_code == 201, contract_res.text
    contract = contract_res.json()
    assert contract["contract_number"].startswith("CTR-")
    assert contract["status"] == "ACTIVE"
    assert len(contract["equipments"]) == 1
    assert contract["equipments"][0]["id"] == ipfa_id
    contract_id = contract["id"]

    # Create service request under preventive contract -> Should auto-qualify to UNDER_CONTRACT!
    req_payload = {
        "customer_id": cust_id,
        "equipment_id": ipfa_id,
        "intervention_type": "PREVENTIVE_MAINTENANCE",
        "urgency_level": "NORMAL",
        "request_origin": "CONTRACT_PREVENTIVE",
        "client_symptom": "Visite préventive T1 contractuelle.",
        "problem_details": "Contrôle périodique et étalonnage selon contrat actif.",
    }
    req_res = client.post("/api/v1/maintenance/requests", headers=headers, json=req_payload)
    assert req_res.status_code == 201, req_res.text
    req_data = req_res.json()
    assert req_data["commercial_coverage"] == "UNDER_CONTRACT"

    # 4. Acceptance Test 16: Verify fleet maintenance separation
    # Create internal fleet vehicle and test that internal fleet vehicles are accessible
    # and separate from customer weighing equipments
    fleet_res = client.get("/api/v1/vehicles", headers=headers)
    assert fleet_res.status_code == 200
    assert isinstance(fleet_res.json(), list)

    equipments_res = client.get("/api/v1/maintenance/equipments", headers=headers)
    assert equipments_res.status_code == 200
    assert isinstance(equipments_res.json(), list)
    # Confirm equipments belong to customers and are weighing instruments
    for eq in equipments_res.json():
        assert "instrument_category" in eq
        assert eq["instrument_category"] in ("IPFNA", "IPFA", None)


# --------------------------------------------------------------------------
# SCENARIOS 13, 10 & 11: INVOICING INTEGRATION, DOUBLE BILLING & PERMISSIONS
# --------------------------------------------------------------------------
def test_sav_invoicing_integration_and_technician_permission_checks(client: TestClient):
    headers = get_admin_headers(client)
    uid = uuid.uuid4().hex[:6]

    # Setup customer, equipment, intervention
    cust_res = client.post(
        "/api/v1/partners",
        headers=headers,
        json={
            "legal_name": f"Sucrerie {uid} SA",
            "trade_name": f"Sucrerie {uid}",
            "partner_type": "CUSTOMER",
            "city": "Casablanca",
        },
    )
    assert cust_res.status_code in (200, 201)
    customer_id = cust_res.json()["id"]

    eq_res = client.post(
        "/api/v1/maintenance/equipments",
        headers=headers,
        json={
            "customer_id": customer_id,
            "designation": f"Pont-bascule {uid}",
            "instrument_category": "IPFNA",
            "capacity_max": 60000,
            "scale_interval_e": 20,
        },
    )
    assert eq_res.status_code == 201
    equipment_id = eq_res.json()["id"]

    # Create intervention
    int_res = client.post(
        "/api/v1/maintenance/interventions",
        headers=headers,
        json={
            "customer_id": customer_id,
            "equipment_id": equipment_id,
            "intervention_type": "REPAIR",
            "priority": "HIGH",
            "labor_cost": 3500.0,
            "travel_cost": 800.0,
            "parts_cost": 1200.0,
        },
    )
    assert int_res.status_code == 201
    intervention_id = int_res.json()["id"]

    # Add a spare part
    part_res = client.post(
        f"/api/v1/maintenance/interventions/{intervention_id}/parts",
        headers=headers,
        json={
            "designation": "Boîte de jonction 6 capteurs IP68",
            "quantity": 1.0,
            "unit_price": 1200.0,
            "tax_rate": 20.0,
        },
    )
    assert part_res.status_code == 201

    # Enter execution details
    exec_res = client.put(
        f"/api/v1/maintenance/interventions/{intervention_id}",
        headers=headers,
        json={
            "work_performed": "Remplacement boîte de jonction et équilibrage des angles.",
            "technical_result": "REPAIRED_TESTED",
            "commissioning_decision": "AUTHORIZED",
            "report_status": "PENDING_VALIDATION",
            "execution_status": "COMPLETED",
        },
    )
    assert exec_res.status_code == 200

    # Test Technician Permission: create a user with ONLY TECHNICIEN role
    from app.core.bootstrap import bootstrap_system
    db = SessionLocal()
    bootstrap_system(db)
    tech_role = db.query(Role).filter(Role.name == "TECHNICIEN").first()
    assert tech_role is not None

    tech_email = f"tech.{uid}@pesage.ma"
    tech_password = "Password123!"
    tech_user = User(
        email=tech_email,
        password_hash=hash_password(tech_password),
        first_name="Tarek",
        last_name="Tech",
        is_active=True,
    )
    tech_user.roles.append(tech_role)
    db.add(tech_user)
    db.commit()
    db.close()

    tech_login = client.post("/api/v1/auth/login", json={"email": tech_email, "password": tech_password})
    assert tech_login.status_code == 200
    tech_headers = {"Authorization": f"Bearer {tech_login.json()['access_token']}"}

    # Technician attempts to validate report -> 403 Forbidden!
    tech_val_res = client.post(
        f"/api/v1/maintenance/interventions/{intervention_id}/validate-report",
        headers=tech_headers,
        json={"approved": True, "validation_notes": "Tentative de validation par le technicien"},
    )
    assert tech_val_res.status_code == 403, f"Expected 403 Forbidden for technician validation, got {tech_val_res.status_code}"

    # Now admin validates the report
    admin_val_res = client.post(
        f"/api/v1/maintenance/interventions/{intervention_id}/validate-report",
        headers=headers,
        json={"approved": True, "validation_notes": "Rapport vérifié et validé par le responsable SAV"},
    )
    assert admin_val_res.status_code == 200
    assert admin_val_res.json()["report_status"] == "VALIDATED"
    assert admin_val_res.json()["is_locked"] is True

    # Close intervention with TO_INVOICE
    close_res = client.post(
        f"/api/v1/maintenance/interventions/{intervention_id}/close",
        headers=headers,
        json={
            "financial_status": "TO_INVOICE",
            "closure_notes": "Dossier validé et transmis en comptabilité pour facturation.",
        },
    )
    assert close_res.status_code == 200
    assert close_res.json()["financial_status"] == "TO_INVOICE"

    # Check candidates listing for invoices
    cand_res = client.get("/api/v1/invoices/candidates/interventions", headers=headers)
    assert cand_res.status_code == 200
    candidate_ids = [c["id"] for c in cand_res.json()]
    assert intervention_id in candidate_ids

    # Generate invoice from intervention
    inv_res = client.post(
        "/api/v1/invoices/from-intervention",
        headers=headers,
        json={
            "intervention_id": intervention_id,
            "payment_terms": "30 jours",
            "notes": "Facturation directe SAV",
        },
    )
    assert inv_res.status_code == 201, inv_res.text
    invoice = inv_res.json()
    assert invoice["reference"].startswith("FAC-")
    assert invoice["customer_id"] == customer_id
    assert len(invoice["items"]) >= 3  # Labor, Travel, Spare Part

    # Verify intervention status updated to INVOICED
    int_check = client.get(f"/api/v1/maintenance/interventions/{intervention_id}", headers=headers)
    assert int_check.status_code == 200
    assert int_check.json()["financial_status"] == "INVOICED"
    assert int_check.json()["invoice_id"] == invoice["id"]

    # Verify candidate listing no longer includes this intervention
    cand_after = client.get("/api/v1/invoices/candidates/interventions", headers=headers)
    assert cand_after.status_code == 200
    assert intervention_id not in [c["id"] for c in cand_after.json()]

    # Verify double-invoicing rejection (400 Bad Request)
    double_res = client.post(
        "/api/v1/invoices/from-intervention",
        headers=headers,
        json={"intervention_id": intervention_id},
    )
    assert double_res.status_code == 400
    assert "déjà été facturée" in double_res.text or "double facturation" in double_res.text
