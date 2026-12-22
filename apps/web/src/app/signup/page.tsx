"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FileArchive, ShieldCheck } from "lucide-react";
import { ApiError, apiFetch } from "@/lib/api";

export default function SignupPage() {
  const router = useRouter();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [orgName, setOrgName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      await apiFetch("/api/v1/auth/signup", {
        method: "POST",
        body: JSON.stringify({
          display_name: displayName,
          email,
          password,
          organization_name: orgName || undefined,
        }),
      });
      router.push(orgName ? "/dashboard" : "/onboarding");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to create account.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="grid min-h-screen bg-canvas lg:grid-cols-12">
      {/* Left Brand Panel */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-obsidian p-12 text-white lg:col-span-5 lg:flex">
        <div className="pointer-events-none absolute inset-0 bg-dark-grid opacity-55" />
        <div
          className="pointer-events-none absolute -top-20 -right-20 h-96 w-96 rounded-full opacity-25 blur-3xl"
          style={{ background: "radial-gradient(circle, #14B8A6 0%, transparent 70%)" }}
        />

        <Link href="/" className="relative flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10 ring-1 ring-white/20">
            <ShieldCheck className="h-4 w-4 text-teal-300" />
          </span>
          <span className="font-display text-[15px] font-semibold tracking-tight">
            Receivable Recovery OS
          </span>
        </Link>

        <div className="relative space-y-6">
          <h2 className="font-display text-[30px] font-semibold leading-[1.15] tracking-tight">
            Start with one clean receivables workspace.
          </h2>
          <p className="text-[14px] leading-relaxed text-slate-300">
            Import invoices via CSV/XLSX, upload supporting documents, and generate
            versioned Evidence Packs in minutes.
          </p>

          {/* Mini preview card */}
          <div className="rounded-lg border border-white/10 bg-white/[0.05] p-4 backdrop-blur-sm">
            <div className="flex items-center justify-between text-[11px]">
              <span className="flex items-center gap-1.5 font-medium text-teal-300">
                <FileArchive className="h-3.5 w-3.5" />
                Evidence Pack Export
              </span>
              <span className="font-mono text-slate-400">v1 · manifest.json</span>
            </div>
            <div className="mt-3 space-y-1.5 font-mono text-[11px] text-slate-300">
              <div className="flex justify-between">
                <span>summary_v1.pdf</span>
                <span className="text-emerald-300">verified</span>
              </div>
              <div className="flex justify-between">
                <span>po_2026_412.pdf</span>
                <span className="text-slate-400">e4b1…77c2</span>
              </div>
              <div className="flex justify-between">
                <span>challan_881.pdf</span>
                <span className="text-slate-400">9a02…19f4</span>
              </div>
            </div>
          </div>
        </div>

        <p className="relative font-mono text-[11px] text-slate-400">
          Private storage · Signed downloads · Zero auto-send
        </p>
      </div>

      {/* Right Form Panel */}
      <div className="flex flex-col items-center justify-center px-6 py-12 lg:col-span-7">
        <div className="w-full max-w-[420px]">
          <Link href="/" className="mb-8 flex items-center gap-2 lg:hidden">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-white">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <span className="font-display text-sm font-semibold text-ink">
              Receivable Recovery OS
            </span>
          </Link>

          <div className="rounded-xl bg-surface p-8 shadow-elevated">
            <h1 className="font-display text-[22px] font-semibold tracking-tight text-ink">
              Create your workspace
            </h1>
            <p className="mt-1 text-[13px] text-muted">
              Set up an isolated receivables ledger for your business.
            </p>

            {error && (
              <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-danger">
                {error}
              </div>
            )}

            <form onSubmit={onSubmit} className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-[12.5px] font-medium text-ink" htmlFor="name">
                  Your name
                </label>
                <input
                  id="name"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="input-field"
                  placeholder="Aarav Mehta"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[12.5px] font-medium text-ink" htmlFor="org">
                  Organization name
                </label>
                <input
                  id="org"
                  required
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  className="input-field"
                  placeholder="Bharat Precision Components Pvt Ltd"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[12.5px] font-medium text-ink" htmlFor="email">
                  Work email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field"
                  placeholder="finance@company.in"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[12.5px] font-medium text-ink" htmlFor="password">
                  Password (min. 8 characters)
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field"
                  placeholder="Create a strong password"
                />
              </div>
              <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
                {loading ? "Creating workspace..." : "Create workspace"}
              </button>
            </form>

            <p className="mt-6 text-center text-[12.5px] text-muted">
              Already have an account?{" "}
              <Link href="/login" className="font-semibold text-primary hover:underline">
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
