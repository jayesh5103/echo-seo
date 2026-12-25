"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/layout/AppShell";
import { GlassCard } from "@/components/ui";
import { GlassButton } from "@/components/ui/GlassButton";
import { GlassInput } from "@/components/ui/GlassInput";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { apiRequest } from "@/lib/api";
import { Sun, Moon, Palette, Monitor } from "lucide-react";

interface ThemeSettings {
  theme_mode: string;
  accent_color: string;
  glass_opacity: string;
  reduced_motion: boolean;
  font_size: string;
}

export default function ThemeSettingsPage() {
  const [themeMode, setThemeMode] = useState<string>("dark");
  const [accentColor, setAccentColor] = useState<string>("lavender");
  const [glassOpacity, setGlassOpacity] = useState<string>("medium");
  const [reducedMotion, setReducedMotion] = useState(false);
  const [fontSize, setFontSize] = useState<string>("medium");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const data = await apiRequest<ThemeSettings>("/api/v1/settings/theme");
        if (!active) return;
        setThemeMode(data.theme_mode);
        setAccentColor(data.accent_color);
        setGlassOpacity(data.glass_opacity);
        setReducedMotion(data.reduced_motion);
        setFontSize(data.font_size);
        applyTheme(data);
      } catch (err) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load settings.");
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  async function saveSettings() {
    setLoading(true);
    try {
      await apiRequest("/api/v1/settings/theme", {
        method: "PUT",
        body: JSON.stringify({
          theme_mode: themeMode,
          accent_color: accentColor,
          glass_opacity: glassOpacity,
          reduced_motion: reducedMotion,
          font_size: fontSize,
        }),
      });
      applyTheme({ theme_mode: themeMode, accent_color: accentColor, glass_opacity: glassOpacity, reduced_motion: reducedMotion, font_size: fontSize });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings.");
    } finally {
      setLoading(false);
    }
  }

  function applyTheme(settings: ThemeSettings) {
    const root = document.documentElement;
    if (settings.theme_mode === "dark") {
      root.classList.remove("light");
      root.classList.add("dark");
    } else if (settings.theme_mode === "light") {
      root.classList.remove("dark");
      root.classList.add("light");
    } else {
      if (window.matchMedia("(prefers-color-scheme: dark)").matches) {
        root.classList.remove("light");
        root.classList.add("dark");
      } else {
        root.classList.remove("dark");
        root.classList.add("light");
      }
    }
  }

  return (
    <AppShell title="Theme Settings" subtitle="Customize your EchoSEO experience">
      <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        <GlassCard className="lg:col-span-2 space-y-4">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-white">Theme Mode</h2>
            <p className="text-xs text-[var(--text-secondary)]">Choose how EchoSEO appears on your screen.</p>
          </div>
          <div className="grid gap-3 grid-cols-3">
            {["dark", "light", "system"].map((mode) => (
              <GlassButton
                key={mode}
                variant={themeMode === mode ? "primary" : "ghost"}
                onClick={() => setThemeMode(mode)}
                className="flex flex-col items-center text-xs"
              >
                {mode === "dark" ? (
                  <Moon className="w-5 h-5 mb-2 text-[var(--accent-lavender)]" />
                ) : mode === "light" ? (
                  <Sun className="w-5 h-5 mb-2 text-[var(--accent-gold)]" />
                ) : (
                  <Monitor className="w-5 h-5 mb-2 text-[var(--accent-mint)]" />
                )}
                {mode.charAt(0).toUpperCase() + mode.slice(1)}
              </GlassButton>
            ))}
          </div>
        </GlassCard>
        <GlassCard className="lg:col-span-2 space-y-6">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-white">Accent Color</h2>
            <p className="text-xs text-[var(--text-secondary)]">Choose your brand accent color for buttons, highlights, and links.</p>
          </div>
          <div className="grid gap-3 grid-cols-4">
            {[
              { id: "lavender", label: "Lavender", color: "var(--accent-lavender)" },
              { id: "mint", label: "Mint", color: "var(--accent-mint)" },
              { id: "gold", label: "Gold", color: "var(--accent-gold)" },
              { id: "coral", label: "Coral", color: "var(--accent-coral)" },
            ].map((color) => (
              <GlassButton
                key={color.id}
                variant={accentColor === color.id ? "primary" : "ghost"}
                onClick={() => setAccentColor(color.id)}
                className="flex flex-col items-center text-xs"
              >
                <span>{color.label}</span>
                <div className="w-6 h-6 rounded-full" style={{ backgroundColor: color.color }} />
              </GlassButton>
            ))}
          </div>
        </GlassCard>
        <GlassCard className="lg:col-span-1 space-y-6">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-white">Accessibility</h2>
            <p className="text-xs text-[var(--text-secondary)]">Adjust settings for better readability and comfort.</p>
          </div>
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded-lg bg-[var(--surface-glass-3)] border border-[var(--border-subtle)] flex items-center justify-center">
                  <Monitor className="w-4 h-4 text-[var(--text-secondary)]" />
                </div>
                <div className="flex flex-col">
                  <span className="text-xs font-medium text-white">Reduced Motion</span>
                  <span className="text-xs text-[var(--text-secondary)]">Reduce motion for accessibility</span>
                </div>
              </div>
              <div className="relative w-10 h-6 rounded-full bg-[var(--border-subtle)]">
                <input
                  type="checkbox"
                  checked={reducedMotion}
                  onChange={(e) => setReducedMotion(e.target.checked)}
                  className="peer absolute w-full h-full appearance-none cursor-pointer"
                />
                <span className="absolute w-4 h-4 bg-[var(--accent-lavender)] rounded-full transition-all"></span>
              </div>
            </div>
          </div>
        </GlassCard>
      </div>

      <div className="mt-8 flex justify-between items-center">
        <p className="text-sm text-[var(--text-secondary)]">Changes apply immediately across your dashboard.</p>
        <GlassButton
          variant="primary"
          onClick={saveSettings}
          disabled={loading}
        >
          {loading ? "Saving..." : "Save Changes"}
        </GlassButton>
      </div>
    </AppShell>
  );
}
