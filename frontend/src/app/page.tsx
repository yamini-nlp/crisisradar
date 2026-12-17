"use client";

import { useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { TopNav } from "@/components/layout/TopNav";
import { Sidebar } from "@/components/layout/Sidebar";
import { CrisisMap } from "@/components/map/CrisisMap";
import { EventFeed } from "@/components/events/EventFeed";
import { EventDetailDrawer } from "@/components/events/EventDetailDrawer";
import { StatsOverview } from "@/components/charts/StatsOverview";
import { TrendChart } from "@/components/charts/TrendChart";
import { AlertCenter } from "@/components/alerts/AlertCenter";
import { DataQualityDashboard } from "@/components/charts/DataQualityDashboard";
import { MLModelDashboard } from "@/components/charts/MLModelDashboard";
import { useUIStore } from "@/stores";
import { useWebSocket } from "@/hooks/useWebSocket";

const panelVariants = {
  initial: { opacity: 0, y: 6 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, y: -6 },
};

export default function DashboardPage() {
  const { activePanel } = useUIStore();
  useWebSocket();

  return (
    <div className="flex flex-col h-screen overflow-hidden">
      <TopNav />

      <div className="flex-1 flex overflow-hidden relative">
        <Sidebar />
        {activePanel === "map" && (
          <div className="w-80 flex-shrink-0 border-r border-cr overflow-hidden">
            <EventFeed />
          </div>
        )}

        <main className="flex-1 overflow-hidden relative">
          <AnimatePresence mode="wait">
            {activePanel === "map" && (
              <motion.div key="map" {...panelVariants} transition={{ duration: 0.25 }} className="absolute inset-0">
                <CrisisMap />
              </motion.div>
            )}
            {activePanel === "events" && (
              <motion.div key="events" {...panelVariants} transition={{ duration: 0.25 }} className="absolute inset-0 overflow-y-auto">
                <div className="max-w-screen-xl mx-auto p-4">
                  <StatsOverview />
                  <div className="mt-4 glass-panel rounded-md overflow-hidden" style={{ height: 500 }}>
                    <EventFeed />
                  </div>
                </div>
              </motion.div>
            )}
            {activePanel === "trends" && (
              <motion.div key="trends" {...panelVariants} transition={{ duration: 0.25 }} className="absolute inset-0 overflow-y-auto">
                <div className="max-w-screen-xl mx-auto p-4 space-y-4">
                  <StatsOverview />
                  <div className="glass-panel rounded-md" style={{ height: 420 }}>
                    <TrendChart />
                  </div>
                </div>
              </motion.div>
            )}
            {activePanel === "models" && (
              <motion.div key="models" {...panelVariants} transition={{ duration: 0.25 }} className="absolute inset-0 overflow-y-auto">
                <div className="max-w-screen-lg mx-auto p-4">
                  <MLModelDashboard />
                </div>
              </motion.div>
            )}
            {activePanel === "quality" && (
              <motion.div key="quality" {...panelVariants} transition={{ duration: 0.25 }} className="absolute inset-0 overflow-y-auto">
                <div className="max-w-screen-lg mx-auto p-4">
                  <DataQualityDashboard />
                </div>
              </motion.div>
            )}
            {activePanel === "alerts" && (
              <motion.div key="alerts" {...panelVariants} transition={{ duration: 0.25 }} className="absolute inset-0 overflow-y-auto">
                <div className="max-w-screen-lg mx-auto p-4">
                  <AlertCenter />
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </main>
      </div>

      <EventDetailDrawer />
      <ToastContainer />
    </div>
  );
}

function ToastContainer() {
  const { notificationToasts, removeToast } = useUIStore();

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 pointer-events-none">
      <AnimatePresence>
        {notificationToasts.map((toast) => (
          <motion.div
            key={toast.id}
            initial={{ opacity: 0, x: 40, scale: 0.9 }}
            animate={{ opacity: 1, x: 0, scale: 1 }}
            exit={{ opacity: 0, x: 40, scale: 0.9 }}
            className={`glass-panel-elevated rounded-sm px-4 py-3 max-w-xs pointer-events-auto border ${
              toast.type === "error"
                ? "border-cr-critical/40"
                : toast.type === "warning"
                ? "border-cr-medium/40"
                : "border-cr-accent/30"
            }`}
          >
            <div className="flex items-start gap-2">
              <div
                className={`w-1.5 h-1.5 rounded-full mt-1.5 flex-shrink-0 ${
                  toast.type === "error" ? "bg-cr-critical" : toast.type === "warning" ? "bg-cr-medium" : "bg-cr-accent"
                }`}
              />
              <p className="text-xs font-mono text-cr-text">{toast.message}</p>
              <button
                onClick={() => removeToast(toast.id)}
                className="text-cr-dim hover:text-cr-muted ml-2 flex-shrink-0 text-[10px]"
              >
                ✕
              </button>
            </div>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  );
}
