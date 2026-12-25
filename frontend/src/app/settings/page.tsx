"use client";

import React from "react";
import { Palette, User, Globe } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui";
import { GlassButton } from "@/components/ui/GlassButton";
import { StatusBadge } from "@/components/ui/StatusBadge";

export default function SettingsPage() {
  return (
    <AppShell title="Settings" subtitle="Manage your account and preferences">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="cursor-pointer cursor-pointer hover:border-[var(--accent-lavender)]/50 transition-all" onClick={() => window.location.href = "/settings/theme"}>
          <GlassCard className="p-6">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--accent-lavender)]/10 text-[var(--accent-lavender-text)] border border-[var(--accent-lavender)]/30">
                  <Palette className="w-5 h-5" />
                </div>
                <div className="flex-1">
                  <h3 className="text-lg font-semibold text-white">Theme &amp; Appearance</h3>
                  <p className="text-sm text-[var(--text-secondary)]">Customize colors, contrast, and display settings.</p>
                </div>
              </div>
              <GlassButton variant="secondary" size="sm" onClick={() => window.location.href = "/settings/theme"}>
                Go
              </GlassButton>
            </div>
            <div className="space-y-3">
              <div className="flex items-center justify-between py-3 border-b border-[var(--border-subtle)]">
                <span className="text-xs font-medium text-[var(--text-secondary)]">Theme Mode</span>
                <span className="text-xs text-[var(--text-secondary)]">Dark</span>
              </div>
              <div className="flex items-center justify-between py-3 border-b border-[var(--border-subtle)]">
                <span className="text-xs font-medium text-[var(--text-secondary)]">Accent Color</span>
                <span className="text-xs text-[var(--accent-lavender)]">Lavender</span>
              </div>
              <div className="flex items-center justify-between py-3">
                <span className="text-xs font-medium text-[var(--text-secondary)]">Font Size</span>
                <span className="text-xs text-[var(--text-secondary)]">Medium</span>
              </div>
            </div>
          </GlassCard>
        </div>
        <GlassCard className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)]">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]">
                <User className="w-5 h-5 text-[var(--text-secondary)]" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-white">Account</h3>
                <p className="text-sm text-[var(--text-secondary)]">Manage your account details</p>
              </div>
            </div>
            <GlassButton variant="secondary" size="sm" onClick={() => {}}>
              Manage
            </GlassButton>
          </div>
          <div className="space-y-3">
            <div className="flex items-center justify-between py-3 border-b border-[var(--border-subtle)]">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Email Address</span>
              <span className="text-xs text-[var(--text-secondary)]">you@company.com</span>
            </div>
            <div className="flex items-center justify-between py-3 border-b border-[var(--border-subtle)]">
              <span className="text-xs font-medium text-[var(--text-secondary)]">Role</span>
              <span className="text-xs font-medium text-[var(--accent-mint)]">Owner</span>
            </div>
          </div>
        </GlassCard>
        <GlassCard className="p-6 rounded-[var(--radius-card)] border border-[var(--border-subtle)] bg-[var(--surface-glass-2)] text-[var(--text-primary)]">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-[var(--surface-glass-3)] border border-[var(--border-subtle)]">
                <Globe className="w-5 h-5 text-[var(--text-secondary)]" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-white">Integrations</h3>
                <p className="text-sm text-[var(--text-secondary)]">Connect GSC, GA4, PSI</p>
              </div>
            </div>
            <GlassButton variant="secondary" size="sm" onClick={() => window.location.href = "/settings/integrations"}>
              Manage
            </GlassButton>
          </div>
        </GlassCard>
      </div>
    </AppShell>
  );
}
