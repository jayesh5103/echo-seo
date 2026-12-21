import {
  Line,
  LineChart,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface HealthTrendChartProps {
  data: Array<{ date: string; score: number }>;
}

export function HealthTrendChart({ data }: HealthTrendChartProps) {
  if (data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center">
        <p className="text-[var(--text-secondary)] text-sm">
          No trend data available yet. Run audits to see your health score over time.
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
            tick={{ fontSize: 11, fill: "#b0abb8" }}
            axisLine={false}
            tickMargin={8}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#b0abb8" }}
            axisLine={false}
            domain={[0, 100]}
            tickFormatter={(val) => `${val}`}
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
            dataKey="score"
            stroke="var(--accent-lavender)"
            strokeWidth={3}
            dot={{ fill: "var(--accent-lavender)", strokeWidth: 2, stroke: "#ffffff" }}
            activeDot={{ r: 6 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
