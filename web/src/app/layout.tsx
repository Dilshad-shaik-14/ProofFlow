import type { Metadata, Viewport } from "next";
import "./globals.css";
import { AuthProvider } from "@/components/AuthContext";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "ProofFlow — Civic Repair Verification",
  description:
    "ProofFlow treats 'closed' as a claim to verify: provenance-backed evidence, pure Trust Engine verdicts, and warranty recurrence tracking.",
  manifest: "/manifest.json",
};

export const viewport: Viewport = {
  themeColor: "#0F766E",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col">
        <AuthProvider>
          <Navbar />
          <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
            {children}
          </main>
          <footer className="border-t border-slate-200 bg-white">
            <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-5 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between sm:px-6">
              <p>
                <strong>ProofFlow</strong> · Civic repair verification pilot (Indiranagar Ward 80).
              </p>
              <p>
                Verdicts indicate <em>consistency with</em> provenance checks, never absolute proof. Costs are{" "}
                <em>estimated</em>. No officer-level public rankings.
              </p>
            </div>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
