# Security & Privacy Threat Model

| Threat | Mitigation |
| --- | --- |
| **Cross-tenant data leakage / IDOR** | Server resolves `organization_id` strictly from authenticated session + membership; every repository query filters by `organization_id`; adversarial cross-tenant pytest suite tests reads, writes, search, exports, and signed file URLs. |
| **Account takeover / Session hijacking** | Argon2id password hashing; opaque hashed session tokens; `HttpOnly` + `SameSite=Lax` + `Secure` (prod); rate-limited auth endpoints; session revocation on logout. |
| **CSRF** | `SameSite=Lax` cookie + CSRF token header check on state-changing requests. |
| **Malicious file uploads** | Allowlisted extensions & MIME magic-byte verification; strict 15 MB size limit; SHA-256 content hashing; files stored outside web root with randomized storage keys; `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff` on downloads. Honest `malware_scan_state` (`basic_validated` locally; ClamAV adapter hook for prod). |
| **Permanent public file URLs** | No public bucket/static serving. Every download uses a short-lived HMAC-signed URL verified against tenant session & expiry. |
| **AI prompt injection** | Uploaded documents/OCR text treated strictly as untrusted data. No arbitrary tool calling or code execution. Deterministic schema validation (`Pydantic`) rejects invalid types/values. Human review required before committing facts. |
| **Unauthorized outbound messages** | Follow-up messages cannot transition to `sent` without an explicit `Approval` record from an authorized role (`owner`, `admin`, `finance_manager`). |
| **Secret & PII leakage in logs** | `structlog` processor redacts `password`, `token`, `cookie`, `authorization`, `bank_account`, raw invoice text, and secrets. Never expose stack traces to clients. |
| **Unsupported legal claims** | UI and Evidence Pack exports carry explicit disclaimers; MSMED statutory calculations are never hard-coded as binding legal determinations. |
