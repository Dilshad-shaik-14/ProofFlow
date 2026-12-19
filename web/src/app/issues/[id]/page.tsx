"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Info,
  MapPin,
  RefreshCcw,
  Scale,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
} from "lucide-react";
import { api, IssueDetailOut } from "@/api/client";
import { useAuth } from "@/components/AuthContext";
import { CaptureCamera, CaptureResult } from "@/components/CaptureCamera";
import { SignalBadge, StatusBadge, VerdictBadge } from "@/components/StatusBadge";
import {
  CATEGORY_LABELS,
  daysRemaining,
  EVENT_LABELS,
  formatDate,
  formatINR,
} from "@/lib/format";

export default function IssueDetailPage() {
  const params = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const [issue, setIssue] = useState<IssueDetailOut | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Confirm/dispute state
  const [confNote, setConfNote] = useState("");
  const [confCapture, setConfCapture] = useState<CaptureResult | null>(null);
  const [confBusy, setConfBusy] = useState(false);

  // Officer appeal state
  const [appealReason, setAppealReason] = useState("");
  const [appealBusy, setAppealBusy] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const loadIssue = useCallback(async () => {
    if (!params?.id) return;
    try {
      setIssue(await api.getIssue(params.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load issue.");
    } finally {
      setLoading(false);
    }
  }, [params?.id]);

  useEffect(() => {
    loadIssue();
  }, [loadIssue]);

  const handleConfirm = async (kind: "confirm" | "dispute" | "community_confirm") => {
    if (!issue) return;
    setConfBusy(true);
    setActionMsg(null);
    setError(null);
    try {
      let photoAssetId: string | undefined;
      if (confCapture) {
        const asset = await api.uploadPhoto(confCapture.blob, `${kind}.jpg`, kind === "dispute" ? "dispute" : "confirm", issue.id);
        photoAssetId = asset.id;
      }
      const updated = await api.confirmOrDispute(issue.id, {
        kind,
        note: confNote || (kind === "confirm" ? "Confirmed fixed." : "Disputed: issue not resolved."),
        photo_asset_id: photoAssetId,
        capture_token: confCapture?.captureToken?.token,
      });
      setIssue(updated);
      setConfNote("");
      setConfCapture(null);
      setActionMsg(
        kind === "dispute"
          ? "Dispute submitted. Claim has been routed to the admin review queue."
          : kind === "community_confirm"
          ? "Supporting community confirmation recorded."
          : "Repair confirmed. Warranty monitoring is now active."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record response.");
    } finally {
      setConfBusy(false);
    }
  };

  const handleAppeal = async (claimId: string) => {
    if (!issue || !appealReason.trim()) return;
    setAppealBusy(true);
    setError(null);
    try {
      const updated = await api.submitAppeal(issue.id, claimId, appealReason.trim());
      setIssue(updated);
      setAppealReason("");
      setActionMsg("Appeal submitted and attached to the admin review queue.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit appeal.");
    } finally {
      setAppealBusy(false);
    }
  };

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading evidence timeline...</div>;
  if (!issue) {
    return (
      <div className="mx-auto max-w-lg pf-card p-8 text-center space-y-3">
        <p className="text-sm text-rose-700">{error || "Issue not found (sign in required)."}</p>
        <Link href="/login" className="pf-btn-primary">Sign in</Link>
      </div>
    );
  }

  const latestClaim = issue.claims[0] || null;
  const latestVer = latestClaim?.latest_verification || null;
  const wDays = daysRemaining(issue.warranty_until);
  const reopenedBanner = searchParams.get("reopened") === "1";

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          href={user?.role === "admin" ? "/admin" : user?.role === "officer" ? "/officer" : "/my-issues"}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Back to list
        </Link>
        <span className="font-mono text-xs text-slate-500">
          {issue.reference_code} · {CATEGORY_LABELS[issue.category] || issue.category}
        </span>
      </div>

      {reopenedBanner && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <RefreshCcw className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <div>
            <strong>Matched an existing defect within the warranty window!</strong> Instead of creating a
            duplicate ticket, ProofFlow reopened <strong>{issue.reference_code}</strong> (reopen #{issue.reopen_count})
            and preserved all prior repair records.
          </div>
        </div>
      )}

      {actionMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" /> {actionMsg}
        </div>
      )}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800" role="alert">
          {error}
        </div>
      )}

      {/* Header card */}
      <section className="pf-card p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-bold text-slate-500">{issue.reference_code}</span>
              <StatusBadge status={issue.status} />
              {latestVer && <VerdictBadge verdict={latestVer.verdict} subtype={latestVer.verified_subtype} />}
              {issue.reopen_count > 0 && (
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-800 ring-1 ring-rose-200">
                  <RefreshCcw className="h-3 w-3" aria-hidden="true" /> Recurrence ×{issue.reopen_count}
                </span>
              )}
              {issue.is_overdue && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
                  <AlertTriangle className="h-3 w-3" aria-hidden="true" /> Overdue SLA
                </span>
              )}
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{issue.title}</h1>
            <p className="text-sm text-slate-600">{issue.description || "No additional description provided."}</p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-right">
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
              Estimated cost ({issue.cost_source.replace("_", " ")})
            </div>
            <div className="text-lg font-bold text-slate-900">{formatINR(issue.est_cost)}</div>
            <div className="text-[10px] text-slate-500">Estimate only, not audited spending</div>
          </div>
        </div>

        <div className="grid gap-3 border-t border-slate-100 pt-4 text-xs text-slate-600 sm:grid-cols-4">
          <div className="flex items-center gap-1.5">
            <MapPin className="h-3.5 w-3.5 text-civic-700" aria-hidden="true" />
            <span className="font-mono">{issue.latitude.toFixed(5)}, {issue.longitude.toFixed(5)}</span>
          </div>
          <div>
            <span className="text-slate-400">Ward:</span> {issue.ward_name}
          </div>
          <div>
            <span className="text-slate-400">Department:</span> {issue.department_name}
          </div>
          <div>
            <span className="text-slate-400">Warranty:</span>{" "}
            {issue.status === "monitoring" && wDays !== null ? (
              <strong className="text-teal-700">{wDays} days remaining</strong>
            ) : issue.status === "closed" ? (
              <strong className="text-emerald-700">Window passed</strong>
            ) : (
              "—"
            )}
          </div>
        </div>
      </section>

      {/* Before / After Evidence Comparison */}
      <section className="grid gap-4 md:grid-cols-2">
        <div className="pf-card overflow-hidden">
          <div className="border-b border-slate-100 px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Before photo (initial citizen report)
          </div>
          {issue.before_photo_url ? (
            <img src={issue.before_photo_url} alt="Before repair evidence" className="h-64 w-full object-cover" />
          ) : (
            <div className="flex h-64 items-center justify-center bg-slate-50 text-xs text-slate-400">
              No report photo attached
            </div>
          )}
        </div>
        <div className="pf-card overflow-hidden">
          <div className="border-b border-slate-100 px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
            After photo (latest repair claim)
          </div>
          {issue.after_photo_url ? (
            <img src={issue.after_photo_url} alt="After repair claim evidence" className="h-64 w-full object-cover" />
          ) : (
            <div className="flex h-64 items-center justify-center bg-slate-50 text-xs text-slate-400">
              Awaiting field officer repair claim photo
            </div>
          )}
        </div>
      </section>

      {/* Trust Engine Verdict & Signals Breakdown */}
      {latestClaim && latestVer && (
        <section className="pf-card p-6 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-civic-700" aria-hidden="true" />
                <h2 className="text-lg font-bold text-slate-900">Trust Engine evaluation</h2>
                <VerdictBadge verdict={latestVer.verdict} subtype={latestVer.verified_subtype} />
              </div>
              <p className="text-xs text-slate-500">
                Decided by <strong>{latestVer.decided_by}</strong> · Code version{" "}
                <span className="font-mono">{latestVer.code_version}</span> · {formatDate(latestVer.decided_at)}
              </p>
            </div>
          </div>

          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            <strong>Reasons:</strong> {latestVer.reasons.join(" · ")}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wider text-slate-500">
                  <th className="py-2 pr-3">Signal</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Finding</th>
                  <th className="py-2 pr-3">Threshold</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {Object.values(latestVer.signals).map((sig) => (
                  <tr key={sig.name}>
                    <td className="py-2.5 pr-3 font-mono font-medium text-slate-800 whitespace-nowrap">
                      {sig.name}
                    </td>
                    <td className="py-2.5 pr-3">
                      <SignalBadge status={sig.status} />
                    </td>
                    <td className="py-2.5 pr-3 text-slate-700">{sig.summary}</td>
                    <td className="py-2.5 pr-3 font-mono text-[11px] text-slate-500 whitespace-nowrap">
                      {String(sig.threshold ?? "—")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-start gap-2 rounded-lg bg-slate-50 p-3 text-[11px] text-slate-600">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" aria-hidden="true" />
            <span>{issue.disclaimer}</span>
          </div>
        </section>
      )}

      {/* Citizen Confirm / Dispute Panel (F5) */}
      {latestClaim && user?.role === "citizen" && (
        <section className="pf-card p-6 space-y-4">
          <h2 className="text-base font-bold text-slate-900">Confirm or dispute this repair</h2>
          <p className="text-xs text-slate-600">
            A dispute routes the claim straight to the department admin review queue with your note and
            optional live proof photo.
          </p>
          <CaptureCamera
            purpose="dispute"
            issueId={issue.id}
            defaultLat={issue.latitude}
            defaultLon={issue.longitude}
            onCaptured={setConfCapture}
            label="Optional: capture proof photo for confirmation or dispute"
          />
          <textarea
            className="pf-input min-h-[70px]"
            placeholder="Describe whether the defect is properly resolved or still persists..."
            value={confNote}
            onChange={(e) => setConfNote(e.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={confBusy}
              onClick={() => handleConfirm("confirm")}
              className="pf-btn-primary text-xs"
            >
              <ThumbsUp className="h-4 w-4" aria-hidden="true" /> Confirm repair fixed
            </button>
            <button
              type="button"
              disabled={confBusy}
              onClick={() => handleConfirm("dispute")}
              className="inline-flex items-center gap-2 rounded-lg border border-rose-300 bg-rose-50 px-4 py-2 text-xs font-semibold text-rose-800 hover:bg-rose-100"
            >
              <ThumbsDown className="h-4 w-4" aria-hidden="true" /> Dispute repair
            </button>
            <button
              type="button"
              disabled={confBusy}
              onClick={() => handleConfirm("community_confirm")}
              className="pf-btn-secondary text-xs"
            >
              Community confirm (supporting only)
            </button>
          </div>
        </section>
      )}

      {/* Officer Appeal Panel (from Gaps checklist) */}
      {latestClaim &&
        user?.role === "officer" &&
        latestVer &&
        (latestVer.verdict === "suspicious" || latestVer.verdict === "needs_review") && (
          <section className="pf-card p-6 space-y-3">
            <div className="flex items-center gap-2">
              <Scale className="h-5 w-5 text-amber-700" aria-hidden="true" />
              <h2 className="text-base font-bold text-slate-900">Appeal flagged verdict</h2>
            </div>
            <p className="text-xs text-slate-600">
              If GPS drifted under tree cover or a technical signal mis-fired, record an appeal explanation for
              the department admin reviewing this claim.
            </p>
            <textarea
              className="pf-input min-h-[70px]"
              placeholder="Explain why this evidence is consistent with the completed repair..."
              value={appealReason}
              onChange={(e) => setAppealReason(e.target.value)}
            />
            <button
              type="button"
              disabled={appealBusy || appealReason.trim().length < 8}
              onClick={() => handleAppeal(latestClaim.id)}
              className="pf-btn-secondary text-xs"
            >
              {appealBusy ? "Submitting appeal..." : "Submit appeal to admin"}
            </button>
          </section>
        )}

      {/* Append-only Evidence Timeline (F7, D13) */}
      <section className="pf-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-900">Evidence timeline (append-only)</h2>
            <p className="text-xs text-slate-500">
              Every state transition is written atomically in the same database transaction. Rows cannot be
              edited or deleted.
            </p>
          </div>
          <span className="font-mono text-xs text-slate-400">{issue.events.length} events</span>
        </div>

        <ol className="relative space-y-4 border-l border-slate-200 pl-6">
          {issue.events.map((ev) => (
            <li key={ev.id} className="relative">
              <span className="absolute -left-[29px] top-1 flex h-3.5 w-3.5 items-center justify-center rounded-full border-2 border-white bg-civic-700 ring-2 ring-civic-100" />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-sm font-semibold text-slate-900">
                  {EVENT_LABELS[ev.type] || ev.type}
                </div>
                <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-500">
                  <Clock className="h-3 w-3" aria-hidden="true" /> {formatDate(ev.created_at)}
                </span>
              </div>
              <div className="mt-0.5 text-xs text-slate-600">
                Actor: <strong>{ev.actor_name}</strong> ({ev.actor_role})
                {ev.from_status && ev.to_status && (
                  <span className="ml-2 font-mono text-[11px] text-slate-500">
                    {ev.from_status} → {ev.to_status}
                  </span>
                )}
              </div>
              {Object.keys(ev.payload || {}).length > 0 && (
                <div className="mt-1.5 rounded bg-slate-50 px-2.5 py-1.5 font-mono text-[11px] text-slate-600 overflow-x-auto">
                  {JSON.stringify(ev.payload)}
                </div>
              )}
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}
