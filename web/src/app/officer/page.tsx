"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Play, Send, Wrench } from "lucide-react";
import { api, IssueSummaryOut } from "@/api/client";
import { useAuth } from "@/components/AuthContext";
import { CaptureCamera, CaptureResult } from "@/components/CaptureCamera";
import { StatusBadge, VerdictBadge } from "@/components/StatusBadge";
import { CATEGORY_LABELS, formatINR, formatShortDate } from "@/lib/format";

export default function OfficerPage() {
  const { user, loading } = useAuth();
  const [issues, setIssues] = useState<IssueSummaryOut[]>([]);
  const [selected, setSelected] = useState<IssueSummaryOut | null>(null);
  const [capture, setCapture] = useState<CaptureResult | null>(null);
  const [note, setNote] = useState("");
  const [estCost, setEstCost] = useState<string>("");
  const [costSource, setCostSource] = useState<"configured" | "authority_reported">("configured");
  const [claimLat, setClaimLat] = useState<number>(12.9716);
  const [claimLon, setClaimLon] = useState<number>(77.6412);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const loadWork = useCallback(async () => {
    try {
      const list = await api.listIssues();
      setIssues(list);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    if (user && (user.role === "officer" || user.role === "admin")) {
      loadWork();
    }
  }, [user, loadWork]);

  const openClaimForm = (iss: IssueSummaryOut) => {
    setSelected(iss);
    setCapture(null);
    setNote("");
    setEstCost(String(iss.est_cost || ""));
    setClaimLat(iss.latitude);
    setClaimLon(iss.longitude);
    setMsg(null);
    setErr(null);
  };

  const handleStartWork = async (iss: IssueSummaryOut) => {
    setBusy(true);
    setErr(null);
    try {
      await api.startWork(iss.id, "Field crew dispatched to site.");
      setMsg(`Started work on ${iss.reference_code}.`);
      await loadWork();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not start work.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitClaim = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !capture) {
      setErr("Capture an in-app after-photo before submitting the repair claim.");
      return;
    }
    setBusy(true);
    setErr(null);
    setMsg(null);
    try {
      const asset = await api.uploadPhoto(capture.blob, "repair_after.jpg", "claim", selected.id);
      const updated = await api.submitClaim(selected.id, {
        photo_asset_id: asset.id,
        capture_token: capture.captureToken?.token,
        latitude: claimLat,
        longitude: claimLon,
        captured_at_device: capture.capturedAtDevice,
        note: note || "Repair completed and photographed on site.",
        est_cost: estCost ? Number(estCost) : undefined,
        cost_source: costSource,
      });
      const ver = updated.claims[0]?.latest_verification;
      setMsg(
        `Claim submitted for ${selected.reference_code}. Trust Engine verdict: ${ver?.verdict.toUpperCase() || "PENDING"}.`
      );
      setSelected(null);
      await loadWork();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Failed to submit claim.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading...</div>;
  if (!user || (user.role !== "officer" && user.role !== "admin")) {
    return (
      <div className="mx-auto max-w-md pf-card p-8 text-center space-y-3">
        <h1 className="text-lg font-bold">Officer sign-in required</h1>
        <Link href="/login" className="pf-btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Assigned field work</h1>
        <p className="text-sm text-slate-600">
          Department-scoped queue for <strong>{user.department_name || "your department"}</strong>.
          Upload repair evidence through the in-app camera capture flow.
        </p>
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

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3 space-y-3">
          {issues.map((iss) => (
            <div key={iss.id} className="pf-card p-4 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-semibold text-slate-500">{iss.reference_code}</span>
                    <StatusBadge status={iss.status} />
                    {iss.latest_verdict && (
                      <VerdictBadge verdict={iss.latest_verdict} subtype={iss.latest_verified_subtype} />
                    )}
                  </div>
                  <Link href={`/issues/${iss.id}`} className="block text-base font-semibold text-slate-900 hover:text-civic-700">
                    {iss.title}
                  </Link>
                  <div className="text-xs text-slate-500">
                    {CATEGORY_LABELS[iss.category]} · {formatShortDate(iss.first_reported_at)} · Est. {formatINR(iss.est_cost)}
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {iss.status === "assigned" && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleStartWork(iss)}
                    className="pf-btn-secondary py-1.5 text-xs"
                  >
                    <Play className="h-3.5 w-3.5" aria-hidden="true" /> Start work
                  </button>
                )}
                {(iss.status === "assigned" || iss.status === "in_progress") && (
                  <button
                    type="button"
                    onClick={() => openClaimForm(iss)}
                    className="pf-btn-primary py-1.5 text-xs"
                  >
                    <Wrench className="h-3.5 w-3.5" aria-hidden="true" /> Submit repair claim
                  </button>
                )}
                <Link href={`/issues/${iss.id}`} className="pf-btn-secondary py-1.5 text-xs">
                  View timeline
                </Link>
              </div>
            </div>
          ))}
        </div>

        <div className="lg:col-span-2">
          {selected ? (
            <form onSubmit={handleSubmitClaim} className="pf-card sticky top-20 p-5 space-y-4">
              <div>
                <div className="font-mono text-xs font-semibold text-civic-700">{selected.reference_code}</div>
                <h2 className="text-base font-bold text-slate-900">Submit repair claim</h2>
                <p className="text-xs text-slate-500">{selected.title}</p>
              </div>

              <CaptureCamera
                purpose="claim"
                issueId={selected.id}
                defaultLat={selected.latitude}
                defaultLon={selected.longitude}
                onCaptured={(res) => {
                  setCapture(res);
                  if (res.latitude !== null) setClaimLat(res.latitude);
                  if (res.longitude !== null) setClaimLon(res.longitude);
                }}
                label="After-photo evidence (capture token)"
              />

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-600">Claim Lat</label>
                  <input
                    type="number"
                    step="0.00001"
                    className="pf-input font-mono text-xs"
                    value={claimLat}
                    onChange={(e) => setClaimLat(Number(e.target.value))}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-600">Claim Lon</label>
                  <input
                    type="number"
                    step="0.00001"
                    className="pf-input font-mono text-xs"
                    value={claimLon}
                    onChange={(e) => setClaimLon(Number(e.target.value))}
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-600">Estimated cost (INR)</label>
                  <input
                    type="number"
                    className="pf-input text-xs"
                    value={estCost}
                    onChange={(e) => setEstCost(e.target.value)}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-600">Cost source</label>
                  <select
                    className="pf-input text-xs"
                    value={costSource}
                    onChange={(e) => setCostSource(e.target.value as "configured" | "authority_reported")}
                  >
                    <option value="configured">Configured estimate</option>
                    <option value="authority_reported">Authority reported</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-600">Work summary</label>
                <textarea
                  className="pf-input min-h-[68px] text-xs"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Describe materials used and repair completed..."
                />
              </div>

              <div className="flex gap-2">
                <button type="submit" disabled={busy || !capture} className="pf-btn-primary flex-1 text-xs">
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                  {busy ? "Evaluating..." : "Submit claim"}
                </button>
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="pf-btn-secondary text-xs"
                >
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <div className="pf-card p-6 text-center text-xs text-slate-500">
              Select an <strong>Assigned</strong> or <strong>In progress</strong> issue to capture an
              after-photo and trigger Trust Engine evaluation.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
