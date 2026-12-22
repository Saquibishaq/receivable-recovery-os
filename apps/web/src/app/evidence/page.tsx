"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Link2, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageState";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import { formatFileSize, humanize } from "@/lib/format";

interface ExtractedField {
  value: string | null;
  confidence: number;
  source?: { page?: number; quote?: string | null };
}

interface DocItem {
  id: string;
  original_name: string;
  mime_type: string;
  size_bytes: number;
  sha256: string;
  document_type: string;
  extraction_status: string;
  malware_scan_state: string;
  duplicate_of_document_id: string | null;
  linked_count: number;
  extraction: {
    id: string;
    model_version: string;
    confidence: number | null;
    status: string;
    output_json: {
      document_type?: string;
      fields?: Record<string, ExtractedField>;
      warnings?: string[];
    };
  } | null;
  match_suggestions: Array<{
    invoice_id: string;
    invoice_number: string;
    buyer_name: string;
    score: number;
    reasons: string[];
  }>;
}

interface InvoiceOption {
  id: string;
  invoice_number: string;
  buyer_name: string;
}

const EVIDENCE_TYPES = [
  "commercial_basis",
  "invoice",
  "fulfilment",
  "acceptance",
  "communications",
  "payment",
];

export default function EvidenceInboxPage() {
  const [docs, setDocs] = useState<DocItem[]>([]);
  const [invoices, setInvoices] = useState<InvoiceOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ text: string; tone: "success" | "warning" } | null>(null);
  const [linkTarget, setLinkTarget] = useState<Record<string, { invoiceId: string; type: string }>>({});

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [docRes, invRes] = await Promise.all([
        apiFetch<DocItem[]>("/api/v1/documents"),
        apiFetch<{ items: InvoiceOption[] }>("/api/v1/receivables"),
      ]);
      setDocs(docRes);
      setInvoices(invRes.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load evidence inbox.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    setNotice(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch<{ duplicate_of_document_id: string | null; original_name: string }>(
        "/api/v1/documents/upload",
        { method: "POST", body: fd }
      );
      setNotice(
        res.duplicate_of_document_id
          ? { text: `Uploaded ${res.original_name} — byte-level duplicate detected.`, tone: "warning" }
          : { text: `Uploaded and extracted ${res.original_name}. Please review extracted fields.`, tone: "success" }
      );
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleMarkReviewed(doc: DocItem) {
    try {
      await apiFetch(`/api/v1/documents/${doc.id}/review`, {
        method: "POST",
        body: JSON.stringify({
          document_type: doc.document_type,
          reviewed_fields: doc.extraction?.output_json?.fields ?? {},
        }),
      });
      setNotice({ text: `Marked ${doc.original_name} as human-reviewed.`, tone: "success" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Review failed.");
    }
  }

  async function handleLink(docId: string, invoiceId: string, evidenceType: string, rationale?: string) {
    try {
      await apiFetch("/api/v1/evidence-links", {
        method: "POST",
        body: JSON.stringify({
          document_id: docId,
          invoice_id: invoiceId,
          evidence_type: evidenceType,
          match_rationale: rationale,
        }),
      });
      setNotice({ text: "Evidence link confirmed and recorded in audit log.", tone: "success" });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not link document.");
    }
  }

  return (
    <AppShell
      title="Evidence Inbox"
      subtitle="Upload PDFs, images, or CSVs; review page-cited extractions; confirm invoice links"
      actions={
        <label className="btn-primary cursor-pointer">
          <Upload className="h-3.5 w-3.5" />
          {uploading ? "Uploading..." : "Upload document"}
          <input
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.csv,.xlsx"
            onChange={handleUpload}
            className="hidden"
          />
        </label>
      }
    >
      {notice && (
        <div
          className={`mb-4 flex items-center gap-2 rounded-md border px-4 py-2.5 text-xs ${
            notice.tone === "warning"
              ? "border-amber-200 bg-amber-50 text-amber-800"
              : "border-success/20 bg-success-subtle text-success"
          }`}
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{notice.text}</span>
        </div>
      )}
      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && !error && docs.length === 0 && (
        <EmptyState
          title="Evidence inbox is empty"
          description="Upload tax invoices, purchase orders, delivery challans, or acceptance records. Files are stored privately and extracted locally with page citations."
        />
      )}

      {!loading && !error && docs.length > 0 && (
        <div className="space-y-4">
          {docs.map((doc) => {
            const fields = doc.extraction?.output_json?.fields ?? {};
            const warnings = doc.extraction?.output_json?.warnings ?? [];
            const sel = linkTarget[doc.id] ?? {
              invoiceId: invoices[0]?.id ?? "",
              type: doc.document_type === "purchase_order" ? "commercial_basis" : doc.document_type === "delivery_challan" ? "fulfilment" : doc.document_type === "acceptance_record" ? "acceptance" : "invoice",
            };

            return (
              <div key={doc.id} className="card p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-sm font-semibold text-ink">{doc.original_name}</h2>
                      <StatusBadge status={doc.extraction_status} />
                      <StatusBadge status={doc.malware_scan_state} />
                      {doc.duplicate_of_document_id && (
                        <StatusBadge status="duplicate" />
                      )}
                    </div>
                    <p className="mt-1 text-[11px] tabular-nums text-muted">
                      Type: {humanize(doc.document_type)} · {formatFileSize(doc.size_bytes)} ·
                      SHA-256: {doc.sha256.slice(0, 14)}… · Linked: {doc.linked_count}
                    </p>
                  </div>
                  {doc.extraction_status !== "reviewed" && (
                    <button
                      onClick={() => handleMarkReviewed(doc)}
                      className="btn-secondary py-1.5 text-xs"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Confirm extraction
                    </button>
                  )}
                </div>

                {/* Extracted fields with provenance */}
                {Object.keys(fields).length > 0 && (
                  <div className="mt-4 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                    {Object.entries(fields).map(([key, f]) => (
                      <div
                        key={key}
                        className="rounded border border-border bg-canvas px-3 py-2 text-xs"
                      >
                        <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.05em] text-muted">
                          <span>{humanize(key)}</span>
                          <span className="tabular-nums">
                            {Math.round((f.confidence ?? 0) * 100)}% · p.{f.source?.page ?? 1}
                          </span>
                        </div>
                        <div className="mt-1 font-medium text-ink">{f.value ?? "—"}</div>
                        {f.source?.quote && (
                          <div className="mt-0.5 truncate text-[10px] text-muted" title={f.source.quote}>
                            &ldquo;{f.source.quote}&rdquo;
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {warnings.length > 0 && (
                  <div className="mt-3 text-[11px] text-warning">
                    Note: {warnings.join(" · ")}
                  </div>
                )}

                {/* Suggested matches (never auto-merged) */}
                {doc.match_suggestions.length > 0 && (
                  <div className="mt-4 rounded-md border border-primary/20 bg-primary-subtle p-3">
                    <p className="text-[11px] font-medium text-primary">
                      Suggested invoice matches (requires human confirmation)
                    </p>
                    <div className="mt-2 space-y-1.5">
                      {doc.match_suggestions.map((m) => (
                        <div
                          key={m.invoice_id}
                          className="flex flex-wrap items-center justify-between gap-2 text-xs"
                        >
                          <span>
                            <strong>{m.invoice_number}</strong> ({m.buyer_name}) —{" "}
                            <span className="text-muted">{m.reasons.join("; ")}</span>
                          </span>
                          <button
                            onClick={() =>
                              handleLink(doc.id, m.invoice_id, sel.type, m.reasons.join("; "))
                            }
                            className="btn-secondary py-1 text-[11px]"
                          >
                            <Link2 className="h-3 w-3" />
                            Confirm link ({m.score}%)
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Manual link bar */}
                {invoices.length > 0 && (
                  <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3">
                    <select
                      value={sel.invoiceId}
                      onChange={(e) =>
                        setLinkTarget((prev) => ({
                          ...prev,
                          [doc.id]: { ...sel, invoiceId: e.target.value },
                        }))
                      }
                      className="input-field w-auto py-1 text-xs"
                    >
                      {invoices.map((inv) => (
                        <option key={inv.id} value={inv.id}>
                          {inv.invoice_number} — {inv.buyer_name}
                        </option>
                      ))}
                    </select>
                    <select
                      value={sel.type}
                      onChange={(e) =>
                        setLinkTarget((prev) => ({
                          ...prev,
                          [doc.id]: { ...sel, type: e.target.value },
                        }))
                      }
                      className="input-field w-auto py-1 text-xs"
                    >
                      {EVIDENCE_TYPES.map((t) => (
                        <option key={t} value={t}>
                          {humanize(t)}
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={() => handleLink(doc.id, sel.invoiceId, sel.type)}
                      className="btn-secondary py-1 text-xs"
                    >
                      <Link2 className="h-3.5 w-3.5" />
                      Link to invoice
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </AppShell>
  );
}
