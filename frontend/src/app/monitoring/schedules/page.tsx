"use client";

import React, { useEffect, useState } from "react";
import { ArrowRight, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { StatusBadge } from "@/components/ui/StatusBadge";
import {
  ApiError,
  ScheduleDto,
  apiRequest,
} from "@/lib/api";
import { ScheduleForm } from "@/components/SchedulesList";
import { SchedulesList } from "@/components/SchedulesList";

export default function MonitoringSchedulesPage() {
  const [schedules, setSchedules] = useState<ScheduleDto[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await apiRequest<ScheduleDto[]>(
          "/api/v1/monitoring/schedules"
        );
        if (!active) return;
        setSchedules(data);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          setError("Sign in to access schedules.");
        } else {
          setError(err instanceof Error ? err.message : "Failed to load schedules.");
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
      void apiRequest<ScheduleDto[]>(
        "/api/v1/monitoring/schedules"
      ).then((data) => setSchedules(data));
    };
    window.addEventListener("schedule-updated", handler);
    return () => window.removeEventListener("schedule-updated", handler);
  }, []);

  async function handleRefresh() {
    setLoading(true);
    try {
      const data = await apiRequest<ScheduleDto[]>(
        "/api/v1/monitoring/schedules"
      );
      setSchedules(data);
    } catch {
      // keep existing state
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <AppShell title="Scheduled Audits" subtitle="Automated recurring audits">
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
      <AppShell title="Scheduled Audits" subtitle="Automated recurring audits">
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
      title="Scheduled Audits"
      subtitle="Automate recurring audits for your properties"
      primaryAction={
        <div className="flex items-center gap-3">
          <PillButton
            onClick={handleRefresh}
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            <span>Refresh</span>
          </PillButton>
          <PillButton href="/properties/new" variant="secondary">
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
            <span>Add Property</span>
          </PillButton>
        </div>
      }
    >
      <div className="space-y-6">
        <GlassCard>
          <SchedulesList
            schedules={schedules}
            onRefresh={handleRefresh}
          />
        </GlassCard>
        <GlassCard>
          <ScheduleForm onAdd={() => {
            void apiRequest<ScheduleDto[]>(
              "/api/v1/monitoring/schedules"
            ).then((data) => setSchedules(data));
          }} />
        </GlassCard>
      </div>
    </AppShell>
  );
}
