from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.auth import RegisterRequest

VALID = {
    "full_name": "Ada Obi", "email": "ada@example.com", "phone": "08031234567", "password": "abcdef12",
    "date_of_birth": "1990-01-01", "address": "1 Test Street, Benin City", "occupation": "Trader",
    "next_of_kin_name": "Ben Obi", "next_of_kin_phone": "+234 803 123 4568", "id_type": "nin",
    "id_number": "12345678901", "bank_name": "Access Bank", "account_name": "Ada Obi",
    "account_number": "0123456789",
}


def test_valid_registration_normalises_phone_numbers():
    request = RegisterRequest(**VALID)
    assert request.phone == "08031234567"
    assert request.next_of_kin_phone == "08031234568"


@pytest.mark.parametrize(
    "field,value",
    [
        ("phone", "00000000000"),
        ("phone", "08001234567"),
        ("phone", "0803123456"),
        ("phone", "not a number"),
        ("bank_name", "Made Up Bank"),
        ("occupation", "Wizard"),
        ("date_of_birth", date.today().replace(year=date.today().year - 17, day=1).isoformat()),
    ],
)
def test_rejects_invalid_values(field, value):
    with pytest.raises(ValidationError):
        RegisterRequest(**{**VALID, field: value})
