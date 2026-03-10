"use client";

import {
  BarChart,
  Bar,
  LineChart,
  Line,
  ScatterChart,
  Scatter,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Label,
} from "recharts";

interface ChartProps {
  chart: {
    type: string;
    title: string;
    data: Record<string, unknown>;
  };
}

const COLORS = ["#3b82f6", "#06b6d4", "#8b5cf6", "#f59e0b", "#ef4444", "#10b981", "#f97316", "#ec4899"];

function formatValue(value: unknown, unit?: string): string {
  if (typeof value !== "number" || !isFinite(value)) return String(value ?? "");
  if (unit === "EUR" || unit === "euros" || unit === "\u20ac") {
    if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M \u20ac`;
    if (Math.abs(value) >= 1_000) return `${(value / 1_000).toFixed(1)}K \u20ac`;
    return `${value.toFixed(2)} \u20ac`;
  }
  if (unit === "%" || unit === "pct") return `${value.toFixed(1)}%`;
  if (unit === "jours" || unit === "days") return `${value.toFixed(0)} j`;
  if (unit) {
    if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M ${unit}`;
    if (Math.abs(value) >= 1_000) return `${(value / 1_000).toFixed(1)}K ${unit}`;
    return `${value % 1 === 0 ? value : value.toFixed(2)} ${unit}`;
  }
  if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `${(value / 1_000).toFixed(1)}K`;
  return value % 1 === 0 ? value.toString() : value.toFixed(2);
}

export default function ChartRenderer({ chart }: ChartProps) {
  const { type, title, data } = chart;

  const xLabel = (data.x_label as string) || "";
  const yLabel = (data.y_label as string) || "";
  const unit = (data.unit as string) || "";

  const hasSeries = data.series && typeof data.series === "object" && !Array.isArray(data.series);
  const seriesKeys = hasSeries ? Object.keys(data.series as Record<string, number[]>) : [];

  const transformData = () => {
    const x = (data.x || data.labels || data.historical_x || []) as string[];
    if (hasSeries) {
      const series = data.series as Record<string, number[]>;
      return x.map((val: string, i: number) => {
        const row: Record<string, unknown> = { name: String(val) };
        for (const key of seriesKeys) {
          row[key] = Number(series[key]?.[i]) || 0;
        }
        return row;
      });
    }
    const y = (data.y || data.values || data.historical_y || []) as number[];
    return x.map((val: string, i: number) => ({
      name: String(val),
      value: Number(y[i]) || 0,
    }));
  };

  const chartData = transformData();

  const tooltipStyle = { backgroundColor: "#1e293b", border: "1px solid #334155", borderRadius: 8 };
  const tooltipFormatter = (value: unknown) => [formatValue(value, unit), yLabel || "Valeur"];

  return (
    <div>
      <h4 className="text-sm font-medium text-slate-300 mb-1">{title}</h4>
      {(xLabel || yLabel || unit) && (
        <p className="text-[10px] text-slate-500 mb-2">
          {yLabel && <span>{yLabel}</span>}
          {yLabel && unit && <span> ({unit})</span>}
          {!yLabel && unit && <span>Unite: {unit}</span>}
          {xLabel && <span> par {xLabel}</span>}
        </p>
      )}
      <ResponsiveContainer width="100%" height={300}>
        {type === "bar" ? (
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} angle={chartData.length > 6 ? -30 : 0} textAnchor={chartData.length > 6 ? "end" : "middle"} height={chartData.length > 6 ? 60 : 30}>
              {xLabel && <Label value={xLabel} position="insideBottom" offset={-5} style={{ fill: "#64748b", fontSize: 11 }} />}
            </XAxis>
            <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} tickFormatter={(v) => formatValue(v, unit)}>
              {yLabel && <Label value={yLabel} angle={-90} position="insideLeft" style={{ fill: "#64748b", fontSize: 11 }} />}
            </YAxis>
            <Tooltip contentStyle={tooltipStyle} formatter={tooltipFormatter} />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
            {hasSeries ? (
              seriesKeys.map((key, i) => (
                <Bar key={key} dataKey={key} name={key} fill={COLORS[i % COLORS.length]} radius={[4, 4, 0, 0]} />
              ))
            ) : (
              <Bar dataKey="value" name={yLabel || "Valeur"} fill="#3b82f6" radius={[4, 4, 0, 0]} />
            )}
          </BarChart>
        ) : type === "line" ? (
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }}>
              {xLabel && <Label value={xLabel} position="insideBottom" offset={-5} style={{ fill: "#64748b", fontSize: 11 }} />}
            </XAxis>
            <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} tickFormatter={(v) => formatValue(v, unit)}>
              {yLabel && <Label value={yLabel} angle={-90} position="insideLeft" style={{ fill: "#64748b", fontSize: 11 }} />}
            </YAxis>
            <Tooltip contentStyle={tooltipStyle} formatter={tooltipFormatter} />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
            {hasSeries ? (
              seriesKeys.map((key, i) => (
                <Line key={key} type="monotone" dataKey={key} name={key} stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot={{ r: 3 }} />
              ))
            ) : (
              <Line type="monotone" dataKey="value" name={yLabel || "Valeur"} stroke="#3b82f6" strokeWidth={2} dot={{ r: 3 }} />
            )}
          </LineChart>
        ) : type === "scatter" ? (
          <ScatterChart>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} name={xLabel || "X"}>
              {xLabel && <Label value={xLabel} position="insideBottom" offset={-5} style={{ fill: "#64748b", fontSize: 11 }} />}
            </XAxis>
            <YAxis dataKey="value" tick={{ fill: "#94a3b8", fontSize: 11 }} name={yLabel || "Y"} tickFormatter={(v) => formatValue(v, unit)}>
              {yLabel && <Label value={yLabel} angle={-90} position="insideLeft" style={{ fill: "#64748b", fontSize: 11 }} />}
            </YAxis>
            <Tooltip contentStyle={tooltipStyle} formatter={tooltipFormatter} />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
            <Scatter name={yLabel || "Donnees"} data={chartData} fill="#3b82f6" />
          </ScatterChart>
        ) : type === "pie" ? (
          <PieChart>
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              outerRadius={100}
              label={({ name, value }) => `${name}: ${formatValue(value, unit)}`}
              labelLine={{ stroke: "#64748b" }}
            >
              {chartData.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip contentStyle={tooltipStyle} formatter={tooltipFormatter} />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
          </PieChart>
        ) : type === "heatmap" ? (
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
            <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} tickFormatter={(v) => formatValue(v, unit)} />
            <Tooltip contentStyle={tooltipStyle} formatter={tooltipFormatter} />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
            <Bar dataKey="value" name={yLabel || "Valeur"} fill="#8b5cf6" radius={[4, 4, 0, 0]} />
          </BarChart>
        ) : (
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} />
            <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} tickFormatter={(v) => formatValue(v, unit)} />
            <Tooltip contentStyle={tooltipStyle} formatter={tooltipFormatter} />
            <Legend wrapperStyle={{ fontSize: 11, color: "#94a3b8" }} />
            <Bar dataKey="value" name={yLabel || "Valeur"} fill="#3b82f6" radius={[4, 4, 0, 0]} />
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
