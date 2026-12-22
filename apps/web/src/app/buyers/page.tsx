"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus, X } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EmptyState, ErrorState, LoadingState } from "@/components/PageState";
import { ApiError, apiFetch } from "@/lib/api";
import { formatMoney } from "@/lib/format";

interface BuyerRow {
  id: string;
  legal_name: string;
  gstin: string | null;
  contact_name: string | null;
  contact_email: string | null;
  invoice_count: number;
  outstanding_minor: number;
}

export default function BuyersPage() {
  const [buyers, setBuyers] = useState<BuyerRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showNew, setShowNew] = useState(false);

  const [legalName, setLegalName] = useState("");
  const [gstin, setGstin] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setBuyers(await apiFetch<BuyerRow[]>("/api/v1/buyers"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load buyers.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await apiFetch("/api/v1/buyers", {
        method: "POST",
        body: JSON.stringify({
          legal_name: legalName,
          gstin: gstin || null,
          contact_name: contactName || null,
          contact_email: contactEmail || null,
        }),
      });
      setShowNew(false);
      setLegalName("");
      setGstin("");
      setContactName("");
      setContactEmail("");
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not add buyer.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <AppShell
      title="Buyers"
      subtitle="Customer directory and outstanding exposure based strictly on workspace records"
      actions={
        <button onClick={() => setShowNew(true)} className="btn-primary">
          <Plus className="h-3.5 w-3.5" />
          Add buyer
        </button>
      }
    >
      {loading && <LoadingState />}
      {!loading && error && <ErrorState message={error} onRetry={load} />}
      {!loading && !error && buyers.length === 0 && (
        <EmptyState
          title="No buyers added yet"
          description="Buyers are created automatically during CSV/XLSX import, or you can add them manually here."
          action={
            <button onClick={() => setShowNew(true)} className="btn-primary">
              Add buyer
            </button>
          }
        />
      )}
      {!loading && !error && buyers.length > 0 && (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-[13px]">
            <thead className="border-b border-border bg-canvas text-[11px] uppercase tracking-[0.05em] text-muted">
              <tr>
                <th className="px-5 py-2.5 font-medium">Buyer</th>
                <th className="px-3 py-2.5 font-medium">GSTIN</th>
                <th className="px-3 py-2.5 font-medium">Contact</th>
                <th className="px-3 py-2.5 text-right font-medium">Invoices</th>
                <th className="px-5 py-2.5 text-right font-medium">Outstanding</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {buyers.map((b) => (
                <tr key={b.id} className="hover:bg-canvas/60">
                  <td className="px-5 py-3 font-medium text-ink">{b.legal_name}</td>
                  <td className="px-3 py-3 tabular-nums text-xs text-muted">
                    {b.gstin || "—"}
                  </td>
                  <td className="px-3 py-3 text-xs text-muted">
                    <div>{b.contact_name || "—"}</div>
                    <div className="text-[11px]">{b.contact_email || ""}</div>
                  </td>
                  <td className="px-3 py-3 text-right tabular-nums text-ink">
                    {b.invoice_count}
                  </td>
                  <td className="px-5 py-3 text-right font-medium tabular-nums text-ink">
                    {formatMoney(b.outstanding_minor, "INR")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showNew && (
        <div className="fixed inset-0 z-50 flex justify-end bg-ink/25">
          <div className="flex h-full w-full max-w-md flex-col border-l border-border bg-surface shadow-sm">
            <div className="flex items-center justify-between border-b border-border px-5 py-4">
              <h2 className="text-sm font-semibold text-ink">Add buyer</h2>
              <button onClick={() => setShowNew(false)} className="btn-ghost p-1">
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreate} className="space-y-4 p-5">
              <div>
                <label className="mb-1 block text-xs font-medium text-ink">Legal name</label>
                <input
                  required
                  value={legalName}
                  onChange={(e) => setLegalName(e.target.value)}
                  className="input-field"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-ink">GSTIN (optional)</label>
                <input
                  value={gstin}
                  onChange={(e) => setGstin(e.target.value.toUpperCase())}
                  className="input-field tabular-nums"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-ink">Contact name</label>
                <input
                  value={contactName}
                  onChange={(e) => setContactName(e.target.value)}
                  className="input-field"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-ink">Accounts email</label>
                <input
                  type="email"
                  value={contactEmail}
                  onChange={(e) => setContactEmail(e.target.value)}
                  className="input-field"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowNew(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving ? "Saving..." : "Save buyer"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
