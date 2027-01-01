# BIEALS Project — Full Discovery Log

This is the complete history of requirements-gathering for the BIEALS
project, carried over from the original chat so nothing gets lost when
work continues in Claude Code. `CLAUDE.md` in the repo root is the short
version Claude Code loads automatically; this file is the detailed record
behind it.

---

## 1. The client and the ask

**Client:** BIEALS Enterprise and BIEALS Innoventures (one brand, sometimes
operating as two named entities — see open item in "Unresolved" below).
Nigeria-based (Benin City, Edo State). A savings/thrift and contributions
business ("thrift & contributions") looking to move from a flyer/WhatsApp
group operation to a proper website + member system.

**What was originally asked for:** "a website." What it turned out to be,
once the client's BRD (Business Requirements Document) was reviewed: a
full financial operations management system — public website + secure
member portal + admin/ops dashboard + financial ledger + workflow engine,
not just a brochure site. The client's own BRD stated this explicitly:
*"The web developer's responsibility is not only to create a website, but
to build a complete financial operations management system."*

## 2. The three-product breakdown (from the original BRD review)

1. **Public website** — Home, About, Services, Savings Plans, Turn-by-Turn,
   Foodstuff Contributions, Loans, FAQ, Contact, Terms & Privacy,
   Registration/Login.
2. **Member portal** (authenticated) — balance, profile, savings plans,
   contributions, payment history, turn-by-turn payout schedule, foodstuff
   contributions, loan applications/repayment tracking, referrals,
   statements.
3. **Admin/operations system** — five access levels (Super Admin,
   Administrators, Finance Officers, Loan Officers, + role-based
   permissions), member management, savings management, contribution
   groups, payout scheduling, loan approval workflows, transaction ledger,
   late-payment calculations, referral engine, reports, audit logs,
   notifications.

## 3. Documentation produced

Six Word documents were produced and are archived in `docs/requirements/`
(v1.1 — corrected business name throughout):

| Document | Covers |
|---|---|
| `PRD.docx` | Product scope, user roles, functional requirements, acceptance criteria, open decisions |
| `TRD.docx` | Architecture, tech stack proposal, Paystack integration, financial formulas, security/testing/deployment requirements |
| `App_Flow.docx` | Step-by-step user journeys: registration, savings, turn-by-turn, foodstuff, loans, reconciliation, referrals |
| `Design_Brief.docx` | Design direction, information architecture, UX principles, accessibility, deliverables |
| `Background_Schema.docx` | Logical/domain data model — entities, relationships, state models, invariants |
| `Implementation_Schema.docx` | Proposed physical PostgreSQL schema — tables, constraints, indexes |

These were drafted iteratively as the client answered open questions (see
timeline below), and are the single best source for exact wording on
anything not repeated in this log.

## 4. Timeline of how requirements were resolved

Requirements did **not** arrive all at once. They came in rounds, and each
round sometimes *contradicted* an earlier round. The sequence matters
because when two documents disagree, the **more specific, more recent,
explicitly-confirmed answer generally wins** — but several contradictions
were never actually resolved (see Section 6).

1. Initial BRD reviewed → 3-product breakdown identified → documents
   drafted as v1 with explicit TBD markers rather than guessed defaults.
2. Client answered a first round of 10 open questions (withdrawal rules,
   loan interest formula, processing fee, payment reconciliation process,
   payment provider, existing-data migration, referral calculation, data
   retention, role-based report access, long-term membership size). Two
   items remained open after this round: turn-by-turn group formula for
   "doesn't fill," and loan eligibility/maximum formula.
3. Six formal documents generated (PRD, TRD, App Flow, Design Brief,
   Background Schema, Implementation Schema) — v1.0.
4. Client flagged the business name was wrong in the docs
   ("BIEALS Enterprise & Innoventures" instead of two names) → all six
   documents corrected to "BIEALS Enterprise and BIEALS Innoventures" → v1.1.
5. Client provided the turn-by-turn **default/late-payment** policy
   (₦5,000/day, no joint liability, payout hold) — this answered a
   *related but different* question than the "group doesn't fill" one
   that was still open.
6. Client then provided the actual **"group doesn't fill" policy**
   (extend / postpone / alternative arrangement / refund), closing that
   open item, along with a simplified 2-option recommendation (extend or
   refund only) that conflicts slightly with the 4-option formal policy —
   **this choice was never made final**.
7. Client sent brand material: an ID card image, a Terms & Conditions
   flyer/infographic, and the logo file (all now archived in
   `docs/brand-assets/`). This flyer introduced **new figures that
   conflict with the TRD**: 5% loan interest (vs. TRD's confirmed 20%
   flat), a 6-month minimum-contribution rule for earning interest, a
   "subsequent charge" (bank/admin/website fee) with no amount given, and
   a rule that taking a loan disqualifies a member from the standard
   interest rate.
