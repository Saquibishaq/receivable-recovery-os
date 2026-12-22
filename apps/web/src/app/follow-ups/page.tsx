"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Check, Copy, Send, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageState";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, AuthMe, apiFetch } from "@/lib/api";
import { formatDateTime, humanize } from "@/lib/format";

interface FollowUpRow {
  id: string;
  invoice_id: string;
  invoice_number: string;
  buyer_name: string;
  channel: string;
  recipient: string;
  subject: string;
  body: string;
  ai_assisted: boolean;
  approval_state: string;
  delivery_status: string;
  outcome_note: string | null;
  created_at: string;
}

export default function FollowUpsPage() {
  const [items, setItems] = useState<FollowUpRow[]>([]);
  const [role, setRole] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canApprove =
    role === "owner" || role === "admin" || role === "finance_manager";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [fuRes, meRes] = await Promise.all([
        apiFetch<FollowUpRow[]>("/api/v1/follow-ups"),
        apiFetch<AuthMe>("/api/v1/auth/me"),
      ]);
      setItems(fuRes);
      setRole(meRes.active_organization?.role ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load follow-ups.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function decide(id: string, decision: "approved" | "rejected") {
    setNotice(null);
    setActionError(null);
    try {
      await apiFetch(`/api/v1/follow-ups/${id}/approve`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      setNotice(`Follow-up ${decision}.`);
      await load();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Approval failed.");
    }
  }

  async function recordManualSent(id: string) {
    setNotice(null);
    setActionError(null);
    try {
      await apiFetch(`/api/v1/follow-ups/${id}/record-outcome`, {
        method: "POST",
        body: JSON.stringify({
          outcome_note: "Approved draft copied and sent manually outside app.",
          mark_manually_sent: true,
        }),
      });
      setNotice("Manual send outcome recorded in audit history.");
      await load();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Could not record outcome.");
    }
  }

  async function copyDraft(f: FollowUpRow) {
    await navigator.clipboard.writeText(`Subject: ${f.subject}\n\n${f.body}`);
    setNotice("Draft copied to clipboard.");
  }

  return (
    <AppShell
      title="Follow-up Centre"
      subtitle="Human approval queue — no message is ever sent without an explicit approval record"
    >
      {notice && (
        <div className="mb-4 rounded-md border border-success/20 bg-success-subtle px-4 py-2.5 text-xs text-success">
          {notice}
        </div>
      )}
      {actionError && (
        <div className="mb-4 rounded-md border border-danger/20 bg-danger-subtle px-4 py-2.5 text-xs text-danger">
          {actionError}
        </div>
      )}
      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No follow-ups drafted"
          description="Open any invoice workspace and click 'Draft follow-up' to prepare a neutral, factual message for review."
          action={
            <Link href="/invoices" className="btn-primary">
              Open invoices
            </Link>
          }
        />
      )}

      {!loading && !error && items.length > 0 && (
        <div className="space-y-4">
          {items.map((f) => (
            <div key={f.id} className="card p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/invoices/${f.invoice_id}`}
                      className="text-sm font-semibold text-ink hover:text-primary hover:underline"
                    >
                      {f.invoice_number}
                    </Link>
                    <span className="text-xs text-muted">· {f.buyer_name}</span>
                    <StatusBadge status={f.approval_state} />
                    <StatusBadge status={f.delivery_status} />
                  </div>
                  <p className="mt-1 text-[11px] text-muted">
                    To: {f.recipient} · {f.ai_assisted ? "AI-assisted template draft" : "Manual"} ·{" "}
                    {formatDateTime(f.created_at)}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button onClick={() => copyDraft(f)} className="btn-ghost py-1 text-xs">
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </button>
                  {f.approval_state === "pending_approval" && canApprove && (
                    <>
                      <button
                        onClick={() => decide(f.id, "rejected")}
                        className="btn-secondary py-1 text-xs text-danger"
                      >
                        <X className="h-3.5 w-3.5" />
                        Reject
                      </button>
                      <button
                        onClick={() => decide(f.id, "approved")}
                        className="btn-primary py-1 text-xs"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Approve draft
                      </button>
                    </>
                  )}
                  {f.approval_state === "approved" && f.delivery_status === "not_sent" && canApprove && (
                    <button
                      onClick={() => recordManualSent(f.id)}
                      className="btn-secondary py-1 text-xs"
                    >
                      <Send className="h-3.5 w-3.5" />
                      Record manual send
                    </button>
                  )}
                </div>
              </div>

              <div className="mt-3 rounded-md border border-border bg-canvas p-3.5 text-xs">
                <div className="font-medium text-ink">Subject: {f.subject}</div>
                <pre className="mt-2 whitespace-pre-wrap font-sans leading-relaxed text-muted">
                  {f.body}
                </pre>
              </div>
              {f.outcome_note && (
                <p className="mt-2 text-[11px] text-muted">
                  Outcome: {f.outcome_note} · Status: {humanize(f.delivery_status)}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </AppShell>
  );
}
