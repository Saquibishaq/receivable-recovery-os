"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Plus, Upload } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageState";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { formatDate, formatDateTime, formatMoney } from "@/lib/format";

interface OverviewResponse {
  as_of_date: string;
  freshness_utc: string;
  currency: string;
  due_soon_window_days: number;
  metrics: {
    total_open_minor: number;
    overdue_minor: number;
    overdue_count: number;
    due_soon_minor: number;
    due_soon_count: number;
    disputed_minor: number;
    evidence_gap_count: number;
    pending_extractions: number;
    pending_approvals: number;
    total_invoices: number;
  };
  ageing: {
    current: number;
    d1_30: number;
    d31_60: number;
    d61_90: number;
    d90_plus: number;
  };
  next_actions: Array<{
    invoice_id: string;
    invoice_number: string;
    buyer_name: string;
    due_date: string;
    outstanding_minor: number;
    currency: string;
    status: string;
    completeness_percent: number;
    primary_reason: string;
  }>;
}

export default function DashboardPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch<OverviewResponse>("/api/v1/receivables/overview");
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const ageingData = data
    ? [
        { bucket: "Current", amount: data.ageing.current / 100 },
        { bucket: "1–30d", amount: data.ageing.d1_30 / 100 },
        { bucket: "31–60d", amount: data.ageing.d31_60 / 100 },
        { bucket: "61–90d", amount: data.ageing.d61_90 / 100 },
        { bucket: "90+d", amount: data.ageing.d90_plus / 100 },
      ]
    : [];

  return (
    <AppShell
      title="Overview"
      subtitle={
        data
          ? `As of ${formatDate(data.as_of_date)} · Refreshed ${formatDateTime(data.freshness_utc)}`
          : "Portfolio health and next actions"
      }
      actions={
        <>
          <Link href="/evidence" className="btn-secondary">
            <Upload className="h-3.5 w-3.5" />
            Upload evidence
          </Link>
          <Link href="/invoices" className="btn-primary">
            <Plus className="h-3.5 w-3.5" />
            Manage invoices
          </Link>
        </>
      }
    >
      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && !error && data && (
        <div className="space-y-6">
          {/* KPI Strip */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Link
              href="/invoices"
              className="card p-5 transition-colors hover:border-primary/40"
            >
              <p className="label-overline">Total open receivables</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-ink">
                {formatMoney(data.metrics.total_open_minor, data.currency)}
              </p>
              <p className="mt-1.5 text-[11px] text-muted">
                Sum of outstanding balances across {data.metrics.total_invoices} active
                invoice(s)
              </p>
            </Link>

            <Link
              href="/invoices?status=overdue"
              className="card p-5 transition-colors hover:border-danger/40"
            >
              <p className="label-overline">Overdue balance</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-danger">
                {formatMoney(data.metrics.overdue_minor, data.currency)}
              </p>
              <p className="mt-1.5 text-[11px] text-muted">
                {data.metrics.overdue_count} invoice(s) past due date (does not infer legal
                default)
              </p>
            </Link>

            <Link
              href="/invoices?status=due_soon"
              className="card p-5 transition-colors hover:border-warning/40"
            >
              <p className="label-overline">
                Due within {data.due_soon_window_days} days
              </p>
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-warning">
                {formatMoney(data.metrics.due_soon_minor, data.currency)}
              </p>
              <p className="mt-1.5 text-[11px] text-muted">
                {data.metrics.due_soon_count} invoice(s) approaching configured due window
              </p>
            </Link>

            <Link
              href="/evidence"
              className="card p-5 transition-colors hover:border-primary/40"
            >
              <p className="label-overline">Evidence & review queue</p>
              <p className="mt-2 text-2xl font-semibold tracking-tight tabular-nums text-ink">
                {data.metrics.evidence_gap_count}
              </p>
              <p className="mt-1.5 text-[11px] text-muted">
                Open invoices &lt;80% checklist · {data.metrics.pending_extractions} doc(s)
                to review · {data.metrics.pending_approvals} approval(s)
              </p>
            </Link>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Next Actions Queue */}
            <div className="card lg:col-span-7">
              <div className="flex items-center justify-between border-b border-border px-5 py-3.5">
                <div>
                  <h2 className="text-sm font-semibold text-ink">Next-action queue</h2>
                  <p className="text-[11px] text-muted">
                    Rule-flagged invoices requiring evidence or follow-up review
                  </p>
                </div>
                <Link
                  href="/invoices"
                  className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline"
                >
                  View all <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              {data.next_actions.length === 0 ? (
                <div className="p-5">
                  <EmptyState
                    title="No open actions right now"
                    description="Import your CSV/XLSX invoices or upload documents to begin tracking evidence and due dates."
                    action={
                      <Link href="/invoices" className="btn-primary">
                        Import or add invoice
                      </Link>
                    }
                  />
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-border bg-canvas text-[11px] uppercase tracking-[0.05em] text-muted">
                      <tr>
                        <th className="px-5 py-2.5 font-medium">Invoice / Buyer</th>
                        <th className="px-3 py-2.5 font-medium">Status</th>
                        <th className="px-3 py-2.5 font-medium">Reason</th>
                        <th className="px-5 py-2.5 text-right font-medium">Outstanding</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {data.next_actions.map((item) => (
                        <tr key={item.invoice_id} className="hover:bg-canvas/70">
                          <td className="px-5 py-3">
                            <Link
                              href={`/invoices/${item.invoice_id}`}
                              className="whitespace-nowrap font-medium text-ink hover:text-primary hover:underline"
                            >
                              {item.invoice_number}
                            </Link>
                            <div className="text-[11px] text-muted">{item.buyer_name}</div>
                          </td>
                          <td className="px-3 py-3">
                            <StatusBadge status={item.status} />
                          </td>
                          <td className="px-3 py-3 text-xs text-muted">
                            <div>{item.primary_reason}</div>
                            <div className="text-[11px] tabular-nums">
                              Checklist: {item.completeness_percent}%
                            </div>
                          </td>
                          <td className="px-5 py-3 text-right font-medium tabular-nums text-ink">
                            {formatMoney(item.outstanding_minor, item.currency)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Ageing Buckets */}
            <div className="card flex flex-col lg:col-span-5">
              <div className="border-b border-border px-5 py-3.5">
                <h2 className="text-sm font-semibold text-ink">Receivables ageing</h2>
                <p className="text-[11px] text-muted">
                  Outstanding balance grouped by days past due date ({data.currency})
                </p>
              </div>
              <div className="h-64 flex-1 p-5">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={ageingData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E7E5" vertical={false} />
                    <XAxis
                      dataKey="bucket"
                      tick={{ fill: "#66727D", fontSize: 11 }}
                      axisLine={{ stroke: "#E2E7E5" }}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: "#66727D", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      formatter={(v: number) =>
                        formatMoney(Math.round(v * 100), data.currency)
                      }
                      contentStyle={{
                        backgroundColor: "#FFFFFF",
                        border: "1px solid #E2E7E5",
                        borderRadius: "6px",
                        fontSize: "12px",
                      }}
                    />
                    <Bar dataKey="amount" fill="#1E6A62" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
