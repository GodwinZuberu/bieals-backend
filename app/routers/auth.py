import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.roles import MEMBER, MEMBERSHIP_APPROVERS
from app.crypto import encrypt
from app.database import get_db
from app.deps import get_current_user
from app.email import send_email
from app.models.identity import MemberBankAccount, MemberProfile, MembershipApplication, Role, User, UserRole
from app.schemas.auth import (
    ActivateRequest,
    CurrentUserResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResendRequest,
    TokenResponse,
)
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

LINK_LIFETIME = timedelta(hours=24)
RESEND_WAIT = timedelta(minutes=1)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _send_activation(db: Session, user: User, background: BackgroundTasks) -> None:
    """Issue a fresh single-use link. Only its hash is stored."""
    token = secrets.token_urlsafe(32)
    user.activation_token_hash = _hash_token(token)
    user.activation_expires_at = datetime.now(timezone.utc) + LINK_LIFETIME
    db.commit()
    link = f"{get_settings().frontend_url}/activate?token={token}"
    background.add_task(
        send_email,
        user.email,
        "Activate your BIEALS account",
        f"Open this link to confirm your email address. It expires in 24 hours.\n\n{link}\n\n"
        "After that, your application goes to management for approval.",
    )


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest, background: BackgroundTasks, db: Session = Depends(get_db)
) -> MessageResponse:
    if db.scalar(select(User).where(User.email == payload.email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")
    if db.scalar(select(User).where(User.phone == payload.phone)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Phone number already registered.")

    user = User(
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        status="active",
    )
    db.add(user)
    db.flush()

    member_role = db.scalar(select(Role).where(Role.code == MEMBER))
    if member_role is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Member role is not seeded. Run the seed script before accepting registrations.",
        )
    db.add(UserRole(user_id=user.id, role_id=member_role.id))

    profile = MemberProfile(
        user_id=user.id,
        full_name=payload.full_name,
        date_of_birth=payload.date_of_birth,
        address=payload.address,
        occupation=payload.occupation,
        next_of_kin=f"{payload.next_of_kin_name}, {payload.next_of_kin_phone}",
        id_type=payload.id_type,
        id_number_encrypted=encrypt(payload.id_number),
        id_number_last4=payload.id_number[-4:],
        status="pending",  # member number is assigned on approval
    )
    db.add(profile)
    db.flush()

    db.add(
        MemberBankAccount(
            member_profile_id=profile.id,
            bank_name=payload.bank_name,
            account_name=payload.account_name,
            account_number_encrypted=encrypt(payload.account_number),
            last4=payload.account_number[-4:],
        )
    )
    db.add(MembershipApplication(member_profile_id=profile.id, decision="pending"))
    _send_activation(db, user, background)

    return MessageResponse(message="Check your email for the activation link.")


@router.post("/activate", response_model=MessageResponse)
def activate(payload: ActivateRequest, db: Session = Depends(get_db)) -> MessageResponse:
    user = db.scalar(select(User).where(User.activation_token_hash == _hash_token(payload.token)))
    if user is None or user.activation_expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This activation link is invalid, already used or expired.",
        )
    user.email_verified_at = datetime.now(timezone.utc)
    user.activation_token_hash = None
    user.activation_expires_at = None
    db.commit()
    return MessageResponse(message="Email confirmed. You can log in once management approves your application.")


@router.post("/resend-activation", response_model=MessageResponse)
def resend_activation(
    payload: ResendRequest, background: BackgroundTasks, db: Session = Depends(get_db)
) -> MessageResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is not None and user.email_verified_at is None:
        recently_sent = (
            user.activation_expires_at is not None
            and user.activation_expires_at - LINK_LIFETIME > datetime.now(timezone.utc) - RESEND_WAIT
        )
        if not recently_sent:
            _send_activation(db, user, background)
    # Same answer either way, so this can't be used to discover accounts.
    return MessageResponse(message="If that account needs activation, a new link has been sent.")


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    def refuse(detail: str) -> None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    if user.status != "active":
        refuse("Account is not active.")
    if user.email_verified_at is None:
        refuse("Activate your account first, using the link we emailed you.")

    roles = [ur.role.code for ur in user.roles]
    profile = user.member_profile
    if profile is not None and profile.status == "suspended":
        refuse("Your membership is suspended. Please contact BIEALS.")
    if not MEMBERSHIP_APPROVERS.intersection(roles) and (profile is None or profile.status != "approved"):
        if profile is not None and profile.status == "rejected":
            refuse("Your application was not approved. Please contact BIEALS.")
        refuse("Your application is awaiting management approval.")

    return TokenResponse(access_token=create_access_token(subject=str(user.id), roles=roles))


@router.get("/me", response_model=CurrentUserResponse)
def me(user: User = Depends(get_current_user)) -> CurrentUserResponse:
    roles = [ur.role.code for ur in user.roles]
    profile = user.member_profile
    return CurrentUserResponse(
        id=str(user.id),
        email=user.email,
        roles=roles,
        member_number=profile.member_number if profile else None,
        member_status=profile.status if profile else None,
    )
