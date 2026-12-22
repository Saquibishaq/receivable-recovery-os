"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Search, Upload, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageState";
import { StatusBadge } from "@/components/StatusBadge";
import { ApiError, apiFetch } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";

interface InvoiceRow {
  id: string;
  buyer_id: string;
  buyer_name: string;
  invoice_number: string;
  po_number: string | null;
  issue_date: string;
  due_date: string;
  currency: string;
  total_minor: number;
  outstanding_minor: number;
  status: string;
  evidence_completeness: number | null;
  last_followup_at: string | null;
}

interface Buyer {
  id: string;
  legal_name: string;
}

interface ImportResult {
  dry_run: boolean;
  total_rows: number;
  imported: number;
  skipped_duplicates: number;
  errors: Array<{ row: number; error: string }>;
  preview: Array<{
    row: number;
    buyer_name: string;
    invoice_number: string;
    due_date: string;
    total_minor: number;
    currency: string;
    status: string;
  }>;
}

const STATUS_FILTERS = [
  { value: "all", label: "All" },
  { value: "open", label: "Open" },
  { value: "due_soon", label: "Due soon" },
  { value: "overdue", label: "Overdue" },
  { value: "disputed", label: "Disputed" },
  { value: "partially_paid", label: "Partially paid" },
  { value: "paid", label: "Paid" },
];

