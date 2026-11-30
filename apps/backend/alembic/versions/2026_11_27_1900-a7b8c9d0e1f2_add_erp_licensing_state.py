"""add_erp_licensing_state (PESAGE Licensing Platform R2 client integration)

Creates the single-row table `erp_licensing_state` specified by R2
`docs/ERP_LISTEN_NOTIFY.md` §1 (+ two diagnostic columns), and on PostgreSQL the
NOTIFY trigger of §3 so every backend worker reloads the state immediately.

No existing table is modified. Downgrade removes only licensing objects
(the ERP then needs a new activation after upgrading again).

Revision ID: a7b8c9d0e1f2
Revises: f4a5b6c7d8e9
Create Date: 2026-11-27 19:00:00.000000
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a7b8c9d0e1f2"
down_revision: Union[str, None] = "f4a5b6c7d8e9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID_TEXT = sa.String(36).with_variant(postgresql.UUID(as_uuid=False), "postgresql")


def upgrade() -> None:
    op.create_table(
        "erp_licensing_state",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("installation_id", UUID_TEXT, nullable=True),
        sa.Column("signed_token", sa.Text(), nullable=True),
        sa.Column("token_kid", sa.String(length=64), nullable=True),
        sa.Column("token_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("token_iat", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'UNLICENSED'"), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_validated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_known_good_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("license_id", UUID_TEXT, nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_attempt_result", sa.String(length=64), nullable=True),
        sa.CheckConstraint("id = 1", name="ck_erp_licensing_state_single_row"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO erp_licensing_state (id, token_version, status) VALUES (1, 0, 'UNLICENSED')")

    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION erp_licensing_state_notify() RETURNS trigger AS $$
            BEGIN
              PERFORM pg_notify('pesage_license_state', NEW.token_version::text);
              RETURN NEW;
            END $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_erp_licensing_state_notify
              AFTER UPDATE OF signed_token, token_version, status, installation_id ON erp_licensing_state
              FOR EACH ROW EXECUTE FUNCTION erp_licensing_state_notify();
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_erp_licensing_state_notify ON erp_licensing_state")
        op.execute("DROP FUNCTION IF EXISTS erp_licensing_state_notify()")
    op.drop_table("erp_licensing_state")