8. Client sent a more formal "Official Website Development Assets" brief:
   confirmed fonts (Poppins, Montserrat), a **different** brand colour
   direction (Navy Blue + Gold + White, vs. the existing green/lime logo),
   full business description + an expanded list of 7 services (4 beyond
   the original BRD scope), confirmation that **loans launch January
   2027**, the office address, and domain name options/recommendation
   (not yet confirmed as purchased).
9. A forwardable "decisions needed from management" list was produced
   covering all unresolved conflicts at that point (8 items) — sent to the
   client for management sign-off. **As of this log, no answers to that
   list have come back yet.**
10. Client asked for a Vercel-deployable codebase "by EOD." Scope was
    narrowed (via explicit confirmation) to **public website only**, built
    with **Next.js frontend now, Python backend later** (backend language
    choice deferred). The website in this repo is the result.
11. Client asked to move the project to Claude Code for actual
    build/deploy work (this sandbox has no npm registry access) — this
    log, `CLAUDE.md`, the requirements docs, and the brand assets were
    archived into the repo for that handoff.

## 5. Confirmed business rules (safe to build against)

- **Registration fee:** ₦5,000 one-time. Accepted ID: NIN, driver's
  licence, or international passport. Unique Member ID assigned on GM
  approval; rejection requires a reason.
- **Savings cycle:** September–August, annually.
- **Personal savings withdrawal:** blocked before 1 year from contribution
  date; **no withdrawal fee** on personal contributions.
- **Referral interest:** starts at 5%, +1 percentage point for every 3
  qualifying referrals (referred member must register **and** make a
  qualifying payment). Rate applies to the member's total eligible
  contribution for the savings cycle. Example given: ₦1,000,000 contributed
  + 3 referrals → 6% → ₦60,000 interest → ₦1,060,000 total.
- **Late fee — personal contribution & foodstuff:** ₦1,000/day, starting
  the day after the due date, weekends/public holidays included, **no
  cap**, partial payment does not reduce the daily penalty, waivable by
  management with a stated reason.
- **Turn-by-turn default fee:** ₦5,000/day of default. The defaulter alone
  is liable for their contribution + penalties — **no joint liability**
  among other group members. A due payout for the defaulter may be put on
  hold until they settle. Repeated default may lead to "appropriate
  action" by management (specific actions not yet defined).
- **Turn-by-turn group doesn't fill:** management may extend registration,
  postpone the start date, offer an alternative arrangement (with affected
  members' consent), or refund. No unilateral change to a member's terms
  without notice + consent. No payout is ever funded by uncollected
  contributions. *(See Section 6 — the exact decision procedure was never
  fully locked down.)*
- **Payment reconciliation:** member pays → submits evidence via official
  channel → management verifies against bank statement → matched to member
  record → status progresses PENDING → VERIFIED → POSTED → RECONCILED.
  Daily reconciliation against bank statements; monthly reconciliation of
  bank balance + pending transactions against accounting records.
  Exceptions (missing name, wrong amount, wrong account, duplicate, unclear
  narration) go to Pending/Unreconciled until resolved.
- **Payment provider:** Paystack. Client registers and owns the account,
  provides credentials via a secure channel (not email/chat). Transaction
  charges are borne by the paying member, not BIEALS. Manual (cash/bank
  transfer) payments also supported and verified by management.
- **Data retention:** 7 years.
- **Role-based report access:** confirmed hierarchy — Administrator/
  Management (full access), Finance/Account Officer (payment,
  contribution, reconciliation, financial reports), Staff (assigned
  duties only), Members (own records only), Auditor (read-only).
- **Long-term scale target:** 1,000–5,000 active members (from ~50 in
  year one).
- **Foodstuff savings:** ₦3,000/week, cycle runs December–November,
  distribution begins first week of December, prices locked for the
  active cycle, **no cash substitution**.
- **Loans:** scheduled to commence **January 2027**.
- **No existing member data to migrate** — all members (old and new)
  re-register through the new online registration system.
- **Official contact channels:** 08144071763, 08104592051,
  biealsenterprise@gmail.com, 7 Omoruyi Street, off Upper Mission
  Extension, Benin City, Edo State, Nigeria. WhatsApp + designated support
  numbers are the official communication channels.
- **Fonts:** Poppins and Montserrat (confirmed, no conflict).
- **Motto:** most recent explicitly-labeled version is "Life Is Better
  With Financial Freedom." (An earlier ID card/flyer used "Empowering
  Lives Through Financial Freedom" instead — never formally reconciled,
  but the explicitly-labeled "Motto" field takes precedence here.)

## 6. Unresolved conflicts — get an explicit answer before coding these

These are **contradictions between client documents**, not just missing
information. Do not silently pick one side — ask the client directly.

1. **Loan interest rate.** TRD/Implementation Schema: 20% flat interest +
   1% processing fee, with a full worked example (₦500,000 principal →
   ₦100,000 interest → ₦600,000 total repayment → ₦5,000 processing fee →
   ₦495,000 net before other deductions). T&C flyer: loans capped at 50%
   of total contributions, 5% interest. **These cannot both be true.**
