"""Encryption for sensitive values at rest (ID numbers, bank account numbers).

Losing DATA_ENCRYPTION_KEY makes the stored values unreadable, so back it up.
"""

from cryptography.fernet import Fernet

from app.config import get_settings


def encrypt(value: str) -> str:
    return Fernet(get_settings().data_encryption_key).encrypt(value.encode()).decode()
