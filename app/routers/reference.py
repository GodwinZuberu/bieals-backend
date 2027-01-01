from fastapi import APIRouter

from app.reference import COMMON_BANKS, OCCUPATIONS, OTHER_BANKS

router = APIRouter(prefix="/reference", tags=["reference"])


@router.get("/options")
def options() -> dict[str, list[str]]:
    return {"common_banks": COMMON_BANKS, "other_banks": OTHER_BANKS, "occupations": OCCUPATIONS}
