# ADR 0001 — Stack and Modular Monolith

- **Status:** Accepted
- **Date:** 2026-12-22

## Context
The repository is greenfield. Locally available runtimes/services: Node 20, pnpm 10, Python 3.12 via `uv`, PostgreSQL 16 (running), Redis 8 (running), Tesseract, Ghostscript. Docker is not installed.

## Decision
Use a modular monolith:
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind CSS + Radix primitives + TanStack Table + Recharts + Lucide Icons.
- **Backend:** FastAPI (Python 3.12 managed by `uv`) + SQLAlchemy 2.0 (async) + Alembic + PostgreSQL 16.
- **Queue:** Redis + ARQ (with synchronous dev fallback if Redis is unavailable).
- **PDF/OCR:** `pdfplumber` + `pypdf` (MIT/BSD, avoiding AGPL `PyMuPDF`) + `tesseract` + `gs`. Evidence Pack PDFs via `reportlab` (BSD).
- **Logging:** `structlog` JSON with PII/secret redaction.

## Consequences
- Fast iteration, strong type contracts (OpenAPI), single deployable backend, zero AGPL licensing risks, works locally without Docker.
