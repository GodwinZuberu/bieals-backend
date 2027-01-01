"""Payment flow against the configured database. Everything runs inside one
transaction that is rolled back, so no rows are left behind.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.deps import get_current_user
from app.main import app
from app.models import MemberProfile, Role, User, UserRole


@pytest.fixture
def world():
    connection = engine.connect()
    outer = connection.begin()
    db = Session(bind=connection, join_transaction_mode="create_savepoint")
    current: dict = {}

    def person(role: str) -> User:
        user = User(email=f"{uuid.uuid4().hex}@example.com", password_hash="x")
        db.add(user)
        db.flush()
        db.add(MemberProfile(user_id=user.id, full_name=f"Test {role}", status="approved"))
        db.add(UserRole(user_id=user.id, role_id=db.scalar(select(Role.id).where(Role.code == role))))
        db.commit()
        return user

    people = {name: person(role) for name, role in
              [("officer", "finance_officer"), ("boss", "general_manager"), ("member", "member")]}
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: current["user"]
    client = TestClient(app)

    def call(who: str, method: str, path: str, **kwargs):
        current["user"] = people[who]
        return client.request(method, path, **kwargs)

    try:
        yield call, people, db
    finally:
        app.dependency_overrides.clear()
        db.close()
        outer.rollback()
        connection.close()


def _balances(call):
    return {b["name"]: b["balance_kobo"] for b in call("boss", "GET", "/payments").json()["balances"]}


def test_registration_fee_flow(world):
    call, people, db = world
    before = _balances(call)
    body = {
        "member_profile_id": str(people["member"].member_profile.id),
        "method": "bank_transfer",
        "paid_on": "2026-12-30",
        "reference": uuid.uuid4().hex,
    }

    assert call("member", "POST", "/payments", json=body).status_code == 403
    assert call("officer", "POST", "/payments", json={**body, "reference": " "}).status_code == 422
    assert call("officer", "POST", "/payments", json={**body, "paid_on": "2099-01-01"}).status_code == 422

    created = call("officer", "POST", "/payments", json=body)
    assert created.status_code == 201, created.text
    pid = created.json()["id"]
    assert created.json()["amount_kobo"] == 500_000
    assert call("officer", "POST", "/payments", json=body).status_code == 409
    assert call("officer", "POST", f"/payments/{pid}/verify").status_code == 403
    assert _balances(call) == before  # pending money isn't in the ledger

    posted = call("boss", "POST", f"/payments/{pid}/verify")
    assert posted.status_code == 200, posted.text
    assert posted.json()["status"] == "posted" and posted.json()["receipt_number"].startswith("RCT-")
    assert call("boss", "POST", f"/payments/{pid}/verify").status_code == 409
    after = _balances(call)
    assert after["Bank account"] - before["Bank account"] == 500_000
    assert after["Registration fee income"] - before["Registration fee income"] == 500_000
    assert call("member", "GET", "/payments/mine").json()[0]["receipt_number"]

    assert call("officer", "POST", f"/payments/{pid}/reconcile").json()["status"] == "reconciled"

    for statement in ("UPDATE ledger_entries SET amount_kobo = 1", "DELETE FROM ledger_transactions"):
        with pytest.raises(DBAPIError, match="cannot be changed"):
            with db.begin_nested():
                db.execute(text(statement))

    assert call("boss", "POST", f"/payments/{pid}/reverse", json={"reason": "Wrong member"}).json()["status"] == "reversed"
    assert _balances(call) == before
    assert call("officer", "POST", "/payments", json=body).status_code == 201  # can be recorded again


def test_recorder_cannot_verify_and_nobody_handles_their_own(world):
    call, people, _ = world
    body = {"member_profile_id": str(people["member"].member_profile.id), "method": "cash", "paid_on": "2026-12-30"}
    pid = call("boss", "POST", "/payments", json=body).json()["id"]
    refused = call("boss", "POST", f"/payments/{pid}/verify")
    assert refused.status_code == 409 and "someone else" in refused.json()["detail"]
    own = {**body, "member_profile_id": str(people["boss"].member_profile.id)}
    assert call("boss", "POST", "/payments", json=own).status_code == 409
