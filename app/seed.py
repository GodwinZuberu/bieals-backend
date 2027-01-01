"""Seed the `roles` table.

Run once after migrations, before accepting any registrations or logins:

    python -m app.seed

Safe to re-run — skips roles that already exist.
"""

from sqlalchemy import select

from app.core.roles import ALL_ROLES
from app.database import SessionLocal
from app.models.identity import Role

ROLE_NAMES = {
    "member": "Member",
    "staff": "Staff",
    "finance_officer": "Finance / Account Officer",
    "loan_officer": "Loan Officer",
    "administrator": "Administrator / Management",
    "general_manager": "General Manager",
    "managing_director": "Managing Director",
    "auditor": "Auditor",
}


def seed_roles() -> None:
    db = SessionLocal()
    try:
        existing_codes = set(db.scalars(select(Role.code)))
        created = 0
        for code in ALL_ROLES:
            if code in existing_codes:
                continue
            db.add(Role(code=code, name=ROLE_NAMES.get(code, code.replace("_", " ").title())))
            created += 1
        db.commit()
        print(f"Seeded {created} new role(s); {len(existing_codes)} already existed.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_roles()
