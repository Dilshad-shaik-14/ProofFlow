"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, CloudOff, RefreshCw, Send } from "lucide-react";
import { api } from "@/api/client";
import { useAuth } from "@/components/AuthContext";
import { CaptureCamera, CaptureResult } from "@/components/CaptureCamera";
import {
  dataUrlToBlob,
  enqueueOfflineReport,
  listOfflineReports,
  QueuedReport,
  removeOfflineReport,
} from "@/lib/offlineQueue";

export default function ReportPage() {
  const router = useRouter();
  const { user, loading } = useAuth();

  const [category, setCategory] = useState<"pothole" | "drain_blockage" | "streetlight">("pothole");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [lat, setLat] = useState(12.97165);
  const [lon, setLon] = useState(77.64125);
  const [capture, setCapture] = useState<CaptureResult | null>(null);
  const [consent, setConsent] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [queued, setQueued] = useState<QueuedReport[]>([]);
  const [syncMsg, setSyncMsg] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    try {
      setQueued(await listOfflineReports());
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const handleCaptured = (res: CaptureResult) => {
    setCapture(res);
    if (res.latitude !== null) setLat(res.latitude);
    if (res.longitude !== null) setLon(res.longitude);
  };

  const syncOfflineQueue = async () => {
    setSyncMsg(null);
    let synced = 0;
    for (const item of queued) {
      try {
        let photoAssetId: string | undefined;
        if (item.photo_data_url) {
          const blob = dataUrlToBlob(item.photo_data_url);
          const asset = await api.uploadPhoto(blob, "offline_report.jpg", "report");
          photoAssetId = asset.id;
        }
        await api.createIssue({
          category: item.category,
          title: item.title,
          description: item.description,
          latitude: item.latitude,
          longitude: item.longitude,
          photo_asset_id: photoAssetId,
          capture_token: item.capture_token,
          captured_at_device: item.captured_at_device,
          submitted_offline: true,
          consent_accepted: true,
        });
        await removeOfflineReport(item.id);
        synced += 1;
      } catch {
        break;
      }
    }
    await loadQueue();
    setSyncMsg(synced > 0 ? `Synced ${synced} queued report(s).` : "Unable to sync right now.");
  };

  const blobToDataUrl = (blob: Blob): Promise<string> =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(blob);
    });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!title.trim()) {
      setError("Please add a short title describing the defect.");
      return;
    }
    if (!consent) {
      setError("Please accept the privacy notice before submitting.");
      return;
    }

    setBusy(true);
    try {
      // Queue locally if browser is offline (F1 requirement)
      if (typeof navigator !== "undefined" && !navigator.onLine) {
        const item: QueuedReport = {
          id: crypto.randomUUID(),
          category,
          title: title.trim(),
          description: description.trim(),
          latitude: lat,
          longitude: lon,
          captured_at_device: capture?.capturedAtDevice || new Date().toISOString(),
          photo_data_url: capture ? await blobToDataUrl(capture.blob) : undefined,
          capture_token: capture?.captureToken?.token,
          queued_at: new Date().toISOString(),
        };
        await enqueueOfflineReport(item);
        await loadQueue();
        setSyncMsg("You are offline. Report saved to local queue and ready to sync when online.");
        setTitle("");
        setDescription("");
        setCapture(null);
        return;
      }

      let photoAssetId: string | undefined;
      if (capture) {
        const asset = await api.uploadPhoto(capture.blob, "report_capture.jpg", "report");
        photoAssetId = asset.id;
      }

      const result = await api.createIssue({
        category,
        title: title.trim(),
        description: description.trim(),
        latitude: Number(lat),
        longitude: Number(lon),
        photo_asset_id: photoAssetId,
        capture_token: capture?.captureToken?.token,
        captured_at_device: capture?.capturedAtDevice,
        submitted_offline: false,
        consent_accepted: consent,
      });

      const query = result.recurrence_reopened ? "?reopened=1" : "";
      router.push(`/issues/${result.issue.id}${query}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading...</div>;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-lg pf-card p-8 text-center space-y-4">
        <h1 className="text-xl font-bold text-slate-900">Sign in to report an issue</h1>
        <p className="text-sm text-slate-600">
          Every citizen report uses a verified phone OTP so ProofFlow can issue a single-use capture token
          and notify you when the repair needs confirmation.
        </p>
        <Link href="/login" className="pf-btn-primary">
          Sign in with Phone OTP
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Report a civic defect</h1>
        <p className="mt-1 text-sm text-slate-600">
          Capture live proof on site. Reports near a recently repaired defect (within 25 m) automatically
          reopen the original issue inside its warranty window.
        </p>
      </div>

      {queued.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <CloudOff className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              <strong>{queued.length} report(s)</strong> queued offline on this device.
            </span>
          </div>
          <button type="button" onClick={syncOfflineQueue} className="pf-btn-secondary py-1.5 text-xs">
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> Sync now
          </button>
        </div>
      )}

      {syncMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" /> {syncMsg}
        </div>
      )}

      <form onSubmit={handleSubmit} className="pf-card space-y-5 p-6">
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800" role="alert">
            {error}
          </div>
        )}

        <div>
          <span className="mb-2 block text-xs font-semibold uppercase tracking-wider text-slate-500">
            Category
          </span>
          <div className="grid grid-cols-3 gap-2">
            {(
              [
                ["pothole", "Pothole"],
                ["drain_blockage", "Drain blockage"],
                ["streetlight", "Streetlight"],
              ] as const
            ).map(([val, lbl]) => (
              <button
                key={val}
                type="button"
                onClick={() => setCategory(val)}
                className={`rounded-lg border px-3 py-2.5 text-xs font-semibold transition ${
                  category === val
                    ? "border-civic-700 bg-civic-50 text-civic-800"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>

        <CaptureCamera
          purpose="report"
          defaultLat={lat}
          defaultLon={lon}
          onCaptured={handleCaptured}
          label="1. Capture photo proof (in-app camera)"
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="lat" className="mb-1 block text-xs font-medium text-slate-700">
              Latitude (WGS 84)
            </label>
            <input
              id="lat"
              type="number"
              step="0.00001"
              className="pf-input font-mono text-xs"
              value={lat}
              onChange={(e) => setLat(Number(e.target.value))}
              required
            />
          </div>
          <div>
            <label htmlFor="lon" className="mb-1 block text-xs font-medium text-slate-700">
              Longitude (WGS 84)
            </label>
            <input
              id="lon"
              type="number"
              step="0.00001"
              className="pf-input font-mono text-xs"
              value={lon}
              onChange={(e) => setLon(Number(e.target.value))}
              required
            />
          </div>
        </div>

        <div>
          <label htmlFor="issue-title" className="mb-1 block text-xs font-medium text-slate-700">
            Short title
          </label>
          <input
            id="issue-title"
            type="text"
            className="pf-input"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Deep pothole near 12th Main bus bay"
            minLength={4}
            required
          />
        </div>

        <div>
          <label htmlFor="issue-desc" className="mb-1 block text-xs font-medium text-slate-700">
            Location details / hazard note
          </label>
          <textarea
            id="issue-desc"
            className="pf-input min-h-[84px]"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Landmark, lane affected, or whether this is a recurring defect."
          />
        </div>

        <label className="flex items-start gap-2 text-xs text-slate-600">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="mt-0.5 rounded border-slate-300 text-civic-700 focus:ring-civic-700"
          />
          <span>
            DPDP Act notice: this photo is used strictly to verify civic repairs. Avoid capturing private
            personal documents; EXIF GPS is stripped from display copies.
          </span>
        </label>

        <button type="submit" disabled={busy} className="pf-btn-primary w-full py-3">
          <Send className="h-4 w-4" aria-hidden="true" />
          {busy ? "Submitting report..." : "Submit verified report"}
        </button>
      </form>
    </div>
  );
}
