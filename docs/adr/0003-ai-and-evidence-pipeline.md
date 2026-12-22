# ADR 0003 — AI, OCR, and Human-in-the-Loop Evidence Pipeline

- **Status:** Accepted
- **Date:** 2026-12-22

## Context
No external LLM API keys are configured in the environment. The blueprint requires strict JSON Schema outputs, page/quote provenance, prompt-injection isolation, and human review before committing facts or sending outbound messages.

## Decision
1. Wrap OCR behind `OCRAdapter` (`pdfplumber` for digital PDFs → `gs` + `tesseract` for scanned PDFs/images).
2. Wrap LLM inference behind `AIProviderAdapter`:
   - Default local-only deterministic extractor (`deterministic-v1`) runs immediately with zero API cost or external data egress, extracting invoice numbers, dates, GSTIN, totals, and PO references with exact page & text-span provenance and confidence scores.
   - Optional external LLM adapter (`gemini` / `openai` / `anthropic`) activates only when feature flag + API key are explicitly configured.
3. Wrap outbound email behind `EmailAdapter` (default: `manual_export` mode — drafts saved, approved, copied/downloaded, manual outcome logged; no real email sent without explicit user approval and configured provider).
4. Every extraction and correction creates a versioned `Extraction` record with `model_version`, `prompt_version`, `schema_version`, and `output_hash`.

## Consequences
- Full end-to-end document workflow works offline/locally with zero fabricated outputs.
- Zero risk of sending unapproved external emails or leaking customer documents to third-party LLMs by default.
