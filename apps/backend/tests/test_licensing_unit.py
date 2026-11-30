"""
Licensing integration tests that need NO licensing server.

The real ERP application (FastAPI app, middleware, routes, database) is used. Tokens are
signed by a test authority key in the exact R2 format (tests/licensing_testkit.py) and
installed through the SDK HeartbeatProcessor, exactly like an authority response.
"""
import random
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from app.core.config import settings
from app.db.database import engine
from app.licensing import licensing_config
from app.licensing.licensing_service import LicensingRuntime, runtime
from app.licensing.pg_store import SqlLicenseStateStore
from app.licensing.route_policy import build_route_policy
from app.licensing.sdk.pesage_license_client import ActionClass, HeartbeatAction, LicenseMode
from app.licensing.sdk.pesage_license_client.client import AuthorityUnreachable, LicensingClient
from app.licensing.sdk.pesage_license_client.store import SqliteLicenseStateStore
from tests.licensing_testkit import FakeAuthority, make_config, standalone_engine, tamper_payload, wipe_licensing_state

UTC = timezone.utc
ADMIN = {"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD}


@pytest.fixture
def authority():
    return FakeAuthority()


@pytest.fixture
def lic(tmp_path, authority):
    """The application's licensing runtime, enabled and configured for an isolated test installation."""
    keys = tmp_path / "keys"
    authority.write_public_key(keys)
    wipe_licensing_state(engine)
    runtime.reset(make_config(tmp_path, keys), engine)
    runtime.ensure_initialized()
    assert runtime.config_error is None, runtime.config_error
    yield runtime
    wipe_licensing_state(engine)
    runtime.reset(None)  # back to the environment configuration


def _admin_headers(client):
    res = client.post("/api/v1/auth/login", json=ADMIN)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _install(rt, token):
    return rt.components.heartbeat.handle_response(200, FakeAuthority.response(token))


def _create_category(client, headers, name="Cat licence"):
    code = "LIC-" + str(random.randint(10000, 99999))
    return client.post("/api/v1/categories", json={"name": f"{name} {code}", "code": code}, headers=headers)


# ---------------------------------------------------------------------------
# 1, 19 — no license: activation reachable, business blocked by the BACKEND
# ---------------------------------------------------------------------------
def test_starts_unlicensed_and_blocks_business_routes(client, lic):
    status = client.get("/api/v1/license/status").json()
    assert status["mode"] == "UNLICENSED" and status["reason"] == "NOT_ACTIVATED"
    assert status["licensing_enabled"] is True and status["activated"] is False

    headers = _admin_headers(client)                       # login still works
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    res = client.get("/api/v1/products", headers=headers)  # reads blocked when unlicensed
    assert res.status_code == 403
    assert res.json()["error"]["details"]["reason"] == "LICENSE_REQUIRED"
    assert _create_category(client, headers).status_code == 403
    # licensing pages remain available
    details = client.get("/api/v1/license/details", headers=headers)
    assert details.status_code == 200 and details.json()["installation_id"] == lic.installation_id
    assert "signed_token" not in details.text


def test_activation_endpoints_require_an_administrator(client, lic):
    headers = _admin_headers(client)
    perms = client.get("/api/v1/permissions", headers=headers)  # unlicensed: business routes blocked
    assert perms.status_code == 403
    assert client.post("/api/v1/license/activate", json={"license_key": "PES-AAAA-BBBB-CCCC"}).status_code == 401


# ---------------------------------------------------------------------------
# 4, 17, 18 — verified token -> FULL; modules usable; enforcement in backend
# ---------------------------------------------------------------------------
def test_valid_signed_token_enables_the_erp(client, lic, authority):
    result = _install(lic, authority.token(lic.installation_id))
    assert result.action == HeartbeatAction.LEASE_EXTENDED
    state = lic.current_state()
    assert state.mode == LicenseMode.FULL and state.reason == "OK"

    headers = _admin_headers(client)
    assert client.get("/api/v1/products", headers=headers).status_code == 200
    created = _create_category(client, headers)
    assert created.status_code in (200, 201), created.text
    details = client.get("/api/v1/license/details", headers=headers).json()
    assert details["customer"] == "Pesage Test SARL" and details["license_type"] == "COMMERCIAL"
    assert details["max_installations"] == 1 and details["token_version"] == 1


# ---------------------------------------------------------------------------
# 5 — tampered token rejected (response and stored state)
# ---------------------------------------------------------------------------
def test_tampered_token_is_rejected(lic, authority):
    good = authority.token(lic.installation_id)
    forged = tamper_payload(good, exp=int((datetime.now(UTC) + timedelta(days=3650)).timestamp()))
    result = _install(lic, forged)
    assert result.action == HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE and result.reason == "INVALID_SIGNATURE"
    assert lic.current_state().mode == LicenseMode.UNLICENSED

    # someone edits the token directly in the database
    _install(lic, good)
    with engine.begin() as conn:
        conn.execute(sa.text("UPDATE erp_licensing_state SET signed_token = :t WHERE id = 1"), {"t": forged})
    lic.invalidate_cache()
    state = lic.current_state()
    assert state.mode == LicenseMode.UNLICENSED and state.reason == "INVALID_SIGNATURE"


# ---------------------------------------------------------------------------
# 6 — expired contract -> read-only (reads allowed, writes 402)
# ---------------------------------------------------------------------------
def test_expired_contract_is_read_only(client, lic, authority):
    now = datetime.now(UTC)
    token = authority.token(lic.installation_id, iat=now - timedelta(days=3), exp=now - timedelta(hours=1))
    _install(lic, token)
    state = lic.current_state()
    assert state.mode == LicenseMode.READ_ONLY and state.reason == "CONTRACT_EXPIRED"

    headers = _admin_headers(client)
    assert client.get("/api/v1/products", headers=headers).status_code == 200
    blocked = _create_category(client, headers)
    assert blocked.status_code == 402
    assert blocked.json()["error"]["details"]["reason"] == "LICENSE_READ_ONLY_LOCKOUT"
    assert client.get("/api/v1/exports/products", headers=headers).status_code == 200  # in-memory export allowed


# ---------------------------------------------------------------------------
# 7 — wrong public key
# ---------------------------------------------------------------------------
def test_token_signed_by_unpinned_key_is_rejected(lic):
    impostor_same_kid = FakeAuthority()  # same kid, different key
    result = _install(lic, impostor_same_kid.token(lic.installation_id))
    assert result.action == HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE and result.reason == "INVALID_SIGNATURE"
    impostor_other_kid = FakeAuthority(kid="attacker-key")
    result = _install(lic, impostor_other_kid.token(lic.installation_id))
    assert result.reason == "UNTRUSTED_SIGNING_KEY"
    assert lic.current_state().mode == LicenseMode.UNLICENSED


def test_token_for_another_installation_or_company_is_rejected(lic, authority):
    other = "11111111-2222-4333-8444-555555555555"
    assert _install(lic, authority.token(other)).reason == "INSTALLATION_MISMATCH"
    assert _install(lic, authority.token(lic.installation_id, company_code="OTHER-CO")).reason == "COMPANY_IDENTITY_MISMATCH"
    assert lic.current_state().mode == LicenseMode.UNLICENSED


# ---------------------------------------------------------------------------
# 8 — signed revocation / suspension -> read-only; unsigned errors never revoke
# ---------------------------------------------------------------------------
def test_signed_revocation_moves_to_read_only(client, lic, authority):
    _install(lic, authority.token(lic.installation_id, ver=1))
    # unsigned 403 (proxy/attacker) is ignored
    assert lic.components.heartbeat.handle_response(403, {"error": "revoked"}).action == HeartbeatAction.KEPT_EXISTING_LEASE
    assert lic.current_state().mode == LicenseMode.FULL
    result = _install(lic, authority.token(lic.installation_id, ver=2, status="REVOKED"))
    assert result.action == HeartbeatAction.STATUS_CHANGE_APPLIED
    state = lic.current_state()
    assert state.mode == LicenseMode.READ_ONLY and state.reason == "LICENSE_REVOKED"
    headers = _admin_headers(client)
    assert _create_category(client, headers).status_code == 402
    assert client.get("/api/v1/categories", headers=headers).status_code == 200


# ---------------------------------------------------------------------------
# 9 — temporary outage keeps the lease
# ---------------------------------------------------------------------------
def test_network_outage_keeps_the_current_lease(lic, authority):
    _install(lic, authority.token(lic.installation_id))

    def unreachable(method, url, payload, timeout):
        raise AuthorityUnreachable("URLError")

    lic.components.client = LicensingClient("http://127.0.0.1:9", transport=unreachable)
    result = lic.validate_now()
    assert result["action"] == "KEPT_EXISTING_LEASE"
    assert lic.current_state().mode == LicenseMode.FULL
    status = lic.public_status()
    assert status["authority_unreachable"] is True and status["last_attempt_result"] == "NETWORK_UNREACHABLE"

    def server_error(method, url, payload, timeout):
        return 503, None

    lic.components.client = LicensingClient("http://127.0.0.1:9", transport=server_error)
    assert lic.validate_now()["action"] == "KEPT_EXISTING_LEASE"
    assert lic.current_state().mode == LicenseMode.FULL


# ---------------------------------------------------------------------------
# 10 — lease expiration (7-day offline window) -> read-only; window capped at 7 days
# ---------------------------------------------------------------------------
def test_lease_expiration_triggers_read_only(lic, authority):
    now = datetime.now(UTC)
    _install(lic, authority.token(lic.installation_id, iat=now - timedelta(days=8), lease_until=now - timedelta(days=1)))
    state = lic.current_state()
    assert state.mode == LicenseMode.READ_ONLY and state.reason == "LEASE_EXPIRED"


def test_online_lease_never_exceeds_seven_days(lic, authority):
    now = datetime.now(UTC)
    token = authority.token(lic.installation_id, iat=now - timedelta(days=8), lease_until=now + timedelta(days=30), ver=1)
    _install(lic, token)
    assert lic.current_state().reason == "LEASE_EXPIRED"  # iat + 7 days already passed


def test_clock_rollback_is_detected(lic, authority):
    _install(lic, authority.token(lic.installation_id))
    lic.components.store.advance_last_known_good_time(datetime.now(UTC) + timedelta(days=2))
    lic.invalidate_cache()
    state = lic.current_state()
    assert state.mode == LicenseMode.READ_ONLY and state.reason == "CLOCK_ROLLBACK_SUSPECTED"


# ---------------------------------------------------------------------------
# 12, 13 — trial -> commercial; older token replay rejected
# ---------------------------------------------------------------------------
def test_trial_to_commercial_transition(lic, authority):
    trial_lic = "aaaaaaaa-0000-4000-8000-000000000001"
    commercial_lic = "bbbbbbbb-0000-4000-8000-000000000002"
    now = datetime.now(UTC).replace(microsecond=0)
    trial = authority.token(lic.installation_id, lic_id=trial_lic, license_type="TRIAL", company_code="TRIAL-1A2B3C4D5E",
                            ver=3, iat=now - timedelta(minutes=2))
    assert _install(lic, trial).action == HeartbeatAction.LEASE_EXTENDED
    assert lic.public_status()["license_type"] == "TRIAL"

    commercial = authority.token(lic.installation_id, lic_id=commercial_lic, ver=1, iat=now)
    assert _install(lic, commercial).action == HeartbeatAction.LEASE_EXTENDED  # ver 1 accepted after trial ver 3
    assert lic.public_status()["license_type"] == "COMMERCIAL"

    # the superseded trial's late DEACTIVATED token must not displace the commercial license
    late_trial = authority.token(lic.installation_id, lic_id=trial_lic, license_type="TRIAL",
                                 company_code="TRIAL-1A2B3C4D5E", ver=4, status="DEACTIVATED", iat=now + timedelta(seconds=1))
    assert _install(lic, late_trial).action == HeartbeatAction.IGNORED_STALE_RESPONSE
    assert lic.current_state().mode == LicenseMode.FULL


def test_older_token_replay_is_rejected(lic, authority):
    now = datetime.now(UTC).replace(microsecond=0)
    v1 = authority.token(lic.installation_id, ver=1, iat=now - timedelta(minutes=5))
    v2 = authority.token(lic.installation_id, ver=2, iat=now - timedelta(minutes=1), status="SUSPENDED")
    _install(lic, v1)
    _install(lic, v2)
    replay = _install(lic, v1)
    assert replay.action == HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE and replay.reason == "TOKEN_REPLAYED"
    assert lic.current_state().reason == "LICENSE_SUSPENDED"
    # same version, older issuance (out-of-order heartbeat) is ignored
    v2_older = authority.token(lic.installation_id, ver=2, iat=now - timedelta(minutes=3))
    assert _install(lic, v2_older).action == HeartbeatAction.IGNORED_STALE_RESPONSE


# ---------------------------------------------------------------------------
# Offline bundle import (air-gapped installations)
# ---------------------------------------------------------------------------
def test_offline_bundle_import(client, lic, authority):
    headers = _admin_headers(client)
    online_token = authority.token(lic.installation_id)
    refused = client.post("/api/v1/license/offline-bundle", json={"bundle": online_token}, headers=headers)
    assert refused.status_code == 400 and refused.json()["error"]["details"]["reason"] == "WRONG_TOKEN_KIND"
    bundle = authority.token(lic.installation_id, offline_days=30)
    ok = client.post("/api/v1/license/offline-bundle", json={"bundle": bundle}, headers=headers)
    assert ok.status_code == 200, ok.text
    assert ok.json()["mode"] == "FULL" and ok.json()["offline_bundle"] is True


# ---------------------------------------------------------------------------
# 14 — restart keeps identity and state
# ---------------------------------------------------------------------------
def test_restart_preserves_licensing_state(tmp_path, lic, authority):
    _install(lic, authority.token(lic.installation_id))
    iid, cfg = lic.installation_id, lic.config
    lic.reset(cfg, engine)          # simulates a backend restart (new process state)
    lic.ensure_initialized()
    assert lic.installation_id == iid and lic.identity_action == "VERIFIED"
    assert lic.current_state().mode == LicenseMode.FULL


# ---------------------------------------------------------------------------
# Identity safety, configuration safety
# ---------------------------------------------------------------------------
def test_identity_conflict_halts_licensing_but_keeps_diagnostics(client, lic, authority):
    _install(lic, authority.token(lic.installation_id))
    cfg = lic.config
    cfg.installation_id_file.write_text("9b2f6c9d-1234-4567-89ab-cdef01234567\n", encoding="utf-8")  # cloned/other disk
    lic.reset(cfg, engine)
    lic.ensure_initialized()
    assert lic.config_error == "INSTALLATION_IDENTITY_CONFLICT"
    assert client.get("/api/v1/license/status").json()["reason"] == "INSTALLATION_IDENTITY_CONFLICT"
    headers = _admin_headers(client)
    assert client.get("/api/v1/products", headers=headers).status_code == 403
    res = client.post("/api/v1/license/activate", json={"license_key": "PESAGE-AAAA-BBBB-CCCC"}, headers=headers)
    assert res.status_code == 409 and res.json()["error"]["details"]["reason"] == "INSTALLATION_IDENTITY_CONFLICT"


def test_private_key_in_trusted_keys_is_refused(tmp_path, authority):
    keys = tmp_path / "keys"
    keys.mkdir()
    from cryptography.hazmat.primitives import serialization

    (keys / "leaked_private.pem").write_bytes(
        authority.private_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    )
    rt = LicensingRuntime(engine=standalone_engine(tmp_path / "s.db"), config=make_config(tmp_path, keys))
    rt.ensure_initialized()
    assert rt.config_error == "TRUSTED_KEYS_INVALID"
    assert rt.current_state().mode == LicenseMode.UNLICENSED


def test_missing_company_identity_or_keys_or_https(tmp_path, authority):
    keys = tmp_path / "keys"
    authority.write_public_key(keys)
    for cfg, expected in (
        (make_config(tmp_path / "a", keys, company_code=None), "COMPANY_IDENTITY_NOT_CONFIGURED"),
        (make_config(tmp_path / "b", tmp_path / "empty"), "NO_TRUSTED_KEYS"),
        (make_config(tmp_path / "c", keys, api_url="http://licence.example.com"), "LICENSING_API_URL_INVALID"),
    ):
        (tmp_path / "empty").mkdir(exist_ok=True)
        rt = LicensingRuntime(engine=standalone_engine(tmp_path / f"{expected}.db"), config=cfg)
        rt.ensure_initialized()
        assert rt.config_error == expected


def test_licensing_cannot_be_disabled_in_production(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "LICENSING_ENABLED", False)
    cfg = licensing_config.load_config()
    assert cfg.enabled is True and cfg.forced_on_in_production is True
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    assert licensing_config.load_config().enabled is False


# ---------------------------------------------------------------------------
# Store: same ordering semantics as the SDK reference store
# ---------------------------------------------------------------------------
def test_sql_store_matches_sdk_reference_ordering(tmp_path, authority):
    rnd = random.Random(20261127)
    iid = "8047b65f-581f-4894-9da1-fd0d7f70bd67"
    base = datetime.now(UTC).replace(microsecond=0)
    lic_ids = ["aaaaaaaa-0000-4000-8000-000000000001", "bbbbbbbb-0000-4000-8000-000000000002", None]
    for run in range(30):
        ref = SqliteLicenseStateStore(tmp_path / f"ref{run}.db")
        erp = SqlLicenseStateStore(standalone_engine(tmp_path / f"erp{run}.db"))
        for _ in range(25):
            ver = rnd.randint(1, 4)
            iat = base + timedelta(seconds=rnd.randint(-5, 5))
            status = rnd.choice(["ACTIVE", "ACTIVE", "REVOKED", "DEACTIVATED"])
            lic_id = rnd.choice(lic_ids)
            token = authority.token(iid, ver=ver, iat=iat, status=status, lic_id=lic_id or "x")
            args = dict(token=token, kid="k", version=ver, issued_at=iat, status=status,
                        lease_until=iat + timedelta(days=7), expires_at=iat + timedelta(days=365),
                        validated_at=iat, license_id=lic_id)
            a = ref.save_token_if_newer(**args)
            b = erp.save_token_if_newer(**args)
            assert a == b, (run, args["version"], status, lic_id)
            assert ref.load().signed_token == erp.load().signed_token
    # clock marker never moves backwards; installation id first writer wins
    erp.advance_last_known_good_time(base + timedelta(days=1))
    assert erp.advance_last_known_good_time(base) == base + timedelta(days=1)
    erp2 = SqlLicenseStateStore(standalone_engine(tmp_path / "id.db"))
    assert erp2.set_installation_id_if_absent(iid) == iid
    assert erp2.set_installation_id_if_absent("11111111-2222-4333-8444-555555555555") == iid


# ---------------------------------------------------------------------------
# Route classification (explicit, never by HTTP verb)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "method,path,expected",
    [
        ("OPTIONS", "/api/v1/sales", ActionClass.EXEMPT_LIFECYCLE),
        ("GET", "/health", ActionClass.EXEMPT_LIFECYCLE),
        ("POST", "/api/v1/auth/login", ActionClass.EXEMPT_LIFECYCLE),
        ("GET", "/api/v1/auth/me", ActionClass.EXEMPT_LIFECYCLE),
        ("PUT", "/api/v1/auth/me", ActionClass.MUTATION),
        ("POST", "/api/v1/auth/register", ActionClass.MUTATION),
        ("POST", "/api/v1/license/activate", ActionClass.EXEMPT_LIFECYCLE),
        ("GET", "/api/v1/license/status", ActionClass.EXEMPT_LIFECYCLE),
        ("GET", "/api/v1/invoices", ActionClass.READ_ONLY),
        ("GET", "/api/v1/exports/sales", ActionClass.READ_ONLY),
        ("POST", "/api/v1/sales", ActionClass.MUTATION),
        ("DELETE", "/api/v1/products/1", ActionClass.MUTATION),
        ("POST", "/api/v1/planning/check-reminders", ActionClass.MUTATION),
        ("POST", "/api/v1/notifications/1/read", ActionClass.MUTATION),
        ("PATCH", "/api/v1/unknown/route", ActionClass.MUTATION),
    ],
)
def test_route_classification(method, path, expected):
    assert build_route_policy().classify(method, path) == expected


def test_client_refuses_plain_http_to_remote_hosts():
    with pytest.raises(ValueError):
        LicensingClient("http://licensing.pesage.ma")
    LicensingClient("https://licensing.pesage.ma")
    LicensingClient("http://127.0.0.1:8100")
