import {
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
} from "recharts";

interface CategoryScoreChartProps {
  seo: number | null;
  aeo: number | null;
  geo: number | null;
  wcag: number | null;
}

const DATA_KEYS = [
  { key: "seo", label: "SEO", color: "var(--accent-lavender)" },
  { key: "aeo", label: "AEO", color: "var(--accent-mint)" },
  { key: "geo", label: "GEO", color: "var(--accent-gold)" },
  { key: "wcag", label: "WCAG", color: "var(--accent-coral)" },
];

export function CategoryScoreChart({
  seo,
  aeo,
  geo,
  wcag,
}: CategoryScoreChartProps) {
  const hasData =
    seo !== null || aeo !== null || geo !== null || wcag !== null;

  if (!hasData) {
    return (
      <div className="h-64 flex items-center justify-center">
        <p className="text-[var(--text-secondary)] text-sm">
          No category scores yet. Run an audit to see your 4-pillar breakdown.
        </p>
      </div>
    );
  }

  const data = [
    {
      seo: seo ?? 0,
      aeo: aeo ?? 0,
      geo: geo ?? 0,
      wcag: wcag ?? 0,
      full: 100,
    },
  ];

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height={200}>
        <RadarChart data={data} outerRadius={80}>
          <PolarGrid />
          <PolarAngleAxis
            dataKey="full"
            tickLine={false}
            axisLine={false}
            tick={{ fontSize: 11, fill: "#b0abb8" }}
          />
          <PolarRadiusAxis tick={{ fontSize: 10, fill: "#b0abb8" }} />
          {DATA_KEYS.map((entry) => (
            <Radar
              key={entry.key}
              dataKey={entry.key}
              stroke={entry.color}
              strokeWidth={3}
              fill={entry.color}
              fillOpacity={0.1}
            />
          ))}
        </RadarChart>
      </ResponsiveContainer>
    </div>
  );
}
