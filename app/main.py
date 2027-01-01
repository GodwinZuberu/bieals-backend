from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers import admin, auth, members, payments, reference
from app.routers.stubs import foodstuff_router, loans_router, savings_router, turn_by_turn_router

settings = get_settings()

app = FastAPI(
    title="BIEALS API",
    description="Backend for BIEALS Enterprise and BIEALS Innoventures.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    """Railway (and anything else) can hit this to confirm the service is up."""
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(reference.router)
app.include_router(admin.router)
app.include_router(members.router)
app.include_router(payments.router)
app.include_router(savings_router)
app.include_router(turn_by_turn_router)
app.include_router(foodstuff_router)
app.include_router(loans_router)
