"use client";

import { useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, ExternalLink, TrendingUp, AlertTriangle, BarChart2, Brain, Globe, Clock, Users, Zap } from "lucide-react";
import { formatDistanceToNow, format } from "date-fns";
import { useEventStore } from "@/stores";
import { useEvent, useEventPredictions, useSimilarEvents } from "@/hooks/useQueries";
import { SEVERITY_COLORS, EVENT_TYPE_ICONS } from "@/types";
import type { SeverityLevel } from "@/types";

export function EventDetailDrawer() {
  const { selectedEventId, setSelectedEventId } = useEventStore();
  const { data: event, isLoading } = useEvent(selectedEventId);
  const { data: prediction } = useEventPredictions(selectedEventId);
  const { data: similar } = useSimilarEvents(selectedEventId);

  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedEventId(null);
    };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [setSelectedEventId]);

  return (
    <AnimatePresence>
      {selectedEventId && (
        <>
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setSelectedEventId(null)}
            className="fixed inset-0 bg-black/40 z-40"
          />
          <motion.div
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 30, stiffness: 300 }}
            className="fixed right-0 top-0 bottom-0 w-full max-w-lg glass-panel-elevated border-l border-cr-bright z-50 overflow-y-auto scrollbar-thin"
          >
            {isLoading ? (
              <DrawerSkeleton />
            ) : event ? (
              <DrawerContent
                event={event}
                prediction={prediction ?? event.escalation_prediction ?? null}
                similar={similar ?? []}
                onClose={() => setSelectedEventId(null)}
                setSelectedEventId={setSelectedEventId}
              />
            ) : (
              <div className="flex items-center justify-center h-full text-cr-muted">
                <p className="font-mono text-sm">Event not found</p>
              </div>
            )}
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}

