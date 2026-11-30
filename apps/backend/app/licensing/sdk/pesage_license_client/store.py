"""
Durable licensing state shared by ALL worker processes of the ERP backend.

The ERP keeps one row (id = 1) in `erp_licensing_state` in its own PostgreSQL
database (see LICENSING_INTEGRATION_DESIGN.md section 14.1). Every Uvicorn
worker reads that row; nothing important lives only in process memory.

This module defines the storage contract and ships `SqliteLicenseStateStore`,
a reference implementation used by the SDK tests (and usable as a template for
the ERP's PostgreSQL implementation). Its writes are atomic compare-and-set
statements, so concurrent workers can never:
  * create two different installation IDs,
  * replace a newer token with an older one (version is monotonic),
  * move last_known_good_time backwards.
"""
import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterator, Optional, Protocol


@dataclass(frozen=True)
class StoredLicenseState:
    installation_id: Optional[str]
    signed_token: Optional[str]
    token_kid: Optional[str]
    token_version: int
    token_issued_at: Optional[datetime]
    status: str
    lease_until: Optional[datetime]
    expires_at: Optional[datetime]
    last_validated_at: Optional[datetime]
    last_known_good_time: Optional[datetime]
    license_id: Optional[str] = None


class LicenseStateStore(Protocol):
    def load(self) -> StoredLicenseState: ...

    def get_installation_id(self) -> Optional[str]: ...

    def set_installation_id_if_absent(self, installation_id: str) -> str: ...

    def overwrite_installation_id(self, installation_id: str) -> None: ...

    def save_token_if_newer(
        self,
        token: str,
        kid: str,
        version: int,
        issued_at: datetime,
        status: str,
        lease_until: datetime,
        expires_at: datetime,
        validated_at: datetime,
        license_id: Optional[str] = None,
    ) -> bool: ...

    def advance_last_known_good_time(self, now: datetime) -> datetime: ...


def _to_ts(dt: Optional[datetime]) -> Optional[float]:
    return None if dt is None else dt.timestamp()