2. **Loan maximum amount.** Earlier client answer: ₦1,000,000 ceiling —
   but the same answer's own fee-table examples go up to a ₦2,000,000
   loan. The T&C flyer instead frames the max as "50% of total
   contributions" (no fixed naira ceiling). Three different answers exist.
3. **Interest eligibility window.** T&C flyer: members only earn interest
   after 6 months of contribution. Never added to the PRD as a confirmed
   rule — unclear if this means 6 months in the *current cycle* or 6
   months of *total membership*.
4. **Loan disqualifies interest.** T&C flyer: "once you withdraw your
   money as a loan, you cannot take the same 5% [interest] as others."
   Meaning is unclear — zero interest entirely, reduced interest, or only
   on the portion used as loan collateral?
5. **"Subsequent charge."** T&C flyer mentions a recurring bank/admin/
   website charge deducted from personal contributions — no amount or
   frequency was ever given.
6. **Turn-by-turn refund mechanics.** The formal "doesn't fill" policy
   mentions "a clear refund timeline and applicable, previously disclosed
   charges" without stating either the timeline or the charges. Also
   unclear: the exact membership threshold required to avoid triggering
   this policy at all (100% of target, or some lower threshold).
7. **Turn-by-turn policy scope.** The formal policy gives management 4
   options (extend / postpone / alternative arrangement / refund). The
   client's own follow-up "recommendation" narrows this to 2 options
   (extend or refund only), dropping "alternative arrangement." Which one
   is the actual final policy was never confirmed.
8. **Brand colours.** Existing public logo (already printed on ID cards)
   is green/lime/black. A later, more formal brand brief recommends Navy
   Blue + Gold + White instead, with no acknowledgment of the existing
   green identity. This website currently ships with the **green**
   palette (see `tailwind.config.ts`) as the safer default, pending a
   final decision.
9. **Domain name.** Client provided a recommendation
   (biealsinnoventures.com.ng) and 3 alternatives, but never confirmed
   which is actually registered/purchased. Meanwhile, the printed ID card
   already publicly shows `www.biealsenterprise.com` — if a different
   domain is chosen, printed material already in circulation will be
   inconsistent with the live site.
10. **New service lines' scope.** The expanded service list (Children's
    School Fees Savings, Daily Savings, Small Business Savings Plans,
    Financial Contribution Schemes) — unclear whether these need full
    backend support (accounts, contribution tracking, rules) like
    Personal Savings, or are informational-only for now. Currently built
    as informational cards only on the public site.
11. **Legal entity structure.** Unclear whether "BIEALS Enterprise" and
    "BIEALS Innoventures" are one registered entity trading under two
    names, or two distinct legal entities (matters for the Terms &
    Conditions and the Paystack merchant account).
12. **Backend language.** Node.js vs Python was left open in the TRD.
    When asked directly for the EOD website build, the client chose
    "Next.js frontend now, Python backend later" — so the backend is
    expected to be a **separate Python service**, not Next.js API routes,
    once Phase 2 starts. Hosting for that service is still undecided
    (Vercel only natively hosts the frontend + serverless Node/Edge
    functions — a Python backend will likely need its own host, e.g.
    Railway, Render, Fly.io, or a Python-friendly serverless platform).
13. **Notification vendors** (email/SMS/WhatsApp providers) — not chosen.
14. **Document/object storage provider** for encrypted KYC/bank documents
    — not chosen.
15. **Chart of accounts / formal accounting treatment** for the ledger —
    not yet defined; needs finance sign-off.
16. **Non-functional targets** — uptime, response time, concurrent-user
    profile, backup frequency/RPO-RTO, supported browsers, accessibility
    level — none formally agreed yet.

A consolidated "decisions needed from management" message covering most of
the above was sent to the client for sign-off. **No response had come back
as of this repo being created** — check with the client directly before
assuming any of these are resolved.

## 7. What's already built (this repo)

Public website only — Next.js 14 (App Router) + TypeScript + Tailwind CSS.
See `README.md` for the file structure and deploy instructions, and
`CLAUDE.md` for the short-form summary of all of the above. Disputed
figures (items 1–7 in Section 6) are deliberately **not published** on any
page — they show a "pending confirmation" banner instead.

## 8. Recommended next steps

1. Get the client's answers to the Section 6 conflicts — these block
   Phase 2 feature work, not the already-built website.
2. Decide Python backend hosting (since Vercel won't run it natively).
3. Turn `docs/requirements/Implementation_Schema.docx` into real database
   migrations once the chart-of-accounts and loan-formula conflicts are
   settled.
4. Build authentication + member portal + admin portal per the App Flow
   document, once the backend framework is set up.
5. Integrate Paystack once the client hands over credentials via a secure
   channel.
