"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ApiError,
  AlertDto,
  apiRequest,
} from "@/lib/api";
import { AlertsList } from "@/components/AlertsList";

export default function MonitoringPage() {
  const [alerts, setAlerts] = useState<AlertDto[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const [alertsRes, countRes] = await Promise.all([
          apiRequest<AlertDto[]>("/api/v1/monitoring/alerts"),
          apiRequest<{ unread_count: number }>(
            "/api/v1/monitoring/alerts/unread-count"
          ),
        ]);
        if (!active) return;
        setAlerts(alertsRes);
        setUnreadCount(countRes.unread_count);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access alerts.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load alerts.");
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const handler = () => {
      void apiRequest<AlertDto[]>("/api/v1/monitoring/alerts").then((data) => {
        setAlerts(data);
      });
      void apiRequest<{ unread_count: number }>(
        "/api/v1/monitoring/alerts/unread-count"
      ).then((data) => setUnreadCount(data.unread_count));
    };
    window.addEventListener("alert-updated", handler);
    return () => window.removeEventListener("alert-updated", handler);
  }, []);

  async function handleRefresh() {
    setLoading(true);
    try {
      const [alertsRes, countRes] = await Promise.all([
        apiRequest<AlertDto[]>("/api/v1/monitoring/alerts"),
        apiRequest<{ unread_count: number }>(
          "/api/v1/monitoring/alerts/unread-count"
        ),
      ]);
      setAlerts(alertsRes);
      setUnreadCount(countRes.unread_count);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <AppShell title="Monitoring" subtitle="Alerts & notifications">
        <div className="grid gap-4 md:grid-cols-3">
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
          <SkeletonBlock className="h-56" />
        </div>
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="Monitoring" subtitle="Alerts & notifications">
        <GlassCard>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <StatusBadge tone="warn" label="Authentication Required" />
              <p className="text-sm text-[var(--text-secondary)] pt-1">{error}</p>
            </div>
            <PillButton href="/auth/login">Sign In</PillButton>
          </div>
        </GlassCard>
      </AppShell>
    );
  }

  return (
    <AppShell
      title="Monitoring"
      subtitle="In-app alerts & notifications"
      primaryAction={
        <PillButton
          onClick={handleRefresh}
        >
          <span>Refresh</span>
        </PillButton>
      }
    >
      <div className="space-y-6">
        <GlassCard>
          <AlertsList
            alerts={alerts}
            unreadCount={unreadCount}
            onRefresh={handleRefresh}
          />
        </GlassCard>
      </div>
    </AppShell>
  );
}
