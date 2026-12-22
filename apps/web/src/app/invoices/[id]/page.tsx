"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  CheckCircle2,
  Download,
  FileArchive,
  MailPlus,
  Plus,
  ShieldAlert,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ErrorState, LoadingState } from "@/components/PageState";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import { formatDate, formatDateTime, formatMoney, humanize } from "@/lib/format";

interface InvoiceDetail {
  invoice: {
    id: string;
    invoice_number: string;
    po_number: string | null;
    issue_date: string;
    due_date: string;
    due_date_provenance: string;
    delivery_date: string | null;
    acceptance_date: string | null;
    currency: string;
    total_minor: number;
    outstanding_minor: number;
    status: string;
    dispute_reason: string | null;
    source_system: string;
  };
  buyer: {
    id: string;
    legal_name: string;
    gstin: string | null;
    contact_name: string | null;
    contact_email: string | null;
  };
  checklist: {
    completeness_percent: number;
    satisfied_count: number;
    applicable_count: number;
    disclaimer: string;
    items: Array<{
      category: string;
      label: string;
      description: string;
      status: string;
      rationale: string;
    }>;
    flags: Array<{
      code: string;
      severity: string;
      label: string;
      rule: string;
    }>;
  };
  evidence_links: Array<{
    id: string;
    document_id: string;
    original_name: string;
    document_type: string;
    evidence_type: string;
    review_state: string;
    sha256: string;
  }>;
  payments: Array<{
    allocation_id: string;
    payment_date: string;
    amount_minor: number;
    currency: string;
    source_ref: string | null;
  }>;
  follow_ups: Array<{
    id: string;
    channel: string;
    recipient: string;
    subject: string;
    approval_state: string;
    delivery_status: string;
    ai_assisted: boolean;
    created_at: string;
  }>;
  timeline: Array<{
    id: string;
    event_type: string;
    occurred_at: string;
    payload: Record<string, unknown>;
  }>;
}

