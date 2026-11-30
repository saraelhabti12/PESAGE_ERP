"""
Local (offline-capable) verification of PESAGE entitlement tokens.

Implements the checklist of LICENSING_INTEGRATION_DESIGN.md section 12.2:

  1. Header: alg == "EdDSA", typ == "PESAGE-LIC", kid present in the PINNED ring
  2. Ed25519 signature over "<header>.<payload>"
  3. iss == "pesage-licensing-authority"
  4. aud == "pesage-erp"
  5. sub == this server's installation_id
  6. company identity: company_code and/or ice_tax_id match the local profile
  7. ver >= highest version already accepted (anti-replay)
  8. iat <= now + 5 min (skew tolerance applies to issuance ONLY)
  9. status == "ACTIVE"
 10. now <= lease_until  (strict, no skew, no grace)
 11. now <= exp          (strict, no skew, no grace)

Lease hardening: for ONLINE tokens the effective lease is
    min(lease_until, iat + 7 days, exp)
so even a misconfigured authority or an old token carrying a longer lease (or
a legacy "grace_days" claim, which is ignored) can never extend the offline
window beyond seven days.

Offline bundles (offline=true, use="offline_bundle") must carry their own signed
`bundle_exp` which equals lease_until; they are valid until min(bundle_exp, exp).
"""
import base64
import binascii
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from cryptography.exceptions import InvalidSignature

from . import errors
from .keyring import TrustedKeyRing

ISSUER = "pesage-licensing-authority"
AUDIENCE = "pesage-erp"
TOKEN_TYPE = "PESAGE-LIC"
ISSUANCE_SKEW = timedelta(minutes=5)
MAX_ONLINE_LEASE = timedelta(days=7)
MAX_TOKEN_LENGTH = 16_384


def _b64decode(segment: str) -> bytes:
    if not segment or "=" in segment or len(segment) % 4 == 1:
        raise errors.MalformedTokenError("invalid base64url segment")
    try:
        return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))
    except (binascii.Error, ValueError) as exc:
        raise errors.MalformedTokenError("invalid base64url segment") from exc


