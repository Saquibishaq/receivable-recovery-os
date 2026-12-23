# Receivable Recovery OS

An evidence-first B2B SaaS receivables intelligence platform for Indian micro and small businesses — built to make getting paid predictable, auditable, and operationally calm.

> **Disclaimer:** Prepared from records supplied by the workspace; not legal advice; verify before external use.

## Live Deployment

- **Web App (Vercel):** https://receivable-recovery-os.vercel.app
- **Backend API (Render):** https://receivable-recovery-os-api.onrender.com
- **API Health Check:** https://receivable-recovery-os.vercel.app/health
- **API Docs (Swagger):** https://receivable-recovery-os-api.onrender.com/docs

*(Note: The backend runs on Render's free tier, so the first request after ~15 minutes of inactivity may take ~30–60 seconds to wake up.)*

## Architecture Overview

Modular monolith with strict tenant isolation:

- **`apps/web`** — Next.js (App Router) + TypeScript + Tailwind CSS + Radix primitives + TanStack Table + Recharts + Lucide Icons
- **`apps/api`** — FastAPI (Python 3.12 via `uv`) + SQLAlchemy 2.0 (async) + Alembic + PostgreSQL 16 + Redis/ARQ
- **`docs/`** — Architecture Decision Records (ADRs), design system, threat model, data model

## Quick Start (Local)

### Prerequisites
- Node.js 20+, `pnpm` 10+
- Python 3.12+, `uv`
- PostgreSQL 16 (running locally)
- Redis (optional; async worker uses Redis when available)
- Tesseract + Ghostscript (optional; used for scanned PDF OCR fallback)

### 1. Backend
```bash
cd apps/api
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn src.main:app --reload --port 8000
```

### 2. Frontend
```bash
cd apps/web
cp .env.example .env.local
pnpm install
pnpm dev
```

Open http://localhost:3000.

## Key Engineering Guarantees
- **Server-side tenant isolation** on every query, mutation, search, export, and signed file download URL.
- **Exact money arithmetic** using integer minor units (`BIGINT`) + ISO 4217 currency code.
- **UTC storage**, workspace-timezone rendering.
- **Append-only audit trail** and immutable `BusinessEvent` timeline.
- **Human-in-the-loop AI**: strict JSON Schema validation, page-level source provenance, never auto-merges or auto-sends.
- **Honest file scanning**: local fallback validates MIME magic bytes, file size, and safe parsing and reports `basic_validated` (never claims antivirus-clean without ClamAV/cloud scanner).

## Testing & Quality
```bash
make check   # runs backend ruff, mypy, pytest + frontend lint, typecheck, build
```
