import {
  Pie,
  PieChart,
  Cell,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface SeverityDistributionChartProps {
  counts: {
    critical: number;
    high: number;
    medium: number;
    low: number;
    info: number;
  };
}

const SEVERITY_COLORS: Record<string, string> = {
  Critical: "var(--accent-coral)",
  High: "var(--accent-coral)",
  Medium: "var(--accent-gold)",
  Low: "var(--accent-lavender)",
  Info: "var(--text-muted)",
};

const SEVERITY_LABELS: Record<string, string> = {
  Critical: "Critical",
  High: "High",
  Medium: "Medium",
  Low: "Low",
  Info: "Info",
};

export function SeverityDistributionChart({
  counts,
}: SeverityDistributionChartProps) {
  const total =
    counts.critical + counts.high + counts.medium + counts.low + counts.info;

  if (total === 0) {
    return (
      <div className="h-64 flex flex-col items-center justify-center">
        <p className="text-[var(--text-secondary)] text-sm mb-2">
          No issues found.
        </p>
        <p className="text-xs text-[var(--text-muted)]">
          Your site is in great shape!
        </p>
      </div>
    );
  }

  const data = [
    { name: "Critical", value: counts.critical },
    { name: "High", value: counts.high },
    { name: "Medium", value: counts.medium },
    { name: "Low", value: counts.low },
    { name: "Info", value: counts.info },
  ].filter((d) => d.value > 0);

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height={200}>
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={80}
            outerRadius={100}
            fill="#8884d8"
            labelLine={false}
          >
            {data.map((entry, index) => (
              <Cell
                key={`cell-${index}`}
                fill={SEVERITY_COLORS[entry.name] ?? "#b0abb8"}
              />
            ))}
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
          </Pie>
        </PieChart>
      </ResponsiveContainer>
      <div className="flex justify-center gap-4 text-xs text-[var(--text-secondary)] mt-4">
        {data.map((d) => (
          <span
            key={d.name}
            className="flex items-center gap-1.5"
          >
            <span
              className="w-3 h-3 rounded-full"
              style={{
                backgroundColor: SEVERITY_COLORS[d.name] ?? "#b0abb8",
              }}
            />
            {SEVERITY_LABELS[d.name]}: {d.value}
          </span>
        ))}
      </div>
    </div>
  );
}
