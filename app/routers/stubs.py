"""Placeholder routers for modules that are documented but not yet built.

Each of these depends on a business rule that's still unresolved between
client documents (see docs/DISCOVERY_LOG.md, Section 6) — building the
real logic now means guessing at numbers that might be wrong. These
endpoints exist so the API surface matches the product scope and the
frontend has a stable URL to call once each module is implemented for
real; they intentionally return 501 rather than fake data.
"""

from fastapi import APIRouter, HTTPException, status


def _not_implemented_router(prefix: str, tag: str, blocked_on: str) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=[tag])

    @router.get("/", include_in_schema=True)
    def not_implemented() -> None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=(
                f"{tag.capitalize()} is not implemented yet. Blocked on: {blocked_on} "
                "— see docs/DISCOVERY_LOG.md, Section 6."
            ),
        )

    return router


savings_router = _not_implemented_router(
    "/savings", "savings",
    "interest-eligibility window (6-month rule) and the loan-disqualifies-interest rule "
    "need confirming before balances/interest can be calculated correctly",
)

turn_by_turn_router = _not_implemented_router(
    "/turn-by-turn", "turn-by-turn",
    "refund timeline/charges and the minimum-membership threshold for the "
    "'group doesn't fill' policy are not finalized",
)

foodstuff_router = _not_implemented_router(
    "/foodstuff", "foodstuff",
    "no hard conflicts here, but it depends on the Savings/Finance ledger "
    "being built first — build this once Savings is real",
)

loans_router = _not_implemented_router(
    "/loans", "loans",
    "loan interest rate (20% flat vs. 5%) and maximum loan amount "
    "(₦1,000,000 vs. 50% of contributions) directly conflict — get a single "
    "confirmed answer before writing the loan calculation. Loans are "
    "expected to have launched January 2027 per the client, so this is "
    "time-sensitive.",
)
