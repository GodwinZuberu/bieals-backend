"""Identity domain models.

Maps to the `Identity` domain in docs/requirements/Background_Schema.docx
and the `users` / `roles` / `user_roles` / `member_profiles` /
`membership_applications` / `member_documents` / `member_bank_accounts`
tables in docs/requirements/Implementation_Schema.docx.

Scope note: this is the MVP slice. The full schema doc also defines a
granular `permissions` / `role_permissions` table for fine-grained access
control beyond simple role checks — not implemented yet. Add it if role-only
checks (see app/core/roles.py) turn out not to be granular enough.
"""

import uuid
from datetime import datetime, date

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    # "active" | "suspended" | "deactivated" — kept as a plain string rather
    # than a DB enum so status values can change without a migration.
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    activation_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    activation_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user", cascade="all, delete-orphan", foreign_keys="UserRole.user_id"
    )
    member_profile: Mapped["MemberProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan",
        foreign_keys="MemberProfile.user_id"
    )

    def has_role(self, *role_codes: str) -> bool:
        assigned = {ur.role.code for ur in self.roles}
        return assigned.intersection(role_codes) != set()


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = _uuid_pk()
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)

    users: Mapped[list["UserRole"]] = relationship(back_populates="role")


class UserRole(Base):
    """Association table: which role(s) a user holds."""

    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_roles_user_role"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id", ondelete="CASCADE"))
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(foreign_keys=[user_id], back_populates="roles")
    role: Mapped["Role"] = relationship()


class MemberProfile(Base):
    """A member's profile. One-to-one with the login (User) row.

    PRD: "Multiple savings accounts/plans per member" hangs off this row,
    not off User directly — savings/turn-by-turn/loan models (Phase 2b)
    should foreign-key to MemberProfile.id.
    """

    __tablename__ = "member_profiles"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    member_number: Mapped[str | None] = mapped_column(String(32), unique=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    address: Mapped[str | None] = mapped_column(Text)
    occupation: Mapped[str | None] = mapped_column(String(255))
    next_of_kin: Mapped[str | None] = mapped_column(String(255))
    id_type: Mapped[str | None] = mapped_column(String(32))
    id_number_encrypted: Mapped[str | None] = mapped_column(String(512))
    id_number_last4: Mapped[str | None] = mapped_column(String(4))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    # "pending" | "approved" | "rejected" | "suspended" | "reactivated"
    approved_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="member_profile", foreign_keys=[user_id])
    documents: Mapped[list["MemberDocument"]] = relationship(back_populates="member_profile")
    bank_accounts: Mapped[list["MemberBankAccount"]] = relationship(back_populates="member_profile")


class MembershipApplication(Base):
    """PRD FR-02: GM decision with actor, time and rejection reason."""

    __tablename__ = "membership_applications"

    id: Mapped[uuid.UUID] = _uuid_pk()
    member_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("member_profiles.id", ondelete="CASCADE"), nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # FK to a `payments` table intentionally omitted — that table doesn't
    # exist until the Finance domain is built in Phase 2b. Plain UUID for
    # now; add the ForeignKey once `payments` exists and backfill via
    # migration.
    fee_payment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    decision: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    # "pending" | "approved" | "rejected"
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejection_reason: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    """Append-only history of admin actions (TRD TR-11)."""

    __tablename__ = "audit_logs"

    id: Mapped[uuid.UUID] = _uuid_pk()
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    target_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MemberDocument(Base):
    """KYC / identity documents. Stores only a pointer — the actual file
    belongs in private encrypted object storage (provider TBD, see
    docs/DISCOVERY_LOG.md open item on document storage).
    """

    __tablename__ = "member_documents"

    id: Mapped[uuid.UUID] = _uuid_pk()
    member_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("member_profiles.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[str] = mapped_column(String(64), nullable=False)  # "nin" | "drivers_licence" | "passport"
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    encrypted: Mapped[bool] = mapped_column(Boolean, default=True)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    retention_until: Mapped[date | None] = mapped_column(Date)  # 7-year retention rule (confirmed)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    member_profile: Mapped["MemberProfile"] = relationship(back_populates="documents")


class MemberBankAccount(Base):
    __tablename__ = "member_bank_accounts"

    id: Mapped[uuid.UUID] = _uuid_pk()
    member_profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("member_profiles.id", ondelete="CASCADE"), nullable=False
    )
    bank_name: Mapped[str] = mapped_column(String(128), nullable=False)
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    # Stored encrypted at the application layer before persisting — see
    # docs/DISCOVERY_LOG.md security notes. last4 is kept in the clear for
    # UI display ("...1234") without decrypting the full number.
    account_number_encrypted: Mapped[str] = mapped_column(String(512), nullable=False)
    last4: Mapped[str] = mapped_column(String(4), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")

    member_profile: Mapped["MemberProfile"] = relationship(back_populates="bank_accounts")
