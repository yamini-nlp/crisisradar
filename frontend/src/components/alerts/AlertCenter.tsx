"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Bell, BellOff, CheckCheck, AlertTriangle, Clock, ChevronRight, Shield } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { useAlertStore, useUIStore } from "@/stores";
import { useAlerts, useAcknowledgeAlert, useCreateAlertRule } from "@/hooks/useQueries";
import type { Alert, SeverityLevel } from "@/types";
import { SEVERITY_COLORS } from "@/types";

export function AlertCenter() {
  const { isSoundEnabled, toggleSound, markAllRead } = useAlertStore();
  const { data, isLoading, refetch } = useAlerts(false);
  const { data: allAlerts } = useAlerts(undefined);
  const acknowledgeAlert = useAcknowledgeAlert();
  const createRule = useCreateAlertRule();
  const [threshold, setThreshold] = useState("");
  const thresholdValue = Number(threshold);
  const thresholdValid = threshold.trim() !== "" && Number.isFinite(thresholdValue) && thresholdValue >= 0 && thresholdValue <= 10;

  const handleCreateRule = () => {
    if (!thresholdValid) {
      useUIStore.getState().addToast("Enter a severity threshold between 0 and 10", "warning");
      return;
    }
    createRule.mutate(
      {
        name: `Severity >= ${thresholdValue}`,
        description: `Alert when severity score reaches ${thresholdValue}`,
        rule_type: "threshold",
        conditions: { min_severity: thresholdValue },
        notification_channels: [],
        cooldown_minutes: 60,
      },
      {
        onSuccess: () => {
          setThreshold("");
          useUIStore.getState().addToast(`Alert rule created (severity >= ${thresholdValue})`, "info");
        },
        onError: () => {
          useUIStore.getState().addToast("Failed to create alert rule", "error");
        },
      }
    );
  };

  const alerts = data?.items ?? [];
  const unacknowledged = alerts.filter((a) => !a.acknowledged);
  const allItems = allAlerts?.items ?? [];

  const handleAcknowledge = (id: string) => {
    acknowledgeAlert.mutate({ id, by: "analyst" });
    useAlertStore.getState().acknowledgeAlert(id);
  };

  const handleMarkAll = () => {
    unacknowledged.forEach((a) => handleAcknowledge(a.id));
    markAllRead();
  };

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-cr">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-syne font-bold text-cr-text tracking-wide">Alert Center</h2>
            <p className="text-[10px] font-mono text-cr-muted mt-0.5">
              {unacknowledged.length} unacknowledged · {allItems.length} total
            </p>
          </div>
          <div className="flex items-center gap-2">
            {unacknowledged.length > 0 && (
              <button
                onClick={handleMarkAll}
                className="flex items-center gap-1 text-[10px] font-mono text-cr-muted hover:text-cr-accent transition-colors"
              >
                <CheckCheck className="w-3.5 h-3.5" />
                Mark all read
              </button>
            )}
            <button
              onClick={toggleSound}
              className={`p-1.5 hover:bg-white/5 rounded-sm transition-colors ${isSoundEnabled ? "text-cr-accent" : "text-cr-muted"}`}
            >
              {isSoundEnabled ? <Bell className="w-3.5 h-3.5" /> : <BellOff className="w-3.5 h-3.5" />}
            </button>
          </div>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {isLoading ? (
          <div className="p-4 space-y-3">
            {Array.from({ length: 5 }).map((_, i) => (
              <div key={i} className="skeleton h-20 rounded-md" />
            ))}
          </div>
        ) : alerts.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full gap-3 text-cr-muted">
            <Shield className="w-10 h-10 opacity-20" />
            <p className="text-xs font-mono">No active alerts</p>
          </div>
        ) : (
          <div className="p-3 space-y-2">
            <AnimatePresence mode="popLayout">
              {alerts.map((alert, i) => (
                <AlertCard
                  key={alert.id}
                  alert={alert}
                  index={i}
                  onAcknowledge={() => handleAcknowledge(alert.id)}
                />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      <div className="p-4 border-t border-cr glass-panel">
        <p className="text-[10px] font-mono text-cr-dim uppercase tracking-widest mb-2">Alert Rule Quick-Add</p>
        <div className="flex gap-2">
          <input
            placeholder="Min severity threshold (0-10)"
            type="number"
            min={0}
            max={10}
            step={0.5}
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") handleCreateRule();
            }}
            className="flex-1 px-3 py-2 bg-cr-deep border border-cr rounded-sm text-xs font-mono text-cr-text placeholder:text-cr-dim focus:outline-none focus:border-cr-accent/50"
          />
          <button
            onClick={handleCreateRule}
            disabled={createRule.isPending}
            className="px-4 py-2 disabled:opacity-50 bg-cr-accent/20 border border-cr-accent/40 text-cr-accent text-[10px] font-mono rounded-sm hover:bg-cr-accent/30 transition-colors">
            Create Rule
          </button>
        </div>
      </div>
    </div>
  );
}

function AlertCard({ alert, index, onAcknowledge }: {
  alert: Alert;
  index: number;
  onAcknowledge: () => void;
}) {
  const severityColor = SEVERITY_COLORS[alert.severity as SeverityLevel] ?? "#6b7280";
  const isCritical = alert.severity === "critical" || alert.severity === "high";

  return (
    <motion.div
      layout
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ delay: index * 0.04 }}
      className={`relative p-3 rounded-sm border transition-all ${
        alert.acknowledged
          ? "border-cr opacity-50"
          : isCritical
          ? "border-cr-critical/40 bg-cr-critical/5 critical-glow"
          : "border-cr hover:border-cr-bright"
      }`}
    >
      <div
        className="absolute left-0 top-0 bottom-0 w-0.5 rounded-full"
        style={{ backgroundColor: severityColor }}
      />

      <div className="pl-2">
        <div className="flex items-start justify-between gap-2 mb-1.5">
          <div className="flex items-center gap-2 flex-1 min-w-0">
            <AlertTriangle
              className="w-3.5 h-3.5 flex-shrink-0"
              style={{ color: severityColor }}
            />
            <p className="text-xs font-syne font-semibold text-cr-text line-clamp-1">{alert.title}</p>
          </div>
          {!alert.acknowledged && (
            <button
              onClick={onAcknowledge}
              className="flex-shrink-0 p-1 hover:bg-white/5 rounded-sm text-cr-dim hover:text-cr-low transition-colors"
              title="Acknowledge"
            >
              <CheckCheck className="w-3 h-3" />
            </button>
          )}
        </div>

        <p className="text-[10px] font-mono text-cr-muted line-clamp-2 leading-relaxed">{alert.message}</p>

        <div className="flex items-center gap-3 mt-2">
          <span
            className="text-[9px] font-mono px-1.5 py-0.5 rounded-sm border uppercase tracking-widest"
            style={{ color: severityColor, borderColor: `${severityColor}33`, backgroundColor: `${severityColor}11` }}
          >
            {alert.severity}
          </span>
          <div className="flex items-center gap-1 text-[10px] font-mono text-cr-dim">
            <Clock className="w-3 h-3" />
            {formatDistanceToNow(new Date(alert.triggered_at), { addSuffix: true })}
          </div>
          <span className={`text-[9px] font-mono uppercase ${
            alert.delivery_status === "delivered" ? "text-cr-low" :
            alert.delivery_status === "failed" ? "text-cr-critical" : "text-cr-muted"
          }`}>
            {alert.delivery_status}
          </span>
        </div>
      </div>
    </motion.div>
  );
}