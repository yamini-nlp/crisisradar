"use client";

import { motion, AnimatePresence } from "framer-motion";
import { Bell, LogOut, Radio } from "lucide-react";
import { formatDistanceToNow } from "date-fns";
import { useUIStore, useWSStore } from "@/stores";
import { useAlerts, useStats } from "@/hooks/useQueries";
import { useAuthStore } from "@/stores/auth";

export function TopNav() {
  const { isConnected, lastHeartbeat, connectionCount } = useWSStore();
  const { setActivePanel } = useUIStore();
  const username = useAuthStore((s) => s.username);
  const logout = useAuthStore((s) => s.logout);
  const { data: stats } = useStats();
  const { data: pendingAlerts } = useAlerts(false);
  const unreadCount = pendingAlerts?.total ?? 0;

  return (
    <header className="relative z-50 h-12 glass-panel border-b border-cr flex items-center px-4 gap-4 shrink-0">
      <div className="flex items-center gap-2.5 mr-4">
        <div className="relative">
          <Radio className="w-5 h-5 text-cr-accent" />
          <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-cr-accent animate-ping opacity-75" />
        </div>
        <span className="font-syne font-bold text-sm tracking-widest text-cr-text uppercase">
          Crisis<span className="text-cr-accent">Radar</span>
        </span>
        <span className="data-tag">v1.0</span>
      </div>

      <div className="h-4 w-px bg-cr-border mx-1" />

      <div className="flex items-center gap-4 flex-1">
        <StatBadge label="Active" value={stats?.active_events ?? "—"} color="text-cr-critical" pulse />
        <StatBadge label="24h Events" value={stats?.events_last_24h ?? "—"} color="text-cr-text" />
        <StatBadge label="Avg Severity" value={stats ? `${stats.average_severity.toFixed(1)}/10` : "—"} color="text-cr-medium" />
        <StatBadge label="Critical" value={stats?.critical_events ?? "—"} color="text-cr-critical" />
      </div>

      <div className="flex items-center gap-3 ml-auto">
        <LiveIndicator isConnected={isConnected} lastHeartbeat={lastHeartbeat} connectionCount={connectionCount} />
        <button
          onClick={() => setActivePanel("alerts")}
          aria-label="Open alert center"
          className="relative p-1.5 rounded hover:bg-cr-elevated transition-colors"
        >
          <Bell className="w-4 h-4 text-cr-muted" />
          {unreadCount > 0 && (
            <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-cr-critical text-white text-[9px] font-bold flex items-center justify-center">
              {unreadCount > 9 ? "9+" : unreadCount}
            </span>
          )}
        </button>
        <div className="flex items-center gap-1.5 px-2 py-1 rounded bg-cr-surface border border-cr">
          <span className="font-mono text-[10px] text-cr-muted">{username}</span>
          <button onClick={logout} aria-label="Sign out" className="text-cr-muted hover:text-cr-accent">
            <LogOut className="w-3 h-3" />
          </button>
        </div>
      </div>
    </header>
  );
}

function StatBadge({ label, value, color, pulse }: { label: string; value: string | number; color: string; pulse?: boolean }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <span className="font-mono text-[9px] uppercase tracking-widest text-cr-dim">{label}</span>
      <span className={`font-mono text-sm font-bold ${color} ${pulse ? "pulse-critical" : ""}`}>{value}</span>
    </div>
  );
}

function LiveIndicator({ isConnected, lastHeartbeat, connectionCount }: { isConnected: boolean; lastHeartbeat: string | null; connectionCount: number }) {
  return (
    <div className="flex items-center gap-2">
      <AnimatePresence mode="wait">
        {isConnected ? (
          <motion.div key="conn" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-cr-low animate-pulse" />
            <span className="font-mono text-[10px] text-cr-low uppercase">Live</span>
            {connectionCount > 0 && <span className="font-mono text-[9px] text-cr-dim">· {connectionCount}</span>}
          </motion.div>
        ) : (
          <motion.div key="disc" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-cr-critical" />
            <span className="font-mono text-[10px] text-cr-critical uppercase">Offline</span>
          </motion.div>
        )}
      </AnimatePresence>
      {lastHeartbeat && (
        <span className="font-mono text-[9px] text-cr-dim hidden md:inline">
          {formatDistanceToNow(new Date(lastHeartbeat), { addSuffix: true })}
        </span>
      )}
    </div>
  );
}
