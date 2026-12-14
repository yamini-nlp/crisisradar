"use client";

import { motion } from "framer-motion";
import { Brain, Activity, BarChart2, CheckCircle, Clock, Cpu } from "lucide-react";
import { format } from "date-fns";
import { useModels } from "@/hooks/useQueries";
import type { ModelVersion } from "@/types";

const METRIC_LABELS: Record<string, string> = {
  auc: "AUC-ROC",
  precision: "Precision",
  recall: "Recall",
  f1: "F1 Score",
  calibration: "Calibration",
  mse: "MSE",
  mae: "MAE",
  r2: "R²",
};

const METRIC_COLORS: Record<string, string> = {
  auc: "#2563ff",
  precision: "#22c55e",
  recall: "#f97316",
  f1: "#a855f7",
  calibration: "#06b6d4",
  mse: "#ef4444",
  mae: "#eab308",
  r2: "#22c55e",
};

export function MLModelDashboard() {
  const { data: models, isLoading } = useModels();

  if (isLoading) {
    return (
      <div className="p-4 space-y-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <div key={i} className="skeleton h-40 rounded-md" />
        ))}
      </div>
    );
  }

  const activeModels = (models ?? []).filter((m) => m.is_active);
  const allModels = models ?? [];

  if (allModels.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center h-full gap-3 text-cr-muted p-8">
        <Brain className="w-12 h-12 opacity-20" />
        <p className="text-sm font-syne font-semibold">No ML Models Registered</p>
        <p className="text-xs font-mono text-cr-dim text-center">
          Train and register models using the ML pipeline. Active models will appear here with performance metrics.
        </p>
        <div className="glass-panel rounded-md p-4 mt-4 w-full max-w-sm text-[10px] font-mono text-cr-muted space-y-1">
          <p className="text-cr-dim uppercase tracking-widest mb-2">Built-in Models</p>
          <ModelPlaceholder name="Severity Scoring Engine" type="rule-based + xgboost" status="active" />
          <ModelPlaceholder name="Escalation Forecaster" type="xgboost + shap" status="active" />
          <ModelPlaceholder name="Anomaly Detector" type="isolation forest" status="active" />
          <ModelPlaceholder name="NLP Processor" type="distilbert + spacy" status="active" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-cr">
        <h2 className="text-sm font-syne font-bold text-cr-text tracking-wide">ML Model Registry</h2>
        <p className="text-[10px] font-mono text-cr-muted mt-0.5">
          {activeModels.length} active · {allModels.length} total versions
        </p>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin p-4 space-y-4">
        {allModels.map((model, i) => (
          <ModelCard key={model.id} model={model} index={i} />
        ))}
      </div>
    </div>
  );
}

function ModelCard({ model, index }: { model: ModelVersion; index: number }) {
  const hasMetrics = Object.keys(model.metrics).length > 0;
  const hasFeatureImportance = Object.keys(model.feature_importance).length > 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.08 }}
      className={`glass-panel rounded-md p-4 border ${
        model.is_active ? "border-cr-accent/30" : "border-cr"
      }`}
    >
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-2">
          <Brain className={`w-4 h-4 ${model.is_active ? "text-cr-accent" : "text-cr-muted"}`} />
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-syne font-bold text-cr-text">{model.model_name}</span>
              {model.is_active && (
                <span className="text-[9px] font-mono text-cr-accent border border-cr-accent/30 bg-cr-accent/10 px-1.5 py-0.5 rounded-sm">
                  ACTIVE
                </span>
              )}
            </div>
            <p className="text-[10px] font-mono text-cr-dim">
              v{model.version} · {model.model_type}
            </p>
          </div>
        </div>
        <div className="text-right text-[10px] font-mono text-cr-dim">
          <p>{model.training_samples.toLocaleString()} samples</p>
          <p>{(model.training_duration_seconds ?? 0).toFixed(1)}s training</p>
        </div>
      </div>

      {hasMetrics && (
        <div className="mb-3">
          <p className="text-[9px] font-mono text-cr-dim uppercase tracking-widest mb-2">Performance Metrics</p>
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(model.metrics).filter(([, value]) => typeof value === "number").map(([key, value]) => (
              <MetricTile
                key={key}
                label={METRIC_LABELS[key] ?? key.toUpperCase()}
                value={value}
                color={METRIC_COLORS[key] ?? "#6b7280"}
              />
            ))}
          </div>
        </div>
      )}

      {hasFeatureImportance && (
        <div>
          <p className="text-[9px] font-mono text-cr-dim uppercase tracking-widest mb-2">Feature Importance</p>
          <div className="space-y-1.5">
            {Object.entries(model.feature_importance)
              .sort(([, a], [, b]) => b - a)
              .slice(0, 8)
              .map(([feat, importance]) => {
                const max = Math.max(...Object.values(model.feature_importance));
                return (
                  <div key={feat} className="flex items-center gap-2">
                    <span className="text-[9px] font-mono text-cr-muted w-36 truncate capitalize">
                      {feat.replace(/_/g, " ")}
                    </span>
                    <div className="flex-1 h-1 bg-cr-deep rounded-full overflow-hidden">
                      <motion.div
                        className="h-full bg-cr-accent/60 rounded-full"
                        initial={{ width: 0 }}
                        animate={{ width: `${(importance / max) * 100}%` }}
                        transition={{ duration: 0.7, delay: 0.2 }}
                      />
                    </div>
                    <span className="text-[9px] font-mono text-cr-dim tabular-nums w-12 text-right">
                      {(importance * 100).toFixed(1)}%
                    </span>
                  </div>
                );
              })}
          </div>
        </div>
      )}

      <div className="flex items-center gap-4 mt-3 pt-3 border-t border-cr text-[10px] font-mono text-cr-dim">
        <div className="flex items-center gap-1">
          <Clock className="w-3 h-3" />
          {format(new Date(model.created_at), "MMM d, yyyy")}
        </div>
        {model.deployed_at && (
          <div className="flex items-center gap-1">
            <Activity className="w-3 h-3" />
            Deployed {format(new Date(model.deployed_at), "MMM d, yyyy")}
          </div>
        )}
      </div>
    </motion.div>
  );
}

function MetricTile({ label, value, color }: { label: string; value: number; color: string }) {
  const displayValue = value <= 1 ? `${(value * 100).toFixed(1)}%` : value.toFixed(4);
  const pct = Math.min(value <= 1 ? value * 100 : (value / 10) * 100, 100);

  return (
    <div className="bg-cr-deep rounded-sm p-2 border border-cr">
      <div className="flex items-center justify-between mb-1">
        <span className="text-[9px] font-mono text-cr-dim">{label}</span>
        <span className="text-[10px] font-mono font-bold" style={{ color }}>
          {displayValue}
        </span>
      </div>
      <div className="h-0.5 bg-cr-surface rounded-full overflow-hidden">
        <motion.div
          className="h-full rounded-full"
          style={{ backgroundColor: color }}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.8 }}
        />
      </div>
    </div>
  );
}

function ModelPlaceholder({ name, type, status }: { name: string; type: string; status: string }) {
  return (
    <div className="flex items-center justify-between py-1.5 border-b border-cr last:border-0">
      <div>
        <p className="text-cr-muted">{name}</p>
        <p className="text-cr-dim">{type}</p>
      </div>
      <span className="text-cr-low flex items-center gap-1">
        <CheckCircle className="w-3 h-3" /> {status}
      </span>
    </div>
  );
}