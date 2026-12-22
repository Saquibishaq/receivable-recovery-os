import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  FileArchive,
  FileCheck2,
  Lock,
  MailCheck,
  ShieldCheck,
} from "lucide-react";

const SAMPLE_CHECKLIST = [
  { label: "Commercial basis (PO-2026-412)", state: "Linked", tone: "text-emerald-700 bg-emerald-50 ring-emerald-200/80" },
  { label: "Tax invoice PDF · page 1 cited", state: "Verified", tone: "text-emerald-700 bg-emerald-50 ring-emerald-200/80" },
  { label: "Delivery challan / LR receipt", state: "Linked", tone: "text-emerald-700 bg-emerald-50 ring-emerald-200/80" },
  { label: "Buyer acceptance record", state: "Missing", tone: "text-amber-700 bg-amber-50 ring-amber-200/80" },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-canvas text-ink">
      {/* Sticky Glass Header */}
      <header className="sticky top-0 z-30 border-b border-border/80 bg-surface/80 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#126F65] to-[#0B3B38] text-white shadow-button">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <span className="font-display text-[14.5px] font-semibold tracking-tight text-ink">
              Receivable Recovery OS
            </span>
          </Link>
          <div className="flex items-center gap-2.5">
            <Link href="/login" className="btn-ghost">
              Sign in
            </Link>
            <Link href="/signup" className="btn-primary">
              Create workspace
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero with Live Ledger Preview */}
      <section className="relative overflow-hidden border-b border-border bg-surface">
        <div className="pointer-events-none absolute inset-0 bg-dot-grid opacity-45" />
        <div
          className="pointer-events-none absolute -top-28 right-0 h-[420px] w-[520px] rounded-full opacity-25 blur-3xl"
          style={{
            background: "radial-gradient(circle, #14B8A6 0%, transparent 70%)",
          }}
        />
        <div className="relative mx-auto grid max-w-6xl items-center gap-12 px-6 py-20 lg:grid-cols-12 lg:py-24">
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-200/80 bg-teal-50/70 px-3 py-1 text-[11.5px] font-medium text-teal-900">
              <span className="h-1.5 w-1.5 rounded-full bg-teal-600" />
              Built for Indian MSME finance teams
            </div>
            <h1 className="mt-5 font-display text-[40px] font-bold leading-[1.08] tracking-[-0.03em] text-ink sm:text-[50px]">
              Know what is owed, what proves it, and what happens next.
            </h1>
            <p className="mt-5 max-w-xl text-[15.5px] leading-[1.65] text-ink-secondary">
              Connect tax invoices, purchase orders, delivery proof, and buyer
              acknowledgements into one calm, auditable system of record — with
              human-approved follow-ups and verifiable Evidence Packs.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/signup" className="btn-primary px-5 py-2.5 text-[14px]">
                Create free workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/login" className="btn-secondary px-5 py-2.5 text-[14px]">
                Sign in to workspace
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-[12px] text-muted">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
                Exact minor-unit INR math
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
                Server-side tenant isolation
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
                Human approval gates
              </span>
            </div>
          </div>

          {/* Product Preview Sheet */}
          <div className="lg:col-span-6">
            <div className="rounded-xl bg-surface p-1.5 shadow-elevated">
              <div className="overflow-hidden rounded-lg border border-border bg-surface">
                <div className="flex items-center justify-between border-b border-border bg-surface-subtle px-5 py-3.5">
                  <div>
                    <div className="font-mono text-[11px] font-medium text-muted">
                      ILLUSTRATIVE PREVIEW · INV-2026-0142
                    </div>
                    <div className="mt-0.5 font-display text-[15px] font-semibold text-ink">
                      Bharat Precision Components Pvt Ltd
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-display text-[18px] font-bold tabular-nums text-ink">
                      ₹1,25,000.00
                    </div>
                    <div className="text-[11px] font-medium text-amber-700">
                      Due in 4 days
                    </div>
                  </div>
                </div>

                <div className="p-5">
                  <div className="flex items-center justify-between text-[12px]">
                    <span className="font-semibold text-ink">Evidence completeness</span>
                    <span className="font-mono font-medium tabular-nums text-primary">
                      75% · 3 of 4 core docs
                    </span>
                  </div>
                  <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div className="h-full w-3/4 rounded-full bg-gradient-to-r from-[#0F5F56] to-[#14B8A6]" />
                  </div>

                  <div className="mt-4 divide-y divide-border rounded-lg border border-border">
                    {SAMPLE_CHECKLIST.map((row) => (
                      <div
                        key={row.label}
                        className="flex items-center justify-between px-3.5 py-2.5 text-[12.5px]"
                      >
                        <span className="text-ink-secondary">{row.label}</span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10.5px] font-medium ring-1 ring-inset ${row.tone}`}
                        >
                          {row.state}
                        </span>
                      </div>
                    ))}
                  </div>

                  <div className="mt-4 flex items-center justify-between rounded-lg border border-border bg-surface-subtle px-3.5 py-2.5 text-[11.5px]">
                    <span className="flex items-center gap-2 font-medium text-ink">
                      <FileArchive className="h-3.5 w-3.5 text-primary" />
                      Evidence Pack v1 ready
                    </span>
                    <span className="font-mono text-[10.5px] text-muted">
                      SHA-256 · 8f3c…9a21
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Bento */}
      <section className="mx-auto max-w-6xl px-6 py-20">
        <div className="max-w-2xl">
          <h2 className="font-display text-[28px] font-semibold tracking-tight text-ink">
            Designed for auditability, not dashboard noise.
          </h2>
          <p className="mt-2.5 text-[14.5px] leading-relaxed text-ink-secondary">
            Every number traces back to a verified invoice, every AI extraction cites its
            source page, and every outbound message waits for explicit human approval.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-3">
          <div className="card-interactive p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-50 text-primary ring-1 ring-teal-200/70">
              <FileCheck2 className="h-5 w-5" />
            </div>
            <h3 className="mt-5 font-display text-[15.5px] font-semibold text-ink">
              Evidence checklist engine
            </h3>
            <p className="mt-2 text-[13px] leading-relaxed text-ink-secondary">
              Track commercial basis, tax invoice, fulfilment, acceptance, communications,
              and payment separately — distinguishing missing from not applicable.
            </p>
          </div>

          <div className="card-interactive p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-50 text-success ring-1 ring-emerald-200/70">
              <MailCheck className="h-5 w-5" />
            </div>
            <h3 className="mt-5 font-display text-[15.5px] font-semibold text-ink">
              Controlled follow-ups
            </h3>
            <p className="mt-2 text-[13px] leading-relaxed text-ink-secondary">
              Generate neutral, factual reminder drafts from verified facts. Named finance
              reviewers approve before copying, exporting, or recording outcomes.
            </p>
          </div>

          <div className="card-interactive p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-100 text-ink ring-1 ring-slate-200">
              <Lock className="h-5 w-5" />
            </div>
            <h3 className="mt-5 font-display text-[15.5px] font-semibold text-ink">
              Tenant-isolated & versioned
            </h3>
            <p className="mt-2 text-[13px] leading-relaxed text-ink-secondary">
              Strict server-side organization scoping, expiring signed downloads, immutable
              audit logs, and versioned PDF/ZIP packs with SHA-256 manifests.
            </p>
          </div>
        </div>
      </section>

      {/* Obsidian Guardrail Band */}
      <section className="mx-auto max-w-6xl px-6 pb-20">
        <div className="relative overflow-hidden rounded-xl bg-obsidian px-8 py-10 text-white shadow-elevated">
          <div className="pointer-events-none absolute inset-0 bg-dark-grid opacity-50" />
          <div className="relative flex flex-col justify-between gap-6 md:flex-row md:items-center">
            <div className="max-w-2xl">
              <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-teal-300">
                Scope & Compliance Posture
              </p>
              <h3 className="mt-2 font-display text-[20px] font-semibold tracking-tight">
                An operational system of record — never autonomous legal advice.
              </h3>
              <p className="mt-2 text-[13px] leading-relaxed text-slate-300">
                Receivable Recovery OS organizes workspace-supplied records, highlights
                missing proof, and records human decisions. All exported packs carry
                provenance timestamps, file hashes, and explicit verification disclaimers.
              </p>
            </div>
            <Link
              href="/signup"
              className="inline-flex shrink-0 items-center justify-center gap-2 rounded-md bg-white px-5 py-2.5 text-[13px] font-semibold text-obsidian transition-colors hover:bg-slate-100"
            >
              Launch workspace
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
