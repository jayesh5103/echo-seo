"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { GlassCard } from "@/components/ui";
import { GlassButton } from "@/components/ui/GlassButton";
import { GlassInput } from "@/components/ui/GlassInput";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest, setStoredToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const path = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body = mode === "login" ? { email, password } : { email, full_name: fullName, password };
      const res = await apiRequest<{ access_token: string }>(path, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setStoredToken(res.access_token);
      router.push("/workspace");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleGoogleLogin(provider: "google" | "google-oauth") {
    try {
      window.location.href = `/api/v1/auth/oauth/${provider}`;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center p-4 sm:p-8 bg-[var(--surface-canvas)]">
      <section className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-block text-xl font-bold tracking-tight text-white">
            EchoSEO.
          </Link>
          <h1 className="text-2xl font-semibold text-white">{mode === "login" ? "Sign in to Workspace" : "Create Local Account"}</h1>
          <p className="text-sm text-[var(--text-secondary)]">Unified SEO, AEO, GEO &amp; WCAG 2.2 intelligence</p>
        </div>
        <GlassCard>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error ? (
              <div role="alert" className="rounded-[var(--radius-inner)] bg-[var(--accent-coral)]/15 border border-[var(--accent-coral)]/40 p-3 text-sm text-[var(--accent-coral)]">{error}</div>
            ) : null}
            {mode === "register" ? (
              <div className="space-y-1.5">
                <label htmlFor="full-name" className="block text-xs font-medium text-[var(--text-secondary)]">Full Name</label>
                <GlassInput id="full-name" type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Jayesh" />
              </div>
            ) : null}
            <div className="space-y-1.5">
              <label htmlFor="email" className="block text-xs font-medium text-[var(--text-secondary)]">Email Address</label>
              <GlassInput id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="password" className="block text-xs font-medium text-[var(--text-secondary)]">Password</label>
              <GlassInput id="password" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" />
            </div>
            <GlassButton type="submit" disabled={submitting} variant="primary" className="w-full">{submitting ? "Working..." : "Continue"}</GlassButton>
          </form>
          <div className="mt-5 pt-4 border-t border-[var(--border-subtle)] flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <StatusBadge tone="info" label="AES-256-GCM Local Vault" />
            <button type="button" onClick={() => { setError(null); setMode(mode === "login" ? "register" : "login"); }} className="min-h-[44px] px-2 text-white underline-offset-4 hover:underline">{mode === "login" ? "Create account" : "Sign in instead"}</button>
          </div>
          <div className="mt-6 flex flex-col items-center gap-3">
            <div className="relative w-full">
              <div className="absolute inset-0 flex items-center"><span className="w-full border-t border-[var(--border-subtle)]" /></div>
              <div className="relative flex justify-center text-xs uppercase text-[var(--text-secondary)]"><span className="px-2 bg-[var(--surface-glass-2)]">Or connect with</span></div>
            </div>
            <div className="flex gap-3 w-full"><button onClick={() => handleGoogleLogin("google")} className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-white/5 px-4 text-sm text-white focus:outline-none focus:ring-1 focus:ring-[var(--accent-lavender)] transition-colors hover:bg-white/10"><div className="flex items-center gap-2"><svg className="w-5 h-5" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26H5.91v-6h3.12v2.57h1.58z" /><path fill="#34A853" d="M5.52 7.18c0-.51.18-1.01.48-1.39-1.42.36-2.44 1.72-2.44 3.36 0 1.58 1.05 2.86 2.44 3.36 0 1.58 1.05 2.86 2.44 3.36v1.84h2.65v-1.84h1.58z" /><path fill="#FBBC05" d="M5.52 9.47c0-.61.22-1.17.48-1.39-1.42.36-2.44 1.72-2.44 3.36 0 1.58 1.05 2.86 2.44 3.36v1.84h2.65v-1.84h1.58z" /><path fill="#EA4335" d="M7.55 9.47c0-1.01.83-1.81 1.84-1.81 1.81 0 2.81 1.36 2.81 2.94v1.12c0 1.53-1.3 2.84-2.81 2.84-1.95 0-3.27-1.35-3.57-2.89h2.26c.24.68 1.04 1.19 1.82 1.19 1.43 0 2.5-1.16 2.5-2.6v-1.45h2.25v1.45c0 1.46-.74 2.62-2.25 2.62-1.92 0-3.42-1.56-3.42-3.62 0-2.01 1.5-3.66 3.43-3.66 1.36 0 2.47.63 3.05 1.44l1.85-1.29c-.64-.74-1.26-1.17-2.16-1.17z" /></svg>
                  Google
                </div>
              </button>
            </div>
          </div>
        </GlassCard>
      </section>
    </main>
  );
}
