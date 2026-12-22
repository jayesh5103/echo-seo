"use client";

import {
  Line,
  LineChart,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface CompetitorTrendChartProps {
  snapshots: Array<{
    seo_score: number | null;
    wcag_score: number | null;
    geo_score: number | null;
    captured_at: string;
  }>;
}

export function CompetitorTrendChart({ snapshots }: CompetitorTrendChartProps) {
  const data = snapshots
    .slice()
    .reverse()
    .map((s) => ({
      date: new Date(s.captured_at).toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
      }),
      seo: s.seo_score ?? 0,
      wcag: s.wcag_score ?? 0,
      geo: s.geo_score ?? 0,
    }));

  if (data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center">
        <p className="text-[var(--text-secondary)] text-sm">
          No trend data yet. Crawl the competitor to see score history.
        </p>
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 10, fill: "#b0abb8" }}
            axisLine={false}
            tickMargin={8}
          />
          <YAxis
            tick={{ fontSize: 10, fill: "#b0abb8" }}
            axisLine={false}
            domain={[0, 100]}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "rgba(23, 19, 29, 0.9)",
              border: "1px solid rgba(255,255,255,0.1)",
              borderRadius: 8,
              color: "#ffffff",
              fontSize: 12,
            }}
            itemStyle={{ color: "#b0abb8" }}
            labelStyle={{ color: "#ffffff", fontWeight: 600 }}
          />
          <Line
            type="monotone"
            dataKey="seo"
            stroke="var(--accent-lavender)"
            strokeWidth={3}
            dot={{ fill: "var(--accent-lavender)", strokeWidth: 2, stroke: "#ffffff" }}
            activeDot={{ r: 6 }}
            name="SEO"
          />
          <Line
            type="monotone"
            dataKey="wcag"
            stroke="var(--accent-mint)"
            strokeWidth={3}
            dot={{ fill: "var(--accent-mint)", strokeWidth: 2, stroke: "#ffffff" }}
            activeDot={{ r: 6 }}
            name="WCAG"
          />
          <Line
            type="monotone"
            dataKey="geo"
            stroke="var(--accent-gold)"
            strokeWidth={3}
            dot={{ fill: "var(--accent-gold)", strokeWidth: 2, stroke: "#ffffff" }}
            activeDot={{ r: 6 }}
            name="GEO"
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
