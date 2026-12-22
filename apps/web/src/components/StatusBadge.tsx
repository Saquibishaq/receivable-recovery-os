import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FileWarning,
  MinusCircle,
  ShieldAlert,
} from "lucide-react";

type Variant = "neutral" | "primary" | "warning" | "danger" | "success";

const STATUS_MAP: Record<string, { label: string; variant: Variant }> = {
  open: { label: "Open", variant: "primary" },
  due_soon: { label: "Due soon", variant: "warning" },
  overdue: { label: "Overdue", variant: "danger" },
  disputed: { label: "Disputed", variant: "danger" },
  partially_paid: { label: "Partially paid", variant: "warning" },
  paid: { label: "Paid", variant: "success" },
  draft: { label: "Draft", variant: "neutral" },
  needs_review: { label: "Needs review", variant: "warning" },
  reviewed: { label: "Reviewed", variant: "success" },
  archived: { label: "Archived", variant: "neutral" },
  linked: { label: "Linked", variant: "success" },
  missing: { label: "Missing", variant: "warning" },
  not_applicable: { label: "Not applicable", variant: "neutral" },
  not_reviewed: { label: "Not reviewed", variant: "warning" },
  pending_approval: { label: "Pending approval", variant: "warning" },
  approved: { label: "Approved", variant: "success" },
  rejected: { label: "Rejected", variant: "danger" },
  manual_sent: { label: "Recorded sent", variant: "success" },
  not_sent: { label: "Not sent", variant: "neutral" },
  basic_validated: { label: "Basic validated", variant: "neutral" },
  duplicate: { label: "Duplicate", variant: "warning" },
};

const STYLES: Record<Variant, string> = {
  neutral: "bg-slate-100/90 text-slate-600 ring-slate-200/80",
  primary: "bg-teal-50/90 text-teal-800 ring-teal-200/70",
  warning: "bg-amber-50/90 text-amber-800 ring-amber-200/80",
  danger: "bg-red-50/90 text-red-700 ring-red-200/80",
  success: "bg-emerald-50/90 text-emerald-800 ring-emerald-200/80",
};

function StatusIcon({ variant, status }: { variant: Variant; status: string }) {
  if (status === "not_applicable") return <MinusCircle className="h-3 w-3 shrink-0 opacity-75" />;
  if (status === "disputed") return <ShieldAlert className="h-3 w-3 shrink-0" />;
  if (variant === "success") return <CheckCircle2 className="h-3 w-3 shrink-0" />;
  if (variant === "danger") return <AlertCircle className="h-3 w-3 shrink-0" />;
  if (variant === "warning") return <FileWarning className="h-3 w-3 shrink-0" />;
  return <Clock className="h-3 w-3 shrink-0 opacity-75" />;
}

export function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_MAP[status] ?? {
    label: status.replaceAll("_", " "),
    variant: "neutral" as Variant,
  };
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-medium leading-4 ring-1 ring-inset ${STYLES[cfg.variant]}`}
    >
      <StatusIcon variant={cfg.variant} status={status} />
      <span>{cfg.label}</span>
    </span>
  );
}
