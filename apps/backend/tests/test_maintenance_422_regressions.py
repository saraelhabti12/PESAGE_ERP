import pytest
from datetime import datetime, timezone
from fastapi import status
from fastapi.testclient import TestClient

from app.models.partner_model import BusinessPartner, PartnerType


@pytest.fixture
def test_customer(db_session):
    """Creates a test customer partner in the isolated test database."""
    cust = BusinessPartner(
        code="CL-TEST-422",
        legal_name="Client Test 422 Regression SARL",
        trade_name="Test 422 SARL",
        partner_type=PartnerType.CUSTOMER,
        is_active=True,
    )
    db_session.add(cust)
    db_session.commit()
    db_session.refresh(cust)
    return cust


# ---------------------------------------------------------------------------
# 1. GET QUERY PARAMETER REGRESSION TESTS (Resolving empty string / ALL -> 422)
# ---------------------------------------------------------------------------
def test_get_requests_empty_query_params_returns_200(client: TestClient, admin_token_headers: dict):
    """Ensures GET /api/v1/maintenance/requests with empty params does not fail with 422."""
    response = client.get(
        "/api/v1/maintenance/requests?customer_id=&equipment_id=&status=",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_get_contracts_empty_query_params_returns_200(client: TestClient, admin_token_headers: dict):
    """Ensures GET /api/v1/maintenance/contracts with empty params does not fail with 422."""
    response = client.get(
        "/api/v1/maintenance/contracts?customer_id=&contract_type=&status=",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_get_equipments_empty_query_params_returns_200(client: TestClient, admin_token_headers: dict):
    """Ensures GET /api/v1/maintenance/equipments with empty params does not fail with 422."""
    response = client.get(
        "/api/v1/maintenance/equipments?customer_id=&equipment_type=&status=",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_get_interventions_empty_query_params_returns_200(client: TestClient, admin_token_headers: dict):
    """Ensures GET /api/v1/maintenance/interventions with empty params does not fail with 422."""
    response = client.get(
        "/api/v1/maintenance/interventions?customer_id=&equipment_id=&technician_id=&vehicle_id=&year=&month=",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_get_maintenance_stats_empty_query_params_returns_200(client: TestClient, admin_token_headers: dict):
    """Ensures GET /api/v1/maintenance/stats with empty params does not fail with 422."""
    response = client.get(
        "/api/v1/maintenance/stats?year=&month=",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_200_OK


def test_get_requests_with_all_filter_returns_200(client: TestClient, admin_token_headers: dict):
    """Ensures GET /api/v1/maintenance/requests?customer_id=ALL returns 200 without 422."""
    response = client.get(
        "/api/v1/maintenance/requests?customer_id=ALL&equipment_id=null",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_200_OK
    assert isinstance(response.json(), list)


def test_get_requests_with_invalid_non_int_param_still_fails_422(client: TestClient, admin_token_headers: dict):
    """Ensures true validation errors (non-numeric garbage parameter) properly return 422."""
    response = client.get(
        "/api/v1/maintenance/requests?customer_id=not_a_valid_number",
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ---------------------------------------------------------------------------
# 2. POST /api/v1/maintenance/requests REGRESSION TESTS
# ---------------------------------------------------------------------------
def test_create_request_with_frontend_payload_succeeds(
    client: TestClient, admin_token_headers: dict, test_customer: BusinessPartner
):
    """
    Tests that POST /api/v1/maintenance/requests succeeds with frontend payload:
    - request_origin: 'CLIENT_COMPLAINT' (normalized to CUSTOMER_CLAIM)
    - commercial_coverage: 'GOODWILL_GESTURE' (normalized to PENDING_REVIEW)
    - issue_description: 'Problème de pesée sur pont bascule'
    """
    payload = {
        "customer_id": test_customer.id,
        "request_origin": "CLIENT_COMPLAINT",
        "intervention_type": "CORRECTIVE_MAINTENANCE",
        "urgency_level": "NORMAL",
        "issue_description": "Problème d'étalonnage et dérive de zéro",
        "commercial_coverage": "GOODWILL_GESTURE",
        "customer_po_number": "PO-TEST-422",
    }
    response = client.post(
        "/api/v1/maintenance/requests",
        json=payload,
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    data = response.json()
    assert data["customer_id"] == test_customer.id
    assert data["request_origin"] == "CUSTOMER_CLAIM"
    assert data["commercial_coverage"] == "PENDING_REVIEW"
    assert data["client_symptom"] == "Problème d'étalonnage et dérive de zéro"
    assert data["issue_description"] == "Problème d'étalonnage et dérive de zéro"
    assert data["request_number"].startswith("DEM-")

    # Verify retrieval
    get_res = client.get(f"/api/v1/maintenance/requests/{data['id']}", headers=admin_token_headers)
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["client_symptom"] == data["client_symptom"]
    assert get_res.json()["issue_description"] == data["issue_description"]


def test_create_request_missing_required_fields_fails_422(client: TestClient, admin_token_headers: dict):
    """Ensures omitting required fields or passing invalid types still returns 422."""
    # Missing customer_id and client_symptom
    response = client.post(
        "/api/v1/maintenance/requests",
        json={"urgency_level": "NORMAL"},
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


# ---------------------------------------------------------------------------
# 3. POST /api/v1/maintenance/contracts REGRESSION TESTS
# ---------------------------------------------------------------------------
def test_create_contract_with_frontend_payload_succeeds(
    client: TestClient, admin_token_headers: dict, test_customer: BusinessPartner
):
    """
    Tests that POST /api/v1/maintenance/contracts succeeds with frontend payload:
    - contract_type: 'PREVENTIVE_AND_CURATIVE' (normalized to PREVENTIVE_CORRECTIVE)
    - contract_amount_ht: 24000.0 (normalized to amount_ht)
    - periodic_visits_per_year: 4 (normalized to included_visits)
    """
    payload = {
        "customer_id": test_customer.id,
        "title": "Contrat Maintenance Annuel Ponts Bascules",
        "contract_type": "PREVENTIVE_AND_CURATIVE",
        "status": "ACTIVE",
        "start_date": "2026-01-01T00:00:00Z",
        "end_date": "2026-12-31T23:59:59Z",
        "periodic_visits_per_year": 4,
        "contract_amount_ht": 24000.0,
        "notes": "Contrat préventif & curatif pièces incluses",
    }
    response = client.post(
        "/api/v1/maintenance/contracts",
        json=payload,
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    data = response.json()
    assert data["customer_id"] == test_customer.id
    assert data["contract_type"] == "PREVENTIVE_CORRECTIVE"
    assert data["amount_ht"] == 24000.0
    assert data["contract_amount_ht"] == 24000.0
    assert data["included_visits"] == 4
    assert data["periodic_visits_per_year"] == 4
    assert data["contract_number"].startswith("CTR-")

    # Verify retrieval
    get_res = client.get(f"/api/v1/maintenance/contracts/{data['id']}", headers=admin_token_headers)
    assert get_res.status_code == status.HTTP_200_OK
    get_data = get_res.json()
    assert get_data["contract_amount_ht"] == 24000.0
    assert get_data["amount_ht"] == 24000.0
    assert get_data["periodic_visits_per_year"] == 4
    assert get_data["included_visits"] == 4


def test_create_contract_with_calibration_only_succeeds(
    client: TestClient, admin_token_headers: dict, test_customer: BusinessPartner
):
    """Tests normalization of CALIBRATION_ONLY to LEGAL_METROLOGY."""
    payload = {
        "customer_id": test_customer.id,
        "title": "Contrat Suivi Poinçonnage Annuel",
        "contract_type": "CALIBRATION_ONLY",
        "status": "ACTIVE",
        "start_date": "2026-01-01T00:00:00Z",
        "end_date": "2026-12-31T23:59:59Z",
        "periodic_visits_per_year": 1,
        "contract_amount_ht": 6000.0,
    }
    response = client.post(
        "/api/v1/maintenance/contracts",
        json=payload,
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_201_CREATED, response.text
    assert response.json()["contract_type"] == "LEGAL_METROLOGY"


def test_create_contract_missing_required_fields_fails_422(client: TestClient, admin_token_headers: dict):
    """Ensures omitting required fields still returns 422."""
    response = client.post(
        "/api/v1/maintenance/contracts",
        json={"notes": "No title or customer"},
        headers=admin_token_headers,
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
