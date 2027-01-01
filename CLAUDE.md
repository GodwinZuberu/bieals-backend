# BIEALS Backend — Project Context

This is the **backend API** for BIEALS Enterprise and BIEALS Innoventures.
The frontend (public website) is a separate repo — Next.js/TypeScript,
deployed on Vercel. This repo is Python/FastAPI, deployed on Railway.

Read `docs/DISCOVERY_LOG.md` for the full requirements history before
building anything new — it has every confirmed business rule and every
unresolved conflict between client documents. The short version is below.

## What exists in this repo right now

**Identity/Auth only.** Register, login (JWT), "who am I," and the GM/Admin
membership-approval workflow (PRD FR-02). That's it. Everything else
(Savings, Turn-by-Turn, Foodstuff, Loans, the financial ledger, payment
reconciliation, Paystack) is **not implemented** — see `app/routers/stubs.py`,
which returns `501 Not Implemented` with a note on exactly what's blocking
each module.

Built without internet access to the Python package index, so **this has
never been through a real `pip install` or test run.** Verify it before
trusting it:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
# Point DATABASE_URL (in .env, copy from .env.example) at a real Postgres —
# a local one via `docker run -p 5432:5432 -e POSTGRES_PASSWORD=postgres postgres:16` works.
alembic revision --autogenerate -m "initial schema"
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
# then: curl localhost:8000/health
```

If something doesn't import or run, that's expected on the first try —
fix it and move on; the architecture is what matters, not that every line
was already battle-tested.

## Architecture decisions already made (don't redo these without reason)

- **Framework:** FastAPI (sync endpoints — FastAPI runs `def` routes in a
  threadpool automatically, so this is fine without async/await
  complexity, which matters since none of this was tested before handoff).
- **ORM:** SQLAlchemy 2.0, typed declarative style (`Mapped[...]`).
- **Migrations:** Alembic, configured in `alembic/env.py` to read
  `DATABASE_URL` from `app.config.Settings` and autogenerate from
  `app.models`.
- **Auth:** JWT access tokens (`python-jose`), bcrypt password hashing
  (`passlib`). Role check via `app.deps.require_roles(...)` — see
  `app/core/roles.py` for the role list (matches PRD Section 3: member,
  staff, finance_officer, loan_officer, administrator, general_manager,
  managing_director, auditor).
- **IDs:** UUID primary keys everywhere, matching
  `docs/requirements/Implementation_Schema.docx` conventions.
- **Hosting:** Railway for the API itself. `railway.json` + `Procfile` are
  set up for it. Migrations are **not** run automatically on deploy — run
  `railway run alembic upgrade head` (and `railway run python -m app.seed`
  once) manually after each deploy that changes the schema, until a
  proper release-step automation is set up.
- **Database:** Supabase Postgres (not Railway's Postgres plugin — client
  already had a Supabase account set up, so the API on Railway connects
  out to Supabase via `DATABASE_URL`). Nothing in the ORM/migration layer
  cares that it's Supabase rather than any other Postgres — it's still
  plain SQLAlchemy + Alembic against a connection string. Two things that
  *are* Supabase-specific: (1) the direct connection requires
  `?sslmode=require`; (2) if connections are ever pooled through
  Supabase's Supavisor, use **session mode**, not transaction mode —
  transaction-mode pgbouncer breaks some prepared-statement behavior
  SQLAlchemy/psycopg can rely on. See `.env.example` and the README's
  "Database: Supabase" section for both connection-string forms. Don't
  edit tables via Supabase's dashboard table editor once Alembic owns the
  schema — it'll drift.
- **Money:** not yet represented anywhere in this repo (no ledger/payment
  tables exist yet). When you build the Finance domain, the
  Implementation Schema recommends integer kobo or `NUMERIC(19,2)` —
  **pick one and use it everywhere**, never floating point.

## Confirmed business rules safe to build against

See `docs/DISCOVERY_LOG.md` Section 5 for the full list with exact
wording. Highlights relevant to backend logic:

- Registration fee ₦5,000. Savings cycle September–August. Personal
  withdrawal blocked before 1 year, no withdrawal fee.
- Referral interest: 5% base + 1 point per 3 qualifying referrals.
- Late fee ₦1,000/day (personal contribution & foodstuff), ₦5,000/day
  (turn-by-turn default) — no cap, weekends/holidays included, waivable
  with a reason.
- Payment lifecycle: PENDING → VERIFIED → POSTED → RECONCILED.
- Paystack is the online payment provider; charges borne by the member.
- 7-year data retention.
- Role-based report access is already enforced at the role level in this
  repo's `require_roles` dependency — extend it per-endpoint as new
  report endpoints are built, don't bolt access control on after the fact.

## ⚠️ Do not build these until the client gives one single answer

Full detail in `docs/DISCOVERY_LOG.md` Section 6. The two that matter most
for backend work:

1. **Loan interest:** 20% flat + 1% fee (TRD, with a worked example) vs.
   5% interest / 50%-of-contributions cap (T&C flyer). These contradict.
   **Loans were supposed to launch January 2027 per the client** — this is
   time-sensitive, not a someday problem.
2. **Interest eligibility & loan-disqualifies-interest rule** — both
   mentioned once, never formally confirmed.

Everything else blocking a module is listed inline in
`app/routers/stubs.py`.

## Conventions — keep these

- New domain tables follow `docs/requirements/Implementation_Schema.docx`
  naming (snake_case table names, UUID PKs, `created_at`/`updated_at` on
  mutable tables, append-only audit/ledger tables).
- Every endpoint that touches money or a role-restricted action must
  enforce permission server-side via `require_roles(...)` — never rely on
  the frontend to hide a button as the only protection (TRD TR-08).
- Don't hard-code a disputed figure (Section 6) as if it were settled —
  either block the endpoint (see `stubs.py` pattern) or make it a
  `SystemSetting`-style configurable value the client can confirm without
  a redeploy.
