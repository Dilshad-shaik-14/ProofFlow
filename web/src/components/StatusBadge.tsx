import { STATUS_LABELS, VERDICT_LABELS } from "@/lib/format";

const STATUS_STYLES: Record<string, string> = {
  reported: "bg-slate-100 text-slate-800 ring-slate-200",
  triaged: "bg-slate-100 text-slate-800 ring-slate-200",
  assigned: "bg-sky-50 text-sky-800 ring-sky-200",
  in_progress: "bg-blue-50 text-blue-800 ring-blue-200",
  repair_claimed: "bg-indigo-50 text-indigo-800 ring-indigo-200",
  verification: "bg-indigo-50 text-indigo-800 ring-indigo-200",
  verified: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  monitoring: "bg-teal-50 text-teal-800 ring-teal-200",
  needs_review: "bg-amber-50 text-amber-900 ring-amber-200",
  closed: "bg-emerald-50 text-emerald-900 ring-emerald-300",
};

const VERDICT_STYLES: Record<string, string> = {
  verified: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  needs_review: "bg-amber-50 text-amber-900 ring-amber-200",
  suspicious: "bg-rose-50 text-rose-800 ring-rose-200",
};

const SIGNAL_STYLES: Record<string, string> = {
  pass: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  warn: "bg-amber-50 text-amber-900 ring-amber-200",
  fail: "bg-amber-50 text-amber-900 ring-amber-300",
  suspicious: "bg-rose-50 text-rose-800 ring-rose-200",
  info: "bg-slate-100 text-slate-700 ring-slate-200",
  pending: "bg-sky-50 text-sky-800 ring-sky-200",
};

export function StatusBadge({ status }: { status: string }) {
  const cls = STATUS_STYLES[status] || "bg-slate-100 text-slate-800 ring-slate-200";
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cls}`}>
      {STATUS_LABELS[status] || status}
    </span>
  );
}

export function VerdictBadge({ verdict, subtype }: { verdict: string; subtype?: string | null }) {
  const cls = VERDICT_STYLES[verdict] || "bg-slate-100 text-slate-800 ring-slate-200";
  const label =
    verdict === "verified" && subtype === "unconfirmed"
      ? "Verified (unconfirmed)"
      : VERDICT_LABELS[verdict] || verdict;
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${cls}`}>
      {label}
    </span>
  );
}

export function SignalBadge({ status }: { status: string }) {
  const cls = SIGNAL_STYLES[status] || "bg-slate-100 text-slate-700 ring-slate-200";
  return (
    <span className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ring-1 ring-inset ${cls}`}>
      {status}
    </span>
  );
}
