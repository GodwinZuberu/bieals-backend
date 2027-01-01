"""Payments and the double-entry ledger (Implementation Schema section 8).

Money is held as integer kobo. Posted ledger rows can't be updated or deleted
(a database trigger enforces it); mistakes are corrected with a reversal.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.identity import MemberProfile, User, _uuid_pk


class Payment(Base):
    """PENDING -> POSTED (verified) -> RECONCILED, or REJECTED / REVERSED."""

    __tablename__ = "payments"
    __table_args__ = (CheckConstraint("amount_kobo > 0", name="ck_payments_amount"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    member_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("member_profiles.id", ondelete="RESTRICT"), index=True
    )
    category: Mapped[str] = mapped_column(String(32))
    method: Mapped[str] = mapped_column(String(16))
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
    paid_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(16), default="pending", index=True)
    receipt_number: Mapped[str | None] = mapped_column(String(20), unique=True)
    recorded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reconciled_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(Text)  # why it was rejected or reversed

    member: Mapped[MemberProfile] = relationship()
    recorder: Mapped[User] = relationship(foreign_keys=[recorded_by])


class LedgerAccount(Base):
    __tablename__ = "ledger_accounts"

    id: Mapped[uuid.UUID] = _uuid_pk()
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(16))  # asset | income


class LedgerTransaction(Base):
    __tablename__ = "ledger_transactions"
    # One posting and at most one reversal per payment, so nothing posts twice.
    __table_args__ = (UniqueConstraint("payment_id", "event_type", name="uq_ledger_transactions_payment_event"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("payments.id", ondelete="RESTRICT"))
    event_type: Mapped[str] = mapped_column(String(16))  # payment | reversal
    reversal_of_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ledger_transactions.id"))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    entries: Mapped[list["LedgerEntry"]] = relationship()


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("amount_kobo > 0", name="ck_ledger_entries_amount"),
        CheckConstraint("direction in ('debit', 'credit')", name="ck_ledger_entries_direction"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ledger_transactions.id", ondelete="RESTRICT"), index=True
    )
    account_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("ledger_accounts.id", ondelete="RESTRICT"))
    direction: Mapped[str] = mapped_column(String(6))
    amount_kobo: Mapped[int] = mapped_column(BigInteger)
