"use client";

import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Globe,
  Map,
  Shield,
  Zap,
  Database,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { useUIStore } from "@/stores";

const NAV_ITEMS = [
  { id: "map", label: "Global Map", icon: Map, shortLabel: "MAP" },
  { id: "events", label: "Event Feed", icon: Globe, shortLabel: "FEED" },
  { id: "trends", label: "Trend Analysis", icon: BarChart3, shortLabel: "TREND" },
  { id: "alerts", label: "Alert Center", icon: AlertTriangle, shortLabel: "ALERT" },
  { id: "models", label: "ML Models", icon: Zap, shortLabel: "ML" },
  { id: "quality", label: "Data Quality", icon: Database, shortLabel: "DQ" },
] as const;

export function Sidebar() {
  const { sidebarOpen, activePanel, setSidebarOpen, setActivePanel } = useUIStore();

  return (
    <motion.aside
      animate={{ width: sidebarOpen ? 200 : 56 }}
      transition={{ duration: 0.2, ease: "easeInOut" }}
      className="relative z-40 h-full glass-panel border-r border-cr flex flex-col shrink-0 overflow-hidden"
    >
      <div className="flex flex-col gap-1 p-2 flex-1 mt-2">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activePanel === item.id;
          return (
            <motion.button
              key={item.id}
              onClick={() => setActivePanel(item.id as typeof activePanel)}
              whileHover={{ x: 2 }}
              className={`
                relative flex items-center gap-3 px-2 py-2.5 rounded text-left transition-all duration-150
                ${isActive
                  ? "bg-cr-accent/15 border border-cr-accent/30 text-cr-text"
                  : "hover:bg-cr-elevated border border-transparent text-cr-text-muted hover:text-cr-text"
                }
              `}
            >
              {isActive && (
                <motion.div
                  layoutId="active-indicator"
                  className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-6 bg-cr-accent rounded-r"
                />
              )}
              <Icon className={`w-4 h-4 shrink-0 ${isActive ? "text-cr-accent" : ""}`} />
              {sidebarOpen && (
                <motion.span
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="text-xs font-syne font-medium truncate"
                >
                  {item.label}
                </motion.span>
              )}
              {!sidebarOpen && (
                <span className="sr-only">{item.label}</span>
              )}
            </motion.button>
          );
        })}
      </div>

      <div className="p-2 border-t border-cr">
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          className="w-full flex items-center justify-center p-2 rounded hover:bg-cr-elevated transition-colors text-cr-text-muted hover:text-cr-text"
        >
          {sidebarOpen ? <ChevronLeft className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
        </button>
      </div>
    </motion.aside>
  );
}
