"use client";

import { useState } from "react";
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, BarChart, Bar, ReferenceLine,
} from "recharts";
import { format, parseISO } from "date-fns";
import { TrendingUp, TrendingDown, Minus, Calendar, RefreshCw } from "lucide-react";
import { useTrends } from "@/hooks/useQueries";
import type { EventType } from "@/types";

const EVENT_TYPES: Array<{ value: EventType | ""; label: string }> = [
  { value: "", label: "All Types" },
  { value: "earthquake", label: "Earthquake" },
  { value: "wildfire", label: "Wildfire" },
  { value: "flood", label: "Flood" },
  { value: "hurricane", label: "Hurricane" },
  { value: "epidemic", label: "Epidemic" },
  { value: "conflict", label: "Conflict" },
];

const INTERVALS = [
  { value: "hour", label: "Hourly", days: 7 },
  { value: "day", label: "Daily", days: 30 },
  { value: "week", label: "Weekly", days: 90 },
  { value: "month", label: "Monthly", days: 365 },
];

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="glass-panel-elevated p-3 rounded-sm border border-cr-bright text-xs font-mono">
      <p className="text-cr-muted mb-1">{label}</p>
      {payload.map((entry: any) => (
        <p key={entry.dataKey} style={{ color: entry.color }}>
          {entry.name}: <span className="font-bold">{entry.value}</span>
        </p>
      ))}
    </div>
  );
};

