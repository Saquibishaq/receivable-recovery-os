"use client";

import { useEffect, useState } from "react";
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
import { ErrorState, LoadingState } from "@/components/PageState";
import { apiFetch } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";

interface OverviewResponse {
  as_of_date: string;
  currency: string;
  metrics: {
    total_open_minor: number;
    overdue_minor: number;
    due_soon_minor: number;
    disputed_minor: number;
    evidence_gap_count: number;
    total_invoices: number;
  };
  ageing: {
    current: number;
    d1_30: number;
    d31_60: number;
    d61_90: number;
    d90_plus: number;
  };
}

export default function ReportsPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<OverviewResponse>("/api/v1/receivables/overview")
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load reports."))
      .finally(() => setLoading(false));
  }, []);

  const rows = data
    ? [
        { bucket: "Current (not yet due)", amount_minor: data.ageing.current },
        { bucket: "1–30 days past due", amount_minor: data.ageing.d1_30 },
        { bucket: "31–60 days past due", amount_minor: data.ageing.d31_60 },
        { bucket: "61–90 days past due", amount_minor: data.ageing.d61_90 },
        { bucket: "90+ days past due", amount_minor: data.ageing.d90_plus },
      ]
    : [];

  return (
    <AppShell
      title="Reports"
      subtitle="Portfolio ageing breakdown and operational evidence summary"
    >
      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} />}
      {!loading && !error && data && (
        <div className="space-y-6">
          <div className="card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
              <div>
                <h2 className="text-sm font-semibold text-ink">Ageing buckets</h2>
                <p className="text-[11px] text-muted">
                  As of {formatDate(data.as_of_date)} · Calculated from invoice due_date and
                  verified outstanding balance
                </p>
              </div>
              <span className="text-xs font-medium tabular-nums text-ink">
                Total open: {formatMoney(data.metrics.total_open_minor, data.currency)}
              </span>
            </div>

            <div className="mt-5 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rows.map((r) => ({ name: r.bucket, val: r.amount_minor / 100 }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E7E5" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "#66727D", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#66727D", fontSize: 11 }} />
                  <Tooltip
                    formatter={(v: number) => formatMoney(Math.round(v * 100), data.currency)}
                  />
                  <Bar dataKey="val" fill="#1E6A62" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="border-b border-border bg-canvas text-[11px] uppercase tracking-[0.05em] text-muted">
                <tr>
                  <th className="px-5 py-2.5 font-medium">Ageing bucket</th>
                  <th className="px-5 py-2.5 text-right font-medium">Outstanding amount</th>
                  <th className="px-5 py-2.5 text-right font-medium">Share of open</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {rows.map((r) => {
                  const pct =
                    data.metrics.total_open_minor > 0
                      ? ((r.amount_minor / data.metrics.total_open_minor) * 100).toFixed(1)
                      : "0.0";
                  return (
                    <tr key={r.bucket}>
                      <td className="px-5 py-3 text-ink">{r.bucket}</td>
                      <td className="px-5 py-3 text-right font-medium tabular-nums text-ink">
                        {formatMoney(r.amount_minor, data.currency)}
                      </td>
                      <td className="px-5 py-3 text-right tabular-nums text-muted">{pct}%</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}