function DrawerContent({ event, prediction, similar, onClose, setSelectedEventId }: {
  event: import("@/types").CrisisEvent;
  prediction: import("@/types").EscalationPrediction | null;
  similar: import("@/types").CrisisEvent[];
  onClose: () => void;
  setSelectedEventId: (id: string | null) => void;
}) {
  const severity = event.severity_score;
  const severityColor = severity ? SEVERITY_COLORS[severity.severity_level as SeverityLevel] : "#6b7280";
  const anomaly = event.anomaly_detection;
  const nlp = event.nlp_summary;

  return (
    <div className="flex flex-col h-full">
      <div className="sticky top-0 bg-cr-elevated/90 backdrop-blur-sm border-b border-cr px-6 py-4 z-10">
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="text-xl">{EVENT_TYPE_ICONS[event.event_type]}</span>
              <span className="data-tag">{event.event_type}</span>
              <span className="data-tag">{event.source}</span>
              <StatusBadge status={event.status} />
            </div>
            <h2 className="text-sm font-syne font-bold text-cr-text leading-snug">{event.title}</h2>
          </div>
          <button
            onClick={onClose}
            className="p-2 hover:bg-white/5 rounded-sm text-cr-muted hover:text-cr-text transition-colors flex-shrink-0"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="flex-1 p-6 space-y-6">
        {severity && (
          <Section icon={<Zap className="w-3.5 h-3.5" />} title="Severity Assessment">
            <div className="flex items-end gap-4 mb-4">
              <div>
                <div className="text-4xl font-mono font-bold tabular-nums" style={{ color: severityColor }}>
                  {severity.score.toFixed(1)}
                </div>
                <div className="text-[10px] font-mono text-cr-muted">out of 10</div>
              </div>
              <div className="flex-1">
                <div className="relative h-2 bg-cr-deep rounded-full overflow-hidden mb-1">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={{ width: `${severity.score * 10}%` }}
                    transition={{ delay: 0.2, duration: 0.8, ease: "easeOut" }}
                    className="absolute inset-y-0 left-0 rounded-full"
                    style={{ backgroundColor: severityColor }}
                  />
                </div>
                <div className="flex justify-between text-[9px] font-mono text-cr-dim">
                  <span>CI: {severity.confidence_lower.toFixed(1)}</span>
                  <span className="capitalize font-bold" style={{ color: severityColor }}>
                    {severity.severity_level}
                  </span>
                  <span>{severity.confidence_upper.toFixed(1)}</span>
                </div>
              </div>
            </div>

            {Object.keys(severity.feature_contributions).length > 0 && (
              <div className="space-y-2">
                <p className="text-[10px] font-mono text-cr-dim uppercase tracking-widest">Feature Contributions</p>
                {Object.entries(severity.feature_contributions)
                  .sort(([, a], [, b]) => b - a)
                  .slice(0, 6)
                  .map(([key, value]) => (
                    <FeatureBar key={key} label={key.replace(/_/g, " ")} value={value} max={3.5} />
                  ))}
              </div>
            )}
          </Section>
        )}

        {prediction && (
          <Section icon={<TrendingUp className="w-3.5 h-3.5" />} title="7-Day Escalation Forecast">
            <div className="flex items-center gap-4 mb-4">
              <div className="relative w-20 h-20">
                <svg viewBox="0 0 80 80" className="w-full h-full -rotate-90">
                  <circle cx="40" cy="40" r="34" fill="none" stroke="rgba(255,255,255,0.05)" strokeWidth="8" />
                  <motion.circle
                    cx="40" cy="40" r="34"
                    fill="none"
                    stroke={prediction.probability_7d > 0.7 ? "#ef4444" : prediction.probability_7d > 0.4 ? "#f97316" : "#22c55e"}
                    strokeWidth="8"
                    strokeLinecap="round"
                    strokeDasharray={`${2 * Math.PI * 34}`}
                    initial={{ strokeDashoffset: 2 * Math.PI * 34 }}
                    animate={{ strokeDashoffset: 2 * Math.PI * 34 * (1 - prediction.probability_7d) }}
                    transition={{ delay: 0.3, duration: 1, ease: "easeOut" }}
                  />
                </svg>
                <div className="absolute inset-0 flex items-center justify-center">
                  <span className="text-sm font-mono font-bold text-cr-text">
                    {(prediction.probability_7d * 100).toFixed(0)}%
                  </span>
                </div>
              </div>
              <div className="flex-1">
                <p className="text-[10px] font-mono text-cr-dim uppercase mb-2">Top Factors</p>
                {prediction.top_factors.slice(0, 4).map((f, i) => (
                  <div key={i} className="flex items-center gap-2 mb-1">
                    <span className={`text-[10px] font-mono ${f.direction === "increases" ? "text-cr-critical" : "text-cr-low"}`}>
                      {f.direction === "increases" ? "▲" : "▼"}
                    </span>
                    <span className="text-[10px] font-mono text-cr-muted truncate">{f.factor}</span>
                    <span className="text-[10px] font-mono text-cr-dim ml-auto">
                      {f.magnitude.toFixed(3)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
            {prediction.reasoning && (
              <p className="text-xs text-cr-muted leading-relaxed border-t border-cr pt-3">{prediction.reasoning}</p>
            )}
          </Section>
        )}

        <Section icon={<Globe className="w-3.5 h-3.5" />} title="Event Details">
          <div className="grid grid-cols-2 gap-3">
            <DetailItem label="Location" value={event.location_name || "Unknown"} />
            <DetailItem label="Country" value={event.country_code || "—"} />
            {event.magnitude != null && <DetailItem label="Magnitude" value={`${event.magnitude.toFixed(1)} ${event.magnitude_unit}`} />}
            {event.affected_population != null && <DetailItem label="Affected Pop." value={event.affected_population.toLocaleString()} />}
            {event.casualty_count != null && <DetailItem label="Casualties" value={event.casualty_count.toLocaleString()} />}
            {event.displacement_count != null && <DetailItem label="Displaced" value={event.displacement_count.toLocaleString()} />}
            {event.affected_area_km2 != null && <DetailItem label="Area (km²)" value={event.affected_area_km2.toLocaleString()} />}
            <DetailItem label="Confidence" value={`${(event.confidence_score * 100).toFixed(0)}%`} />
          </div>
        </Section>

        <Section icon={<Clock className="w-3.5 h-3.5" />} title="Timeline">
          <div className="space-y-2 font-mono text-xs">
            <TimelineItem label="Occurred" value={format(new Date(event.occurred_at), "PPpp")} sub={formatDistanceToNow(new Date(event.occurred_at), { addSuffix: true })} />
            <TimelineItem label="Ingested" value={format(new Date(event.ingested_at), "PPpp")} />
          </div>
        </Section>

        {anomaly && anomaly.is_anomaly && (
          <Section icon={<AlertTriangle className="w-3.5 h-3.5 text-cr-critical" />} title="Anomaly Detected">
            <div className="flex items-center gap-3 mb-2">
              <div className="flex-1 h-1.5 bg-cr-deep rounded-full overflow-hidden">
                <motion.div
                  className="h-full bg-cr-critical"
                  initial={{ width: 0 }}
                  animate={{ width: `${anomaly.anomaly_score * 100}%` }}
                  transition={{ delay: 0.3, duration: 0.8 }}
                />
              </div>
              <span className="text-xs font-mono text-cr-critical font-bold">
                {(anomaly.anomaly_score * 100).toFixed(1)}%
              </span>
            </div>
            <p className="text-[10px] font-mono text-cr-muted">{anomaly.anomaly_type.replace(/_/g, " ")}</p>
            {anomaly.description && (
              <p className="text-xs text-cr-muted mt-2 leading-relaxed">{anomaly.description}</p>
            )}
          </Section>
        )}

        {nlp && (
          <Section icon={<Brain className="w-3.5 h-3.5" />} title="NLP Analysis">
            {nlp.summary_text && (
              <p className="text-xs text-cr-muted leading-relaxed mb-3">{nlp.summary_text}</p>
            )}
            <div className="flex items-center gap-3 mb-3">
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-mono text-cr-dim">SENTIMENT</span>
                <span className={`text-[10px] font-mono font-bold ${
                  nlp.sentiment_label === "positive" ? "text-cr-low" :
                  nlp.sentiment_label === "negative" ? "text-cr-critical" : "text-cr-muted"
                }`}>{nlp.sentiment_label}</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="text-[10px] font-mono text-cr-dim">LANG</span>
                <span className="text-[10px] font-mono text-cr-muted uppercase">{nlp.detected_language}</span>
              </div>
            </div>
            {nlp.keywords.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {nlp.keywords.slice(0, 10).map((kw) => (
                  <span key={kw} className="data-tag">{kw}</span>
                ))}
              </div>
            )}
          </Section>
        )}

        {similar.length > 0 && (
          <Section icon={<BarChart2 className="w-3.5 h-3.5" />} title="Similar Historical Events">
            <div className="space-y-2">
              {similar.slice(0, 5).map((e) => (
                <div key={e.id} onClick={() => setSelectedEventId(e.id)} className="flex items-center gap-2 p-2 bg-cr-deep rounded-sm border border-cr hover:border-cr-bright transition-colors cursor-pointer group">
                  <span className="text-sm">{EVENT_TYPE_ICONS[e.event_type]}</span>
                  <div className="flex-1 min-w-0">
                    <p className="text-[10px] font-mono text-cr-muted truncate group-hover:text-cr-text transition-colors">
                      {e.title}
                    </p>
                    <p className="text-[9px] font-mono text-cr-dim">
                      {format(new Date(e.occurred_at), "MMM yyyy")}
                    </p>
                  </div>
                  {e.severity_score && (
                    <span className="text-[10px] font-mono font-bold" style={{ color: SEVERITY_COLORS[e.severity_score.severity_level as SeverityLevel] }}>
                      {e.severity_score.score.toFixed(1)}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </Section>
        )}

        {event.source_url && (
          <a
            href={event.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-2 text-xs font-mono text-cr-accent hover:text-white transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5" />
            View original source
          </a>
        )}
      </div>
    </div>
  );
}

function Section({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="glass-panel rounded-md p-4">
      <div className="flex items-center gap-2 mb-3">
        <span className="text-cr-accent">{icon}</span>
        <h3 className="text-xs font-syne font-bold text-cr-text uppercase tracking-widest">{title}</h3>
      </div>
      {children}
    </div>
  );
}

function FeatureBar({ label, value, max }: { label: string; value: number; max: number }) {
  const pct = Math.min(100, (Math.abs(value) / max) * 100);
  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] font-mono text-cr-muted w-36 truncate capitalize">{label}</span>
      <div className="flex-1 h-1 bg-cr-deep rounded-full overflow-hidden">
        <motion.div
          className="h-full bg-cr-accent/60 rounded-full"
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.6 }}
        />
      </div>
      <span className="text-[10px] font-mono text-cr-dim w-10 text-right tabular-nums">
        {value.toFixed(3)}
      </span>
    </div>
  );
}

function DetailItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-[9px] font-mono text-cr-dim uppercase tracking-widest mb-0.5">{label}</p>
      <p className="text-xs font-mono text-cr-text">{value}</p>
    </div>
  );
}

function TimelineItem({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="flex items-start gap-3">
      <div className="w-1.5 h-1.5 rounded-full bg-cr-accent mt-1.5 flex-shrink-0" />
      <div>
        <span className="text-cr-dim">{label}: </span>
        <span className="text-cr-muted">{value}</span>
        {sub && <p className="text-cr-dim text-[10px]">{sub}</p>}
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    active: "text-cr-low border-cr-low/30 bg-cr-low/10",
    monitoring: "text-cr-medium border-cr-medium/30 bg-cr-medium/10",
    resolved: "text-cr-muted border-cr-muted/30 bg-cr-muted/10",
    archived: "text-cr-dim border-cr-dim/30",
  };
  return (
    <span className={`text-[9px] font-mono px-1.5 py-0.5 rounded-sm border uppercase tracking-widest ${colors[status] ?? ""}`}>
      {status}
    </span>
  );
}

function DrawerSkeleton() {
  return (
    <div className="p-6 space-y-4">
      <div className="skeleton h-4 w-32 rounded" />
      <div className="skeleton h-6 w-full rounded" />
      <div className="skeleton h-6 w-3/4 rounded" />
      <div className="h-px bg-cr-border my-4" />
      <div className="skeleton h-24 w-full rounded" />
      <div className="skeleton h-24 w-full rounded" />
      <div className="skeleton h-32 w-full rounded" />
    </div>
  );
}
