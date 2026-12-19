"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Plus, RefreshCcw, ArrowRight } from "lucide-react";
import { api, IssueSummaryOut } from "@/api/client";
import { useAuth } from "@/components/AuthContext";
import { StatusBadge, VerdictBadge } from "@/components/StatusBadge";
import { CATEGORY_LABELS, daysRemaining, formatShortDate } from "@/lib/format";

export default function MyIssuesPage() {
  const { user, loading } = useAuth();
  const [issues, setIssues] = useState<IssueSummaryOut[]>([]);
  const [fetching, setFetching] = useState(true);

  useEffect(() => {
    if (!user) return;
    api
      .listIssues({ mine: user.role === "citizen" })
      .then(setIssues)
      .catch(() => {})
      .finally(() => setFetching(false));
  }, [user]);

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading...</div>;
  if (!user) {
    return (
      <div className="mx-auto max-w-md pf-card p-8 text-center space-y-3">
        <h1 className="text-lg font-bold">Sign in to view your issues</h1>
        <Link href="/login" className="pf-btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">My reported issues</h1>
          <p className="text-sm text-slate-600">Track progress, confirm or dispute repairs, and monitor warranties.</p>
        </div>
        <Link href="/report" className="pf-btn-primary">
          <Plus className="h-4 w-4" aria-hidden="true" /> New report
        </Link>
      </div>

      {fetching ? (
        <div className="pf-card p-8 text-center text-sm text-slate-500">Loading issues...</div>
      ) : issues.length === 0 ? (
        <div className="pf-card p-10 text-center space-y-3">
          <p className="text-sm text-slate-600">You have not reported any civic defects yet.</p>
          <Link href="/report" className="pf-btn-primary">Report your first issue</Link>
        </div>
      ) : (
        <div className="grid gap-4">
          {issues.map((iss) => {
            const wDays = daysRemaining(iss.warranty_until);
            return (
              <Link
                key={iss.id}
                href={`/issues/${iss.id}`}
                className="pf-card group flex flex-col gap-4 p-4 transition hover:border-civic-600 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex items-start gap-4">
                  {iss.before_photo_url ? (
                    <img
                      src={iss.before_photo_url}
                      alt={iss.title}
                      className="h-20 w-28 shrink-0 rounded-lg border border-slate-200 object-cover"
                    />
                  ) : (
                    <div className="flex h-20 w-28 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-[11px] text-slate-400">
                      No photo
                    </div>
                  )}
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-500">{iss.reference_code}</span>
                      <StatusBadge status={iss.status} />
                      {iss.latest_verdict && (
                        <VerdictBadge verdict={iss.latest_verdict} subtype={iss.latest_verified_subtype} />
                      )}
                      {iss.reopen_count > 0 && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-800 ring-1 ring-rose-200">
                          <RefreshCcw className="h-3 w-3" aria-hidden="true" /> Reopened ×{iss.reopen_count}
                        </span>
                      )}
                    </div>
                    <h2 className="text-base font-semibold text-slate-900 group-hover:text-civic-800">
                      {iss.title}
                    </h2>
                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-500">
                      <span>{CATEGORY_LABELS[iss.category] || iss.category}</span>
                      <span>Reported {formatShortDate(iss.first_reported_at)}</span>
                      {wDays !== null && iss.status === "monitoring" && (
                        <span className="font-medium text-teal-700">Warranty: {wDays} days remaining</span>
                      )}
                    </div>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-civic-700 shrink-0">
                  Timeline <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </span>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
