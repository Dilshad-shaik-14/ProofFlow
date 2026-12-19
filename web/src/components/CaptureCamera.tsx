"use client";

import { useEffect, useRef, useState } from "react";
import { Camera, CheckCircle2, RefreshCw, ShieldAlert, MapPin, UploadCloud } from "lucide-react";
import { api, CaptureTokenOut } from "@/api/client";

export interface CaptureResult {
  blob: Blob;
  previewUrl: string;
  captureToken: CaptureTokenOut | null;
  capturedAtDevice: string;
  latitude: number | null;
  longitude: number | null;
  source: "camera" | "dev_fallback";
}

interface CaptureCameraProps {
  purpose: "report" | "claim" | "confirm" | "dispute";
  issueId?: string;
  defaultLat?: number;
  defaultLon?: number;
  onCaptured: (result: CaptureResult) => void;
  label?: string;
}

export function CaptureCamera({
  purpose,
  issueId,
  defaultLat = 12.9716,
  defaultLon = 77.6412,
  onCaptured,
  label = "In-app evidence capture",
}: CaptureCameraProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  const [token, setToken] = useState<CaptureTokenOut | null>(null);
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [lat, setLat] = useState<number | null>(defaultLat);
  const [lon, setLon] = useState<number | null>(defaultLon);
  const [gpsStatus, setGpsStatus] = useState<string>("Using ward pin (click to refresh GPS)");
  const [galleryRejectedMsg, setGalleryRejectedMsg] = useState(false);
  const [issuingToken, setIssuingToken] = useState(false);

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  };

  useEffect(() => {
    return () => stopCamera();
  }, []);

  const requestGps = () => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGpsStatus("Geolocation unavailable; using manual ward pin.");
      return;
    }
    setGpsStatus("Acquiring GPS fix...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLat(Number(pos.coords.latitude.toFixed(6)));
        setLon(Number(pos.coords.longitude.toFixed(6)));
        setGpsStatus(`GPS locked (±${Math.round(pos.coords.accuracy)} m)`);
      },
      () => {
        setGpsStatus("GPS permission denied or unavailable; kept current coordinates.");
      },
      { enableHighAccuracy: true, timeout: 6000 }
    );
  };

  const ensureCaptureToken = async (): Promise<CaptureTokenOut | null> => {
    if (token && new Date(token.expires_at).getTime() > Date.now() + 15000) return token;
    if (typeof navigator !== "undefined" && !navigator.onLine) return null;
    setIssuingToken(true);
    try {
      const issued = await api.issueCaptureToken(purpose, issueId);
      setToken(issued);
      return issued;
    } catch {
      return null;
    } finally {
      setIssuingToken(false);
    }
  };

  const startLiveCamera = async () => {
    setCameraError(null);
    setGalleryRejectedMsg(false);
    await ensureCaptureToken();
    requestGps();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setCameraError("Browser camera API unavailable on this device. Use the field-simulation button below for testing.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraActive(true);
    } catch {
      setCameraError("Could not access camera (no permission or no webcam attached). Use the dev capture fallback below to test provenance flow.");
    }
  };

  const snapFromVideo = async () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    const canvas = document.createElement("canvas");
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 480;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    const activeToken = await ensureCaptureToken();
    const capturedAt = new Date().toISOString();
    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const url = URL.createObjectURL(blob);
        setPreviewUrl(url);
        stopCamera();
        onCaptured({
          blob,
          previewUrl: url,
          captureToken: activeToken,
          capturedAtDevice: capturedAt,
          latitude: lat,
          longitude: lon,
          source: "camera",
        });
      },
      "image/jpeg",
      0.88
    );
  };

  const captureDevFallback = async () => {
    setGalleryRejectedMsg(false);
    const activeToken = await ensureCaptureToken();
    const capturedAt = new Date().toISOString();
    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 420;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const seed = Math.floor(Math.random() * 100);
    ctx.fillStyle = "#E2E8F0";
    ctx.fillRect(0, 0, 640, 150);
    ctx.fillStyle = "#475569";
    ctx.fillRect(0, 150, 640, 270);
    ctx.fillStyle = "#94A3B8";
    ctx.fillRect(0, 144, 640, 10);
    // Distinct road mark per capture so repeated test submissions have distinct pHashes
    ctx.fillStyle = purpose === "claim" ? "#334155" : "#1E293B";
    ctx.beginPath();
    ctx.ellipse(220 + seed * 2, 275 + (seed % 40), 115, 58, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = "#0F766E";
    ctx.fillRect(16, 16, 470, 38);
    ctx.fillStyle = "#FFFFFF";
    ctx.font = "bold 14px sans-serif";
    ctx.fillText(`ProofFlow In-App Capture (${purpose}) · ${new Date().toLocaleTimeString()}`, 28, 40);
    ctx.fillStyle = "#0F172A";
    ctx.fillRect(16, 372, 340, 32);
    ctx.fillStyle = "#E2E8F0";
    ctx.font = "12px monospace";
    ctx.fillText(`GPS: ${lat?.toFixed(5) ?? "none"}, ${lon?.toFixed(5) ?? "none"}`, 28, 392);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        const url = URL.createObjectURL(blob);
        setPreviewUrl(url);
        onCaptured({
          blob,
          previewUrl: url,
          captureToken: activeToken,
          capturedAtDevice: capturedAt,
          latitude: lat,
          longitude: lon,
          source: "dev_fallback",
        });
      },
      "image/jpeg",
      0.88
    );
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">{label}</h3>
          <p className="text-xs text-slate-600">
            Live capture with a server-issued, single-use token (10 min expiry). Gallery uploads are rejected.
          </p>
        </div>
        {token && (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-800 ring-1 ring-emerald-200">
            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Capture token ready
          </span>
        )}
      </div>

      {previewUrl ? (
        <div className="space-y-3">
          <img
            src={previewUrl}
            alt="Captured civic evidence preview"
            className="h-56 w-full rounded-lg border border-slate-200 object-cover"
          />
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1 font-mono">
              <MapPin className="h-3.5 w-3.5 text-civic-700" aria-hidden="true" />
              {lat !== null && lon !== null ? `${lat.toFixed(5)}, ${lon.toFixed(5)}` : "No GPS fix"}
            </span>
            <button
              type="button"
              onClick={() => {
                setPreviewUrl(null);
                startLiveCamera();
              }}
              className="pf-btn-secondary px-3 py-1.5 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" /> Retake photo
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {cameraActive && (
            <div className="relative overflow-hidden rounded-lg bg-slate-900">
              <video ref={videoRef} playsInline muted className="h-56 w-full object-cover" />
              <div className="absolute bottom-3 left-0 right-0 flex justify-center">
                <button type="button" onClick={snapFromVideo} className="pf-btn-primary shadow-lg">
                  <Camera className="h-4 w-4" aria-hidden="true" /> Capture photo now
                </button>
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={startLiveCamera}
              disabled={issuingToken}
              className="pf-btn-primary text-xs"
              aria-label="Open in-app camera"
            >
              <Camera className="h-4 w-4" aria-hidden="true" />
              {cameraActive ? "Camera active" : issuingToken ? "Issuing token..." : "Open in-app camera"}
            </button>

            <button
              type="button"
              onClick={captureDevFallback}
              disabled={issuingToken}
              className="pf-btn-secondary text-xs"
              title="Use when running on a desktop/CI browser without a webcam"
            >
              Simulated camera snap (no webcam)
            </button>

            <button
              type="button"
              onClick={() => setGalleryRejectedMsg(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-slate-300 px-3 py-2 text-xs text-slate-500 hover:border-rose-300 hover:text-rose-700"
            >
              <UploadCloud className="h-3.5 w-3.5" aria-hidden="true" /> Upload from gallery
            </button>
          </div>

          {galleryRejectedMsg && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-xs text-rose-800" role="alert">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                <strong>Gallery uploads are disabled (Decision D8).</strong> ProofFlow relies on capture provenance
                (in-app camera + server-issued expiring token + time/location checks) rather than guessing whether an
                uploaded file was edited.
              </span>
            </div>
          )}

          {cameraError && (
            <p className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">{cameraError}</p>
          )}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200/80 pt-3 text-xs text-slate-600">
        <div className="flex items-center gap-2">
          <MapPin className="h-3.5 w-3.5 text-civic-700" aria-hidden="true" />
          <span>{gpsStatus}</span>
        </div>
        <button type="button" onClick={requestGps} className="font-medium text-civic-700 hover:underline">
          Refresh GPS
        </button>
      </div>
    </div>
  );
}
