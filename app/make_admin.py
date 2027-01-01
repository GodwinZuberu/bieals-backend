"""Give an already-registered account the General Manager role, which can
approve or reject applications:

    python -m app.make_admin you@example.com
"""

import sys
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.roles import GENERAL_MANAGER
from app.database import SessionLocal
from app.models.identity import Role, User, UserRole


def make_admin(email: str) -> None:
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.strip().lower()))
        if user is None:
            sys.exit("No account with that email. Register it on the website first.")
        if not user.has_role(GENERAL_MANAGER):
            role = db.scalar(select(Role).where(Role.code == GENERAL_MANAGER))
            db.add(UserRole(user_id=user.id, role_id=role.id))
        user.email_verified_at = user.email_verified_at or datetime.now(timezone.utc)
        db.commit()
        print("Done. This account can now log in and review applications.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m app.make_admin <email>")
    make_admin(sys.argv[1])
