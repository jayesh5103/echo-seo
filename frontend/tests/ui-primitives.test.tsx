import React from "react";
import { render, screen } from "@testing-library/react";
import { axe } from "vitest-axe";
import { describe, expect, it } from "vitest";
import { GlassCard } from "@/components/ui/GlassCard";
import { PillButton } from "@/components/ui/PillButton";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { ScoreRing } from "@/components/ui/ScoreRing";
import { SkeletonBlock } from "@/components/ui/SkeletonBlock";
import { AppShell } from "@/components/layout/AppShell";
import { formatScore } from "@/lib/api";

describe("Poe/Echo UI Primitives & AppShell", () => {
  it("formats null scores honestly as em-dash", () => {
    expect(formatScore(null)).toBe("—");
    expect(formatScore(undefined)).toBe("—");
    expect(formatScore(88.6)).toBe("89");
  });

  it("renders UI primitives with zero axe-core violations", async () => {
    const { container } = render(
      <AppShell
        title="Command Center"
        subtitle="4-Pillar intelligence"
        primaryAction={<PillButton href="/properties/new">Run New Audit</PillButton>}
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <GlassCard variant="mint">
            <StatusBadge tone="pass" label="PASS" />
            <ScoreRing label="Overall Health" score={92} />
          </GlassCard>
          <GlassCard>
            <StatusBadge tone="warn" label="WARN" />
            <ScoreRing label="Unmeasured CWV" score={null} />
            <SkeletonBlock className="h-8 w-full" />
          </GlassCard>
        </div>
      </AppShell>
    );

    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Command Center");
    expect(screen.getByRole("link", { name: "Run New Audit" })).toHaveAttribute(
      "href",
      "/properties/new"
    );
    expect(screen.getByText("—")).toBeInTheDocument();
    const results = await axe(container);
    expect(results).toHaveNoViolations();
  });
});
