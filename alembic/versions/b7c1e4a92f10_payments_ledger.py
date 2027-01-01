"""payments and ledger

Revision ID: b7c1e4a92f10
Revises: 93493a1114b9
"""
from alembic import op
import sqlalchemy as sa

revision = "b7c1e4a92f10"
down_revision = "93493a1114b9"
branch_labels = None
depends_on = None

LIVE = "status NOT IN ('rejected', 'reversed')"


def _id():
    return sa.Column("id", sa.UUID(), primary_key=True)


def _user(name: str, nullable: bool = False):
    return sa.Column(name, sa.UUID(), sa.ForeignKey("users.id"), nullable=nullable)


def _time(name: str, default: bool = False):
    return sa.Column(
        name, sa.DateTime(timezone=True), server_default=sa.text("now()") if default else None, nullable=not default
    )


def upgrade() -> None:
    op.create_table(
        "payments",
        _id(),
        sa.Column("member_profile_id", sa.UUID(), sa.ForeignKey("member_profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("method", sa.String(16), nullable=False),
        sa.Column("amount_kobo", sa.BigInteger(), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(100)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("receipt_number", sa.String(20), unique=True),
        _user("recorded_by"),
        _time("recorded_at", default=True),
        _user("decided_by", nullable=True),
        _time("decided_at"),
        _user("reconciled_by", nullable=True),
        _time("reconciled_at"),
        sa.Column("reason", sa.Text()),
        sa.CheckConstraint("amount_kobo > 0", name="ck_payments_amount"),
    )
    op.create_index("ix_payments_member_profile_id", "payments", ["member_profile_id"])
    op.create_index("ix_payments_status", "payments", ["status"])
    # One live registration fee per member, and one live use of a bank reference.
    op.create_index(
        "uq_payments_live_registration_fee", "payments", ["member_profile_id"], unique=True,
        postgresql_where=sa.text(f"category = 'registration_fee' AND {LIVE}"),
    )
    op.create_index(
        "uq_payments_live_reference", "payments", [sa.text("lower(reference)")], unique=True,
        postgresql_where=sa.text(f"reference IS NOT NULL AND {LIVE}"),
    )

    accounts = op.create_table(
        "ledger_accounts",
        _id(),
        sa.Column("code", sa.String(40), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
    )
    op.create_table(
        "ledger_transactions",
        _id(),
        sa.Column("payment_id", sa.UUID(), sa.ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("event_type", sa.String(16), nullable=False),
        sa.Column("reversal_of_id", sa.UUID(), sa.ForeignKey("ledger_transactions.id")),
        _user("created_by"),
        _time("posted_at", default=True),
        sa.UniqueConstraint("payment_id", "event_type", name="uq_ledger_transactions_payment_event"),
    )
    op.create_table(
        "ledger_entries",
        _id(),
        sa.Column("transaction_id", sa.UUID(), sa.ForeignKey("ledger_transactions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("account_id", sa.UUID(), sa.ForeignKey("ledger_accounts.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("direction", sa.String(6), nullable=False),
        sa.Column("amount_kobo", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("amount_kobo > 0", name="ck_ledger_entries_amount"),
        sa.CheckConstraint("direction in ('debit', 'credit')", name="ck_ledger_entries_direction"),
    )
    op.create_index("ix_ledger_entries_transaction_id", "ledger_entries", ["transaction_id"])
    op.execute("CREATE SEQUENCE receipt_number_seq")

    op.execute(
        """
        CREATE FUNCTION forbid_ledger_change() RETURNS trigger LANGUAGE plpgsql
        SET search_path = '' AS $$
        BEGIN
            RAISE EXCEPTION 'Posted ledger records cannot be changed. Post a reversal instead.';
        END $$
        """
    )
    for table in ("ledger_transactions", "ledger_entries"):
        op.execute(
            f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION forbid_ledger_change()"
        )

    for table in ("payments", "ledger_accounts", "ledger_transactions", "ledger_entries"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")

    op.bulk_insert(
        accounts,
        [
            {"id": "0b1e0000-0000-4000-8000-000000000001", "code": "cash", "name": "Cash on hand", "type": "asset"},
            {"id": "0b1e0000-0000-4000-8000-000000000002", "code": "bank", "name": "Bank account", "type": "asset"},
            {"id": "0b1e0000-0000-4000-8000-000000000003", "code": "registration_fee_income", "name": "Registration fee income", "type": "income"},
        ],
    )


def downgrade() -> None:
    for table in ("ledger_entries", "ledger_transactions", "ledger_accounts", "payments"):
        op.drop_table(table)
    op.execute("DROP SEQUENCE receipt_number_seq")
    op.execute("DROP FUNCTION forbid_ledger_change()")