export default function InvoiceWorkspacePage() {
  const params = useParams<{ id: string }>();
  const invoiceId = params.id;
  const [data, setData] = useState<InvoiceDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [payAmount, setPayAmount] = useState("");
  const [payDate, setPayDate] = useState("2026-12-22");
  const [payRef, setPayRef] = useState("");
  const [packing, setPacking] = useState(false);
  const [packDownload, setPackDownload] = useState<{ url: string; fileName: string; sha256: string } | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<InvoiceDetail>(`/api/v1/invoices/${invoiceId}`);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load invoice.");
    } finally {
      setLoading(false);
    }
  }, [invoiceId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleDraftFollowUp() {
    setNotice(null);
    try {
      await apiFetch(`/api/v1/invoices/${invoiceId}/follow-ups/draft`, {
        method: "POST",
        body: JSON.stringify({
          template_id:
            data?.invoice.status === "due_soon" ? "gentle_upcoming" : "overdue_factual",
        }),
      });
      setNotice("Draft created and queued in Follow-ups for explicit approval.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create draft.");
    }
  }

  async function handleGeneratePack() {
    setPacking(true);
    setNotice(null);
    try {
      const res = await apiFetch<{
        download_url: string;
        file_name: string;
        sha256: string;
      }>("/api/v1/evidence-packs", {
        method: "POST",
        body: JSON.stringify({ invoice_id: invoiceId }),
      });
      setPackDownload({
        url: res.download_url,
        fileName: res.file_name,
        sha256: res.sha256,
      });
      setNotice(`Generated ${res.file_name} with SHA-256 manifest.`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to generate Evidence Pack.");
    } finally {
      setPacking(false);
    }
  }

  async function handleRecordPayment(e: React.FormEvent) {
    e.preventDefault();
    if (!payAmount) return;
    try {
      await apiFetch(`/api/v1/invoices/${invoiceId}/payments`, {
        method: "POST",
        body: JSON.stringify({
          payment_date: payDate,
          amount: payAmount,
          currency: data?.invoice.currency ?? "INR",
          source_ref: payRef || null,
        }),
      });
      setPayAmount("");
      setPayRef("");
      setNotice("Payment allocation recorded and balance updated.");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not record payment.");
    }
  }

  async function handleToggleNA(category: string, currentState: string) {
    const nextState = currentState === "not_applicable" ? "clear" : "not_applicable";
    try {
      await apiFetch(`/api/v1/invoices/${invoiceId}/checklist-override`, {
        method: "POST",
        body: JSON.stringify({
          category,
          state: nextState,
          reason: nextState === "not_applicable" ? "Marked N/A during review." : null,
        }),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not update checklist.");
    }
  }

  return (
    <AppShell
      title={data ? `Invoice ${data.invoice.invoice_number}` : "Invoice workspace"}
      subtitle={data ? `${data.buyer.legal_name} · Source: ${humanize(data.invoice.source_system)}` : undefined}
      actions={
        <>
          <Link href="/invoices" className="btn-ghost">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back
          </Link>
          {data && (
            <>
              <button onClick={handleDraftFollowUp} className="btn-secondary">
                <MailPlus className="h-3.5 w-3.5" />
                Draft follow-up
              </button>
              <button onClick={handleGeneratePack} disabled={packing} className="btn-primary">
                <FileArchive className="h-3.5 w-3.5" />
                {packing ? "Building pack..." : "Export Evidence Pack"}
              </button>
            </>
          )}
        </>
      }
    >
      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && !error && data && (
        <div className="space-y-6">
          {notice && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-success/20 bg-success-subtle px-4 py-2.5 text-xs text-success">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>{notice}</span>
              </div>
              {packDownload && (
                <a
                  href={packDownload.url}
                  className="inline-flex items-center gap-1 rounded border border-success/30 bg-surface px-2.5 py-1 font-medium text-ink hover:bg-canvas"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download {packDownload.fileName}
                </a>
              )}
            </div>
          )}

          {/* Top Summary Strip */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="card p-4">
              <p className="label-overline">Outstanding balance</p>
              <p className="mt-1.5 text-xl font-semibold tabular-nums text-ink">
                {formatMoney(data.invoice.outstanding_minor, data.invoice.currency)}
              </p>
              <p className="mt-1 text-[11px] tabular-nums text-muted">
                Total: {formatMoney(data.invoice.total_minor, data.invoice.currency)}
              </p>
            </div>
            <div className="card p-4">
              <p className="label-overline">Operational status</p>
              <div className="mt-2">
                <StatusBadge status={data.invoice.status} />
              </div>
              <p className="mt-1.5 text-[11px] text-muted">
                Rule-derived from dates and verified balance
              </p>
            </div>
            <div className="card p-4">
              <p className="label-overline">Due date & provenance</p>
              <p className="mt-1.5 text-base font-semibold tabular-nums text-ink">
                {formatDate(data.invoice.due_date)}
              </p>
              <p className="mt-1 text-[11px] text-muted">
                Provenance: {humanize(data.invoice.due_date_provenance)}
              </p>
            </div>
            <div className="card p-4">
              <p className="label-overline">Evidence checklist</p>
              <p className="mt-1.5 text-xl font-semibold tabular-nums text-primary">
                {data.checklist.completeness_percent}%
              </p>
              <p className="mt-1 text-[11px] text-muted">
                {data.checklist.satisfied_count}/{data.checklist.applicable_count} applicable
                categories linked
              </p>
            </div>
          </div>

          {/* Transparent Rule Flags */}
          {data.checklist.flags.length > 0 && (
            <div className="space-y-2">
              {data.checklist.flags.map((flag) => (
                <div
                  key={flag.code}
                  className={`flex items-start gap-2.5 rounded-md border px-4 py-2.5 text-xs ${
                    flag.severity === "critical"
                      ? "border-danger/20 bg-danger-subtle text-danger"
                      : "border-warning/20 bg-warning-subtle text-warning"
                  }`}
                >
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                  <div>
                    <span className="font-medium">{flag.label}</span>
                    <span className="text-muted"> — {flag.rule}</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Checklist + Evidence Links */}
            <div className="space-y-6 lg:col-span-7">
              <div className="card">
                <div className="border-b border-border px-5 py-3.5">
                  <h2 className="text-sm font-semibold text-ink">
                    Evidence completeness checklist
                  </h2>
                  <p className="text-[11px] text-muted">{data.checklist.disclaimer}</p>
                </div>
                <div className="divide-y divide-border">
                  {data.checklist.items.map((item) => (
                    <div
                      key={item.category}
                      className="flex flex-wrap items-center justify-between gap-3 px-5 py-3"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[13px] font-medium text-ink">
                            {item.label}
                          </span>
                          <StatusBadge status={item.status} />
                        </div>
                        <p className="mt-0.5 text-[11px] text-muted">{item.rationale}</p>
                      </div>
                      {item.status !== "linked" && (
                        <button
                          onClick={() => handleToggleNA(item.category, item.status)}
                          className="btn-ghost text-xs"
                        >
                          {item.status === "not_applicable" ? "Restore" : "Mark N/A"}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <div className="flex items-center justify-between border-b border-border px-5 py-3.5">
                  <h2 className="text-sm font-semibold text-ink">Linked evidence files</h2>
                  <Link
                    href="/evidence"
                    className="text-xs font-medium text-primary hover:underline"
                  >
                    Open Evidence Inbox
                  </Link>
                </div>
                {data.evidence_links.length === 0 ? (
                  <p className="px-5 py-6 text-xs text-muted">
                    No documents linked yet. Upload files in the Evidence Inbox and confirm
                    their link to this invoice.
                  </p>
                ) : (
                  <div className="divide-y divide-border">
                    {data.evidence_links.map((ln) => (
                      <div
                        key={ln.id}
                        className="flex items-center justify-between gap-3 px-5 py-3 text-xs"
                      >
                        <div>
                          <div className="font-medium text-ink">{ln.original_name}</div>
                          <div className="text-[11px] text-muted">
                            {humanize(ln.evidence_type)} · SHA-256: {ln.sha256.slice(0, 12)}…
                          </div>
                        </div>
                        <StatusBadge status={ln.review_state} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Payments, Follow-ups, Timeline */}
            <div className="space-y-6 lg:col-span-5">
              {data.invoice.outstanding_minor > 0 && (
                <div className="card p-5">
                  <h2 className="text-sm font-semibold text-ink">Record payment allocation</h2>
                  <form onSubmit={handleRecordPayment} className="mt-3 space-y-3">
                    <div className="grid grid-cols-2 gap-2.5">
                      <input
                        type="date"
                        required
                        value={payDate}
                        onChange={(e) => setPayDate(e.target.value)}
                        className="input-field py-1.5 text-xs tabular-nums"
                      />
                      <input
                        required
                        value={payAmount}
                        onChange={(e) => setPayAmount(e.target.value)}
                        placeholder="Amount"
                        className="input-field py-1.5 text-xs tabular-nums"
                      />
                    </div>
                    <input
                      value={payRef}
                      onChange={(e) => setPayRef(e.target.value)}
                      placeholder="UTR / Bank reference (optional)"
                      className="input-field py-1.5 text-xs"
                    />
                    <button type="submit" className="btn-secondary w-full py-1.5 text-xs">
                      <Plus className="h-3.5 w-3.5" />
                      Allocate payment
                    </button>
                  </form>
                </div>
              )}

              <div className="card">
                <div className="border-b border-border px-5 py-3.5">
                  <h2 className="text-sm font-semibold text-ink">Follow-ups</h2>
                </div>
                {data.follow_ups.length === 0 ? (
                  <p className="px-5 py-5 text-xs text-muted">
                    No follow-ups drafted yet.
                  </p>
                ) : (
                  <div className="divide-y divide-border">
                    {data.follow_ups.map((f) => (
                      <div key={f.id} className="px-5 py-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-medium text-ink">{f.subject}</span>
                          <StatusBadge status={f.approval_state} />
                        </div>
                        <p className="mt-1 text-[11px] text-muted">
                          To: {f.recipient} · Delivery: {humanize(f.delivery_status)}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="card">
                <div className="border-b border-border px-5 py-3.5">
                  <h2 className="text-sm font-semibold text-ink">Immutable event timeline</h2>
                </div>
                <div className="max-h-72 divide-y divide-border overflow-y-auto">
                  {data.timeline.map((ev) => (
                    <div key={ev.id} className="px-5 py-2.5 text-xs">
                      <div className="font-medium text-ink">
                        {ev.event_type.replaceAll(".", " · ")}
                      </div>
                      <div className="text-[11px] tabular-nums text-muted">
                        {formatDateTime(ev.occurred_at)}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
