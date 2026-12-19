"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { BarChart3, Clock, AlertTriangle, RefreshCcw, ShieldCheck } from "lucide-react";
import { api, DashboardStatsOut } from "@/api/client";
import { useAuth } from "@/components/AuthContext";
import { CATEGORY_LABELS, formatINR } from "@/lib/format";

export default function DashboardPage() {
  const { user, loading } = useAuth();
  const [stats, setStats] = useState<DashboardStatsOut | null>(null);
  const [category, setCategory] = useState<string>("");

  useEffect(() => {
    if (user?.role === "admin") {
      api.dashboard(category || undefined).then(setStats).catch(() => {});
    }
  }, [user, category]);

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading...</div>;
  if (user?.role !== "admin") {
    return (
      <div className="mx-auto max-w-md pf-card p-8 text-center space-y-3">
        <h1 className="text-lg font-bold">Admin dashboard requires admin sign-in</h1>
        <Link href="/login" className="pf-btn-primary">Sign in as Admin</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Department dashboard</h1>
          <p className="text-sm text-slate-600">
            Department-level, contextualized metrics only. No individual officer rankings.
          </p>
        </div>
        <select
          className="pf-input w-48 text-xs"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Filter by category"
        >
          <option value="">All categories</option>
          <option value="pothole">Pothole</option>
          <option value="drain_blockage">Drain blockage</option>
          <option value="streetlight">Streetlight</option>
        </select>
      </div>

      {!stats ? (
        <div className="pf-card p-8 text-center text-sm text-slate-500">Loading metrics...</div>
      ) : (
        <>
          {/* Primary KPIs */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {[
              { label: "Total defects", val: stats.total_issues, cls: "text-slate-900" },
              { label: "Verified", val: stats.verified_count, cls: "text-emerald-700" },
              { label: "Disputed / review", val: stats.disputed_count, cls: "text-amber-700" },
              { label: "Suspicious flags", val: stats.suspicious_count, cls: "text-rose-700" },
              { label: "Recurring", val: stats.recurring_count, cls: "text-rose-700" },
              { label: "Overdue SLA", val: stats.overdue_count, cls: "text-amber-800" },
            ].map((kpi) => (
              <div key={kpi.label} className="pf-card p-4">
                <div className="text-[11px] font-medium text-slate-500">{kpi.label}</div>
                <div className={`mt-1 text-2xl font-bold ${kpi.cls}`}>{kpi.val}</div>
              </div>
            ))}
          </div>

          {/* Timing & Rates */}
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            <div className="pf-card p-5 space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <Clock className="h-3.5 w-3.5 text-civic-700" aria-hidden="true" /> Avg time to assign
              </div>
              <div className="text-2xl font-bold text-slate-900">
                {stats.avg_hours_to_assign !== null ? `${stats.avg_hours_to_assign} h` : "—"}
              </div>
            </div>
            <div className="pf-card p-5 space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" /> Median time to verify
              </div>
              <div className="text-2xl font-bold text-slate-900">
                {stats.median_hours_to_resolve !== null ? `${stats.median_hours_to_resolve} h` : "—"}
              </div>
            </div>
            <div className="pf-card p-5 space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <RefreshCcw className="h-3.5 w-3.5 text-rose-700" aria-hidden="true" /> Recurrence rate
              </div>
              <div className="text-2xl font-bold text-rose-700">{stats.recurrence_rate_pct}%</div>
              <div className="text-[11px] text-slate-500">Inside warranty window</div>
            </div>
            <div className="pf-card p-5 space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
                <AlertTriangle className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" /> Dispute rate
              </div>
              <div className="text-2xl font-bold text-amber-700">{stats.dispute_rate_pct}%</div>
              <div className="text-[11px] text-slate-500">Disputed or flagged claims</div>
            </div>
          </div>

          {/* Estimated Cost Summary (D20) */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="pf-card p-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Estimated cost — verified repairs
              </div>
              <div className="mt-1 text-3xl font-bold text-emerald-800">
                {formatINR(stats.estimated_verified_cost_inr)}
              </div>
              <p className="mt-1 text-[11px] text-slate-500">{stats.cost_label}</p>
            </div>
            <div className="pf-card p-5">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Estimated cost — disputed / in review
              </div>
              <div className="mt-1 text-3xl font-bold text-amber-800">
                {formatINR(stats.estimated_disputed_cost_inr)}
              </div>
              <p className="mt-1 text-[11px] text-slate-500">{stats.cost_label}</p>
            </div>
          </div>

          {/* Category breakdown */}
          <section className="pf-card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <BarChart3 className="h-4.5 w-4.5 text-civic-700" aria-hidden="true" />
              <h2 className="text-base font-bold text-slate-900">Breakdown by category</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                    <th className="py-2 pr-4">Category</th>
                    <th className="py-2 pr-4">Total</th>
                    <th className="py-2 pr-4">Verified</th>
                    <th className="py-2 pr-4">Disputed</th>
                    <th className="py-2 pr-4">Recurring</th>
                    <th className="py-2 pr-4 text-right">Estimated cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {stats.category_breakdown.map((row) => (
                    <tr key={row.category}>
                      <td className="py-3 pr-4 font-semibold text-slate-900">
                        {CATEGORY_LABELS[row.category] || row.category}
                      </td>
                      <td className="py-3 pr-4">{row.total}</td>
                      <td className="py-3 pr-4 text-emerald-700 font-semibold">{row.verified}</td>
                      <td className="py-3 pr-4 text-amber-700 font-semibold">{row.disputed}</td>
                      <td className="py-3 pr-4 text-rose-700 font-semibold">{row.recurring}</td>
                      <td className="py-3 pr-4 text-right font-mono">{formatINR(row.est_cost_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
