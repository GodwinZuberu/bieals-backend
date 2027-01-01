import re
from datetime import date
from typing import Literal

import phonenumbers
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.reference import BANKS, OCCUPATIONS

MINIMUM_AGE = 18

ID_FORMATS = {
    "nin": (r"\d{11}", "A NIN is 11 digits."),
    "passport": (r"[A-Z]\d{8}", "A passport number is a letter followed by 8 digits."),
    "drivers_licence": (r"[A-Z0-9-]{6,20}", "Enter the licence number as printed on the card."),
}


class RegisterRequest(BaseModel):
    """PRD FR-01: profile, KYC and bank information. The ID upload and the
    registration payment are not collected yet (storage and Paystack needed).
    """

    full_name: str = Field(max_length=255)
    email: EmailStr
    phone: str
    password: str
    date_of_birth: date
    address: str = Field(min_length=10, max_length=500)
    occupation: str
    next_of_kin_name: str = Field(min_length=3, max_length=120)
    next_of_kin_phone: str
    id_type: Literal["nin", "drivers_licence", "passport"]
    id_number: str
    bank_name: str
    account_name: str = Field(min_length=3, max_length=255)
    account_number: str

    model_config = {"str_strip_whitespace": True}

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("full_name")
    @classmethod
    def first_and_last_name(cls, value: str) -> str:
        if len(value.split()) < 2 or any(ch.isdigit() for ch in value):
            raise ValueError("Enter your first and last name.")
        return " ".join(value.split())

    @field_validator("phone", "next_of_kin_phone")
    @classmethod
    def nigerian_mobile(cls, value: str) -> str:
        """A real Nigerian mobile range, stored as 080XXXXXXXX. This checks the
        number could exist, not that the applicant owns it (that needs SMS OTP).
        """
        message = "Enter a valid Nigerian mobile number, for example 08031234567."
        try:
            number = phonenumbers.parse(value, "NG")
        except phonenumbers.NumberParseException:
            raise ValueError(message) from None
        if (
            not phonenumbers.is_valid_number_for_region(number, "NG")
            or phonenumbers.number_type(number) != phonenumbers.PhoneNumberType.MOBILE
        ):
            raise ValueError(message)
        return f"0{number.national_number}"

    @field_validator("bank_name")
    @classmethod
    def listed_bank(cls, value: str) -> str:
        if value not in BANKS:
            raise ValueError("Choose your bank from the list.")
        return value

    @field_validator("occupation")
    @classmethod
    def listed_occupation(cls, value: str) -> str:
        if value not in OCCUPATIONS:
            raise ValueError("Choose your occupation from the list.")
        return value

    @field_validator("password")
    @classmethod
    def strong_enough(cls, value: str) -> str:
        if len(value) < 8 or not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Use at least 8 characters with a letter and a number.")
        if len(value.encode()) > 72:
            raise ValueError("Use a shorter password.")
        return value

    @field_validator("date_of_birth")
    @classmethod
    def adult(cls, value: date) -> date:
        today = date.today()
        age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
        if not MINIMUM_AGE <= age <= 120:
            raise ValueError(f"You must be at least {MINIMUM_AGE} years old.")
        return value

    @field_validator("account_number")
    @classmethod
    def nuban(cls, value: str) -> str:
        if not re.fullmatch(r"\d{10}", value):
            raise ValueError("An account number is 10 digits.")
        return value

    @model_validator(mode="after")
    def id_matches_type(self) -> "RegisterRequest":
        self.id_number = self.id_number.upper().replace(" ", "")
        pattern, message = ID_FORMATS[self.id_type]
        if not re.fullmatch(pattern, self.id_number):
            raise ValueError(message)
        return self


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class ActivateRequest(BaseModel):
    token: str = Field(max_length=200)


class ResendRequest(BaseModel):
    email: EmailStr


class MessageResponse(BaseModel):
    message: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    id: str
    email: str
    roles: list[str]
    member_number: str | None = None
    member_status: str | None = None

    model_config = {"from_attributes": True}
