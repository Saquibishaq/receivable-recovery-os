"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Building2,
  FileText,
  FolderInput,
  LayoutDashboard,
  LogOut,
  MailCheck,
  Menu,
  Settings,
  ShieldCheck,
  X,
} from "lucide-react";
import { ApiError, AuthMe, apiFetch } from "@/lib/api";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { href: "/invoices", label: "Invoices", icon: FileText },
      { href: "/evidence", label: "Evidence Inbox", icon: FolderInput },
      { href: "/buyers", label: "Buyers", icon: Building2 },
    ],
  },
  {
    label: "Operations",
    items: [
      { href: "/follow-ups", label: "Follow-ups", icon: MailCheck },
      { href: "/reports", label: "Reports", icon: BarChart3 },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<AuthMe | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    apiFetch<AuthMe>("/api/v1/auth/me")
      .then((data) => {
        setMe(data);
        if (!data.active_organization && pathname !== "/onboarding") {
          router.replace("/onboarding");
        }
      })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          router.replace("/login");
        }
      });
  }, [pathname, router]);

  async function handleLogout() {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } finally {
      router.replace("/login");
    }
  }

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-obsidian/40 backdrop-blur-[2px] lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Refined Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-[252px] flex-col border-r border-border bg-[#FAFBFC] transition-transform duration-150 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between px-4">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-[#126F65] to-[#0B3B38] text-white shadow-button">
              <ShieldCheck className="h-4 w-4" />
            </span>
            <div className="leading-tight">
              <div className="font-display text-[13.5px] font-semibold tracking-tight text-ink">
                Receivable OS
              </div>
              <div className="text-[10.5px] font-medium text-muted">
                Evidence ledger
              </div>
            </div>
          </Link>
          <button
            className="btn-ghost p-1.5 lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Active workspace pill */}
        {me?.active_organization && (
          <div className="mx-3 mb-2 rounded-lg bg-surface p-2.5 shadow-card">
            <p className="truncate text-[12.5px] font-semibold text-ink">
              {me.active_organization.name}
            </p>
            <p className="mt-0.5 flex items-center gap-1.5 text-[11px] capitalize text-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              <span>
                {me.active_organization.role.replaceAll("_", " ")} ·{" "}
                {me.active_organization.default_currency}
              </span>
            </p>
          </div>
        )}

        <nav className="flex-1 space-y-5 px-3 py-3" aria-label="Primary navigation">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <p className="mb-1.5 px-2.5 text-[10.5px] font-semibold uppercase tracking-[0.07em] text-slate-400">
                {group.label}
              </p>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active =
                    pathname === item.href ||
                    (item.href !== "/dashboard" && pathname.startsWith(item.href));
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      className={`group flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition-all duration-150 ${
                        active
                          ? "bg-surface text-ink shadow-card"
                          : "text-ink-secondary hover:bg-slate-900/[0.035] hover:text-ink"
                      }`}
                    >
                      <Icon
                        className={`h-4 w-4 shrink-0 transition-colors ${
                          active ? "text-primary" : "text-slate-400 group-hover:text-slate-600"
                        }`}
                      />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-border p-3">
          <div className="flex items-center justify-between gap-2 rounded-md px-2 py-1.5">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-200 text-[11px] font-semibold text-ink">
                {(me?.user.display_name ?? "U").slice(0, 1).toUpperCase()}
              </div>
              <div className="min-w-0">
                <p className="truncate text-[12px] font-semibold text-ink">
                  {me?.user.display_name ?? "Loading..."}
                </p>
                <p className="truncate text-[11px] text-muted">{me?.user.email ?? ""}</p>
              </div>
            </div>
            <button
              onClick={handleLogout}
              className="btn-ghost shrink-0 p-1.5 text-slate-400 hover:text-danger"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex min-h-16 flex-wrap items-center justify-between gap-3 border-b border-border/80 bg-surface/85 px-4 py-3 backdrop-blur-md sm:px-7">
          <div className="flex min-w-0 items-center gap-3">
            <button
              className="btn-ghost p-1.5 lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <h1 className="truncate font-display text-[19px] font-semibold tracking-tight text-ink">
                {title}
              </h1>
              {subtitle && (
                <p className="mt-0.5 truncate text-[12px] text-muted">{subtitle}</p>
              )}
            </div>
          </div>
          {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
        </header>

        <main className="mx-auto w-full max-w-[1400px] flex-1 px-4 py-6 sm:px-7">
          {children}
        </main>

        <footer className="border-t border-border/70 bg-surface-subtle/60 px-7 py-3 text-[11px] text-muted">
          Prepared from records supplied by the workspace; not legal advice; verify before
          external use.
        </footer>
      </div>
    </div>
  );
}
