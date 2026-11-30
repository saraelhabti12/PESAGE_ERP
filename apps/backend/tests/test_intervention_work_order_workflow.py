import uuid
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient

from app.models.maintenance_model import CommercialCoverage, RequestOrigin, RequestStatus
from app.models.quote_model import QuoteStatus
from app.models.sale_model import SaleStatus


@pytest.fixture
def auth_headers(client: TestClient, admin_token_headers: dict) -> dict:
    return admin_token_headers


@pytest.fixture
def test_setup(client: TestClient, auth_headers: dict):
    uid = uuid.uuid4().hex[:6]

    # Create customer A
    cust_a = client.post(
        "/api/v1/partners",
        headers=auth_headers,
        json={
            "legal_name": f"Client A Pesage {uid} SA",
            "trade_name": f"Client A {uid}",
            "partner_type": "CUSTOMER",
            "email": f"clienta-{uid}@example.ma",
            "phone": "+212522110011",
            "city": "Casablanca",
        },
    ).json()

    # Create customer B
    cust_b = client.post(
        "/api/v1/partners",
        headers=auth_headers,
        json={
            "legal_name": f"Client B Industrie {uid} SA",
            "trade_name": f"Client B {uid}",
            "partner_type": "CUSTOMER",
            "email": f"clientb-{uid}@example.ma",
            "phone": "+212522220022",
            "city": "Tanger",
        },
    ).json()

    # Create equipment for customer A
    eq_a = client.post(
        "/api/v1/maintenance/equipments",
        headers=auth_headers,
        json={
            "customer_id": cust_a["id"],
            "designation": f"Pont-bascule 60T {uid}",
            "equipment_type": "PONTS_BASCULES",
            "instrument_category": "IPFNA",
            "accuracy_class": "CLASSE_III",
            "serial_number": f"SN-{uid}",
        },
    ).json()

    # Create product for quote
    cat = client.post(
        "/api/v1/categories",
        headers=auth_headers,
        json={"name": f"Prestation SAV {uid}", "code": f"CAT_{uid}"},
    ).json()
    unit = client.post(
        "/api/v1/units",
        headers=auth_headers,
        json={"name": f"Forfait {uid}", "abbreviation": f"F{uid[:2]}"},
    ).json()
    ptype = client.post(
        "/api/v1/product-types",
        headers=auth_headers,
        json={"name": "Service SAV", "code": f"S_{uid[:4]}"},
    ).json()
    prod = client.post(
        "/api/v1/products",
        headers=auth_headers,
        json={
            "sku": f"SKU-SAV-{uid}",
            "designation": f"Forfait intervention {uid}",
            "category_id": cat["id"],
            "unit_id": unit["id"],
            "product_type_id": ptype["id"],
            "purchase_price": 500.0,
            "sale_price": 1200.0,
            "tax_rate": 20.0,
            "track_stock": False,
        },
    ).json()

    return {
        "uid": uid,
        "customer_a": cust_a,
        "customer_b": cust_b,
        "equipment_a": eq_a,
        "product": prod,
    }


def test_1_billable_with_validated_quote(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 1: Billable intervention request with accepted quote generates work order."""
    cust = test_setup["customer_a"]
    eq = test_setup["equipment_a"]
    prod = test_setup["product"]

    # 1. Create a quote for customer A
    quote_res = client.post(
        "/api/v1/quotes",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "items": [
                {
                    "product_id": prod["id"],
                    "quantity": 1.0,
                    "unit_price_ht": 1200.0,
                    "tax_rate": 20.0,
                    "discount_rate": 0.0,
                }
            ],
        },
    )
    assert quote_res.status_code == 201, quote_res.text
    quote = quote_res.json()

    # Accept quote
    accept_res = client.post(f"/api/v1/quotes/{quote['id']}/accept", headers=auth_headers)
    assert accept_res.status_code == 200

    # 2. Create billable request linked to accepted quote
    req_res = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "commercial_coverage": "BILLABLE",
            "client_symptom": "Dérive capteur n°3",
            "quote_id": quote["id"],
        },
    )
    assert req_res.status_code == 201, req_res.text
    req_data = req_res.json()
    assert req_data["is_authorized"] is True

    # 3. Convert to work order
    convert_res = client.post(
        f"/api/v1/maintenance/requests/{req_data['id']}/convert-to-work-order",
        headers=auth_headers,
    )
    assert convert_res.status_code == 201, convert_res.text
    wo = convert_res.json()
    assert wo["work_order_code"].startswith("OT-")
    assert wo["request_id"] == req_data["id"]
    assert wo["administrative_status"] == "AUTHORIZED"
    assert wo["financial_status"] == "TO_INVOICE"
    assert wo["quote_id"] == quote["id"]


def test_2_billable_with_valid_customer_po(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 2: Billable intervention request with valid customer PO generates work order."""
    cust = test_setup["customer_a"]
    eq = test_setup["equipment_a"]

    # Case 2a: External PO reference number
    req_res = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "commercial_coverage": "BILLABLE",
            "client_symptom": "Vérification annuelle",
            "customer_po_number": "BC-CLIENT-2026-X99",
        },
    )
    assert req_res.status_code == 201, req_res.text
    req_data = req_res.json()

    convert_res = client.post(
        f"/api/v1/maintenance/requests/{req_data['id']}/convert-to-work-order",
        headers=auth_headers,
    )
    assert convert_res.status_code == 201, convert_res.text
    wo = convert_res.json()
    assert wo["work_order_code"].startswith("OT-")
    assert wo["administrative_status"] == "AUTHORIZED"