export default function InvoicesPage() {
  const [items, setItems] = useState<InvoiceRow[]>([]);
  const [buyers, setBuyers] = useState<Buyer[]>([]);
  const [status, setStatus] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showNew, setShowNew] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [formErr, setFormErr] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const [newBuyerName, setNewBuyerName] = useState("");
  const [selectedBuyerId, setSelectedBuyerId] = useState("");
  const [invNo, setInvNo] = useState("");
  const [poNo, setPoNo] = useState("");
  const [issueDate, setIssueDate] = useState("2026-12-01");
  const [dueDate, setDueDate] = useState("2026-12-31");
  const [totalAmount, setTotalAmount] = useState("");

  const [importFile, setImportFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importing, setImporting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (status !== "all") params.set("status", status);
      if (search.trim()) params.set("search", search.trim());
      const [invRes, buyerRes] = await Promise.all([
        apiFetch<{ items: InvoiceRow[] }>(`/api/v1/receivables?${params.toString()}`),
        apiFetch<Buyer[]>("/api/v1/buyers"),
      ]);
      setItems(invRes.items);
      setBuyers(buyerRes);
      if (buyerRes.length > 0 && !selectedBuyerId) {
        setSelectedBuyerId(buyerRes[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load invoices.");
    } finally {
      setLoading(false);
    }
  }, [status, search, selectedBuyerId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreateInvoice(e: React.FormEvent) {
    e.preventDefault();
    setFormErr(null);
    setSaving(true);
    try {
      let buyerId = selectedBuyerId;
      if (!buyerId && newBuyerName.trim()) {
        const b = await apiFetch<Buyer>("/api/v1/buyers", {
          method: "POST",
          body: JSON.stringify({ legal_name: newBuyerName.trim() }),
        });
        buyerId = b.id;
      }
      if (!buyerId) {
        setFormErr("Please select or create a buyer.");
        setSaving(false);
        return;
      }
      await apiFetch("/api/v1/invoices", {
        method: "POST",
        body: JSON.stringify({
          buyer_id: buyerId,
          invoice_number: invNo,
          po_number: poNo || null,
          issue_date: issueDate,
          due_date: dueDate,
          total_amount: totalAmount,
          currency: "INR",
        }),
      });
      setShowNew(false);
      setInvNo("");
      setPoNo("");
      setTotalAmount("");
      setNewBuyerName("");
      await load();
    } catch (err) {
      setFormErr(err instanceof ApiError ? err.message : "Could not create invoice.");
    } finally {
      setSaving(false);
    }
  }

  async function runImport(dryRun: boolean) {
    if (!importFile) return;
    setImporting(true);
    setFormErr(null);
    try {
      const fd = new FormData();
      fd.append("file", importFile);
      const res = await apiFetch<ImportResult>(
        `/api/v1/invoices/import?dry_run=${dryRun}`,
        { method: "POST", body: fd }
      );
      setImportResult(res);
      if (!dryRun) await load();
    } catch (err) {
      setFormErr(err instanceof ApiError ? err.message : "Import failed.");
    } finally {
      setImporting(false);
    }
  }

  return (
    <AppShell
      title="Invoices"
      subtitle="Searchable receivables register with operational status and evidence completeness"
      actions={
        <>
          <button
            onClick={() => {
              setShowImport(true);
              setImportResult(null);
              setFormErr(null);
            }}
            className="btn-secondary"
          >
            <Upload className="h-3.5 w-3.5" />
            Import CSV / XLSX
          </button>
          <button
            onClick={() => {
              setShowNew(true);
              setFormErr(null);
            }}
            className="btn-primary"
          >
            <Plus className="h-3.5 w-3.5" />
            Add invoice
          </button>
        </>
      }
    >
      {/* Filters */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {STATUS_FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => setStatus(f.value)}
              className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors ${
                status === f.value
                  ? "border-primary bg-primary-subtle text-primary"
                  : "border-border bg-surface text-muted hover:text-ink"
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
        <div className="relative w-full sm:w-64">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-muted" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search invoice, PO, or buyer..."
            className="input-field py-1.5 pl-8 text-xs"
          />
        </div>
      </div>

      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && !error && items.length === 0 && (
        <EmptyState
          title="No invoices found"
          description="Add your first invoice manually or import a CSV/XLSX register. Duplicate rows are safely skipped on re-import."
          action={
            <div className="flex gap-2">
              <button onClick={() => setShowImport(true)} className="btn-secondary">
                Import CSV / XLSX
              </button>
              <button onClick={() => setShowNew(true)} className="btn-primary">
                Add invoice
              </button>
            </div>
          }
        />
      )}

      {!loading && !error && items.length > 0 && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-border bg-canvas text-[11px] uppercase tracking-[0.05em] text-muted">
              <tr>
                <th className="px-5 py-2.5 font-medium">Invoice</th>
                <th className="px-3 py-2.5 font-medium">Buyer</th>
                <th className="px-3 py-2.5 font-medium">Issue / Due</th>
                <th className="px-3 py-2.5 font-medium">Status</th>
                <th className="px-3 py-2.5 font-medium">Evidence</th>
                <th className="px-5 py-2.5 text-right font-medium">Outstanding</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.map((inv) => (
                <tr key={inv.id} className="hover:bg-canvas/60">
                  <td className="px-5 py-3">
                    <Link
                      href={`/invoices/${inv.id}`}
                      className="font-medium text-ink hover:text-primary hover:underline"
                    >
                      {inv.invoice_number}
                    </Link>
                    {inv.po_number && (
                      <div className="text-[11px] text-muted">PO: {inv.po_number}</div>
                    )}
                  </td>
                  <td className="px-3 py-3 text-ink">{inv.buyer_name}</td>
                  <td className="px-3 py-3 tabular-nums text-xs">
                    <div className="text-ink">{formatDate(inv.due_date)}</div>
                    <div className="text-[11px] text-muted">
                      Issued {formatDate(inv.issue_date)}
                    </div>
                  </td>
                  <td className="px-3 py-3">
                    <StatusBadge status={inv.status} />
                  </td>
                  <td className="px-3 py-3">
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 w-16 overflow-hidden rounded-full bg-border">
                        <div
                          className="h-full bg-primary"
                          style={{ width: `${inv.evidence_completeness ?? 0}%` }}
                        />
                      </div>
                      <span className="text-xs tabular-nums text-muted">
                        {inv.evidence_completeness ?? 0}%
                      </span>
                    </div>
                  </td>
                  <td className="px-5 py-3 text-right tabular-nums">
                    <div className="font-medium text-ink">
                      {formatMoney(inv.outstanding_minor, inv.currency)}
                    </div>
                    {inv.outstanding_minor !== inv.total_minor && (
                      <div className="text-[11px] text-muted">
                        of {formatMoney(inv.total_minor, inv.currency)}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* New Invoice Drawer */}
      {showNew && (
        <div className="fixed inset-0 z-50 flex justify-end bg-ink/25">
          <div className="flex h-full w-full max-w-md flex-col border-l border-border bg-surface shadow-sm">
            <div className="flex items-center justify-between border-b border-border px-5 py-4">
              <h2 className="text-sm font-semibold text-ink">Add invoice</h2>
              <button onClick={() => setShowNew(false)} className="btn-ghost p-1">
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreateInvoice} className="flex-1 space-y-4 overflow-y-auto p-5">
              {formErr && (
                <div className="rounded-md border border-danger/20 bg-danger-subtle px-3 py-2 text-xs text-danger">
                  {formErr}
                </div>
              )}
              {buyers.length > 0 ? (
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">Buyer</label>
                  <select
                    value={selectedBuyerId}
                    onChange={(e) => setSelectedBuyerId(e.target.value)}
                    className="input-field"
                  >
                    {buyers.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.legal_name}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">
                    New buyer legal name
                  </label>
                  <input
                    required
                    value={newBuyerName}
                    onChange={(e) => setNewBuyerName(e.target.value)}
                    className="input-field"
                    placeholder="Bharat Components Pvt Ltd"
                  />
                </div>
              )}
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">
                    Invoice number
                  </label>
                  <input
                    required
                    value={invNo}
                    onChange={(e) => setInvNo(e.target.value)}
                    className="input-field"
                    placeholder="INV-2026-001"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">
                    PO number (optional)
                  </label>
                  <input
                    value={poNo}
                    onChange={(e) => setPoNo(e.target.value)}
                    className="input-field"
                    placeholder="PO-442"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">Issue date</label>
                  <input
                    type="date"
                    required
                    value={issueDate}
                    onChange={(e) => setIssueDate(e.target.value)}
                    className="input-field tabular-nums"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-ink">Due date</label>
                  <input
                    type="date"
                    required
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                    className="input-field tabular-nums"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-ink">
                  Total amount (INR)
                </label>
                <input
                  required
                  value={totalAmount}
                  onChange={(e) => setTotalAmount(e.target.value)}
                  className="input-field tabular-nums"
                  placeholder="125000.00"
                />
                <p className="mt-1 text-[11px] text-muted">
                  Stored internally as exact integer minor units (paise).
                </p>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowNew(false)}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving ? "Saving..." : "Save invoice"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Import Drawer */}
      {showImport && (
        <div className="fixed inset-0 z-50 flex justify-end bg-ink/25">
          <div className="flex h-full w-full max-w-lg flex-col border-l border-border bg-surface shadow-sm">
            <div className="flex items-center justify-between border-b border-border px-5 py-4">
              <h2 className="text-sm font-semibold text-ink">Import CSV / XLSX</h2>
              <button onClick={() => setShowImport(false)} className="btn-ghost p-1">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              <p className="text-xs leading-relaxed text-muted">
                Required columns:{" "}
                <code className="rounded bg-canvas px-1 py-0.5 text-ink">
                  buyer_name, invoice_number, issue_date, due_date, total_amount
                </code>
                . Optional: <code className="rounded bg-canvas px-1 py-0.5 text-ink">currency, po_number, buyer_gstin</code>.
                Re-running the same file skips duplicates safely.
              </p>
              {formErr && (
                <div className="rounded-md border border-danger/20 bg-danger-subtle px-3 py-2 text-xs text-danger">
                  {formErr}
                </div>
              )}
              <input
                type="file"
                accept=".csv,.xlsx"
                onChange={(e) => {
                  setImportFile(e.target.files?.[0] ?? null);
                  setImportResult(null);
                }}
                className="input-field text-xs"
              />
              <div className="flex gap-2">
                <button
                  disabled={!importFile || importing}
                  onClick={() => runImport(true)}
                  className="btn-secondary"
                >
                  Preview (dry run)
                </button>
                <button
                  disabled={!importFile || importing}
                  onClick={() => runImport(false)}
                  className="btn-primary"
                >
                  {importing ? "Importing..." : "Commit import"}
                </button>
              </div>
              {importResult && (
                <div className="space-y-3 rounded-md border border-border bg-canvas p-4 text-xs">
                  <div className="flex flex-wrap gap-4 tabular-nums">
                    <span>
                      Total rows: <strong>{importResult.total_rows}</strong>
                    </span>
                    <span className="text-success">
                      {importResult.dry_run ? "Ready" : "Imported"}:{" "}
                      <strong>{importResult.imported}</strong>
                    </span>
                    <span className="text-warning">
                      Duplicates skipped: <strong>{importResult.skipped_duplicates}</strong>
                    </span>
                  </div>
                  {importResult.errors.length > 0 && (
                    <div className="rounded border border-danger/20 bg-danger-subtle p-2.5 text-danger">
                      {importResult.errors.map((e, i) => (
                        <div key={i}>
                          Row {e.row}: {e.error}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
