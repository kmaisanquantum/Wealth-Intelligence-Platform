# Architecture (Checkpoint 1)
Modular monolith: FastAPI backend, one package per domain under `backend/app/domains`.

**Tenant isolation (defence in depth):** (1) token verified against the IdP; (2) tenant resolved from
server-side membership, client `X-Tenant-ID` only selects among memberships; (3) permissions from
server-side role map; (4) `SET LOCAL app.tenant_id` per transaction; (5) PostgreSQL FORCE RLS.
The app DB role must not own tables or have BYPASSRLS.

**Ledger integrity:** Decimal-only engine; balanced in base currency; posted entries immutable in code
and by DB trigger; corrections via reversing entries; audit_logs append-only.

## Not yet done / unverified
- SQL-backed MembershipRepo and DB session wiring (`/ready` is a stub).
- RLS, triggers and migrations are written but NOT yet run against PostgreSQL.
- Keycloak realm config, MFA enforcement, frontend, Redis/Celery, MinIO, AI engine, monitoring stack.
