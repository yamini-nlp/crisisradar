"use client";

import { motion } from "framer-motion";
import { TrendingUp, TrendingDown, Minus, Activity, AlertTriangle, Zap, Globe, Clock, Database } from "lucide-react";
import { useStats } from "@/hooks/useQueries";

export function StatsOverview() {
  const { data: stats, isLoading } = useStats();

  if (isLoading || !stats) {
    return (
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 p-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="skeleton h-20 rounded-md" />
        ))}
      </div>
    );
  }

  const cards = [
    {
      label: "Total Events",
      value: stats.total_events.toLocaleString(),
      sub: "all time",
      icon: <Database className="w-4 h-4" />,
      color: "text-cr-accent",
      borderColor: "border-cr-accent/20",
    },
    {
      label: "Active Events",
      value: stats.active_events.toLocaleString(),
      sub: "currently active",
      icon: <Activity className="w-4 h-4" />,
      color: "text-cr-low",
      borderColor: "border-cr-low/20",
    },
    {
      label: "Last 24 Hours",
      value: stats.events_last_24h.toLocaleString(),
      sub: `${stats.events_last_7d.toLocaleString()} this week`,
      icon: <Clock className="w-4 h-4" />,
      color: "text-cr-medium",
      borderColor: "border-cr-medium/20",
    },
    {
      label: "Critical Events",
      value: stats.critical_events.toLocaleString(),
      sub: `score ≥ 8.0`,
      icon: <AlertTriangle className="w-4 h-4" />,
      color: "text-cr-critical",
      borderColor: "border-cr-critical/20",
    },
    {
      label: "Avg Severity",
      value: stats.average_severity.toFixed(2),
      sub: "across all events",
      icon: <Zap className="w-4 h-4" />,
      color: "text-cr-high",
      borderColor: "border-cr-high/20",
    },
    {
      label: "High Escalation",
      value: stats.high_escalation_count.toLocaleString(),
      sub: "probability > 70%",
      icon: <TrendingUp className="w-4 h-4" />,
      color: "text-cr-critical",
      borderColor: "border-cr-critical/20",
    },
    {
      label: "Anomaly Rate",
      value: `${(stats.anomaly_rate * 100).toFixed(1)}%`,
      sub: "last 7 days",
      icon: <Globe className="w-4 h-4" />,
      color: "text-cr-medium",
      borderColor: "border-cr-medium/20",
    },
    {
      label: "Event Types",
      value: Object.keys(stats.events_by_type).length.toString(),
      sub: "categories tracked",
      icon: <Database className="w-4 h-4" />,
      color: "text-cr-accent",
      borderColor: "border-cr-accent/20",
    },
  ];

  return (
    <div className="space-y-4 p-4">
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {cards.map((card, i) => (
          <motion.div
            key={card.label}
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.05 }}
            className={`glass-panel rounded-md p-3 border ${card.borderColor}`}
          >
            <div className="flex items-start justify-between mb-2">
              <span className={card.color}>{card.icon}</span>
            </div>
            <div className={`text-xl font-mono font-bold tabular-nums ${card.color}`}>
              {card.value}
            </div>
            <div className="text-[10px] font-mono text-cr-muted mt-0.5">{card.label}</div>
            <div className="text-[9px] font-mono text-cr-dim">{card.sub}</div>
          </motion.div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="glass-panel rounded-md p-4">
          <h3 className="text-[10px] font-mono text-cr-dim uppercase tracking-widest mb-3">Events by Type</h3>
          <div className="space-y-2">
            {Object.entries(stats.events_by_type)
              .sort(([, a], [, b]) => b - a)
              .slice(0, 8)
              .map(([type, count]) => {
                const max = Math.max(...Object.values(stats.events_by_type));
                const pct = (count / max) * 100;
                return (
                  <div key={type} className="flex items-center gap-2">
                    <span className="text-[10px] font-mono text-cr-muted w-20 truncate capitalize">{type}</span>
                    <div className="flex-1 h-1 bg-cr-deep rounded-full overflow-hidden">
                      <motion.div
                        className="h-full bg-cr-accent/50 rounded-full"
                        initial={{ width: 0 }}
                        animate={{ width: `${pct}%` }}
                        transition={{ duration: 0.8, delay: 0.1 }}
                      />
                    </div>
                    <span className="text-[10px] font-mono text-cr-dim w-8 text-right tabular-nums">{count}</span>
                  </div>
                );
              })}
          </div>
        </div>

        <div className="glass-panel rounded-md p-4">
          <h3 className="text-[10px] font-mono text-cr-dim uppercase tracking-widest mb-3">Top Affected Countries</h3>
          <div className="space-y-2">
            {stats.top_affected_countries.slice(0, 8).map(({ country_code, count }, i) => {
              const max = stats.top_affected_countries[0]?.count ?? 1;
              const pct = (count / max) * 100;
              return (
                <div key={country_code} className="flex items-center gap-2">
                  <span className="text-[10px] font-mono text-cr-dim w-5">{i + 1}</span>
                  <span className="text-[10px] font-mono text-cr-muted w-10 font-bold">{country_code}</span>
                  <div className="flex-1 h-1 bg-cr-deep rounded-full overflow-hidden">
                    <motion.div
                      className="h-full bg-cr-high/50 rounded-full"
                      initial={{ width: 0 }}
                      animate={{ width: `${pct}%` }}
                      transition={{ duration: 0.8, delay: i * 0.05 }}
                    />
                  </div>
                  <span className="text-[10px] font-mono text-cr-dim w-8 text-right tabular-nums">{count}</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