export function TrendChart() {
  const [interval, setInterval] = useState("day");
  const [eventType, setEventType] = useState<string>("");
  const [days, setDays] = useState(30);
  const [chartType, setChartType] = useState<"area" | "bar">("area");

  const { data, isLoading, refetch, isFetching } = useTrends({
    interval,
    event_type: eventType || undefined,
    days,
  });

  const labelPattern =
    interval === "hour" ? "MMM d HH:mm" : interval === "month" ? "MMM yyyy" : "MMM d";
  const formatBucket = (timestamp: string) => format(parseISO(timestamp), labelPattern);

  const series = data?.series.map((pt) => ({
    ...pt,
    label: formatBucket(pt.timestamp),
  })) ?? [];
  const anomalyLabels = (data?.anomaly_periods ?? []).map(formatBucket);

  const TrendIcon =
    data?.trend_direction === "increasing" ? TrendingUp :
    data?.trend_direction === "decreasing" ? TrendingDown : Minus;

  const trendColor =
    data?.trend_direction === "increasing" ? "text-cr-critical" :
    data?.trend_direction === "decreasing" ? "text-cr-low" : "text-cr-muted";

  return (
    <div className="flex flex-col h-full p-4 space-y-4">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <h2 className="text-sm font-syne font-bold text-cr-text tracking-wide">Temporal Trend Analysis</h2>
          {data && (
            <div className="flex items-center gap-2 mt-0.5">
              <TrendIcon className={`w-3.5 h-3.5 ${trendColor}`} />
              <span className={`text-[10px] font-mono ${trendColor}`}>
                {data.trend_direction} {Math.abs(data.trend_percentage_change).toFixed(1)}%
              </span>
              <span className="text-[10px] font-mono text-cr-dim">
                · {data.total_events.toLocaleString()} total events
              </span>
            </div>
          )}
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="p-1.5 hover:bg-white/5 rounded-sm text-cr-muted hover:text-cr-accent"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? "radar-spin" : ""}`} />
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        <div className="flex rounded-sm overflow-hidden border border-cr">
          {INTERVALS.map(({ value, label }) => (
            <button
              key={value}
              onClick={() => { setInterval(value); setDays(INTERVALS.find(i => i.value === value)?.days ?? 30); }}
              className={`px-3 py-1.5 text-[10px] font-mono tracking-wider transition-colors ${
                interval === value ? "bg-cr-accent/20 text-cr-accent border-r-cr-accent/30" : "text-cr-muted hover:text-cr-text hover:bg-white/5"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <select
          value={eventType}
          onChange={(e) => setEventType(e.target.value)}
          className="bg-cr-surface border border-cr rounded-sm px-3 py-1.5 text-[10px] font-mono text-cr-muted focus:outline-none focus:border-cr-accent/50"
        >
          {EVENT_TYPES.map(({ value, label }) => (
            <option key={value} value={value}>{label}</option>
          ))}
        </select>

        <div className="flex rounded-sm overflow-hidden border border-cr">
          {(["area", "bar"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setChartType(t)}
              className={`px-3 py-1.5 text-[10px] font-mono capitalize tracking-wider transition-colors ${
                chartType === t ? "bg-cr-accent/20 text-cr-accent" : "text-cr-muted hover:text-cr-text hover:bg-white/5"
              }`}
            >
              {t}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 min-h-0">
        {isLoading ? (
          <div className="h-full flex items-center justify-center">
            <div className="w-8 h-8 border-2 border-cr-accent border-t-transparent rounded-full radar-spin" />
          </div>
        ) : series.length === 0 ? (
          <div className="h-full flex items-center justify-center text-cr-muted">
            <div className="text-center">
              <Calendar className="w-8 h-8 mx-auto mb-2 opacity-30" />
              <p className="text-xs font-mono">No data for selected range</p>
            </div>
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            {chartType === "area" ? (
              <AreaChart data={series} margin={{ top: 10, right: 10, bottom: 0, left: 0 }}>
                <defs>
                  <linearGradient id="countGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#2563ff" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#2563ff" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,100,180,0.1)" />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 9, fill: "#3d527a", fontFamily: "var(--font-mono)" }}
                  axisLine={{ stroke: "rgba(56,100,180,0.2)" }}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  tick={{ fontSize: 9, fill: "#3d527a", fontFamily: "var(--font-mono)" }}
                  axisLine={false}
                  tickLine={false}
                  width={32}
                />
                <Tooltip content={<CustomTooltip />} />
                {anomalyLabels.map((label) => (
                  <ReferenceLine key={label} x={label} stroke="#ef4444" strokeDasharray="3 3" />
                ))}
                <Area
                  type="monotone"
                  dataKey="count"
                  name="Events"
                  stroke="#2563ff"
                  strokeWidth={2}
                  fill="url(#countGradient)"
                  dot={false}
                  activeDot={{ r: 4, fill: "#2563ff", strokeWidth: 0 }}
                />
              </AreaChart>
            ) : (
              <BarChart data={series} margin={{ top: 10, right: 10, bottom: 0, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(56,100,180,0.1)" />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 9, fill: "#3d527a", fontFamily: "var(--font-mono)" }}
                  axisLine={{ stroke: "rgba(56,100,180,0.2)" }}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  tick={{ fontSize: 9, fill: "#3d527a", fontFamily: "var(--font-mono)" }}
                  axisLine={false}
                  tickLine={false}
                  width={32}
                />
                <Tooltip content={<CustomTooltip />} />
                {anomalyLabels.map((label) => (
                  <ReferenceLine key={label} x={label} stroke="#ef4444" strokeDasharray="3 3" />
                ))}
                <Bar dataKey="count" name="Events" fill="#2563ff" fillOpacity={0.7} radius={[2, 2, 0, 0]} />
              </BarChart>
            )}
          </ResponsiveContainer>
        )}
      </div>

      {anomalyLabels.length > 0 && (
        <p className="text-[10px] font-mono text-cr-critical">
          {anomalyLabels.length} statistically anomalous period{anomalyLabels.length === 1 ? "" : "s"} marked
          with dashed lines
        </p>
      )}

      {data && series.length > 0 && (
        <div className="grid grid-cols-3 gap-3">
          <MiniStat
            label="Peak Day"
            value={series.reduce((a, b) => (a.count > b.count ? a : b)).label}
            sub={`${series.reduce((a, b) => (a.count > b.count ? a : b)).count} events`}
          />
          <MiniStat
            label="Average"
            value={Math.round(series.reduce((s, p) => s + p.count, 0) / series.length).toLocaleString()}
            sub="events per period"
          />
          <MiniStat
            label="Total"
            value={data.total_events.toLocaleString()}
            sub={`in ${days} days`}
          />
        </div>
      )}
    </div>
  );
}

function MiniStat({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="glass-panel rounded-sm p-3">
      <p className="text-[9px] font-mono text-cr-dim uppercase tracking-widest">{label}</p>
      <p className="text-sm font-mono font-bold text-cr-text mt-0.5">{value}</p>
      <p className="text-[9px] font-mono text-cr-muted">{sub}</p>
    </div>
  );
}
