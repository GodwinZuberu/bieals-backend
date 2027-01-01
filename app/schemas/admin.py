from datetime import date, datetime

from pydantic import BaseModel, EmailStr, Field


class Summary(BaseModel):
    pending_applications: int
    awaiting_activation: int
    approved: int
    suspended: int
    rejected: int
    staff: int


class MemberRow(BaseModel):
    id: str
    full_name: str
    email: str
    phone: str | None
    member_number: str | None
    status: str
    email_verified: bool
    registered_at: datetime


class MemberList(BaseModel):
    total: int
    items: list[MemberRow]


class HistoryEntry(BaseModel):
    action: str
    actor: str | None
    detail: str | None
    at: datetime


class ActivityEntry(BaseModel):
    action: str
    actor: str | None
    target: str | None
    at: datetime


class MemberDetail(MemberRow):
    date_of_birth: date | None
    address: str | None
    occupation: str | None
    next_of_kin: str | None
    id_type: str | None
    id_number_last4: str | None
    bank_accounts: list[str]
    history: list[HistoryEntry]


class StatusChange(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    model_config = {"str_strip_whitespace": True}


class StaffMember(BaseModel):
    user_id: str
    name: str
    email: str
    roles: list[str]


class RoleOption(BaseModel):
    code: str
    name: str


class StaffList(BaseModel):
    items: list[StaffMember]
    roles: list[RoleOption]


class RoleGrant(BaseModel):
    email: EmailStr
    role: str
