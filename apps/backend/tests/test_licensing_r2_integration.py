"""
End-to-end tests against a REAL, DISPOSABLE PESAGE Licensing Platform R2 server.

Skipped unless these environment variables are set (see LICENSING_SETUP_GUIDE.md §6):
  R2_TEST_URL                   e.g. http://127.0.0.1:8100
  R2_TEST_OWNER_EMAIL           owner administrator of that disposable authority
  R2_TEST_OWNER_PASSWORD_FILE   file containing its password
  R2_TEST_PUBLIC_KEYS_DIR       directory containing <kid>_public.pem of that authority

The tests create customers and licenses through the owner API, then drive the ERP
exactly like an administrator: activation, validation, revocation, seats, trial.
NEVER point these variables at a production authority.
"""
import os
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import sqlalchemy as sa

from app.core.config import settings
from app.db.database import engine
from app.licensing.licensing_service import LicensingOperationError, LicensingRuntime, runtime
from app.licensing.sdk.pesage_license_client import HeartbeatAction, LicenseMode
from app.licensing.sdk.pesage_license_client.client import LicensingClient
from tests.licensing_testkit import FakeAuthority, make_config, standalone_engine, wipe_licensing_state

R2_URL = os.getenv("R2_TEST_URL", "").rstrip("/")
OWNER_EMAIL = os.getenv("R2_TEST_OWNER_EMAIL", "")
OWNER_PW_FILE = os.getenv("R2_TEST_OWNER_PASSWORD_FILE", "")
KEYS_DIR = os.getenv("R2_TEST_PUBLIC_KEYS_DIR", "")

