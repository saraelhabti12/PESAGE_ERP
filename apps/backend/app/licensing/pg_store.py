"""
`LicenseStateStore` (PESAGE SDK protocol) on the ERP's own database.

Implements R2 `docs/ERP_LISTEN_NOTIFY.md` section 2 with SQLAlchemy Core:
every write is ONE atomic statement, so concurrent workers can never
  * create two different installation IDs (first writer wins),
  * replace a newer token with an older one (same predicate as the SDK reference store),
  * move last_known_good_time backwards.

PostgreSQL in production (TIMESTAMPTZ / UUID columns, NOTIFY trigger from the migration).
SQLite is supported only for automated tests.

The SDK's `_NEWER_PREDICATE` contains the constant tests `:lic_id IS NOT NULL` and
`:status = 'ACTIVE'`; they are evaluated in Python here (identical semantics), the
column comparisons stay in SQL.
"""
from datetime import datetime, timezone
from typing import Optional

import sqlalchemy as sa
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from app.licensing.sdk.pesage_license_client.store import StoredLicenseState, _token_claims
from app.models.licensing_state_model import erp_licensing_state as T


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:  # SQLite returns naive values; everything is stored in UTC
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def newer_token_predicate(token: str, version: int, issued_at: datetime, status: str, license_id: Optional[str]):
    """SQL predicate: the stored row may be replaced by this VERIFIED token (ERP_LISTEN_NOTIFY.md §2)."""
    iat = _utc(issued_at)
    branches = [T.c.signed_token.is_(None)]
    if license_id is not None:
        # SAME license: versions are comparable
        branches.append(
            sa.and_(
                T.c.license_id.isnot(None),
                T.c.license_id == license_id,
                sa.or_(
                    T.c.token_version < version,
                    sa.and_(T.c.token_version == version, sa.or_(T.c.token_iat.is_(None), T.c.token_iat < iat)),
                    sa.and_(T.c.token_version == version, T.c.token_iat == iat, T.c.signed_token == token),
                ),
            )
        )
        # ANOTHER license (trial -> commercial, replacement): ACTIVE and not issued earlier
        if status == "ACTIVE":
            branches.append(
                sa.and_(
                    T.c.license_id.isnot(None),
                    T.c.license_id != license_id,
                    sa.or_(T.c.token_iat.is_(None), T.c.token_iat <= iat),
                )
            )
        # identity unknown on the stored side (legacy token): newer issuance decides
        branches.append(sa.and_(T.c.license_id.is_(None), sa.or_(T.c.token_iat.is_(None), T.c.token_iat < iat)))
    else:
        # identity unknown on the incoming side: newer issuance decides
        branches.append(sa.or_(T.c.token_iat.is_(None), T.c.token_iat < iat))
    return sa.or_(*branches)


class SqlLicenseStateStore:
    """ERP implementation of the SDK `LicenseStateStore` protocol."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self._ensure_row()

    # ------------------------------------------------------------------
    def _ensure_row(self) -> None:
        with self.engine.begin() as conn:
            exists = conn.execute(sa.select(T.c.id).where(T.c.id == 1)).first()
        if exists:
            return
        try:
            with self.engine.begin() as conn:
                conn.execute(sa.insert(T).values(id=1, token_version=0, status="UNLICENSED"))
        except IntegrityError:
            pass  # another worker created it first

    def load(self) -> StoredLicenseState:
        with self.engine.begin() as conn:
            row = conn.execute(sa.select(T).where(T.c.id == 1)).mappings().first()
        if row is None:
            self._ensure_row()
            return self.load()
        lic_id = row["license_id"]
        if not lic_id and row["signed_token"]:
            lic_id = str(_token_claims(row["signed_token"]).get("lic_id") or "") or None
        return StoredLicenseState(
            installation_id=str(row["installation_id"]) if row["installation_id"] is not None else None,
            signed_token=row["signed_token"],
            token_kid=row["token_kid"],
            token_version=row["token_version"] or 0,
            token_issued_at=_utc(row["token_iat"]),
            status=row["status"],
            lease_until=_utc(row["lease_until"]),
            expires_at=_utc(row["expires_at"]),
            last_validated_at=_utc(row["last_validated_at"]),
            last_known_good_time=_utc(row["last_known_good_time"]),
            license_id=str(lic_id) if lic_id else None,
        )

    def get_installation_id(self) -> Optional[str]:
        return self.load().installation_id

    def set_installation_id_if_absent(self, installation_id: str) -> str:
        """Compare-and-set: the first writer wins; returns the stored value."""
        with self.engine.begin() as conn:
            conn.execute(
                sa.update(T)
                .where(T.c.id == 1, T.c.installation_id.is_(None))
                .values(installation_id=installation_id, updated_at=datetime.now(timezone.utc))
            )
            value = conn.execute(sa.select(T.c.installation_id).where(T.c.id == 1)).scalar()
        return str(value) if value is not None else None

    def overwrite_installation_id(self, installation_id: str) -> None:
        """ONLY for an explicit administrator conflict resolution (CLI). Clears the stored token."""
        with self.engine.begin() as conn:
            conn.execute(
                sa.update(T)
                .where(T.c.id == 1)
                .values(
                    installation_id=installation_id,
                    signed_token=None,
                    token_kid=None,
                    token_version=0,
                    token_iat=None,
                    status="UNLICENSED",
                    lease_until=None,
                    expires_at=None,
                    license_id=None,
                    updated_at=datetime.now(timezone.utc),
                )
            )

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
    ) -> bool:
        """Atomically store a VERIFIED token if it is newer than the stored one."""
        if not license_id:
            license_id = str(_token_claims(token).get("lic_id") or "") or None
        iat = _utc(issued_at)
        stmt = (
            sa.update(T)
            .where(T.c.id == 1, newer_token_predicate(token, int(version), iat, status, license_id))
            .values(
                signed_token=token,
                token_kid=kid,
                token_version=int(version),
                token_iat=iat,
                status=status,
                lease_until=_utc(lease_until),
                expires_at=_utc(expires_at),
                last_validated_at=_utc(validated_at),
                last_known_good_time=iat,  # trusted authority time (ERP_LISTEN_NOTIFY.md §2)
                license_id=license_id,
                updated_at=datetime.now(timezone.utc),
            )
        )
        with self.engine.begin() as conn:
            return conn.execute(stmt).rowcount == 1

    def advance_last_known_good_time(self, now: datetime) -> datetime:
        now = _utc(now)
        with self.engine.begin() as conn:
            conn.execute(
                sa.update(T)
                .where(T.c.id == 1)
                .values(
                    last_known_good_time=sa.case(
                        (sa.or_(T.c.last_known_good_time.is_(None), T.c.last_known_good_time < now), now),
                        else_=T.c.last_known_good_time,
                    )
                )
            )
            value = conn.execute(sa.select(T.c.last_known_good_time).where(T.c.id == 1)).scalar()
        return _utc(value)

    # -- ERP diagnostics (not part of the SDK contract) -----------------
    def record_attempt(self, result: str, at: Optional[datetime] = None) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                sa.update(T)
                .where(T.c.id == 1)
                .values(last_attempt_at=_utc(at or datetime.now(timezone.utc)), last_attempt_result=result[:64])
            )

    def load_attempt(self):
        with self.engine.begin() as conn:
            row = conn.execute(sa.select(T.c.last_attempt_at, T.c.last_attempt_result).where(T.c.id == 1)).first()
        return (_utc(row[0]), row[1]) if row else (None, None)
