"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Info, ShieldCheck, Map } from "lucide-react";
import { api, PublicTransparencyOut } from "@/api/client";
import { CATEGORY_LABELS, formatINR } from "@/lib/format";

export default function TransparencyPage() {
  const [data, setData] = useState<PublicTransparencyOut | null>(null);

  useEffect(() => {
    api.publicTransparency().then(setData).catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-civic-700">
            <ShieldCheck className="h-4 w-4" aria-hidden="true" /> Public Transparency Report
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
            {data?.ward_name || "Indiranagar Ward 80"}
          </h1>
          <p className="text-sm text-slate-600">
            Area-level verified, disputed, and recurring repair counts. Individual officer names and
            rankings are excluded.
          </p>
        </div>
        <Link href="/hotspots" className="pf-btn-secondary text-xs">
          <Map className="h-4 w-4" aria-hidden="true" /> View Hotspot Map
        </Link>
      </div>

      {!data ? (
        <div className="pf-card p-8 text-center text-sm text-slate-500">Loading public report...</div>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="pf-card p-5">
              <div className="text-xs font-medium text-slate-500">Total tracked defects</div>
              <div className="mt-1 text-3xl font-bold text-slate-900">{data.total_issues}</div>
            </div>
            <div className="pf-card p-5">
              <div className="text-xs font-medium text-slate-500">Verified repairs</div>
              <div className="mt-1 text-3xl font-bold text-emerald-700">{data.verified_count}</div>
              <div className="mt-1 text-[11px] text-slate-500">
                Est. {formatINR(data.estimated_verified_cost_inr)}
              </div>
            </div>
            <div className="pf-card p-5">
              <div className="text-xs font-medium text-slate-500">Disputed / in review</div>
              <div className="mt-1 text-3xl font-bold text-amber-700">{data.disputed_count}</div>
              <div className="mt-1 text-[11px] text-slate-500">
                Est. {formatINR(data.estimated_disputed_cost_inr)}
              </div>
            </div>
            <div className="pf-card p-5">
              <div className="text-xs font-medium text-slate-500">Recurring inside warranty</div>
              <div className="mt-1 text-3xl font-bold text-rose-700">{data.recurring_count}</div>
              <div className="mt-1 text-[11px] text-slate-500">{data.monitoring_count} actively monitored</div>
            </div>
          </div>

          <section className="pf-card p-6 space-y-4">
            <h2 className="text-base font-bold text-slate-900">Outcomes by defect category</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-500">
                    <th className="py-2.5 pr-4">Category</th>
                    <th className="py-2.5 pr-4">Total</th>
                    <th className="py-2.5 pr-4">Verified</th>
                    <th className="py-2.5 pr-4">Disputed</th>
                    <th className="py-2.5 pr-4">Recurring</th>
                    <th className="py-2.5 pr-4 text-right">Estimated cost</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.category_summary.map((row) => (
                    <tr key={row.category}>
                      <td className="py-3.5 pr-4 font-semibold text-slate-900">
                        {CATEGORY_LABELS[row.category] || row.category}
                      </td>
                      <td className="py-3.5 pr-4">{row.total}</td>
                      <td className="py-3.5 pr-4 font-semibold text-emerald-700">{row.verified}</td>
                      <td className="py-3.5 pr-4 font-semibold text-amber-700">{row.disputed}</td>
                      <td className="py-3.5 pr-4 font-semibold text-rose-700">{row.recurring}</td>
                      <td className="py-3.5 pr-4 text-right font-mono text-xs">{formatINR(row.estimated_cost_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <div className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-slate-400" aria-hidden="true" />
            <span>{data.disclaimer}</span>
          </div>
        </>
      )}
    </div>
  );
}
