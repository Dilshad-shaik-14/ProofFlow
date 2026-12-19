"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  ArrowRight,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  MapPin,
  RefreshCcw,
  ShieldCheck,
  AlertTriangle,
} from "lucide-react";
import { api, PublicTransparencyOut } from "@/api/client";
import { formatINR } from "@/lib/format";
import { useAuth } from "@/components/AuthContext";

export default function HomePage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<PublicTransparencyOut | null>(null);

  useEffect(() => {
    api.publicTransparency().then(setSummary).catch(() => {});
  }, []);

  const primaryCtaHref =
    user?.role === "admin"
      ? "/admin"
      : user?.role === "officer"
      ? "/officer"
      : "/report";
  const primaryCtaLabel =
    user?.role === "admin"
      ? "Open Review Queue"
      : user?.role === "officer"
      ? "Open Assigned Work"
      : "Report an Issue";

  return (
    <div className="space-y-10">
      {/* Hero */}
      <section className="pf-card overflow-hidden p-7 sm:p-10">
        <div className="max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full bg-civic-50 px-3 py-1 text-xs font-semibold text-civic-800 ring-1 ring-civic-200">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Pilot: Indiranagar Ward 80 · Bengaluru
          </div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">
            ProofFlow treats <span className="text-civic-700">&ldquo;closed&rdquo;</span> as a claim to verify, not an outcome.
          </h1>
          <p className="text-base leading-relaxed text-slate-600">
            Conventional grievance portals stop when a ticket is marked closed. ProofFlow verifies how
            repair evidence was captured, explains every Trust Engine signal for human reviewers, tracks
            a warranty window after closure, and automatically reopens defects that return nearby.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link href={primaryCtaHref} className="pf-btn-primary">
              {primaryCtaLabel} <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
            <Link href="/transparency" className="pf-btn-secondary">
              Public Transparency
            </Link>
            <Link href="/hotspots" className="pf-btn-secondary">
              Explore Hotspot Map
            </Link>
          </div>
        </div>
      </section>

      {/* Live ward snapshot */}
      {summary && (
        <section aria-label="Live ward transparency snapshot">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                Live Snapshot · {summary.ward_name}
              </h2>
            </div>
            <Link href="/transparency" className="text-xs font-medium text-civic-700 hover:underline">
              View full area report →
            </Link>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="pf-card p-4">
              <div className="text-xs font-medium text-slate-500">Verified repairs</div>
              <div className="mt-1 text-2xl font-bold text-emerald-700">{summary.verified_count}</div>
              <div className="mt-1 text-[11px] text-slate-500">
                Est. {formatINR(summary.estimated_verified_cost_inr)}
              </div>
            </div>
            <div className="pf-card p-4">
              <div className="text-xs font-medium text-slate-500">Disputed / in review</div>
              <div className="mt-1 text-2xl font-bold text-amber-700">{summary.disputed_count}</div>
              <div className="mt-1 text-[11px] text-slate-500">Never auto-rejected</div>
            </div>
            <div className="pf-card p-4">
              <div className="text-xs font-medium text-slate-500">Recurring defects</div>
              <div className="mt-1 text-2xl font-bold text-rose-700">{summary.recurring_count}</div>
              <div className="mt-1 text-[11px] text-slate-500">Reopened in warranty</div>
            </div>
            <div className="pf-card p-4">
              <div className="text-xs font-medium text-slate-500">Total tracked defects</div>
              <div className="mt-1 text-2xl font-bold text-slate-900">{summary.total_issues}</div>
              <div className="mt-1 text-[11px] text-slate-500">
                {summary.monitoring_count} actively monitored
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Four Questions */}
      <section className="space-y-4">
        <h2 className="text-xl font-bold tracking-tight text-slate-900">
          The four questions ProofFlow answers
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            {
              icon: ClipboardCheck,
              num: "01",
              title: "Was the repair actually completed?",
              desc: "Officers submit an after-photo through the same in-app capture flow before an issue can reach Verified.",
            },
            {
              icon: Camera,
              num: "02",
              title: "Can we trust the evidence?",
              desc: "Pure Trust Engine checks capture token, 30 m geofence, server/device clock, and perceptual-hash duplicates.",
            },
            {
              icon: CheckCircle2,
              num: "03",
              title: "Did the repair last?",
              desc: "Every verified repair enters a category warranty window (45–120 days) with citizen confirm or dispute.",
            },
            {
              icon: RefreshCcw,
              num: "04",
              title: "Is it repeating here or nearby?",
              desc: "New reports within 25 m inside warranty reopen the original issue and illuminate normalized hex hotspots.",
            },
          ].map((q) => (
            <div key={q.num} className="pf-card p-5 space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-civic-50 text-civic-700">
                  <q.icon className="h-4.5 w-4.5" aria-hidden="true" />
                </span>
                <span className="font-mono text-xs font-semibold text-slate-400">{q.num}</span>
              </div>
              <h3 className="text-sm font-semibold text-slate-900">{q.title}</h3>
              <p className="text-xs leading-relaxed text-slate-600">{q.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Role Cards */}
      <section className="grid gap-4 md:grid-cols-3">
        <div className="pf-card p-5 flex flex-col justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-civic-700">
              <MapPin className="h-3.5 w-3.5" aria-hidden="true" /> Citizen
            </div>
            <h3 className="text-base font-semibold text-slate-900">Report with proof</h3>
            <p className="text-xs text-slate-600">
              Submit potholes, drain blockages, or streetlight outages with live capture, GPS, offline queue,
              and confirm or dispute completed repairs.
            </p>
          </div>
          <Link href="/login" className="text-xs font-semibold text-civic-700 hover:underline">
            Sign in with Phone OTP →
          </Link>
        </div>
        <div className="pf-card p-5 flex flex-col justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-blue-700">
              <ClipboardCheck className="h-3.5 w-3.5" aria-hidden="true" /> Field Officer
            </div>
            <h3 className="text-base font-semibold text-slate-900">Submit verifiable repair claims</h3>
            <p className="text-xs text-slate-600">
              View department-scoped assignments, start field work, upload after-photos with expiring capture
              tokens, and appeal flagged verdicts.
            </p>
          </div>
          <Link href="/login" className="text-xs font-semibold text-civic-700 hover:underline">
            Staff sign in →
          </Link>
        </div>
        <div className="pf-card p-5 flex flex-col justify-between gap-4">
          <div className="space-y-1.5">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-700">
              <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" /> Department Admin
            </div>
            <h3 className="text-base font-semibold text-slate-900">Review flagged claims &amp; policy</h3>
            <p className="text-xs text-slate-600">
              Inspect every signal behind Needs review and Suspicious claims, record reasoned decisions, monitor
              SLA escalations, and tune category policies.
            </p>
          </div>
          <Link href="/login" className="text-xs font-semibold text-civic-700 hover:underline">
            Admin sign in →
          </Link>
        </div>
      </section>
    </div>
  );
}
