"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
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
      const path =
        mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : { email, full_name: fullName, password };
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

  return (
    <main className="min-h-screen flex items-center justify-center p-4 sm:p-8 bg-[var(--surface-canvas)]">
      <section className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <Link
            href="/"
            className="inline-block text-xl font-bold tracking-tight text-white"
          >
            EchoSEO.
          </Link>
          <h1 className="text-2xl font-semibold text-white">
            {mode === "login" ? "Sign in to Workspace" : "Create Local Account"}
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Unified SEO, AEO, GEO &amp; WCAG 2.2 intelligence
          </p>
        </div>

        <GlassCard>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error ? (
              <div role="alert" className="rounded-[var(--radius-inner)] bg-[var(--accent-coral)]/15 border border-[var(--accent-coral)]/40 p-3 text-sm text-[var(--accent-coral)]">
                {error}
              </div>
            ) : null}

            {mode === "register" ? (
              <div className="space-y-1.5">
                <label
                  htmlFor="full-name"
                  className="block text-xs font-medium text-[var(--text-secondary)]"
                >
                  Full Name
                </label>
                <input
                  id="full-name"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
                  placeholder="Jayesh"
                />
              </div>
            ) : null}

            <div className="space-y-1.5">
              <label
                htmlFor="email"
                className="block text-xs font-medium text-[var(--text-secondary)]"
              >
                Email Address
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
                placeholder="you@company.com"
              />
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="password"
                className="block text-xs font-medium text-[var(--text-secondary)]"
              >
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full min-h-[44px] rounded-[var(--radius-inner)] border border-[var(--border-default)] bg-black/30 px-3.5 text-sm text-white"
                placeholder="At least 8 characters"
              />
            </div>

            <PillButton
              type="submit"
              disabled={submitting}
              className="w-full"
            >
              {submitting ? "Working..." : "Continue"}
            </PillButton>
          </form>

          <div className="mt-5 pt-4 border-t border-[var(--border-subtle)] flex items-center justify-between text-xs text-[var(--text-secondary)]">
            <StatusBadge tone="info" label="AES-256-GCM Local Vault" />
            <button
              type="button"
              onClick={() => {
                setError(null);
                setMode(mode === "login" ? "register" : "login");
              }}
              className="min-h-[44px] px-2 text-white underline-offset-4 hover:underline"
            >
              {mode === "login" ? "Create account" : "Sign in instead"}
            </button>
          </div>
        </GlassCard>
      </section>
    </main>
  );
}
