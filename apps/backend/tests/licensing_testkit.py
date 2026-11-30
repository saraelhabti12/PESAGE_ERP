"""
Test kit for the licensing integration (tests only, never imported by the application).

`FakeAuthority` signs tokens with the SAME format and claims as PESAGE Licensing R2
(`backend/app/services/token_service.py`, schema 2) using an ephemeral Ed25519 key, so the
ERP + SDK verification can be exercised offline (tampering, expiry, replay, wrong key...).
End-to-end tests against the real R2 server are in test_licensing_r2_integration.py.
"""
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import sqlalchemy as sa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from app.licensing.licensing_config import LicensingConfig
from app.models.licensing_state_model import erp_licensing_state


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


class FakeAuthority:
    def __init__(self, kid: str = "pesage-test-2026-v1") -> None:
        self.kid = kid
        self.private_key = ed25519.Ed25519PrivateKey.generate()

    def public_pem(self) -> str:
        return self.private_key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode()

    def write_public_key(self, directory: Path) -> Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{self.kid}_public.pem"
        path.write_text(self.public_pem(), encoding="utf-8")
        return path

    def token(
        self,
        installation_id: str,
        *,
        company_code: Optional[str] = "PES-TEST-01",
        ice_tax_id: Optional[str] = None,
        status: str = "ACTIVE",
        ver: int = 1,
        lic_id: Optional[str] = None,
        license_type: str = "COMMERCIAL",
        iat: Optional[datetime] = None,
        exp: Optional[datetime] = None,
        lease_days: int = 7,
        lease_until: Optional[datetime] = None,
        offline_days: Optional[int] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> str:
        now = (iat or datetime.now(timezone.utc)).replace(microsecond=0)
        exp = exp or (now + timedelta(days=365))
        if lease_until is None:
            if status != "ACTIVE":
                lease_until = now
            elif offline_days is not None:
                lease_until = min(now + timedelta(days=offline_days), exp)
            else:
                lease_until = min(now + timedelta(days=lease_days), exp)
        claims: Dict[str, Any] = {
            "schema": 2,
            "jti": str(uuid.uuid4()),
            "iss": "pesage-licensing-authority",
            "aud": "pesage-erp",
            "sub": installation_id,
            "lic_id": lic_id or "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            "company": "Pesage Test SARL",
            "company_code": company_code,
            "ice_tax_id": ice_tax_id,
            "type": license_type,
            "status": status,
            "iat": int(now.timestamp()),
            "server_time": now.isoformat(),
            "exp": int(exp.timestamp()),
            "lease_until": int(lease_until.timestamp()),
            "ver": ver,
            "offline": offline_days is not None,
            "use": "offline_bundle" if offline_days is not None else "online_lease",
            "max_inst": 1,
            "features": {"commercial": True},
        }
        if offline_days is not None:
            claims["bundle_exp"] = claims["lease_until"]
            claims["bundle_validity_days"] = offline_days
        if extra:
            claims.update(extra)
        header = {"alg": "EdDSA", "kid": self.kid, "typ": "PESAGE-LIC"}
        h = b64url(json.dumps(header, separators=(",", ":")).encode())
        p = b64url(json.dumps(claims, separators=(",", ":")).encode())
        sig = self.private_key.sign(f"{h}.{p}".encode("ascii"))
        return f"{h}.{p}.{b64url(sig)}"

    @staticmethod
    def response(token: str) -> Dict[str, Any]:
        return {"signed_entitlement_token": token}


def tamper_payload(token: str, **changes: Any) -> str:
    """Change claims WITHOUT re-signing (what an attacker editing the token would do)."""
    h, p, s = token.split(".")
    claims = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
    claims.update(changes)
    return f"{h}.{b64url(json.dumps(claims, separators=(',', ':')).encode())}.{s}"


def make_config(tmp_path: Path, keys_dir: Path, *, company_code: Optional[str] = "PES-TEST-01",
                api_url: str = "http://127.0.0.1:9", enabled: bool = True,
                ice_tax_id: Optional[str] = None) -> LicensingConfig:
    return LicensingConfig(
        enabled=enabled,
        forced_on_in_production=False,
        api_url=api_url,
        trusted_keys_dir=keys_dir,
        company_code=company_code,
        ice_tax_id=ice_tax_id,
        installation_id_file=tmp_path / "data" / "installation.id",
        validation_interval_hours=24,
        retry_interval_minutes=60,
        http_timeout_seconds=5.0,
        support_contact="support@pesage-test.ma",
        erp_version="test",
    )


def wipe_licensing_state(engine) -> None:
    """Disposable test databases only: remove the licensing row (business data untouched)."""
    with engine.begin() as conn:
        conn.execute(sa.delete(erp_licensing_state))


def standalone_engine(path: Path):
    """A separate small SQLite database holding only erp_licensing_state (a second installation)."""
    eng = sa.create_engine(f"sqlite:///{path}")
    erp_licensing_state.create(eng, checkfirst=True)
    return eng