def test_3_billable_without_quote_nor_po_is_blocked(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 3: Billable intervention without quote or customer PO is blocked with 400 error."""
    cust = test_setup["customer_a"]
    eq = test_setup["equipment_a"]

    req_res = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "commercial_coverage": "BILLABLE",
            "client_symptom": "Panne totale afficheur",
        },
    )
    assert req_res.status_code == 201, req_res.text
    req_data = req_res.json()
    assert req_data["is_authorized"] is False

    # Conversion must fail with 400
    convert_res = client.post(
        f"/api/v1/maintenance/requests/{req_data['id']}/convert-to-work-order",
        headers=auth_headers,
    )
    assert convert_res.status_code == 400
    assert "Prestation facturable non autorisée : devis ou bon de commande client requis." in convert_res.text


def test_4_non_billable_intervention(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 4: Non-billable intervention (goodwill/commercial gesture) is not blocked."""
    cust = test_setup["customer_a"]
    eq = test_setup["equipment_a"]

    req_res = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "commercial_coverage": "NON_BILLABLE",
            "client_symptom": "Geste commercial réglage tare",
        },
    )
    assert req_res.status_code == 201, req_res.text
    req_data = req_res.json()
    assert req_data["is_authorized"] is True

    convert_res = client.post(
        f"/api/v1/maintenance/requests/{req_data['id']}/convert-to-work-order",
        headers=auth_headers,
    )
    assert convert_res.status_code == 201, convert_res.text
    wo = convert_res.json()
    assert wo["administrative_status"] == "AUTHORIZED"
    assert wo["financial_status"] == "NON_BILLABLE"


def test_5_free_or_internal_intervention(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 5: Free/internal, under warranty or under contract interventions are not blocked."""
    cust = test_setup["customer_a"]
    eq = test_setup["equipment_a"]

    # 5a. Under warranty
    req_warranty = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "commercial_coverage": "UNDER_WARRANTY",
            "client_symptom": "Défaut d'usine sous garantie",
        },
    ).json()
    wo_warranty = client.post(
        f"/api/v1/maintenance/requests/{req_warranty['id']}/convert-to-work-order",
        headers=auth_headers,
    )
    assert wo_warranty.status_code == 201
    assert wo_warranty.json()["financial_status"] == "UNDER_WARRANTY"

    # 5b. Internal request
    req_internal = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "request_origin": "INTERNAL_REQUEST",
            "commercial_coverage": "PENDING_REVIEW",
            "client_symptom": "Contrôle qualité interne métrologie",
        },
    ).json()
    wo_internal = client.post(
        f"/api/v1/maintenance/requests/{req_internal['id']}/convert-to-work-order",
        headers=auth_headers,
    )
    assert wo_internal.status_code == 201
    assert wo_internal.json()["financial_status"] == "NON_BILLABLE"


def test_6_quote_exists_but_not_associated_then_associated(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 6: Quote exists in DB for customer but is not associated to request."""
    cust = test_setup["customer_a"]
    eq = test_setup["equipment_a"]
    prod = test_setup["product"]

    # 1. Create and accept a quote
    quote = client.post(
        "/api/v1/quotes",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "items": [{"product_id": prod["id"], "quantity": 1.0, "unit_price_ht": 1000.0, "tax_rate": 20.0}],
        },
    ).json()
    client.post(f"/api/v1/quotes/{quote['id']}/accept", headers=auth_headers)

    # 2. Create billable request WITHOUT quote_id
    req = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust["id"],
            "equipment_id": eq["id"],
            "commercial_coverage": "BILLABLE",
            "client_symptom": "Problème joint d'étanchéité",
        },
    ).json()

    # Conversion without association fails
    blocked = client.post(f"/api/v1/maintenance/requests/{req['id']}/convert-to-work-order", headers=auth_headers)
    assert blocked.status_code == 400
    assert "Prestation facturable non autorisée" in blocked.text

    # Conversion WITH association payload succeeds
    converted = client.post(
        f"/api/v1/maintenance/requests/{req['id']}/convert-to-work-order",
        headers=auth_headers,
        json={"quote_id": quote["id"]},
    )
    assert converted.status_code == 201, converted.text
    wo = converted.json()
    assert wo["quote_id"] == quote["id"]
    assert wo["administrative_status"] == "AUTHORIZED"


def test_7_missing_or_invalid_customer_relation(client: TestClient, auth_headers: dict, test_setup: dict):
    """Scenario 7: Missing customer or invalid relation (e.g. quote belonging to another customer)."""
    cust_a = test_setup["customer_a"]
    cust_b = test_setup["customer_b"]
    eq_a = test_setup["equipment_a"]
    prod = test_setup["product"]

    # Create accepted quote for Customer B
    quote_b = client.post(
        "/api/v1/quotes",
        headers=auth_headers,
        json={
            "customer_id": cust_b["id"],
            "items": [{"product_id": prod["id"], "quantity": 1.0, "unit_price_ht": 800.0, "tax_rate": 20.0}],
        },
    ).json()
    client.post(f"/api/v1/quotes/{quote_b['id']}/accept", headers=auth_headers)

    # Create request for Customer A
    req_a = client.post(
        "/api/v1/maintenance/requests",
        headers=auth_headers,
        json={
            "customer_id": cust_a["id"],
            "equipment_id": eq_a["id"],
            "commercial_coverage": "BILLABLE",
            "client_symptom": "Problème plateau",
        },
    ).json()

    # Attempt to convert Customer A request using Customer B's quote
    cross_cust_res = client.post(
        f"/api/v1/maintenance/requests/{req_a['id']}/convert-to-work-order",
        headers=auth_headers,
        json={"quote_id": quote_b["id"]},
    )
    assert cross_cust_res.status_code == 400
    assert "n'appartient pas au client" in cross_cust_res.text
