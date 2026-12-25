"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BarChart3,
  FileText,
  GitCompare,
  LayoutDashboard,
  Settings,
  User,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", Icon: LayoutDashboard },
  { href: "/workspace", label: "Workspace", Icon: Activity },
  { href: "/reports", label: "Reports", Icon: FileText },
  { href: "/competitors", label: "Competitors", Icon: GitCompare },
  { href: "/content-gaps", label: "Content Gaps", Icon: FileText },
  { href: "/local-seo", label: "Local SEO", Icon: Activity },
  { href: "/ecommerce", label: "E-commerce", Icon: Activity },
  { href: "/monitoring", label: "Monitoring", Icon: Activity },
  { href: "/telemetry", label: "GSC & GA4", Icon: BarChart3 },
  { href: "/blog", label: "Blog Studio", Icon: Activity },
  { href: "/drift", label: "Drift", Icon: GitCompare },
  { href: "/settings", label: "Settings", Icon: Settings },
];

interface AppShellProps {
  title: string;
  subtitle?: string;
  primaryAction?: React.ReactNode;
  children: React.ReactNode;
}

export function AppShell({
  title,
  subtitle,
  primaryAction,
  children,
}: AppShellProps) {
  const pathname = usePathname();

  return (
    <div className="min-h-screen bg-[var(--surface-canvas)] text-[var(--text-primary)] overflow-x-hidden">
      <header className="border-b border-[var(--border-subtle)] bg-[var(--surface-glass-1)]/90 backdrop-blur-xl sticky top-0 z-30">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Link
            href="/"
            className="inline-flex min-h-[44px] items-center gap-2.5 text-lg font-bold tracking-tight text-white"
          >
            <span
              aria-hidden="true"
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent-lavender)] text-[var(--accent-lavender-text)] text-sm font-bold"
            >
              <Activity className="h-4 w-4" />
            </span>
            <span>EchoSEO.</span>
          </Link>

          <nav
            aria-label="Workspace navigation"
            className="flex flex-wrap items-center gap-1 sm:gap-2"
          >
            {NAV_ITEMS.map(({ href, label, Icon }) => {
              const active = pathname === href || pathname?.startsWith(`${href}/`);
              return (
                <Link
                  key={href}
                  href={href}
                  className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3.5 text-xs sm:text-sm font-medium transition-colors ${
                    active
                      ? "bg-white/10 text-white border border-[var(--border-default)]"
                      : "text-[var(--text-secondary)] hover:text-white hover:bg-white/5"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-white">
              {title}
            </h1>
            {subtitle ? (
              <p className="text-sm text-[var(--text-secondary)]">{subtitle}</p>
            ) : null}
          </div>
          {primaryAction ? <div>{primaryAction}</div> : null}
        </div>
        {children}
      </main>
    </div>
  );
}
