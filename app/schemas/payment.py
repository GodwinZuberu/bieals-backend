from datetime import date, datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# Nigeria is UTC+1 all year.
LAGOS = timezone(timedelta(hours=1))


class PaymentCreate(BaseModel):
    """The amount isn't accepted from the caller: the server sets it by category."""

    member_profile_id: str
    method: Literal["cash", "bank_transfer"]
    paid_on: date
    reference: str | None = Field(default=None, max_length=100)

    @field_validator("paid_on")
    @classmethod
    def not_in_future(cls, value: date) -> date:
        if value > datetime.now(LAGOS).date():
            raise ValueError("The payment date can't be in the future.")
        return value

    @model_validator(mode="after")
    def transfers_need_a_reference(self):
        self.reference = (self.reference or "").strip() or None
        if self.method == "bank_transfer" and self.reference is None:
            raise ValueError("Enter the bank reference for a transfer.")
        return self


class Reason(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PaymentOut(BaseModel):
    id: str
    member_name: str
    member_number: str | None
    category: str
    method: str
    amount_kobo: int
    paid_on: date
    reference: str | None
    status: str
    receipt_number: str | None
    recorded_by: str | None
    recorded_at: datetime
    reason: str | None
    # What the signed-in user may do with it now.
    actions: list[str] = []


class MyPayment(BaseModel):
    category: str
    method: str
    amount_kobo: int
    paid_on: date
    status: str
    receipt_number: str | None
    reason: str | None


class Payer(BaseModel):
    member_profile_id: str
    full_name: str
    email: str
    status: str


class AccountBalance(BaseModel):
    name: str
    balance_kobo: int


class PaymentBoard(BaseModel):
    payments: list[PaymentOut]
    balances: list[AccountBalance]
    can_record: bool
