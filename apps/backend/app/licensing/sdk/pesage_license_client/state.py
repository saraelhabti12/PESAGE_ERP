"""
Turn the stored, signed licensing state into an operating mode.

  FULL        everything allowed (now <= lease_until, now <= exp, status ACTIVE)
  READ_ONLY   licensed data stays readable/exportable, all writes blocked:
              lease ended (outage > 7 days), contract/trial ended, signed
              suspension/revocation/deactivation, or suspected clock rollback
  UNLICENSED  no valid token for this installation (never activated, tampered
              local state, identity problem); reads are blocked too

The 7-day window is the ONLY offline allowance. No grace is added to it and no
clock-skew tolerance is applied to any expiry boundary.
"""
import enum
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from . import errors
from .store import StoredLicenseState
from .verifier import ISSUANCE_SKEW, TokenVerifier, VerifiedEntitlement, utcnow


class LicenseMode(str, enum.Enum):
    FULL = "FULL"
    READ_ONLY = "READ_ONLY"
    UNLICENSED = "UNLICENSED"


@dataclass(frozen=True)
class LicenseState:
    mode: LicenseMode
    reason: str
    status: Optional[str] = None
    lease_until: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    offline_bundle: bool = False
    entitlement: Optional[VerifiedEntitlement] = None

    @property
    def can_write(self) -> bool:
        return self.mode == LicenseMode.FULL

    @property
    def can_read(self) -> bool:
        return self.mode in (LicenseMode.FULL, LicenseMode.READ_ONLY)

    def time_left(self, now: Optional[datetime] = None) -> Optional[timedelta]:
        if self.lease_until is None:
            return None
        return max(timedelta(0), self.lease_until - (now or utcnow()))


def evaluate_state(
    stored: StoredLicenseState,
    verifier: TokenVerifier,
    now: Optional[datetime] = None,
) -> LicenseState:
    now = now or utcnow()
    if not stored.signed_token:
        return LicenseState(LicenseMode.UNLICENSED, "NOT_ACTIVATED")
    try:
        # min_version = stored version: the stored token must be the newest accepted one
        ent = verifier.verify_authenticity(stored.signed_token, now=now, min_version=stored.token_version)
    except errors.ClockSkewError:
        return LicenseState(LicenseMode.READ_ONLY, "CLOCK_ROLLBACK_SUSPECTED")
    except errors.LicenseVerificationError as exc:
        return LicenseState(LicenseMode.UNLICENSED, exc.code)

    base = dict(
        status=ent.status,
        lease_until=ent.lease_until,
        expires_at=ent.expires_at,
        offline_bundle=ent.is_offline_bundle,
        entitlement=ent,
    )
    # Fail closed when the local clock is not trustworthy (design 10.2).
    if stored.last_known_good_time is not None and now < stored.last_known_good_time - ISSUANCE_SKEW:
        return LicenseState(LicenseMode.READ_ONLY, "CLOCK_ROLLBACK_SUSPECTED", **base)
    if ent.status != "ACTIVE":
        return LicenseState(LicenseMode.READ_ONLY, f"LICENSE_{ent.status}", **base)
    if now > ent.expires_at:
        return LicenseState(LicenseMode.READ_ONLY, "CONTRACT_EXPIRED", **base)
    if now > ent.lease_until:
        reason = "OFFLINE_BUNDLE_EXPIRED" if ent.is_offline_bundle else "LEASE_EXPIRED"
        return LicenseState(LicenseMode.READ_ONLY, reason, **base)
    return LicenseState(LicenseMode.FULL, "OK", **base)
