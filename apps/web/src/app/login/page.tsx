"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle2, ShieldCheck } from "lucide-react";
import { ApiError, apiFetch } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ active_organization: unknown }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      if (res.active_organization) {
        router.push("/dashboard");
      } else {
        router.push("/onboarding");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in.");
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
          className="pointer-events-none absolute -bottom-24 -left-24 h-96 w-96 rounded-full opacity-25 blur-3xl"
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

        <div className="relative space-y-5">
          <h2 className="font-display text-[32px] font-semibold leading-[1.15] tracking-tight">
            Every invoice backed by verifiable evidence.
          </h2>
          <p className="text-[14px] leading-relaxed text-slate-300">
            Quiet, precise receivables operations for finance teams who value provenance,
            exact arithmetic, and human control.
          </p>
          <div className="space-y-2.5 pt-2 text-[13px] text-slate-200">
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" />
              <span>Tenant-isolated PostgreSQL ledger with audit hashes</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" />
              <span>Page-cited OCR &amp; deterministic extraction</span>
            </div>
            <div className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-teal-400" />
              <span>Explicit approval required before any follow-up send</span>
            </div>
          </div>
        </div>

        <p className="relative font-mono text-[11px] text-slate-400">
          DPDP-minded · India-first · Minor-unit INR
        </p>
      </div>

      {/* Right Form Panel */}
      <div className="flex flex-col items-center justify-center px-6 py-12 lg:col-span-7">
        <div className="w-full max-w-[400px]">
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
              Welcome back
            </h1>
            <p className="mt-1 text-[13px] text-muted">
              Sign in to access your organization&apos;s receivables workspace.
            </p>

            {error && (
              <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs font-medium text-danger">
                {error}
              </div>
            )}

            <form onSubmit={onSubmit} className="mt-6 space-y-4">
              <div>
                <label className="mb-1.5 block text-[12.5px] font-medium text-ink" htmlFor="email">
                  Work email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="input-field"
                  placeholder="finance@company.in"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-[12.5px] font-medium text-ink" htmlFor="password">
                  Password
                </label>
                <input
                  id="password"
                  type="password"
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="input-field"
                  placeholder="••••••••"
                />
              </div>
              <button type="submit" disabled={loading} className="btn-primary w-full py-2.5">
                {loading ? "Signing in..." : "Sign in"}
              </button>
            </form>

            <p className="mt-6 text-center text-[12.5px] text-muted">
              New to Receivable Recovery OS?{" "}
              <Link href="/signup" className="font-semibold text-primary hover:underline">
                Create workspace
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