pytestmark = pytest.mark.skipif(
    not (R2_URL and OWNER_EMAIL and OWNER_PW_FILE and KEYS_DIR),
    reason="No disposable Licensing Authority configured (R2_TEST_URL, R2_TEST_OWNER_*, R2_TEST_PUBLIC_KEYS_DIR)",
)
ADMIN = {"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD}


class Owner:
    """Publisher-side actions through the R2 owner API."""

    def __init__(self) -> None:
        password = Path(OWNER_PW_FILE).read_text(encoding="utf-8").strip()
        res = httpx.post(f"{R2_URL}/v1/admin/auth/login", json={"email": OWNER_EMAIL, "password": password}, timeout=15)
        assert res.status_code == 200, res.text
        self.h = {"Authorization": f"Bearer {res.json()['access_token']}"}

    def customer(self, code: str, name: str = "Société QA SARL") -> int:
        res = httpx.post(f"{R2_URL}/v1/admin/customers", json={"company_code": code, "legal_name": name}, headers=self.h, timeout=15)
        assert res.status_code == 201, res.text
        return res.json()["id"]

    def license(self, customer_id: int, max_installations: int = 1, days: int = 365, license_type: str = "COMMERCIAL"):
        expires = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        res = httpx.post(
            f"{R2_URL}/v1/admin/licenses",
            json={"customer_id": customer_id, "license_type": license_type, "expires_at": expires, "max_installations": max_installations},
            headers=self.h,
            timeout=15,
        )
        assert res.status_code == 201, res.text
        return res.json()  # license_id, license_key (shown once)

    def set_status(self, license_id: str, status: str, **extra):
        res = httpx.post(
            f"{R2_URL}/v1/admin/licenses/{license_id}/status",
            json={"status": status, "reason": "QA test", **extra},
            headers=self.h,
            timeout=15,
        )
        assert res.status_code == 200, res.text


@pytest.fixture(scope="module")
def owner():
    return Owner()


@pytest.fixture
def company_code():
    return f"QA-{uuid.uuid4().hex[:8].upper()}"


@pytest.fixture
def erp(tmp_path, company_code):
    """The ERP's licensing runtime: fresh installation, pointed at the real authority."""
    wipe_licensing_state(engine)
    runtime.reset(make_config(tmp_path, Path(KEYS_DIR), company_code=company_code, api_url=R2_URL), engine)
    runtime.ensure_initialized()
    assert runtime.config_error is None, runtime.config_error
    yield runtime
    wipe_licensing_state(engine)
    runtime.reset(None)


def _admin(client):
    res = client.post("/api/v1/auth/login", json=ADMIN)
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _activate(client, headers, key):
    return client.post("/api/v1/license/activate", json={"license_key": key}, headers=headers)


def _new_category(client, headers):
    code = f"R2-{uuid.uuid4().hex[:6]}"
    return client.post("/api/v1/categories", json={"name": f"Cat {code}", "code": code}, headers=headers)


# 3, 4, 17 ------------------------------------------------------------------
def test_activation_with_the_real_authority(client, erp, owner, company_code):
    lic = owner.license(owner.customer(company_code, "Pesage Casablanca QA SARL"), max_installations=1)
    headers = _admin(client)
    assert client.get("/api/v1/products", headers=headers).status_code == 403  # before activation

    res = _activate(client, headers, lic["license_key"])
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["mode"] == "FULL" and body["license_status"] == "ACTIVE"
    assert body["customer"] == "Pesage Casablanca QA SARL" and body["company_code"] == company_code
    assert body["license_type"] == "COMMERCIAL" and body["max_installations"] == 1
    assert body["license_id"] == lic["license_id"] and body["installation_id"] == erp.installation_id
    assert lic["license_key"] not in res.text  # never echoed back

    with engine.begin() as conn:  # the stored token verifies with the pinned public key
        stored = conn.execute(sa.text("SELECT signed_token, token_version FROM erp_licensing_state WHERE id = 1")).first()
    assert stored[0].count(".") == 2 and stored[1] >= 1
    assert erp.components.verifier.verify(stored[0]).license_id == lic["license_id"]

    assert client.get("/api/v1/products", headers=headers).status_code == 200
    assert _new_category(client, headers).status_code == 201


# 2 ----------------------------------------------------------------------------
def test_invalid_and_revoked_keys_are_rejected(client, erp, owner, company_code):
    headers = _admin(client)
    bad = _activate(client, headers, "PESAGE-0000-0000-0000-0000")
    assert bad.status_code == 400 and bad.json()["error"]["details"]["reason"] == "INVALID_KEY_FORMAT"

    lic = owner.license(owner.customer(company_code))
    owner.set_status(lic["license_id"], "REVOKED")
    revoked = _activate(client, headers, lic["license_key"])
    assert revoked.status_code == 400 and revoked.json()["error"]["details"]["reason"] == "LICENSE_REVOKED"
    assert erp.current_state().mode == LicenseMode.UNLICENSED


# 11 ---------------------------------------------------------------------------
def test_second_installation_is_refused_by_seat_limit(client, erp, owner, company_code, tmp_path):
    lic = owner.license(owner.customer(company_code), max_installations=1)
    assert _activate(client, _admin(client), lic["license_key"]).status_code == 200

    second = LicensingRuntime(
        engine=standalone_engine(tmp_path / "second_server.db"),
        config=make_config(tmp_path / "second", Path(KEYS_DIR), company_code=company_code, api_url=R2_URL),
    )
    second.ensure_initialized()
    assert second.installation_id != erp.installation_id
    with pytest.raises(LicensingOperationError) as exc:
        second.activate(lic["license_key"])
    assert exc.value.reason == "MAX_INSTALLATIONS_EXCEEDED"
    assert second.current_state().mode == LicenseMode.UNLICENSED
    assert erp.current_state().mode == LicenseMode.FULL  # first server unaffected
    # the same server re-activating is idempotent (keeps its seat)
    assert erp.activate(lic["license_key"])["mode"] == "FULL"


# 8, 13 ------------------------------------------------------------------------
def test_suspension_revocation_and_replay(client, erp, owner, company_code):
    lic = owner.license(owner.customer(company_code))
    headers = _admin(client)
    assert _activate(client, headers, lic["license_key"]).status_code == 200
    with engine.begin() as conn:
        first_token = conn.execute(sa.text("SELECT signed_token FROM erp_licensing_state WHERE id = 1")).scalar()

    owner.set_status(lic["license_id"], "SUSPENDED")
    res = client.post("/api/v1/license/validate", headers=headers)
    assert res.status_code == 200 and res.json()["result"]["action"] == "STATUS_CHANGE_APPLIED"
    assert erp.current_state().reason == "LICENSE_SUSPENDED"
    blocked = _new_category(client, headers)
    assert blocked.status_code == 402 and blocked.json()["error"]["details"]["license_reason"] == "LICENSE_SUSPENDED"
    assert client.get("/api/v1/categories", headers=headers).status_code == 200  # data stays readable

    # replay of the older ACTIVE token (ver 1) is rejected: the suspension cannot be undone locally
    replay = erp.components.heartbeat.handle_response(200, {"signed_entitlement_token": first_token})
    assert replay.action == HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE and replay.reason == "TOKEN_REPLAYED"
    assert erp.current_state().reason == "LICENSE_SUSPENDED"

    owner.set_status(lic["license_id"], "ACTIVE")
    assert client.post("/api/v1/license/validate", headers=headers).json()["result"]["action"] == "LEASE_EXTENDED"
    assert erp.current_state().mode == LicenseMode.FULL

    owner.set_status(lic["license_id"], "REVOKED")
    client.post("/api/v1/license/validate", headers=headers)
    state = erp.current_state()
    assert state.mode == LicenseMode.READ_ONLY and state.reason == "LICENSE_REVOKED"


# 9 ----------------------------------------------------------------------------
def test_authority_outage_keeps_the_lease(client, erp, owner, company_code):
    lic = owner.license(owner.customer(company_code))
    assert _activate(client, _admin(client), lic["license_key"]).status_code == 200
    erp.components.client = LicensingClient("http://127.0.0.1:9", timeout=3)  # real connection refused
    result = erp.validate_now()
    assert result["action"] == "KEPT_EXISTING_LEASE"
    assert erp.current_state().mode == LicenseMode.FULL
    assert erp.public_status()["authority_unreachable"] is True


# 12 ---------------------------------------------------------------------------
def test_trial_then_commercial(client, erp, owner, company_code):
    headers = _admin(client)
    trial = client.post("/api/v1/license/trial", json={"company_name": "Essai QA SARL"}, headers=headers)
    assert trial.status_code == 200, trial.text
    assert trial.json()["license_type"] == "TRIAL" and trial.json()["mode"] == "FULL"
    assert trial.json()["company_code"].startswith("TRIAL-")
    again = client.post("/api/v1/license/trial", json={"company_name": "Essai QA SARL"}, headers=headers)
    assert again.status_code == 400  # one trial per installation (authority rule)

    lic = owner.license(owner.customer(company_code))
    res = _activate(client, headers, lic["license_key"])
    assert res.status_code == 200, res.text
    assert res.json()["license_type"] == "COMMERCIAL" and res.json()["mode"] == "FULL"
    # next validation keeps the commercial license (the trial was superseded by the authority)
    time.sleep(1.1)  # authority iat has 1 s resolution; real validations are 24 h apart
    assert client.post("/api/v1/license/validate", headers=headers).json()["result"]["action"] == "LEASE_EXTENDED"
    assert erp.public_status()["license_type"] == "COMMERCIAL"


# 7 + company binding ------------------------------------------------------------
def test_wrong_pinned_key_rejects_authority_tokens(client, owner, company_code, tmp_path):
    wrong_keys = tmp_path / "wrong_keys"
    FakeAuthority(kid=sorted(p.stem.replace("_public", "") for p in Path(KEYS_DIR).glob("*.pem"))[0]).write_public_key(wrong_keys)
    wipe_licensing_state(engine)
    runtime.reset(make_config(tmp_path, wrong_keys, company_code=company_code, api_url=R2_URL), engine)
    try:
        lic = owner.license(owner.customer(company_code))
        res = _activate(client, _admin(client), lic["license_key"])
        assert res.status_code == 400 and res.json()["error"]["details"]["reason"] == "INVALID_SIGNATURE"
        assert runtime.current_state().mode == LicenseMode.UNLICENSED
    finally:
        wipe_licensing_state(engine)
        runtime.reset(None)


def test_license_of_another_company_is_rejected(client, erp, owner):
    lic = owner.license(owner.customer(f"QA-OTHER-{uuid.uuid4().hex[:6].upper()}"))
    res = _activate(client, _admin(client), lic["license_key"])
    assert res.status_code == 400 and res.json()["error"]["details"]["reason"] == "COMPANY_IDENTITY_MISMATCH"
    assert erp.current_state().mode == LicenseMode.UNLICENSED


# 14, 15, 16 -------------------------------------------------------------------
def test_restart_login_and_roles_after_activation(client, erp, owner, company_code):
    lic = owner.license(owner.customer(company_code))
    headers = _admin(client)
    assert _activate(client, headers, lic["license_key"]).status_code == 200
    iid, cfg = erp.installation_id, erp.config

    erp.reset(cfg, engine)  # backend restart
    erp.ensure_initialized()
    assert erp.installation_id == iid and erp.current_state().mode == LicenseMode.FULL
    time.sleep(1.1)  # authority iat has 1 s resolution
    assert erp.validate_now()["action"] == "LEASE_EXTENDED"  # stored token still accepted as proof

    # existing roles & permissions still enforced with a valid license
    perms = {p["code"]: p["id"] for p in client.get("/api/v1/permissions", headers=headers).json()}
    role = client.post("/api/v1/roles", json={"name": f"R2QA_{uuid.uuid4().hex[:6]}", "permission_ids": [perms["products.view"]]}, headers=headers)
    assert role.status_code in (200, 201), role.text
    email = f"r2qa_{uuid.uuid4().hex[:6]}@example.com"
    user = client.post("/api/v1/users", json={"email": email, "password": "Password123!", "first_name": "R2", "last_name": "QA",
                                               "role_ids": [role.json()["id"]]}, headers=headers)
    assert user.status_code in (200, 201), user.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    uh = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/api/v1/products", headers=uh).status_code == 200
    assert client.get("/api/v1/users", headers=uh).status_code == 403              # RBAC unchanged
    assert client.post("/api/v1/license/activate", json={"license_key": lic["license_key"]}, headers=uh).status_code == 403
    assert client.get("/api/v1/license/details", headers=uh).status_code == 403    # admin-only details
    assert client.get("/api/v1/license/status").json()["mode"] == "FULL"            # public summary


# Security: no license key and no token in the logs ------------------------------------------
def test_license_key_and_token_never_logged(client, erp, owner, company_code, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    lic = owner.license(owner.customer(company_code))
    headers = _admin(client)
    assert _activate(client, headers, lic["license_key"]).status_code == 200
    time.sleep(1.1)
    client.post("/api/v1/license/validate", headers=headers)
    with engine.begin() as conn:
        token = conn.execute(sa.text("SELECT signed_token FROM erp_licensing_state WHERE id = 1")).scalar()
    logged = caplog.text
    assert lic["license_key"] not in logged
    assert token not in logged and token.split(".")[2] not in logged
    details = client.get("/api/v1/license/details", headers=headers).text
    assert token.split(".")[2] not in details and lic["license_key"] not in details
