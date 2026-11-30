"""
ERP-side licensing state (PESAGE Licensing Platform R2 integration).

One row (id = 1) shared by every backend worker, as specified in R2
`docs/ERP_LISTEN_NOTIFY.md` section 1. Written ONLY through
`app.licensing.pg_store.SqlLicenseStateStore` (atomic compare-and-set statements).

Never stored here: license keys, private keys.
`signed_token` is the authority-signed entitlement token; it is re-verified with
the pinned public key every time it is read (SDK `evaluate_state`).
"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.db.base import Base

# UUID on PostgreSQL (a malformed value can never be stored), text elsewhere (tests).
UUID_TEXT = sa.String(36).with_variant(postgresql.UUID(as_uuid=False), "postgresql")

erp_licensing_state = sa.Table(
    "erp_licensing_state",
    Base.metadata,
    sa.Column("id", sa.SmallInteger, primary_key=True, autoincrement=False),
    sa.Column("installation_id", UUID_TEXT, nullable=True),
    sa.Column("signed_token", sa.Text, nullable=True),
    sa.Column("token_kid", sa.String(64), nullable=True),
    sa.Column("token_version", sa.Integer, nullable=False, server_default=sa.text("0")),
    sa.Column("token_iat", sa.DateTime(timezone=True), nullable=True),
    sa.Column("status", sa.String(32), nullable=False, server_default=sa.text("'UNLICENSED'")),
    sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_known_good_time", sa.DateTime(timezone=True), nullable=True),
    sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    sa.Column("license_id", UUID_TEXT, nullable=True),
    # ERP diagnostics (not part of the SDK contract): last validation attempt and its outcome,
    # used to display "offline / validation unavailable". Never used for licensing decisions.
    sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
    sa.Column("last_attempt_result", sa.String(64), nullable=True),
    sa.CheckConstraint("id = 1", name="ck_erp_licensing_state_single_row"),
)