def _json(segment: str) -> Dict[str, Any]:
    try:
        value = json.loads(_b64decode(segment).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise errors.MalformedTokenError("invalid JSON segment") from exc
    if not isinstance(value, dict):
        raise errors.MalformedTokenError("JSON segment is not an object")
    return value


def _ts(value: Any, name: str) -> datetime:
    if isinstance(value, bool) or not isinstance(value, int):
        raise errors.MalformedTokenError(f"claim '{name}' must be an integer timestamp")
    return datetime.fromtimestamp(value, tz=timezone.utc)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class VerifiedEntitlement:
    """Claims of a token whose signature and identity were verified."""

    claims: Dict[str, Any]
    kid: str
    raw_token: str = field(repr=False)

    @property
    def status(self) -> str:
        return str(self.claims.get("status"))

    @property
    def version(self) -> int:
        return int(self.claims.get("ver", 0))

    @property
    def is_offline_bundle(self) -> bool:
        return bool(self.claims.get("offline"))

    @property
    def issued_at(self) -> datetime:
        return _ts(self.claims["iat"], "iat")

    @property
    def expires_at(self) -> datetime:
        return _ts(self.claims["exp"], "exp")

    @property
    def lease_until(self) -> datetime:
        """Effective operating boundary (never more than 7 days after iat for online tokens)."""
        lease = _ts(self.claims["lease_until"], "lease_until")
        if self.is_offline_bundle:
            return min(lease, _ts(self.claims["bundle_exp"], "bundle_exp"), self.expires_at)
        return min(lease, self.issued_at + MAX_ONLINE_LEASE, self.expires_at)

    @property
    def license_id(self) -> str:
        return str(self.claims.get("lic_id", ""))

    @property
    def features(self) -> Dict[str, Any]:
        return dict(self.claims.get("features") or {})


class TokenVerifier:
    def __init__(
        self,
        keyring: TrustedKeyRing,
        installation_id: str,
        company_code: Optional[str] = None,
        ice_tax_id: Optional[str] = None,
        issuer: str = ISSUER,
        audience: str = AUDIENCE,
    ) -> None:
        if not company_code and not ice_tax_id:
            raise ValueError("A local company_code or ice_tax_id is required to bind tokens to this company")
        self.keyring = keyring
        self.installation_id = str(installation_id).lower()
        self.company_code = company_code.strip().upper() if company_code else None
        self.ice_tax_id = ice_tax_id.strip() if ice_tax_id else None
        self.issuer = issuer
        self.audience = audience

    # ------------------------------------------------------------------
    def verify_authenticity(
        self,
        token: str,
        now: Optional[datetime] = None,
        min_version: int = 0,
        expected_license_id: Optional[str] = None,
    ) -> VerifiedEntitlement:
        """
        Steps 1-8: proves the token was signed by the authority for THIS
        installation and company, is not a replay, and was not issued in the
        future. It does NOT require status ACTIVE or an unexpired lease, so it is
        also used to accept a signed revocation from the authority.

        Anti-replay (token versions are scoped to ONE license):
        * expected_license_id is None (default, backward compatible): min_version
          is enforced unconditionally, exactly as in SDK 1.1.x.
        * expected_license_id equals the token's lic_id: min_version is enforced.
        * expected_license_id is a DIFFERENT id, or "" (stored identity unknown):
          the token belongs to another license, whose versions start again at 1,
          so min_version of the stored license does not apply. Ordering between
          licenses is then enforced by the store (newer authority iat AND, for a
          known different license, status ACTIVE; see store._NEWER_PREDICATE).
        """
        now = now or utcnow()
        if not isinstance(token, str) or len(token) > MAX_TOKEN_LENGTH:
            raise errors.MalformedTokenError("token missing or too long")
        parts = token.strip().split(".")
        if len(parts) != 3:
            raise errors.MalformedTokenError("expected three dot-separated segments")
        header_b64, payload_b64, sig_b64 = parts
        header = _json(header_b64)

        if header.get("alg") != "EdDSA":
            raise errors.MalformedTokenError(f"unsupported algorithm {header.get('alg')!r}")
        if header.get("typ") != TOKEN_TYPE:
            raise errors.MalformedTokenError("unexpected token type")
        if "crit" in header:
            raise errors.MalformedTokenError("unsupported critical header")
        kid = header.get("kid")
        public_key = self.keyring.get(kid) if isinstance(kid, str) else None
        if public_key is None:
            raise errors.UntrustedKeyError(f"signing key {kid!r} is not pinned in this ERP release")

        signature = _b64decode(sig_b64)
        if len(signature) != 64:
            raise errors.SignatureError("invalid signature length")
        try:
            public_key.verify(signature, f"{header_b64}.{payload_b64}".encode("ascii"))
        except InvalidSignature as exc:
            raise errors.SignatureError("signature verification failed") from exc

        claims = _json(payload_b64)
        for required in ("iss", "aud", "sub", "lic_id", "status", "iat", "exp", "lease_until", "ver"):
            if required not in claims:
                raise errors.MalformedTokenError(f"missing claim '{required}'")

        if claims["iss"] != self.issuer:
            raise errors.IssuerMismatchError("invalid issuer")
        if claims["aud"] != self.audience:
            raise errors.AudienceMismatchError("invalid audience")
        if str(claims["sub"]).lower() != self.installation_id:
            raise errors.InstallationMismatchError("token was issued to another installation")
        self._check_company(claims)

        if isinstance(claims["ver"], bool) or not isinstance(claims["ver"], int):
            raise errors.MalformedTokenError("claim 'ver' must be an integer")

        # Anti-replay protection, scoped to the license (see docstring). The Antigravity
        # draft dropped min_version whenever expected_license_id was not supplied, which
        # silently disabled replay protection for every existing caller (R2 fix).
        token_lic_id = str(claims["lic_id"])
        if expected_license_id is not None and expected_license_id != token_lic_id:
            effective_min_ver = 1
        else:
            effective_min_ver = min_version
        if claims["ver"] < effective_min_ver:
            raise errors.TokenReplayError(f"token version {claims['ver']} < accepted version {effective_min_ver}")

        iat = _ts(claims["iat"], "iat")
        _ts(claims["exp"], "exp")
        _ts(claims["lease_until"], "lease_until")
        if iat > now + ISSUANCE_SKEW:
            raise errors.ClockSkewError("token issued in the future (local clock behind or token forged)")

        if claims.get("offline"):
            if claims.get("use") != "offline_bundle" or "bundle_exp" not in claims:
                raise errors.TokenKindError("offline bundle without its own signed expiry")
            if claims["bundle_exp"] != claims["lease_until"]:
                raise errors.TokenKindError("offline bundle expiry inconsistent")
            _ts(claims["bundle_exp"], "bundle_exp")
        elif claims.get("use", "online_lease") != "online_lease":
            raise errors.TokenKindError("unexpected token use")

        return VerifiedEntitlement(claims=claims, kid=kid, raw_token=token)

    def _check_company(self, claims: Dict[str, Any]) -> None:
        token_ice = (claims.get("ice_tax_id") or "").strip() or None
        token_code = (claims.get("company_code") or "").strip().upper() or None
        token_type = (claims.get("type") or "").strip().upper()
        matched = False
        if self.ice_tax_id and token_ice:
            if token_ice != self.ice_tax_id:
                raise errors.CompanyIdentityMismatchError("ICE / tax id mismatch")
            matched = True
        # Evaluation trials are issued to an anonymous TRIAL-* customer (no ICE): the
        # authority cannot know the ERP's company code yet. A trial token is still bound
        # to THIS installation (sub, checked above), so it is accepted on that basis, but
        # only when it is genuinely a trial (type TRIAL, TRIAL-* code, no ICE). A trial
        # token carrying an ICE must match it (checked above).
        is_trial_identity = token_type == "TRIAL" and bool(token_code) and token_code.startswith("TRIAL-")
        if is_trial_identity:
            matched = True
        elif self.company_code:
            if token_code != self.company_code:
                raise errors.CompanyIdentityMismatchError("company code mismatch")
            matched = True
        if not matched:
            raise errors.CompanyIdentityMismatchError("token carries no company identity matching this ERP")

    # ------------------------------------------------------------------
    def verify(
        self,
        token: str,
        now: Optional[datetime] = None,
        min_version: int = 0,
        expect_offline: Optional[bool] = None,
        expected_license_id: Optional[str] = None,
    ) -> VerifiedEntitlement:
        """Full checklist (1-11): the token currently grants FULL (write) access."""
        now = now or utcnow()
        ent = self.verify_authenticity(token, now=now, min_version=min_version, expected_license_id=expected_license_id)
        if expect_offline is not None and ent.is_offline_bundle != expect_offline:
            raise errors.TokenKindError("offline bundle expected" if expect_offline else "online lease expected")
        if ent.status != "ACTIVE":
            raise errors.LicenseInactiveError(f"license status is {ent.status}")
        if now > ent.expires_at:
            raise errors.ContractExpiredError("contract term ended")
        if now > ent.lease_until:
            if ent.is_offline_bundle:
                raise errors.BundleExpiredError("offline bundle validity ended")
            raise errors.LeaseExpiredError("offline lease ended; online validation required")
        return ent
