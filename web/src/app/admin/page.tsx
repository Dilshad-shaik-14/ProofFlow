"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  RefreshCw,
  Scale,
  Settings2,
  UserCheck,
} from "lucide-react";
import {
  api,
  EscalationOut,
  IssueSummaryOut,
  OfficerSummaryOut,
  PolicyOut,
  ReviewQueueItemOut,
} from "@/api/client";
import { useAuth } from "@/components/AuthContext";
import { SignalBadge, StatusBadge, VerdictBadge } from "@/components/StatusBadge";
import { CATEGORY_LABELS, formatDate } from "@/lib/format";

export default function AdminPage() {
  const { user, loading } = useAuth();
  const [tab, setTab] = useState<"review" | "assign" | "escalations" | "policies">("review");

  const [queue, setQueue] = useState<ReviewQueueItemOut[]>([]);
  const [unassigned, setUnassigned] = useState<IssueSummaryOut[]>([]);
  const [officers, setOfficers] = useState<OfficerSummaryOut[]>([]);
  const [escalations, setEscalations] = useState<EscalationOut[]>([]);
  const [policies, setPolicies] = useState<PolicyOut[]>([]);

  const [decisionNotes, setDecisionNotes] = useState<Record<string, string>>({});
  const [assignOfficer, setAssignOfficer] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [q, issues, offs, escs, pols] = await Promise.all([
        api.reviewQueue(),
        api.listIssues(),
        api.listOfficers(),
        api.escalations(),
        api.listPolicies(),
      ]);
      setQueue(q);
      setUnassigned(issues.filter((i) => i.status === "reported" || i.status === "triaged"));
      setOfficers(offs);
      setEscalations(escs);
      setPolicies(pols);
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to load admin console.");
    }
  }, []);

  useEffect(() => {
    if (user?.role === "admin") loadAll();
  }, [user, loadAll]);

  const handleDecision = async (claimId: string, decision: "accept" | "reject_reinspect") => {
    const note = (decisionNotes[claimId] || "").trim();
    if (note.length < 4) {
      setErr("Please enter a short rationale before recording your decision.");
      return;
    }
    setErr(null);
    setMsg(null);
    try {
      await api.decideClaim(claimId, decision, note);
      setMsg(decision === "accept" ? "Claim accepted and entered warranty monitoring." : "Claim sent back to field team for reinspection.");
      await loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not record decision.");
    }
  };

  const handleAssign = async (issueId: string) => {
    const officerId = assignOfficer[issueId] || officers[0]?.id;
    if (!officerId) return;
    setErr(null);
    try {
      await api.assignIssue(issueId, officerId, "Assigned from department triage queue.");
      setMsg("Issue assigned and recorded in append-only timeline.");
      await loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not assign issue.");
    }
  };

  const handleScanEscalations = async () => {
    setErr(null);
    try {
      const stats = await api.scanEscalations();
      setMsg(`Scan complete: ${stats.escalations_created} new escalation(s), ${stats.warranty_closed} warranty closed.`);
      await loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Scan failed.");
    }
  };

  const handleSavePolicy = async (p: PolicyOut) => {
    setErr(null);
    try {
      await api.updatePolicy(p.id, {
        warranty_days: p.warranty_days,
        recurrence_radius_m: p.recurrence_radius_m,
        assign_deadline_h: p.assign_deadline_h,
        resolve_deadline_h: p.resolve_deadline_h,
        confirmation_window_days: p.confirmation_window_days,
        configured_est_cost_inr: p.configured_est_cost_inr,
        thresholds: p.thresholds,
      });
      setMsg(`Updated ${CATEGORY_LABELS[p.category] || p.category} policy.`);
      await loadAll();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to save policy.");
    }
  };

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading...</div>;
  if (user?.role !== "admin") {
    return (
      <div className="mx-auto max-w-md pf-card p-8 text-center space-y-3">
        <h1 className="text-lg font-bold">Admin access required</h1>
        <Link href="/login" className="pf-btn-primary">Sign in as Admin</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Department review console</h1>
          <p className="text-sm text-slate-600">
            AI triages, humans decide. Review flagged claims, assign work, and tune ward policies.
          </p>
        </div>
        <Link href="/dashboard" className="pf-btn-secondary text-xs">
          Open Department Dashboard →
        </Link>
      </div>

      {msg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" /> {msg}
        </div>
      )}
      {err && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800" role="alert">
          {err}
        </div>
      )}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2">
        {(
          [
            ["review", `Review Queue (${queue.length})`, ClipboardCheck],
            ["assign", `Triage & Assign (${unassigned.length})`, UserCheck],
            ["escalations", `Escalations (${escalations.length})`, AlertTriangle],
            ["policies", "Policy Settings", Settings2],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
              tab === id
                ? "bg-civic-700 text-white"
                : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" /> {label}
          </button>
        ))}
      </div>

      {/* Review Queue Tab */}
      {tab === "review" && (
        <div className="space-y-4">
          {queue.length === 0 ? (
            <div className="pf-card p-10 text-center text-sm text-slate-500">
              No flagged or disputed claims awaiting review.
            </div>
          ) : (
            queue.map((item) => (
              <div key={item.claim_id} className="pf-card p-5 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-slate-500">{item.reference_code}</span>
                      <VerdictBadge verdict={item.verdict} />
                      {item.has_dispute && (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                          Citizen disputed
                        </span>
                      )}
                      {item.has_open_appeal && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-800 ring-1 ring-indigo-200">
                          <Scale className="h-3 w-3" aria-hidden="true" /> Officer appealed
                        </span>
                      )}
                    </div>
                    <Link href={`/issues/${item.issue_id}`} className="text-base font-bold text-slate-900 hover:text-civic-700">
                      {item.title}
                    </Link>
                    <p className="text-xs text-slate-500">
                      {CATEGORY_LABELS[item.category]} · Officer: {item.officer_name} · Claimed {formatDate(item.claimed_at)}
                    </p>
                  </div>
                  <Link href={`/issues/${item.issue_id}`} className="pf-btn-secondary py-1.5 text-xs">
                    Full timeline
                  </Link>
                </div>

                <div className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-xs text-amber-950">
                  <strong>Flagged reasons:</strong> {item.reasons.join(" · ")}
                </div>

                <div className="grid gap-3 md:grid-cols-2">
                  {item.before_photo_url && (
                    <img src={item.before_photo_url} alt="Before" className="h-44 w-full rounded-lg border object-cover" />
                  )}
                  {item.after_photo_url && (
                    <img src={item.after_photo_url} alt="After claim" className="h-44 w-full rounded-lg border object-cover" />
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  {Object.values(item.signals)
                    .filter((s) => s.status !== "info" && s.status !== "pending")
                    .map((s) => (
                      <div key={s.name} className="inline-flex items-center gap-1.5 rounded border border-slate-200 bg-slate-50 px-2 py-1 text-[11px]">
                        <span className="font-mono text-slate-700">{s.name}</span>
                        <SignalBadge status={s.status} />
                      </div>
                    ))}
                </div>

                <div className="flex flex-col gap-2 border-t border-slate-100 pt-3 sm:flex-row">
                  <input
                    type="text"
                    className="pf-input text-xs flex-1"
                    placeholder="Record decision rationale (required, logged permanently)..."
                    value={decisionNotes[item.claim_id] || ""}
                    onChange={(e) => setDecisionNotes((prev) => ({ ...prev, [item.claim_id]: e.target.value }))}
                  />
                  <button
                    type="button"
                    onClick={() => handleDecision(item.claim_id, "accept")}
                    className="pf-btn-primary py-2 text-xs whitespace-nowrap"
                  >
                    Accept claim (start warranty)
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDecision(item.claim_id, "reject_reinspect")}
                    className="inline-flex items-center justify-center rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100 whitespace-nowrap"
                  >
                    Reject → Reinspect
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Triage & Assign Tab */}
      {tab === "assign" && (
        <div className="space-y-3">
          {unassigned.length === 0 ? (
            <div className="pf-card p-10 text-center text-sm text-slate-500">All issues are assigned.</div>
          ) : (
            unassigned.map((iss) => (
              <div key={iss.id} className="pf-card flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-500">{iss.reference_code}</span>
                    <StatusBadge status={iss.status} />
                    {iss.reopen_count > 0 && (
                      <span className="rounded-full bg-rose-50 px-2 py-0.5 text-[11px] font-semibold text-rose-800 ring-1 ring-rose-200">
                        Reopened ×{iss.reopen_count}
                      </span>
                    )}
                  </div>
                  <Link href={`/issues/${iss.id}`} className="text-sm font-semibold text-slate-900 hover:text-civic-700">
                    {iss.title}
                  </Link>
                  <div className="text-xs text-slate-500">{CATEGORY_LABELS[iss.category]} · Reported {formatDate(iss.first_reported_at)}</div>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    className="pf-input w-48 text-xs"
                    value={assignOfficer[iss.id] || officers[0]?.id || ""}
                    onChange={(e) => setAssignOfficer((prev) => ({ ...prev, [iss.id]: e.target.value }))}
                  >
                    {officers.map((o) => (
                      <option key={o.id} value={o.id}>{o.display_name}</option>
                    ))}
                  </select>
                  <button type="button" onClick={() => handleAssign(iss.id)} className="pf-btn-primary py-2 text-xs">
                    Assign
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      {/* Escalations Tab */}
      {tab === "escalations" && (
        <div className="space-y-3">
          <div className="flex justify-end">
            <button type="button" onClick={handleScanEscalations} className="pf-btn-secondary text-xs">
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> Run SLA escalation scan now
            </button>
          </div>
          {escalations.map((es) => (
            <div key={es.id} className="pf-card flex flex-wrap items-center justify-between gap-2 p-4">
              <div className="space-y-0.5">
                <div className="flex items-center gap-2">
                  <span className={`rounded px-2 py-0.5 text-[11px] font-semibold uppercase ${
                    es.level === "supervisor_alert" ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-900"
                  }`}>
                    {es.level.replace("_", " ")}
                  </span>
                  <span className="font-mono text-xs font-semibold text-slate-600">{es.reference_code}</span>
                </div>
                <p className="text-sm text-slate-800">{es.message}</p>
                <p className="text-[11px] text-slate-500">Fired {formatDate(es.fired_at)}</p>
              </div>
              <Link href={`/issues/${es.issue_id}`} className="pf-btn-secondary py-1.5 text-xs">
                Inspect
              </Link>
            </div>
          ))}
        </div>
      )}

      {/* Policy Settings Tab */}
      {tab === "policies" && (
        <div className="grid gap-4 md:grid-cols-3">
          {policies.map((p, idx) => (
            <div key={p.id} className="pf-card p-5 space-y-3">
              <h3 className="text-base font-bold text-slate-900">{CATEGORY_LABELS[p.category] || p.category}</h3>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <label className="space-y-1">
                  <span className="text-slate-500">Warranty (days)</span>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={p.warranty_days}
                    onChange={(e) => {
                      const next = [...policies];
                      next[idx] = { ...p, warranty_days: Number(e.target.value) };
                      setPolicies(next);
                    }}
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-slate-500">Recurrence radius (m)</span>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={p.recurrence_radius_m}
                    onChange={(e) => {
                      const next = [...policies];
                      next[idx] = { ...p, recurrence_radius_m: Number(e.target.value) };
                      setPolicies(next);
                    }}
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-slate-500">Assign SLA (hrs)</span>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={p.assign_deadline_h}
                    onChange={(e) => {
                      const next = [...policies];
                      next[idx] = { ...p, assign_deadline_h: Number(e.target.value) };
                      setPolicies(next);
                    }}
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-slate-500">Resolve SLA (hrs)</span>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={p.resolve_deadline_h}
                    onChange={(e) => {
                      const next = [...policies];
                      next[idx] = { ...p, resolve_deadline_h: Number(e.target.value) };
                      setPolicies(next);
                    }}
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-slate-500">Geofence (m)</span>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={p.thresholds.geofence_m ?? 30}
                    onChange={(e) => {
                      const next = [...policies];
                      next[idx] = { ...p, thresholds: { ...p.thresholds, geofence_m: Number(e.target.value) } };
                      setPolicies(next);
                    }}
                  />
                </label>
                <label className="space-y-1">
                  <span className="text-slate-500">Est. cost (INR)</span>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={p.configured_est_cost_inr}
                    onChange={(e) => {
                      const next = [...policies];
                      next[idx] = { ...p, configured_est_cost_inr: Number(e.target.value) };
                      setPolicies(next);
                    }}
                  />
                </label>
              </div>
              <button type="button" onClick={() => handleSavePolicy(p)} className="pf-btn-primary w-full py-2 text-xs">
                Save policy
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
