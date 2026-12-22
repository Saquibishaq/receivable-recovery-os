# ADR 0002 — Self-Hosted Session Auth & Multi-Tenant Isolation

- **Status:** Accepted
- **Date:** 2026-12-22

## Context
No external auth provider credentials are configured in the environment. India's Digital Personal Data Protection Act (DPDP 2023) favours keeping customer identity data in the same region as financial records when feasible.

## Decision
Implement self-hosted session authentication in PostgreSQL behind a clean auth boundary:
- Passwords hashed with **Argon2id** (`argon2-cffi`).
- Opaque cryptographically random session tokens (32 bytes URL-safe), stored as **SHA-256 hashes** in `auth_sessions`.
- Sent via **`HttpOnly`, `SameSite=Lax`** cookie (`Secure` in production) + explicit `X-CSRF-Token` validation on state-changing requests.
- Full `Organization` / `User` / `Membership` RBAC mirror with roles: `owner`, `admin`, `finance_manager`, `operator`, `viewer`.
- Server-side permission decorator checks granular permissions on every endpoint (never rely on hidden UI).
- Composite tenant-aware scoping in every service query + PostgreSQL RLS policy support in migrations.

## Consequences
- Works 100% end-to-end locally with zero external SaaS keys.
- Stronger DPDP data-residency control.
- Clean boundary allows swapping in Clerk/OIDC later without modifying domain tables.
