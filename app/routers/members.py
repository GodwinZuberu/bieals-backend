import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.roles import ADMINISTRATOR, GENERAL_MANAGER
from app.database import get_db
from app.deps import get_current_user, require_roles
from app.email import send_email
from app.models.identity import MemberProfile, MembershipApplication, User
from app.schemas.member import (
    MembershipDecisionRequest,
    MembershipDecisionResponse,
    MyProfile,
    PendingApplicationSummary,
)

router = APIRouter(prefix="/members", tags=["members"])

_gm_or_admin = require_roles(GENERAL_MANAGER, ADMINISTRATOR)


def _next_member_number(db: Session) -> str:
    """One more than the highest issued. NOT concurrency-safe: replace with a
    DB sequence before approvals happen in parallel.
    """
    highest = db.scalar(select(func.max(MemberProfile.member_number)))
    number = int(highest.removeprefix("BIEALS")) if highest else 0
    return f"BIEALS{number + 1:05d}"


@router.get("/me", response_model=MyProfile)
def my_profile(user: User = Depends(get_current_user)) -> MyProfile:
    """The signed-in user's own record. Takes no id, so nobody can ask for another's."""
    profile = user.member_profile
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This account has no member profile.")
    return MyProfile(
        full_name=profile.full_name,
        email=user.email,
        phone=user.phone,
        member_number=profile.member_number,
        status=profile.status,
        registered_at=profile.created_at,
        approved_at=profile.approved_at if profile.status != "rejected" else None,
        date_of_birth=profile.date_of_birth,
        address=profile.address,
        occupation=profile.occupation,
        next_of_kin=profile.next_of_kin,
        id_type=profile.id_type,
        id_number_last4=profile.id_number_last4,
        bank_accounts=[f"{a.bank_name}, {a.account_name}, ****{a.last4}" for a in profile.bank_accounts],
        roles=[ur.role.code for ur in user.roles],
    )


@router.get(
    "/applications/pending",
    response_model=list[PendingApplicationSummary],
)
def list_pending_applications(
    db: Session = Depends(get_db), viewer: User = Depends(_gm_or_admin)
) -> list[PendingApplicationSummary]:
    """PRD: applications awaiting GM decision."""
    rows = db.execute(
        select(MembershipApplication, MemberProfile)
        .join(MemberProfile, MembershipApplication.member_profile_id == MemberProfile.id)
        .join(User, MemberProfile.user_id == User.id)
        .where(MembershipApplication.decision == "pending", User.email_verified_at.is_not(None))
        .order_by(MembershipApplication.submitted_at)
    ).all()

    return [
        PendingApplicationSummary(
            application_id=str(application.id),
            member_profile_id=str(profile.id),
            full_name=profile.full_name,
            email=profile.user.email,
            phone=profile.user.phone,
            date_of_birth=profile.date_of_birth,
            address=profile.address,
            occupation=profile.occupation,
            next_of_kin=profile.next_of_kin,
            id_type=profile.id_type,
            id_number_last4=profile.id_number_last4,
            bank_accounts=[f"{a.bank_name}, {a.account_name}, ****{a.last4}" for a in profile.bank_accounts],
            submitted_at=application.submitted_at,
            is_own=profile.user_id == viewer.id,
        )
        for application, profile in rows
    ]


@router.post(
    "/applications/{application_id}/decision",
    response_model=MembershipDecisionResponse,
    dependencies=[Depends(_gm_or_admin)],
)
def decide_membership(
    application_id: uuid.UUID,
    payload: MembershipDecisionRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    decider: User = Depends(_gm_or_admin),
) -> MembershipDecisionResponse:
    """PRD FR-02: GM decision with actor, time and rejection reason."""
    application = db.get(MembershipApplication, application_id)
    if application is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")
    if application.decision != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Application is already '{application.decision}', not pending.",
        )
    if not payload.approve and not payload.rejection_reason:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A rejection_reason is required when rejecting an application.",
        )

    profile = db.get(MemberProfile, application.member_profile_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member profile not found.")

    if profile.user_id == decider.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You can't decide your own application. Another admin has to do it.",
        )

    if profile.user.email_verified_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The applicant hasn't confirmed their email yet.")

    now = datetime.now(timezone.utc)
    if payload.approve and profile.member_number is None:
        profile.member_number = _next_member_number(db)
    application.decision = "approved" if payload.approve else "rejected"
    application.decided_by = decider.id
    application.decided_at = now
    application.rejection_reason = payload.rejection_reason

    profile.status = "approved" if payload.approve else "rejected"
    profile.approved_by = decider.id
    profile.approved_at = now

    db.commit()

    if payload.approve:
        message = f"Your membership is approved. Your member number is {profile.member_number}. You can now log in."
    else:
        message = f"Your application was not approved. Reason: {payload.rejection_reason}"
    background.add_task(send_email, profile.user.email, "Your BIEALS application", message)

    return MembershipDecisionResponse(
        application_id=str(application.id),
        member_profile_id=str(profile.id),
        decision=application.decision,
        decided_at=application.decided_at,
    )