def _from_ts(value: Optional[float]) -> Optional[datetime]:
    return None if value is None else datetime.fromtimestamp(value, tz=timezone.utc)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS erp_licensing_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    installation_id TEXT,
    signed_token TEXT,
    token_kid TEXT,
    token_version INTEGER NOT NULL DEFAULT 0,
    token_iat REAL,
    status TEXT NOT NULL DEFAULT 'UNLICENSED',
    lease_until REAL,
    expires_at REAL,
    last_validated_at REAL,
    last_known_good_time REAL,
    updated_at REAL,
    license_id TEXT
);
INSERT OR IGNORE INTO erp_licensing_state (id) VALUES (1);
"""


# Ordering rule shared by every LicenseStateStore implementation (see docs/ERP_LISTEN_NOTIFY.md).
# A verified token replaces the stored one only if it is NEWER according to
# authority-signed claims. Token versions are scoped to ONE license (each license
# starts at ver=1), so the rule depends on whether both tokens name the same lic_id:
#
#   empty store (no token yet)                         -> accept
#   SAME license (stored lic_id = token lic_id):
#       ver > stored_ver                               (status change, renewal: version always bumped)
#       ver = stored_ver AND iat > stored_iat          (later heartbeat for the same version)
#       ver = stored_ver AND identical token           (idempotent re-delivery)
#   DIFFERENT license (both lic_id known, not equal):
#       iat >= stored_iat AND status = ACTIVE          (trial -> commercial, licence replacement;
#                                                       iat has 1 s resolution, so a commercial
#                                                       activation in the same second as the last
#                                                       trial validation must still be accepted)
#   identity UNKNOWN on either side (legacy token without lic_id):
#       iat > stored_iat                               (authority issuance time decides)
#
# Consequences (SDK R2 fix of the Antigravity draft, which accepted ANY token of a
# different license): an older token of a previous license can never be replayed
# over the current one (its iat is older), and a non-ACTIVE token of another
# license (e.g. the superseded trial's DEACTIVATED token) cannot displace an
# ACTIVE token of the current license. A different token with the same (ver, iat)
# never overwrites the stored one.
_NEWER_PREDICATE = (
    "(signed_token IS NULL"
    " OR (license_id IS NOT NULL AND :lic_id IS NOT NULL AND license_id = :lic_id AND ("
    "      token_version < :ver"
    "      OR (token_version = :ver AND (token_iat IS NULL OR token_iat < :iat))"
    "      OR (token_version = :ver AND token_iat = :iat AND signed_token = :token)))"
    " OR (license_id IS NOT NULL AND :lic_id IS NOT NULL AND license_id != :lic_id"
    "      AND :status = 'ACTIVE' AND (token_iat IS NULL OR token_iat <= :iat))"
    " OR ((license_id IS NULL OR :lic_id IS NULL) AND (token_iat IS NULL OR token_iat < :iat)))"
)


def _token_claims(token: Optional[str]) -> dict:
    """Payload of a token that was VERIFIED before it was stored (no re-verification)."""
    if not token:
        return {}
    try:
        from .verifier import _json  # local import avoids a module cycle

        return _json(token.split(".")[1]) or {}
    except Exception:
        return {}


class SqliteLicenseStateStore:
    """Reference store. Safe for many processes: each call is one atomic statement."""

    def __init__(self, path: Path) -> None:
        self.path = str(path)
        with self._conn() as conn:
            conn.executescript(_SCHEMA)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(erp_licensing_state)")}
            if "token_iat" not in columns:  # store files created by SDK 1.1.0
                conn.execute("ALTER TABLE erp_licensing_state ADD COLUMN token_iat REAL")
            if "license_id" not in columns:  # store files created by SDK 1.1.0 / 1.1.1
                conn.execute("ALTER TABLE erp_licensing_state ADD COLUMN license_id TEXT")
            # Legacy rows: persist the identity and issuance time carried by the stored
            # (already verified) token, so the ordering rule above is applied in SQL.
            # Tokens that never carried lic_id keep license_id NULL ("identity unknown").
            row = conn.execute(
                "SELECT signed_token, license_id, token_iat FROM erp_licensing_state WHERE id = 1"
            ).fetchone()
            if row and row[0]:
                claims = _token_claims(row[0])
                lic = str(claims.get("lic_id") or "") or None
                iat = claims.get("iat")
                if lic and not row[1]:
                    conn.execute(
                        "UPDATE erp_licensing_state SET license_id = ? WHERE id = 1 AND license_id IS NULL", (lic,)
                    )
                if row[2] is None and isinstance(iat, (int, float)) and not isinstance(iat, bool):
                    conn.execute(
                        "UPDATE erp_licensing_state SET token_iat = ? WHERE id = 1 AND token_iat IS NULL", (float(iat),)
                    )

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            conn.execute("PRAGMA busy_timeout=30000")
            yield conn
        finally:
            conn.close()

    def load(self) -> StoredLicenseState:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT installation_id, signed_token, token_kid, token_version, status, lease_until, expires_at, "
                "last_validated_at, last_known_good_time, token_iat, license_id FROM erp_licensing_state WHERE id = 1"
            ).fetchone()
        lic_id = row[10] if len(row) > 10 else None
        if not lic_id and row[1]:
            lic_id = str(_token_claims(row[1]).get("lic_id") or "") or None
        return StoredLicenseState(
            installation_id=row[0],
            signed_token=row[1],
            token_kid=row[2],
            token_version=row[3] or 0,
            token_issued_at=_from_ts(row[9]),
            status=row[4],
            lease_until=_from_ts(row[5]),
            expires_at=_from_ts(row[6]),
            last_validated_at=_from_ts(row[7]),
            last_known_good_time=_from_ts(row[8]),
            license_id=lic_id,
        )

    def get_installation_id(self) -> Optional[str]:
        return self.load().installation_id

    def set_installation_id_if_absent(self, installation_id: str) -> str:
        """Compare-and-set: the first writer wins; returns the stored value."""
        with self._conn() as conn:
            conn.execute(
                "UPDATE erp_licensing_state SET installation_id = ?, updated_at = ? WHERE id = 1 AND installation_id IS NULL",
                (installation_id, time.time()),
            )
            return conn.execute("SELECT installation_id FROM erp_licensing_state WHERE id = 1").fetchone()[0]

    def overwrite_installation_id(self, installation_id: str) -> None:
        """ONLY for an explicit administrator conflict resolution."""
        with self._conn() as conn:
            conn.execute(
                "UPDATE erp_licensing_state SET installation_id = ?, signed_token = NULL, token_kid = NULL, "
                "token_version = 0, token_iat = NULL, status = 'UNLICENSED', lease_until = NULL, expires_at = NULL, license_id = NULL, "
                "updated_at = ? WHERE id = 1",
                (installation_id, time.time()),
            )

    def save_token_if_newer(self, token, kid, version, issued_at, status, lease_until, expires_at, validated_at, license_id: Optional[str] = None) -> bool:
        """
        Atomically store a VERIFIED token if it is newer than the stored one (see
        _NEWER_PREDICATE). On success the clock marker is reset to the token's
        authority issuance time: that is trusted time, so a server whose clock was
        wrongly set FORWARD recovers at its next successful validation.
        """
        if license_id is None or license_id == "":
            license_id = str(_token_claims(token).get("lic_id") or "") or None

        params = {
            "token": token,
            "kid": kid,
            "ver": int(version),
            "iat": issued_at.timestamp(),
            "status": status,
            "lease": _to_ts(lease_until),
            "exp": _to_ts(expires_at),
            "validated": _to_ts(validated_at),
            "now": time.time(),
            "lic_id": license_id,
        }
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE erp_licensing_state SET signed_token = :token, token_kid = :kid, token_version = :ver, "
                "token_iat = :iat, status = :status, lease_until = :lease, expires_at = :exp, "
                "last_validated_at = :validated, last_known_good_time = :iat, updated_at = :now, license_id = :lic_id "
                f"WHERE id = 1 AND {_NEWER_PREDICATE}",
                params,
            )
            return cur.rowcount == 1

    def save_token_if_not_older(self, token, kid, version, status, lease_until, expires_at, validated_at) -> bool:
        """DEPRECATED 1.1.0 signature. Delegates to save_token_if_newer (reads iat from the token)."""
        from .verifier import _json  # local import avoids a module cycle

        iat = datetime.fromtimestamp(_json(token.split(".")[1])["iat"], tz=timezone.utc)
        return self.save_token_if_newer(token, kid, version, iat, status, lease_until, expires_at, validated_at)

    def advance_last_known_good_time(self, now: datetime) -> datetime:
        with self._conn() as conn:
            conn.execute(
                "UPDATE erp_licensing_state SET last_known_good_time = "
                "CASE WHEN last_known_good_time IS NULL OR last_known_good_time < ? THEN ? ELSE last_known_good_time END "
                "WHERE id = 1",
                (now.timestamp(), now.timestamp()),
            )
            value = conn.execute("SELECT last_known_good_time FROM erp_licensing_state WHERE id = 1").fetchone()[0]
        return _from_ts(value)

    def dump_json(self) -> str:
        """Debug helper (never logs the token itself)."""
        s = self.load()
        return json.dumps(
            {
                "installation_id": s.installation_id,
                "token_version": s.token_version,
                "token_issued_at": s.token_issued_at.isoformat() if s.token_issued_at else None,
                "status": s.status,
                "lease_until": s.lease_until.isoformat() if s.lease_until else None,
            }
        )


class CachedStateReader:
    """
    Per-worker cache of the shared licensing state (design section 13.1).

    Staleness bound: a worker serves a cached state for at most `ttl_seconds`
    (default 60 s) after the read STARTED. `invalidate()` - called by the ERP's
    PostgreSQL LISTEN handler, by the local heartbeat after it saved a token, and
    after a LISTEN connection (re)connects - forces the next `get()` to reload.

    The database read happens outside the lock, and a generation counter ensures
    that a load which started BEFORE an invalidation can never repopulate the
    cache with pre-invalidation data. See docs/ERP_LISTEN_NOTIFY.md.
    """

    def __init__(self, store: LicenseStateStore, ttl_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic):
        if ttl_seconds < 0:
            raise ValueError("ttl_seconds must be >= 0")
        self._store = store
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._cached: Optional[StoredLicenseState] = None
        self._loaded_at = 0.0
        self._generation = 0

    @property
    def ttl_seconds(self) -> float:
        return self._ttl

    def get(self) -> StoredLicenseState:
        with self._lock:
            if self._cached is not None and self._clock() - self._loaded_at < self._ttl:
                return self._cached
            generation = self._generation
        started = self._clock()
        value = self._store.load()
        with self._lock:
            if generation == self._generation:
                self._cached = value
                self._loaded_at = started
        return value

    def invalidate(self) -> None:
        with self._lock:
            self._generation += 1
            self._cached = None
