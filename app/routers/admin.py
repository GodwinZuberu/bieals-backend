"""Admin area: overview, member directory, suspension and staff roles.

Open to the General Manager and Administrator. Every change is written to
audit_logs.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.roles import ADMINISTRATOR, GENERAL_MANAGER, MEMBERSHIP_APPROVERS, STAFF_ROLES
from app.database import get_db
from app.deps import require_roles
from app.models.identity import AuditLog, MemberProfile, MembershipApplication, Role, User, UserRole
from app.schemas.admin import (
    ActivityEntry,
    HistoryEntry,
    MemberDetail,
    MemberList,
    MemberRow,
    RoleGrant,
    RoleOption,
    StaffList,
    StaffMember,
    StatusChange,
    Summary,
)

_admin = require_roles(GENERAL_MANAGER, ADMINISTRATOR)

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(_admin)])


def _name(user: User | None) -> str | None:
    if user is None:
        return None
    return user.member_profile.full_name if user.member_profile else user.email


def _row(profile: MemberProfile) -> dict:
    return {
        "id": str(profile.id),
        "full_name": profile.full_name,
        "email": profile.user.email,
        "phone": profile.user.phone,
        "member_number": profile.member_number,
        "status": profile.status,
        "email_verified": profile.user.email_verified_at is not None,
        "registered_at": profile.created_at,
    }


def _get_profile(db: Session, profile_id: uuid.UUID) -> MemberProfile:
    profile = db.get(MemberProfile, profile_id)
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found.")
    return profile


@router.get("/summary", response_model=Summary)
def summary(db: Session = Depends(get_db)) -> Summary:
    rows = db.execute(
        select(MemberProfile.status, User.email_verified_at.is_not(None), func.count())
        .join(User, MemberProfile.user_id == User.id)
        .group_by(MemberProfile.status, User.email_verified_at.is_not(None))
    ).all()

    def total(wanted: str, verified: bool | None = None) -> int:
        return sum(n for state, v, n in rows if state == wanted and (verified is None or v == verified))

    staff = db.scalar(
        select(func.count(func.distinct(UserRole.user_id))).join(Role).where(Role.code.in_(STAFF_ROLES))
    )
    return Summary(
        pending_applications=total("pending", True),
        awaiting_activation=total("pending", False),
        approved=total("approved"),
        suspended=total("suspended"),
        rejected=total("rejected"),
        staff=staff or 0,
    )


@router.get("/activity", response_model=list[ActivityEntry])
def activity(limit: int = Query(8, ge=1, le=50), db: Session = Depends(get_db)) -> list[ActivityEntry]:
    """Latest approvals, rejections, suspensions and role changes."""

    def entry(action: str, actor_id: uuid.UUID | None, target: User | None, at) -> ActivityEntry:
        actor = db.get(User, actor_id) if actor_id else None
        return ActivityEntry(action=action, actor=_name(actor), target=_name(target), at=at)

    entries = [
        entry(log.action, log.actor_id, db.get(User, log.target_user_id) if log.target_user_id else None, log.created_at)
        for log in db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit))
    ]
    decided = db.scalars(
        select(MembershipApplication)
        .where(MembershipApplication.decided_at.is_not(None))
        .order_by(MembershipApplication.decided_at.desc())
        .limit(limit)
    )
    for application in decided:
        profile = db.get(MemberProfile, application.member_profile_id)
        entries.append(
            entry(application.decision, application.decided_by, profile.user if profile else None, application.decided_at)
        )
    return sorted(entries, key=lambda e: e.at, reverse=True)[:limit]


@router.get("/members", response_model=MemberList)
def list_members(
    search: str = Query("", max_length=100),
    member_status: str = Query("", alias="status", max_length=32),
    offset: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> MemberList:
    query = select(MemberProfile).join(User, MemberProfile.user_id == User.id)
    if member_status:
        query = query.where(MemberProfile.status == member_status)
    if term := search.strip():
        query = query.where(
            or_(
                *(
                    column.icontains(term, autoescape=True)
                    for column in (MemberProfile.full_name, MemberProfile.member_number, User.email, User.phone)
                )
            )
        )
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    profiles = db.scalars(query.order_by(MemberProfile.created_at.desc()).offset(offset).limit(limit))
    return MemberList(total=total, items=[MemberRow(**_row(p)) for p in profiles])


@router.get("/members/{profile_id}", response_model=MemberDetail)
def member_detail(profile_id: uuid.UUID, db: Session = Depends(get_db)) -> MemberDetail:
    profile = _get_profile(db, profile_id)

    history = [HistoryEntry(action="registered", actor=None, detail=None, at=profile.created_at)]
    for application in db.scalars(
        select(MembershipApplication).where(MembershipApplication.member_profile_id == profile.id)
    ):
        if application.decided_at:
            decider = db.get(User, application.decided_by) if application.decided_by else None
            history.append(
                HistoryEntry(
                    action=application.decision,
                    actor=_name(decider),
                    detail=application.rejection_reason,
                    at=application.decided_at,
                )
            )
    for entry in db.scalars(select(AuditLog).where(AuditLog.target_user_id == profile.user_id)):
        actor = db.get(User, entry.actor_id) if entry.actor_id else None
        history.append(HistoryEntry(action=entry.action, actor=_name(actor), detail=entry.detail, at=entry.created_at))

    return MemberDetail(
        **_row(profile),
        date_of_birth=profile.date_of_birth,
        address=profile.address,
        occupation=profile.occupation,
        next_of_kin=profile.next_of_kin,
        id_type=profile.id_type,
        id_number_last4=profile.id_number_last4,
        bank_accounts=[f"{a.bank_name}, {a.account_name}, ****{a.last4}" for a in profile.bank_accounts],
        history=sorted(history, key=lambda h: h.at, reverse=True),
    )


def _change_status(
    db: Session, actor: User, profile_id: uuid.UUID, expected: str, new: str, action: str, reason: str
) -> None:
    profile = _get_profile(db, profile_id)
    if profile.user_id == actor.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You can't change your own membership status.")
    if profile.status != expected:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This member is '{profile.status}', not '{expected}'.",
        )
    profile.status = new
    db.add(AuditLog(actor_id=actor.id, target_user_id=profile.user_id, action=action, detail=reason))
    db.commit()


@router.post("/members/{profile_id}/suspend", status_code=status.HTTP_204_NO_CONTENT)
def suspend(
    profile_id: uuid.UUID, payload: StatusChange, db: Session = Depends(get_db), actor: User = Depends(_admin)
) -> None:
    _change_status(db, actor, profile_id, "approved", "suspended", "suspended", payload.reason)


@router.post("/members/{profile_id}/reactivate", status_code=status.HTTP_204_NO_CONTENT)
def reactivate(
    profile_id: uuid.UUID, payload: StatusChange, db: Session = Depends(get_db), actor: User = Depends(_admin)
) -> None:
    _change_status(db, actor, profile_id, "suspended", "approved", "reactivated", payload.reason)


@router.get("/staff", response_model=StaffList)
def list_staff(db: Session = Depends(get_db)) -> StaffList:
    users = db.scalars(
        select(User).where(User.roles.any(UserRole.role.has(Role.code.in_(STAFF_ROLES)))).order_by(User.email)
    )
    roles = db.scalars(select(Role).where(Role.code.in_(STAFF_ROLES)).order_by(Role.name))
    return StaffList(
        items=[
            StaffMember(
                user_id=str(u.id),
                name=_name(u),
                email=u.email,
                roles=[ur.role.code for ur in u.roles if ur.role.code in STAFF_ROLES],
            )
            for u in users
        ],
        roles=[RoleOption(code=r.code, name=r.name) for r in roles],
    )


def _staff_role(db: Session, code: str) -> Role:
    role = db.scalar(select(Role).where(Role.code == code)) if code in STAFF_ROLES else None
    if role is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unknown staff role.")
    return role


@router.post("/staff", status_code=status.HTTP_204_NO_CONTENT)
def grant_role(payload: RoleGrant, db: Session = Depends(get_db), actor: User = Depends(_admin)) -> None:
    role = _staff_role(db, payload.role)
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or user.email_verified_at is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No activated account has that email. They need to register and activate first.",
        )
    if user.member_profile and user.member_profile.status == "suspended":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That account is suspended.")
    if user.has_role(role.code):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That account already has this role.")
    db.add(UserRole(user_id=user.id, role_id=role.id, assigned_by=actor.id))
    db.add(AuditLog(actor_id=actor.id, target_user_id=user.id, action="role granted", detail=role.name))
    db.commit()


@router.delete("/staff/{user_id}/roles/{code}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_role(user_id: uuid.UUID, code: str, db: Session = Depends(get_db), actor: User = Depends(_admin)) -> None:
    role = _staff_role(db, code)
    # Also guarantees at least one admin always remains.
    if user_id == actor.id and code in MEMBERSHIP_APPROVERS:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You can't remove your own admin role.")
    assignment = db.scalar(select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id))
    if assignment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That account doesn't have this role.")
    db.delete(assignment)
    db.add(AuditLog(actor_id=actor.id, target_user_id=user_id, action="role removed", detail=role.name))
    db.commit()
