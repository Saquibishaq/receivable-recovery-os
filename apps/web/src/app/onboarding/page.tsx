"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { ApiError, apiFetch } from "@/lib/api";

export default function OnboardingPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [businessType, setBusinessType] = useState("Manufacturing");
  const [gstin, setGstin] = useState("");
  const [timezone, setTimezone] = useState("Asia/Kolkata");
  const [currency, setCurrency] = useState("INR");
  const [dueSoonDays, setDueSoonDays] = useState(7);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await apiFetch("/api/v1/auth/organizations", {
        method: "POST",
        body: JSON.stringify({
          name,
          business_type: businessType,
          gstin: gstin || null,
          timezone,
          default_currency: currency,
          due_soon_window_days: dueSoonDays,
        }),
      });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create organization.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-12">
      <div className="mb-6 flex items-center gap-2.5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#126F65] to-[#0B3B38] text-white shadow-button">
          <ShieldCheck className="h-4 w-4" />
        </span>
        <span className="font-display text-sm font-semibold text-ink">
          Receivable Recovery OS
        </span>
      </div>

      <div className="w-full max-w-lg rounded-xl bg-surface p-8 shadow-elevated">
        <h1 className="font-display text-[22px] font-semibold tracking-tight text-ink">
          Configure your workspace
        </h1>
        <p className="mt-1 text-[13px] text-muted">
          Set currency, timezone, and reminder window defaults for your receivables ledger.
        </p>

        {error && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-danger">
            {error}
          </div>
        )}

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div>
            <label className="mb-1.5 block text-[12.5px] font-medium text-ink">
              Organization name
            </label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="input-field"
              placeholder="Precision Gears LLP"
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-[12.5px] font-medium text-ink">
                Business type
              </label>
              <select
                value={businessType}
                onChange={(e) => setBusinessType(e.target.value)}
                className="input-field"
              >
                <option value="Manufacturing">Micro / Small Manufacturer</option>
                <option value="Wholesale">Wholesaler / Distributor</option>
                <option value="Services">B2B Service Provider</option>
                <option value="CA_Firm">CA / Outsourced Finance Firm</option>
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-[12.5px] font-medium text-ink">
                GSTIN (optional)
              </label>
              <input
                value={gstin}
                onChange={(e) => setGstin(e.target.value.toUpperCase())}
                className="input-field font-mono text-[12.5px]"
                placeholder="27ABCDE1234F1Z5"
              />
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1.5 block text-[12.5px] font-medium text-ink">Timezone</label>
              <input
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-[12.5px] font-medium text-ink">Currency</label>
              <select
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="input-field"
              >
                <option value="INR">INR (₹)</option>
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
              </select>
            </div>
            <div>
              <label className="mb-1.5 block text-[12.5px] font-medium text-ink">
                Due-soon (days)
              </label>
              <input
                type="number"
                min={1}
                max={60}
                value={dueSoonDays}
                onChange={(e) => setDueSoonDays(Number(e.target.value))}
                className="input-field tabular-nums"
              />
            </div>
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
            {loading ? "Saving..." : "Enter workspace"}
          </button>
        </form>
      </div>
    </div>
  );
}
