"use client";

import { motion } from "framer-motion";
import { CheckCircle, XCircle, AlertTriangle, Database, RefreshCw, Wifi } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { useQuality } from "@/hooks/useQueries";
import type { DataQuality, SourceHealth, IngestionSource } from "@/types";

const SOURCE_LABELS: Record<IngestionSource, string> = {
  usgs: "USGS Earthquake",
  nasa_eonet: "NASA EONET",
  reliefweb: "ReliefWeb",
  twitter: "Twitter/X",
  manual: "Manual Entry",
};

export function DataQualityDashboard() {
  const { data, isLoading, refetch, isFetching } = useQuality();

  if (isLoading) {
    return (
      <div className="p-4 space-y-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="skeleton h-32 rounded-md" />
        ))}
      </div>
    );
  }

  const quality = data?.quality_by_source ?? [];
  const health = data?.source_health ?? [];
  const overallScore = data?.overall_health_score ?? 0;

  const getHealthForSource = (source: string): SourceHealth | undefined =>
    health.find((h) => h.source === source);

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-cr flex items-center justify-between">
        <div>
          <h2 className="text-sm font-syne font-bold text-cr-text tracking-wide">Data Quality</h2>
          <div className="flex items-center gap-2 mt-0.5">
            <span className="text-[10px] font-mono text-cr-muted">Overall Health:</span>
            <span
              className={`text-[10px] font-mono font-bold ${
                overallScore >= 0.8 ? "text-cr-low" : overallScore >= 0.6 ? "text-cr-medium" : "text-cr-critical"
              }`}
            >
              {(overallScore * 100).toFixed(1)}%
            </span>
          </div>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="p-1.5 hover:bg-white/5 rounded-sm text-cr-muted hover:text-cr-accent transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? "radar-spin" : ""}`} />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-4">
        <div className="grid grid-cols-1 gap-3">
          {quality.map((q, i) => {
            const sh = getHealthForSource(q.source);
            return (
              <motion.div
                key={q.source}
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.08 }}
                className="glass-panel rounded-md p-4"
              >
                <div className="flex items-center justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <Database className="w-3.5 h-3.5 text-cr-accent" />
                    <span className="text-xs font-syne font-bold text-cr-text">
                      {SOURCE_LABELS[q.source as IngestionSource] ?? q.source}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    {sh && (
                      <div className="flex items-center gap-1.5">
                        {sh.circuit_breaker_open ? (
                          <span className="text-[9px] font-mono text-cr-critical border border-cr-critical/30 px-1.5 py-0.5 rounded-sm">CB OPEN</span>
                        ) : sh.is_healthy ? (
                          <span className="flex items-center gap-1 text-[9px] font-mono text-cr-low">
                            <Wifi className="w-3 h-3" /> HEALTHY
                          </span>
                        ) : (
                          <span className="flex items-center gap-1 text-[9px] font-mono text-cr-critical">
                            <XCircle className="w-3 h-3" /> UNHEALTHY
                          </span>
                        )}
                      </div>
                    )}
                    <ScoreBadge score={q.overall_score} />
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 mb-3">
                  <QualityBar label="Completeness" value={q.completeness_score} />
                  <QualityBar label="Freshness" value={q.freshness_score} />
                  <QualityBar label="Consistency" value={q.consistency_score} />
                  <QualityBar label="Validity" value={q.validity_score} />
                </div>

                <div className="grid grid-cols-3 gap-2 text-[10px] font-mono border-t border-cr pt-3">
                  <div>
                    <span className="text-cr-dim block">Records</span>
                    <span className="text-cr-muted font-bold">{q.record_count.toLocaleString()}</span>
                  </div>
                  <div>
                    <span className="text-cr-dim block">Null Rate</span>
                    <span className={`font-bold ${q.null_rate > 0.1 ? "text-cr-critical" : "text-cr-muted"}`}>
                      {(q.null_rate * 100).toFixed(1)}%
                    </span>
                  </div>
                  <div>
                    <span className="text-cr-dim block">Dup Rate</span>
                    <span className={`font-bold ${q.duplicate_rate > 0.05 ? "text-cr-medium" : "text-cr-muted"}`}>
                      {(q.duplicate_rate * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>

                {q.schema_drift_detected && (
                  <div className="flex items-center gap-1.5 mt-2 text-[10px] font-mono text-cr-medium">
                    <AlertTriangle className="w-3 h-3" />
                    Schema drift detected
                  </div>
                )}

                {sh && (
                  <div className="mt-3 pt-3 border-t border-cr grid grid-cols-2 gap-2 text-[10px] font-mono">
                    <div>
                      <span className="text-cr-dim block">Last Success</span>
                      <span className="text-cr-muted">
                        {sh.last_successful_fetch
                          ? formatDistanceToNow(new Date(sh.last_successful_fetch), { addSuffix: true })
                          : "Never"}
                      </span>
                    </div>
                    <div>
                      <span className="text-cr-dim block">Avg Response</span>
                      <span className="text-cr-muted">{sh.average_response_ms.toFixed(0)}ms</span>
                    </div>
                    <div>
                      <span className="text-cr-dim block">24h Ingested</span>
                      <span className="text-cr-muted">{sh.events_ingested_24h.toLocaleString()}</span>
                    </div>
                    <div>
                      <span className="text-cr-dim block">Failures</span>
                      <span className={sh.consecutive_failures > 0 ? "text-cr-critical font-bold" : "text-cr-muted"}>
                        {sh.consecutive_failures}
                      </span>
                    </div>
                  </div>
                )}
              </motion.div>
            );
          })}
        </div>

        {quality.length === 0 && (
          <div className="flex flex-col items-center justify-center h-64 gap-3 text-cr-muted">
            <Database className="w-10 h-10 opacity-20" />
            <p className="text-xs font-mono">No quality metrics yet</p>
            <p className="text-[10px] font-mono text-cr-dim">Metrics are computed hourly</p>
          </div>
        )}
      </div>
    </div>
  );
}

function QualityBar({ label, value }: { label: string; value: number }) {
  const color =
    value >= 0.85 ? "#22c55e" : value >= 0.6 ? "#eab308" : "#ef4444";
  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <span className="text-[9px] font-mono text-cr-dim uppercase">{label}</span>
        <span className="text-[9px] font-mono font-bold" style={{ color }}>
          {(value * 100).toFixed(0)}%
        </span>
      </div>
      <div className="h-1 bg-cr-deep rounded-full overflow-hidden">
        <motion.div
          className="h-full rounded-full"
          style={{ backgroundColor: color }}
          initial={{ width: 0 }}
          animate={{ width: `${value * 100}%` }}
          transition={{ duration: 0.8 }}
        />
      </div>
    </div>
  );
}

function ScoreBadge({ score }: { score: number }) {
  const pct = Math.round(score * 100);
  const color =
    pct >= 85 ? "text-cr-low border-cr-low/30 bg-cr-low/10" :
    pct >= 60 ? "text-cr-medium border-cr-medium/30 bg-cr-medium/10" :
    "text-cr-critical border-cr-critical/30 bg-cr-critical/10";
  return (
    <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-sm border ${color}`}>
      {pct}%
    </span>
  );
}
