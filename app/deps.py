import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.identity import User
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        raise credentials_error

    user = db.get(User, uuid.UUID(payload["sub"]))
    # Checked on every request, so a suspension also ends existing sessions.
    suspended = user is not None and user.member_profile is not None and user.member_profile.status == "suspended"
    if user is None or user.status != "active" or suspended:
        raise credentials_error
    return user


def require_roles(*allowed_roles: str):
    """FastAPI dependency factory: 403s unless the current user holds one
    of `allowed_roles`. Usage:

        @router.get("/admin-only", dependencies=[Depends(require_roles(ADMINISTRATOR))])
    """

    def checker(user: User = Depends(get_current_user)) -> User:
        if not user.has_role(*allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return checker
