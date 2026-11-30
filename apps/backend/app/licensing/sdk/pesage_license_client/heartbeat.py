"""
Processing of the 24-hour validation exchange (design sections 9.2 and 10.3).

  * network errors, timeouts, DNS failures, 5xx, and any response WITHOUT a
    validly signed token (e.g. a proxy's 401/403 page) never change the
    license: the existing lease keeps running until lease_until;
  * a token that fails verification (tampered, unknown key, wrong installation,
    replayed older version...) is rejected and NEVER extends the lease;
  * a validly signed token is stored, whatever its status, IF it is newer than
    the stored token: higher `ver`, or same `ver` and later authority `iat`
    (store._NEWER_PREDICATE). A signed REVOKED/SUSPENDED/EXPIRED/DEACTIVATED
    status therefore moves every worker to READ_ONLY; a signed ACTIVE token
    extends the lease (max 7 days). An older/out-of-order response is ignored;
  * after every stored change `on_state_change()` is called (wire it to
    CachedStateReader.invalidate and to `NOTIFY pesage_license_state`).
"""
import enum
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Mapping, Optional

from . import errors
from .store import LicenseStateStore
from .verifier import TokenVerifier, utcnow

logger = logging.getLogger("pesage_license_client.heartbeat")


class HeartbeatAction(str, enum.Enum):
    LEASE_EXTENDED = "LEASE_EXTENDED"
    STATUS_CHANGE_APPLIED = "STATUS_CHANGE_APPLIED"
    KEPT_EXISTING_LEASE = "KEPT_EXISTING_LEASE"
    REJECTED_UNTRUSTED_RESPONSE = "REJECTED_UNTRUSTED_RESPONSE"
    IGNORED_STALE_RESPONSE = "IGNORED_STALE_RESPONSE"


@dataclass(frozen=True)
class HeartbeatResult:
    action: HeartbeatAction
    reason: str


def _expected_license(stored) -> Optional[str]:
    """License identity used to scope anti-replay (see TokenVerifier.verify_authenticity).

    Known id -> that id; a stored token WITHOUT identity (legacy) -> "" (unknown, the
    store then orders by authority iat); nothing stored yet -> None (min_version is 0).
    """
    if stored.license_id:
        return stored.license_id
    return "" if stored.signed_token else None


class HeartbeatProcessor:
    def __init__(
        self,
        verifier: TokenVerifier,
        store: LicenseStateStore,
        on_state_change: Optional[Callable[[], None]] = None,
    ) -> None:
        self.verifier = verifier
        self.store = store
        self.on_state_change = on_state_change

    def _save(self, ent, token: str, now: datetime) -> bool:
        saved = self.store.save_token_if_newer(
            token=token,
            kid=ent.kid,
            version=ent.version,
            issued_at=ent.issued_at,
            status=ent.status,
            lease_until=ent.lease_until,
            expires_at=ent.expires_at,
            validated_at=now,
            license_id=ent.license_id,
        )
        if saved:
            self.store.advance_last_known_good_time(now)
            if self.on_state_change is not None:
                try:
                    self.on_state_change()
                except Exception:  # never let a notification hook undo a stored, verified token
                    logger.exception("on_state_change hook failed")
        return saved

    def handle_network_failure(self, description: str) -> HeartbeatResult:
        logger.warning("License validation unreachable (%s); keeping existing lease", description)
        return HeartbeatResult(HeartbeatAction.KEPT_EXISTING_LEASE, f"NETWORK:{description}")

    def handle_response(
        self,
        http_status: int,
        body: Optional[Mapping[str, Any]],
        now: Optional[datetime] = None,
    ) -> HeartbeatResult:
        now = now or utcnow()
        token = body.get("signed_entitlement_token") if isinstance(body, Mapping) else None
        if http_status != 200 or not isinstance(token, str):
            # Unauthenticated error: may come from a proxy or an attacker. Never revoke.
            return self.handle_network_failure(f"HTTP_{http_status}")

        stored = self.store.load()
        try:
            ent = self.verifier.verify_authenticity(
                token,
                now=now,
                min_version=stored.token_version,
                expected_license_id=_expected_license(stored),
            )
        except errors.LicenseVerificationError as exc:
            logger.error("SECURITY: rejected untrusted licensing response (%s)", exc.code)
            return HeartbeatResult(HeartbeatAction.REJECTED_UNTRUSTED_RESPONSE, exc.code)

        if not self._save(ent, token, now):
            logger.warning("Licensing response not newer than the stored token (ver=%s); ignored", ent.version)
            return HeartbeatResult(HeartbeatAction.IGNORED_STALE_RESPONSE, "NOT_NEWER_THAN_STORED_TOKEN")
        if ent.status == "ACTIVE":
            return HeartbeatResult(HeartbeatAction.LEASE_EXTENDED, "OK")
        return HeartbeatResult(HeartbeatAction.STATUS_CHANGE_APPLIED, ent.status)

    def import_offline_bundle(self, bundle_token: str, now: Optional[datetime] = None) -> HeartbeatResult:
        """Import a .peslic file content (air-gapped activation)."""
        now = now or utcnow()
        stored = self.store.load()
        ent = self.verifier.verify(
            bundle_token,
            now=now,
            min_version=stored.token_version,
            expect_offline=True,
            expected_license_id=_expected_license(stored),
        )
        if not self._save(ent, bundle_token, now):
            raise errors.TokenReplayError("a newer license token is already installed")
        return HeartbeatResult(HeartbeatAction.LEASE_EXTENDED, "OFFLINE_BUNDLE_IMPORTED")
