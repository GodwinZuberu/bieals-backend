"""The only code that writes to the ledger."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.finance import LedgerAccount, LedgerEntry, LedgerTransaction, Payment

INCOME_ACCOUNT = {"registration_fee": "registration_fee_income"}
MONEY_ACCOUNT = {"cash": "cash", "bank_transfer": "bank"}


def _account_id(db: Session, code: str):
    return db.scalar(select(LedgerAccount.id).where(LedgerAccount.code == code))


def post_payment(db: Session, payment: Payment, actor_id) -> None:
    """Debit where the money is held, credit what it was for, and issue a receipt."""
    db.add(
        LedgerTransaction(
            payment_id=payment.id,
            event_type="payment",
            created_by=actor_id,
            entries=[
                LedgerEntry(account_id=_account_id(db, MONEY_ACCOUNT[payment.method]), direction="debit", amount_kobo=payment.amount_kobo),
                LedgerEntry(account_id=_account_id(db, INCOME_ACCOUNT[payment.category]), direction="credit", amount_kobo=payment.amount_kobo),
            ],
        )
    )
    number = db.scalar(text("SELECT nextval('receipt_number_seq')"))
    payment.receipt_number = f"RCT-{number:06d}"


def reverse_payment(db: Session, payment: Payment, actor_id) -> None:
    """Mirror the original posting. The original stays as it was."""
    original = db.scalar(
        select(LedgerTransaction).where(
            LedgerTransaction.payment_id == payment.id, LedgerTransaction.event_type == "payment"
        )
    )
    db.add(
        LedgerTransaction(
            payment_id=payment.id,
            event_type="reversal",
            reversal_of_id=original.id,
            created_by=actor_id,
            entries=[
                LedgerEntry(
                    account_id=e.account_id,
                    direction="credit" if e.direction == "debit" else "debit",
                    amount_kobo=e.amount_kobo,
                )
                for e in original.entries
            ],
        )
    )
