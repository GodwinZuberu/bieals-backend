from datetime import date, datetime

from pydantic import BaseModel


class PendingApplicationSummary(BaseModel):
    application_id: str
    member_profile_id: str
    full_name: str
    email: str
    phone: str | None
    date_of_birth: date | None
    address: str | None
    occupation: str | None
    next_of_kin: str | None
    id_type: str | None
    id_number_last4: str | None
    bank_accounts: list[str]
    submitted_at: datetime
    is_own: bool

    model_config = {"from_attributes": True}


class MyProfile(BaseModel):
    full_name: str
    email: str
    phone: str | None
    member_number: str | None
    status: str
    registered_at: datetime
    approved_at: datetime | None
    date_of_birth: date | None
    address: str | None
    occupation: str | None
    next_of_kin: str | None
    id_type: str | None
    id_number_last4: str | None
    bank_accounts: list[str]
    roles: list[str]


class MembershipDecisionRequest(BaseModel):
    """PRD FR-02: GM decision with actor, time and rejection reason."""

    approve: bool
    rejection_reason: str | None = None


class MembershipDecisionResponse(BaseModel):
    application_id: str
    member_profile_id: str
    decision: str
    decided_at: datetime

    model_config = {"from_attributes": True}
