import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { axe } from "vitest-axe";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "@/app/auth/login/page";
import WorkspacePage from "@/app/workspace/page";
import NewPropertyPage from "@/app/properties/new/page";
import AuditExplorerPage from "@/app/audits/[id]/page";
import TelemetryPage from "@/app/telemetry/page";
import BlogStudioPage from "@/app/blog/page";
import DriftPage from "@/app/drift/page";
import IntegrationsPage from "@/app/settings/integrations/page";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  usePathname: () => "/workspace",
  useParams: () => ({ id: "a1" }),
}));

describe("App Router Pages & WCAG 2.2 axe-core Self-Audit", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () =>
        new Response(JSON.stringify([]), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        })
      )
    );
  });

  it("renders LoginPage with zero axe violations", async () => {
    const { container } = render(<LoginPage />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/Sign in/i);
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders WorkspacePage empty state with zero axe violations", async () => {
    const { container } = render(<WorkspacePage />);
    await waitFor(() => {
      expect(screen.getByText(/Add your first website/i)).toBeInTheDocument();
    });
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders NewPropertyPage with zero axe violations", async () => {
    const { container } = render(<NewPropertyPage />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Add Property");
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders TelemetryPage empty state with zero axe violations", async () => {
    const { container } = render(<TelemetryPage />);
    await waitFor(() => {
      expect(screen.getByText(/No Property Configured/i)).toBeInTheDocument();
    });
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders BlogStudioPage with zero axe violations", async () => {
    const { container } = render(<BlogStudioPage />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Blog & Content Studio");
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders DriftPage empty state with zero axe violations", async () => {
    const { container } = render(<DriftPage />);
    await waitFor(() => {
      expect(screen.getByText(/Register a property first/i)).toBeInTheDocument();
    });
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders IntegrationsPage with zero axe violations", async () => {
    const { container } = render(<IntegrationsPage />);
    await waitFor(() => {
      expect(screen.getByText(/Connected Credentials/i)).toBeInTheDocument();
    });
    expect(await axe(container)).toHaveNoViolations();
  });

  it("renders AuditExplorerPage with findings and zero axe violations", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.endsWith("/findings")) {
          return new Response(
            JSON.stringify([
              {
                id: "f1",
                audit_run_id: "a1",
                crawled_page_id: null,
                pillar: "WCAG",
                category: "Perceivable",
                rule_id: "wcag-1.4.3-contrast-aa",
                severity: "High",
                wcag_level: "AA",
                title: "Low contrast text",
                evidence: "3.2:1 vs 4.5:1",
                recommendation: "Darken background or brighten ink",
                effort: "Low",
                surface: "Codebase/CMS",
                verify_check: "Check >= 4.5:1",
                is_resolved: false,
              },
            ]),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (url.endsWith("/fix-kit")) {
          return new Response(JSON.stringify([]), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        return new Response(
          JSON.stringify({
            id: "a1",
            property_id: "p1",
            target_url: "https://example.com/",
            audit_scope: "full",
            status: "completed",
            progress_pct: 100,
            current_stage: "completed",
            health_score: 88,
            seo_score: 90,
            aeo_score: 84,
            geo_score: 85,
            wcag_score: 91,
            pages_crawled: 4,
            error_message: null,
            created_at: "2026-12-20T00:00:00Z",
            completed_at: "2026-12-20T00:01:00Z",
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      })
    );

    const { container } = render(<AuditExplorerPage />);
    await waitFor(() => {
      expect(screen.getByText("Low contrast text")).toBeInTheDocument();
    });
    expect(await axe(container)).toHaveNoViolations();
  });
});
