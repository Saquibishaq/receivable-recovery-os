"use client";

import { useCallback, useEffect, useState } from "react";
import { UserPlus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ErrorState, LoadingState } from "@/components/PageState";
import { ApiError, AuthMe, apiFetch } from "@/lib/api";
import { formatDateTime, humanize } from "@/lib/format";

interface MemberRow {
  id: string;
  email: string;
  display_name: string;
  role: string;
  joined_at: string;
}

interface AuditRow {
  id: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  after_hash: string | null;
  created_at: string;
}

export default function SettingsPage() {
  const [me, setMe] = useState<AuthMe | null>(null);
  const [members, setMembers] = useState<MemberRow[]>([]);
  const [audits, setAudits] = useState<AuditRow[]>([]);
  const [auditAllowed, setAuditAllowed] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [invEmail, setInvEmail] = useState("");
  const [invName, setInvName] = useState("");
  const [invRole, setInvRole] = useState("operator");
  const [invPass, setInvPass] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [meRes, memRes] = await Promise.all([
        apiFetch<AuthMe>("/api/v1/auth/me"),
        apiFetch<MemberRow[]>("/api/v1/auth/members"),
      ]);
      setMe(meRes);
      setMembers(memRes);
      try {
        setAudits(await apiFetch<AuditRow[]>("/api/v1/audit-log?limit=50"));
        setAuditAllowed(true);
      } catch (auditErr) {
        if (auditErr instanceof ApiError && auditErr.status === 403) {
          setAuditAllowed(false);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleInvite(e: React.FormEvent) {
    e.preventDefault();
    setNotice(null);
    setActionError(null);
    try {
      await apiFetch("/api/v1/auth/members/invite", {
        method: "POST",
        body: JSON.stringify({
          email: invEmail,
          display_name: invName,
          role: invRole,
          temporary_password: invPass,
        }),
      });
      setInvEmail("");
      setInvName("");
      setInvPass("");
      setNotice("Teammate added to workspace with server-side RBAC.");
      await load();
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Invite failed.");
    }
  }

  const canManageUsers =
    me?.active_organization?.role === "owner" ||
    me?.active_organization?.role === "admin";

  return (
    <AppShell
      title="Settings"
      subtitle="Organization preferences, role-based access control, and immutable audit log"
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
      {!loading && me && (
        <div className="space-y-6">
          <div className="card p-5">
            <h2 className="text-sm font-semibold text-ink">Workspace profile</h2>
            <dl className="mt-4 grid gap-4 text-xs sm:grid-cols-3">
              <div>
                <dt className="text-muted">Organization</dt>
                <dd className="mt-0.5 font-medium text-ink">
                  {me.active_organization?.name ?? "—"}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Timezone / Currency</dt>
                <dd className="mt-0.5 font-medium text-ink">
                  {me.active_organization?.timezone} · {me.active_organization?.default_currency}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Due-soon reminder window</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-ink">
                  {me.active_organization?.due_soon_window_days} days
                </dd>
              </div>
            </dl>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="card p-5 lg:col-span-6">
              <h2 className="text-sm font-semibold text-ink">Team members</h2>
              <div className="mt-3 divide-y divide-border text-xs">
                {members.map((m) => (
                  <div key={m.id} className="flex items-center justify-between py-2.5">
                    <div>
                      <div className="font-medium text-ink">{m.display_name}</div>
                      <div className="text-[11px] text-muted">{m.email}</div>
                    </div>
                    <span className="rounded-sm border border-border bg-canvas px-2 py-0.5 text-[11px] text-muted">
                      {humanize(m.role)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {canManageUsers && (
            <div className="card p-5 lg:col-span-6">
              <h2 className="text-sm font-semibold text-ink">Invite teammate</h2>
              <form onSubmit={handleInvite} className="mt-3 space-y-3">
                <input
                  required
                  value={invName}
                  onChange={(e) => setInvName(e.target.value)}
                  placeholder="Full name"
                  className="input-field py-1.5 text-xs"
                />
                <input
                  type="email"
                  required
                  value={invEmail}
                  onChange={(e) => setInvEmail(e.target.value)}
                  placeholder="Work email"
                  className="input-field py-1.5 text-xs"
                />
                <div className="grid grid-cols-2 gap-2.5">
                  <select
                    value={invRole}
                    onChange={(e) => setInvRole(e.target.value)}
                    className="input-field py-1.5 text-xs"
                  >
                    <option value="admin">Admin</option>
                    <option value="finance_manager">Finance manager</option>
                    <option value="operator">Operator</option>
                    <option value="viewer">Viewer / auditor</option>
                  </select>
                  <input
                    type="password"
                    required
                    minLength={8}
                    value={invPass}
                    onChange={(e) => setInvPass(e.target.value)}
                    placeholder="Temp password"
                    className="input-field py-1.5 text-xs"
                  />
                </div>
                <button type="submit" className="btn-primary py-1.5 text-xs">
                  <UserPlus className="h-3.5 w-3.5" />
                  Add member
                </button>
              </form>
            </div>
            )}
          </div>

          <div className="card overflow-x-auto">
            <div className="border-b border-border px-5 py-3.5">
              <h2 className="text-sm font-semibold text-ink">Immutable audit log</h2>
              <p className="text-[11px] text-muted">
                Append-only record of workspace mutations with integrity hashes
              </p>
            </div>
            {!auditAllowed ? (
              <p className="px-5 py-6 text-xs text-muted">
                You do not have permission to view the workspace audit log.
              </p>
            ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-canvas text-[10px] uppercase tracking-[0.05em] text-muted">
                <tr>
                  <th className="px-5 py-2 font-medium">Timestamp</th>
                  <th className="px-3 py-2 font-medium">Action</th>
                  <th className="px-3 py-2 font-medium">Resource</th>
                  <th className="px-5 py-2 font-medium">Integrity hash</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {audits.map((a) => (
                  <tr key={a.id}>
                    <td className="px-5 py-2.5 tabular-nums text-muted">
                      {formatDateTime(a.created_at)}
                    </td>
                    <td className="px-3 py-2.5 font-medium text-ink">{a.action}</td>
                    <td className="px-3 py-2.5 text-muted">
                      {a.resource_type}
                      {a.resource_id ? ` · ${a.resource_id.slice(0, 8)}…` : ""}
                    </td>
                    <td className="px-5 py-2.5 font-mono text-[11px] text-muted">
                      {a.after_hash ? `${a.after_hash.slice(0, 14)}…` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
