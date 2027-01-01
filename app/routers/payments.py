"""Registration fee payments: record, verify, reconcile, reverse.

Whoever records a payment can't verify it, and nobody handles their own.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.roles import PAYMENT_RECORDERS, PAYMENT_VERIFIERS, PAYMENT_VIEWERS
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.models.finance import LedgerAccount, LedgerEntry, Payment
from app.models.identity import AuditLog, MemberProfile, User
from app.schemas.payment import AccountBalance, MyPayment, Payer, PaymentBoard, PaymentCreate, PaymentOut, Reason
from app.services.ledger import post_payment, reverse_payment

router = APIRouter(prefix="/payments", tags=["payments"])

_viewer = require_roles(*PAYMENT_VIEWERS)
_recorder = require_roles(*PAYMENT_RECORDERS)
_verifier = require_roles(*PAYMENT_VERIFIERS)

FEES_KOBO = {"registration_fee": 500_000}


def _conflict(message: str) -> HTTPException:
    return HTTPException(status_code=409, detail=message)


def _own(user: User, payment: Payment) -> bool:
    return user.member_profile is not None and user.member_profile.id == payment.member_profile_id


def _actions(user: User, payment: Payment) -> list[str]:
    if _own(user, payment):
        return []
    actions = []
    if user.has_role(*PAYMENT_VERIFIERS):
        if payment.status == "pending" and payment.recorded_by != user.id:
            actions += ["verify", "reject"]
        if payment.status in ("posted", "reconciled"):
            actions.append("reverse")
    if payment.status == "posted" and user.has_role(*PAYMENT_RECORDERS, *PAYMENT_VERIFIERS):
        actions.append("reconcile")
    return actions


def _name(user: User) -> str:
    return user.member_profile.full_name if user.member_profile else user.email


def _out(user: User, p: Payment) -> PaymentOut:
    return PaymentOut(
        id=str(p.id),
        member_name=p.member.full_name,
        member_number=p.member.member_number,
        category=p.category,
        method=p.method,
        amount_kobo=p.amount_kobo,
        paid_on=p.paid_on,
        reference=p.reference,
        status=p.status,
        receipt_number=p.receipt_number,
        recorded_by=_name(p.recorder),
        recorded_at=p.recorded_at,
        reason=p.reason,
        actions=_actions(user, p),
    )


def _balances(db: Session) -> list[AccountBalance]:
    # Assets grow with debits, income with credits.
    sign = case(
        ((LedgerAccount.type == "asset") == (LedgerEntry.direction == "debit"), 1),
        else_=-1,
    )
    rows = db.execute(
        select(LedgerAccount.name, func.coalesce(func.sum(sign * LedgerEntry.amount_kobo), 0))
        .outerjoin(LedgerEntry, LedgerEntry.account_id == LedgerAccount.id)
        .group_by(LedgerAccount.id)
        .order_by(LedgerAccount.code)
    )
    return [AccountBalance(name=name, balance_kobo=int(total)) for name, total in rows]


@router.get("/mine", response_model=list[MyPayment])
def my_payments(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[MyPayment]:
    if user.member_profile is None:
        return []
    rows = db.scalars(
        select(Payment).where(Payment.member_profile_id == user.member_profile.id).order_by(Payment.recorded_at.desc())
    )
    return [MyPayment.model_validate(p, from_attributes=True) for p in rows]


@router.get("", response_model=PaymentBoard)
def board(db: Session = Depends(get_db), user: User = Depends(_viewer)) -> PaymentBoard:
    # Work still to do comes first.
    order = case((Payment.status == "pending", 0), else_=1)
    rows = db.scalars(select(Payment).order_by(order, Payment.recorded_at.desc()).limit(200))
    return PaymentBoard(
        payments=[_out(user, p) for p in rows],
        balances=_balances(db),
        can_record=user.has_role(*PAYMENT_RECORDERS),
    )


@router.get("/payers", response_model=list[Payer])
def payers(
    search: str = Query(min_length=2, max_length=100), db: Session = Depends(get_db), user: User = Depends(_recorder)
) -> list[Payer]:
    """Members with no live registration fee yet."""
    paid = select(Payment.member_profile_id).where(
        Payment.category == "registration_fee", Payment.status.not_in(("rejected", "reversed"))
    )
    term = f"%{search}%"
    rows = db.scalars(
        select(MemberProfile)
        .join(User, User.id == MemberProfile.user_id)
        .where(
            or_(MemberProfile.full_name.ilike(term), User.email.ilike(term), User.phone.ilike(term)),
            MemberProfile.id.not_in(paid),
            User.id != user.id,
        )
        .order_by(MemberProfile.full_name)
        .limit(10)
    )
    return [Payer(member_profile_id=str(m.id), full_name=m.full_name, email=m.user.email, status=m.status) for m in rows]


def _audit(db: Session, actor: User, payment: Payment, action: str, detail: str | None = None) -> None:
    db.add(AuditLog(actor_id=actor.id, target_user_id=payment.member.user_id, action=action, detail=detail))


@router.post("", response_model=PaymentOut, status_code=201)
def record(payload: PaymentCreate, db: Session = Depends(get_db), actor: User = Depends(_recorder)) -> PaymentOut:
    try:
        profile = db.get(MemberProfile, uuid.UUID(payload.member_profile_id))
    except ValueError:
        profile = None
    if profile is None:
        raise HTTPException(status_code=404, detail="Member not found.")
    if profile.user_id == actor.id:
        raise _conflict("You can't record your own payment. Another officer has to do it.")

    payment = Payment(
        member_profile_id=profile.id,
        category="registration_fee",
        method=payload.method,
        amount_kobo=FEES_KOBO["registration_fee"],
        paid_on=payload.paid_on,
        reference=payload.reference,
        recorded_by=actor.id,
    )
    db.add(payment)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise _conflict("This member already has a registration fee recorded, or that bank reference is already used.")
    _audit(db, actor, payment, "payment recorded")
    db.commit()
    return _out(actor, payment)


def _lock(db: Session, actor: User, payment_id: uuid.UUID, action: str) -> Payment:
    """Load the payment with a row lock, so two clicks can't post it twice."""
    payment = db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found.")
    if _own(actor, payment):
        raise _conflict("You can't handle your own payment. Another officer has to do it.")
    if action not in _actions(actor, payment):
        if action in ("verify", "reject") and payment.status == "pending":
            raise _conflict("You recorded this payment, so someone else has to verify it.")
        raise _conflict(f"This payment is {payment.status}, so you can't {action} it.")
    return payment


