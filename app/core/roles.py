"""Role codes, per PRD Section 3 (User Roles).

Kept as plain string constants rather than a Python Enum so new roles can
be added in the database (the `roles` table) without a code change — the
constants here are just the ones the application logic currently branches
on.
"""

MEMBER = "member"
STAFF = "staff"
FINANCE_OFFICER = "finance_officer"
LOAN_OFFICER = "loan_officer"
ADMINISTRATOR = "administrator"
GENERAL_MANAGER = "general_manager"
MANAGING_DIRECTOR = "managing_director"
AUDITOR = "auditor"

ALL_ROLES = [
    MEMBER,
    STAFF,
    FINANCE_OFFICER,
    LOAN_OFFICER,
    ADMINISTRATOR,
    GENERAL_MANAGER,
    MANAGING_DIRECTOR,
    AUDITOR,
]

# Roles who can act on membership applications (PRD FR-02: GM decision).
MEMBERSHIP_APPROVERS = {GENERAL_MANAGER, ADMINISTRATOR}

# Roles considered "back office" — i.e. not an ordinary member.
STAFF_ROLES = {
    STAFF,
    FINANCE_OFFICER,
    LOAN_OFFICER,
    ADMINISTRATOR,
    GENERAL_MANAGER,
    MANAGING_DIRECTOR,
    AUDITOR,
}

# Payments (PRD: finance officer records and posts; MD / management verify).
PAYMENT_RECORDERS = {FINANCE_OFFICER, ADMINISTRATOR, GENERAL_MANAGER}
PAYMENT_VERIFIERS = {ADMINISTRATOR, GENERAL_MANAGER, MANAGING_DIRECTOR}
PAYMENT_VIEWERS = PAYMENT_RECORDERS | PAYMENT_VERIFIERS | {AUDITOR}
