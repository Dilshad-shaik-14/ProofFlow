"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Phone, Mail, ShieldCheck, KeyRound, CheckCircle2 } from "lucide-react";
import { api } from "@/api/client";
import { useAuth } from "@/components/AuthContext";

export default function LoginPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [tab, setTab] = useState<"citizen" | "staff">("citizen");

  // Citizen OTP state
  const [phone, setPhone] = useState("9876543210");
  const [displayName, setDisplayName] = useState("Asha Rao");
  const [consent, setConsent] = useState(true);
  const [otpSent, setOtpSent] = useState(false);
  const [devOtpHint, setDevOtpHint] = useState<string | null>(null);
  const [otpCode, setOtpCode] = useState("");

  // Staff login state
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const resp = await api.requestOtp(phone, consent);
      setOtpSent(true);
      setDevOtpHint(resp.dev_otp_hint);
      if (resp.dev_otp_hint) setOtpCode(resp.dev_otp_hint);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not request OTP.");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const session = await api.verifyOtp(phone, otpCode, displayName);
      setUser(session.user);
      router.push("/my-issues");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid OTP.");
    } finally {
      setBusy(false);
    }
  };

  const handleStaffLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const session = await api.staffLogin(email, password);
      setUser(session.user);
      router.push(session.user.role === "admin" ? "/admin" : "/officer");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Invalid credentials.");
    } finally {
      setBusy(false);
    }
  };

  const fillDemoStaff = (demoEmail: string, demoPass: string) => {
    setTab("staff");
    setEmail(demoEmail);
    setPassword(demoPass);
    setError(null);
  };

  return (
    <div className="mx-auto max-w-md space-y-5">
      <div className="text-center space-y-1.5">
        <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl bg-civic-700 text-white">
          <ShieldCheck className="h-6 w-6" aria-hidden="true" />
        </span>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Sign in to ProofFlow</h1>
        <p className="text-xs text-slate-600">
          Passwordless Phone OTP for citizens · Accountable Argon2id credentials for staff
        </p>
      </div>

      <div className="pf-card overflow-hidden">
        <div className="grid grid-cols-2 border-b border-slate-200 bg-slate-50/60">
          <button
            type="button"
            onClick={() => {
              setTab("citizen");
              setError(null);
            }}
            className={`flex items-center justify-center gap-1.5 py-3 text-xs font-semibold transition ${
              tab === "citizen"
                ? "border-b-2 border-civic-700 bg-white text-civic-800"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <Phone className="h-3.5 w-3.5" aria-hidden="true" /> Citizen OTP
          </button>
          <button
            type="button"
            onClick={() => {
              setTab("staff");
              setError(null);
            }}
            className={`flex items-center justify-center gap-1.5 py-3 text-xs font-semibold transition ${
              tab === "staff"
                ? "border-b-2 border-civic-700 bg-white text-civic-800"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <Mail className="h-3.5 w-3.5" aria-hidden="true" /> Officer / Admin
          </button>
        </div>

        <div className="p-6 space-y-4">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800" role="alert">
              {error}
            </div>
          )}

          {tab === "citizen" ? (
            !otpSent ? (
              <form onSubmit={handleRequestOtp} className="space-y-4">
                <div>
                  <label htmlFor="citizen-phone" className="mb-1 block text-xs font-medium text-slate-700">
                    Mobile number (India)
                  </label>
                  <input
                    id="citizen-phone"
                    type="tel"
                    className="pf-input"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="9876543210"
                    required
                  />
                </div>
                <div>
                  <label htmlFor="citizen-name" className="mb-1 block text-xs font-medium text-slate-700">
                    Display name (optional)
                  </label>
                  <input
                    id="citizen-name"
                    type="text"
                    className="pf-input"
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    placeholder="Your name"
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
                    I consent to my phone number and captured defect photos being stored for civic repair
                    verification (DPDP Act 2023 notice). EXIF GPS is stripped from display copies.
                  </span>
                </label>
                <button type="submit" disabled={busy || !consent} className="pf-btn-primary w-full">
                  {busy ? "Sending OTP..." : "Send verification OTP"}
                </button>
              </form>
            ) : (
              <form onSubmit={handleVerifyOtp} className="space-y-4">
                {devOtpHint && (
                  <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                    <div>
                      <strong>Dev OTP (console provider):</strong>{" "}
                      <span className="font-mono font-bold tracking-widest">{devOtpHint}</span>
                    </div>
                  </div>
                )}
                <div>
                  <label htmlFor="otp-code" className="mb-1 block text-xs font-medium text-slate-700">
                    Enter 6-digit OTP
                  </label>
                  <input
                    id="otp-code"
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    className="pf-input font-mono text-center text-lg tracking-widest"
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value)}
                    required
                  />
                </div>
                <button type="submit" disabled={busy} className="pf-btn-primary w-full">
                  <KeyRound className="h-4 w-4" aria-hidden="true" />
                  {busy ? "Verifying..." : "Verify & Sign in"}
                </button>
                <button
                  type="button"
                  onClick={() => setOtpSent(false)}
                  className="w-full text-center text-xs text-slate-500 hover:underline"
                >
                  Change phone number
                </button>
              </form>
            )
          ) : (
            <form onSubmit={handleStaffLogin} className="space-y-4">
              <div>
                <label htmlFor="staff-email" className="mb-1 block text-xs font-medium text-slate-700">
                  Department email
                </label>
                <input
                  id="staff-email"
                  type="email"
                  className="pf-input"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@proofflow.local"
                  required
                />
              </div>
              <div>
                <label htmlFor="staff-pass" className="mb-1 block text-xs font-medium text-slate-700">
                  Password
                </label>
                <input
                  id="staff-pass"
                  type="password"
                  className="pf-input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
              </div>
              <button type="submit" disabled={busy} className="pf-btn-primary w-full">
                {busy ? "Signing in..." : "Sign in to workspace"}
              </button>
            </form>
          )}
        </div>
      </div>

      {/* Convenient Dev Seed Switcher */}
      <div className="pf-card p-4 space-y-2.5 bg-slate-50/60">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          Seeded dev demo accounts (Indiranagar Ward 80)
        </div>
        <div className="grid gap-2 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => fillDemoStaff("admin@proofflow.local", "ProofFlowAdmin123!")}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs hover:border-civic-600"
          >
            <div className="font-semibold text-slate-900">Ward Admin</div>
            <div className="font-mono text-[10px] text-slate-500">admin@proofflow.local</div>
          </button>
          <button
            type="button"
            onClick={() => fillDemoStaff("ravi.officer@proofflow.local", "ProofFlowOfficer123!")}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs hover:border-civic-600"
          >
            <div className="font-semibold text-slate-900">Field Officer (Ravi)</div>
            <div className="font-mono text-[10px] text-slate-500">ravi.officer@proofflow.local</div>
          </button>
        </div>
      </div>
    </div>
  );
}
