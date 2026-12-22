# Architecture Overview — Receivable Recovery OS

## 1. System Style
Modular monolith (`apps/web` + `apps/api`) backed by PostgreSQL 16 (system of record), private object storage (`StorageAdapter`), and Redis/ARQ async job queue. Domain modules preserve strict boundaries so services can be split only if scale or isolation justifies it.

```
[Browser / Mobile Web]
        │  HTTPS / HttpOnly Session Cookie + CSRF header
        ▼
[Next.js Web App (apps/web)]
        │  REST / JSON (typed from OpenAPI)
        ▼
[FastAPI Modular Monolith (apps/api/src)]
  ├── core/          config, db, security, logging (PII-redacted), errors
  ├── identity/      users, sessions, organizations, memberships, RBAC
  ├── receivables/   buyers, invoices, lines, payments, allocations, CSV import
  ├── evidence/      documents, versions, links, completeness rules, storage
  ├── timeline/      immutable BusinessEvent & AuditLog
  ├── workflow/      follow-up templates, drafts, approval queue, send adapters
  ├── ai/            OCRAdapter, AIProviderAdapter, strict schemas, matching
  ├── reporting/     ageing buckets, KPIs with drill-down, Evidence Pack PDF/ZIP
  └── integrations/  provider-neutral adapter registry (Email, Storage, Accounting)
        │
        ├──► PostgreSQL 16 (tenant-scoped queries + composite FKs + RLS)
        ├──► Private StorageAdapter (local dev disk / S3-compatible prod)
        └──► Redis + ARQ Worker (async OCR, extraction, pack export)
```

## 2. Core Invariants
1. **Tenant Isolation:** Every tenant-owned record carries `organization_id`. Authenticated session resolves active `organization_id` and `role` on the server; client-supplied `tenant_id` / `organization_id` is ignored for authorization.
2. **Exact Money:** Monetary columns store integer minor units (`*_minor: BIGINT`) plus ISO 4217 `currency` (`CHAR(3)`). No floats anywhere in domain logic or DB.
3. **Time:** Stored in UTC (`TIMESTAMPTZ`); formatted in the workspace's configured `timezone` (default `Asia/Kolkata`).
4. **Immutability:** `BusinessEvent` and `AuditLog` are append-only. Document revisions and extraction corrections create new version records rather than overwriting history.
5. **Untrusted Inputs:** Uploaded files, OCR text, and LLM outputs are untrusted. Strict Pydantic validation, MIME magic-byte checks, size limits, and human review gates protect financial records.
6. **Legal & Compliance Restraint:** Evidence completeness is an operational checklist, never a legal conclusion. No hard-coded "45-day MSMED rule". Every Evidence Pack carries a clear disclaimer and SHA-256 manifest.