@router.post("/{payment_id}/verify", response_model=PaymentOut)
def verify(payment_id: uuid.UUID, db: Session = Depends(get_db), actor: User = Depends(_verifier)) -> PaymentOut:
    payment = _lock(db, actor, payment_id, "verify")
    payment.status = "posted"
    payment.decided_by, payment.decided_at = actor.id, datetime.now(timezone.utc)
    post_payment(db, payment, actor.id)
    _audit(db, actor, payment, "payment verified", payment.receipt_number)
    db.commit()
    return _out(actor, payment)


@router.post("/{payment_id}/reject", response_model=PaymentOut)
def reject(
    payment_id: uuid.UUID, payload: Reason, db: Session = Depends(get_db), actor: User = Depends(_verifier)
) -> PaymentOut:
    payment = _lock(db, actor, payment_id, "reject")
    payment.status, payment.reason = "rejected", payload.reason
    payment.decided_by, payment.decided_at = actor.id, datetime.now(timezone.utc)
    _audit(db, actor, payment, "payment rejected", payload.reason)
    db.commit()
    return _out(actor, payment)


@router.post("/{payment_id}/reverse", response_model=PaymentOut)
def reverse(
    payment_id: uuid.UUID, payload: Reason, db: Session = Depends(get_db), actor: User = Depends(_verifier)
) -> PaymentOut:
    payment = _lock(db, actor, payment_id, "reverse")
    reverse_payment(db, payment, actor.id)
    payment.status, payment.reason = "reversed", payload.reason
    _audit(db, actor, payment, "payment reversed", payload.reason)
    db.commit()
    return _out(actor, payment)


@router.post("/{payment_id}/reconcile", response_model=PaymentOut)
def reconcile(
    payment_id: uuid.UUID,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles(*PAYMENT_RECORDERS, *PAYMENT_VERIFIERS)),
) -> PaymentOut:
    """Marks that the money has been matched to the bank statement or cash count."""
    payment = _lock(db, actor, payment_id, "reconcile")
    payment.status = "reconciled"
    payment.reconciled_by, payment.reconciled_at = actor.id, datetime.now(timezone.utc)
    _audit(db, actor, payment, "payment reconciled")
    db.commit()
    return _out(actor, payment)
