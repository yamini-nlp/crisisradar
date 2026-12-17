"use client";

import { forwardRef, useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { formatDistanceToNow } from "date-fns";
import { Search, Filter, RefreshCw, AlertTriangle, ChevronRight, X } from "lucide-react";
import { useEventStore, useMapStore } from "@/stores";
import { useEvents } from "@/hooks/useQueries";
import type { CrisisEvent, EventType, SeverityLevel } from "@/types";
import { EVENT_TYPE_ICONS, SEVERITY_COLORS } from "@/types";

const ALL_EVENT_TYPES: EventType[] = [
  "earthquake", "wildfire", "flood", "hurricane", "tornado", "tsunami", "volcanic", "drought",
  "landslide", "conflict", "epidemic", "industrial", "unknown",
];

export function EventFeed() {
  const { filters, setFilters, selectedEventId, setSelectedEventId } = useEventStore();
  const { flyToEvent } = useMapStore();
  const [searchInput, setSearchInput] = useState("");
  const [showFilters, setShowFilters] = useState(false);
  const setFiltersRef = useRef(setFilters);
  setFiltersRef.current = setFilters;
  const searchMounted = useRef(false);

  useEffect(() => {
    if (!searchMounted.current) {
      searchMounted.current = true;
      return;
    }
    const timer = setTimeout(() => {
      setFiltersRef.current({ search_query: searchInput || undefined });
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const { data, isLoading, refetch, isFetching } = useEvents(filters);
  const events = data?.items ?? [];
  const total = data?.total ?? 0;

  const handleSearch = (v: string) => {
    setSearchInput(v);
  };

  const handleEventClick = (event: CrisisEvent) => {
    setSelectedEventId(event.id);
    if (event.location) flyToEvent(event);
  };

  const handleTypeFilter = (type: EventType) => {
    const current = filters.event_types ?? [];
    const updated = current.includes(type)
      ? current.filter((t) => t !== type)
      : [...current, type];
    setFilters({ event_types: updated.length ? updated : undefined });
  };

  const clearFilters = () => {
    setFilters({ event_types: undefined, min_severity: undefined, search_query: undefined, status: undefined });
    setSearchInput("");
  };

  const activeFilterCount =
    (filters.event_types?.length ?? 0) +
    (filters.min_severity !== undefined ? 1 : 0) +
    (filters.search_query ? 1 : 0) +
    (filters.status ? 1 : 0);

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3 border-b border-cr">
        <div className="flex items-center justify-between mb-3">
          <div>
            <h2 className="text-sm font-syne font-bold text-cr-text tracking-wide">Event Feed</h2>
            <p className="text-[10px] font-mono text-cr-muted mt-0.5">
              {total.toLocaleString()} events · live
            </p>
          </div>
          <div className="flex items-center gap-2">
            {activeFilterCount > 0 && (
              <button onClick={clearFilters} className="text-[10px] font-mono text-cr-muted hover:text-cr-critical flex items-center gap-1">
                <X className="w-3 h-3" />
                {activeFilterCount} filter{activeFilterCount > 1 ? "s" : ""}
              </button>
            )}
            <button
              onClick={() => refetch()}
              disabled={isFetching}
              className="p-1.5 hover:bg-white/5 rounded-sm text-cr-muted hover:text-cr-accent transition-colors"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${isFetching ? "radar-spin" : ""}`} />
            </button>
            <button
              onClick={() => setShowFilters(!showFilters)}
              className={`relative p-1.5 hover:bg-white/5 rounded-sm transition-colors ${showFilters ? "text-cr-accent" : "text-cr-muted"}`}
            >
              <Filter className="w-3.5 h-3.5" />
              {activeFilterCount > 0 && (
                <span className="absolute -top-0.5 -right-0.5 w-3.5 h-3.5 bg-cr-accent text-white text-[8px] rounded-full flex items-center justify-center">
                  {activeFilterCount}
                </span>
              )}
            </button>
          </div>
        </div>

        <div className="relative">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-cr-dim" />
          <input
            value={searchInput}
            onChange={(e) => handleSearch(e.target.value)}
            placeholder="Search events..."
            className="w-full pl-8 pr-3 py-2 bg-cr-deep border border-cr rounded-sm text-xs font-mono text-cr-text placeholder:text-cr-dim focus:outline-none focus:border-cr-accent/50 transition-colors"
          />
        </div>

        <AnimatePresence>
          {showFilters && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="pt-3 space-y-3">
                <div>
                  <p className="text-[10px] font-mono text-cr-dim uppercase tracking-widest mb-2">Event Type</p>
                  <div className="flex flex-wrap gap-1.5">
                    {ALL_EVENT_TYPES.map((type) => {
                      const active = filters.event_types?.includes(type);
                      return (
                        <button
                          key={type}
                          onClick={() => handleTypeFilter(type)}
                          className={`text-[10px] font-mono px-2 py-1 rounded-sm border transition-all ${
                            active
                              ? "bg-cr-accent/15 border-cr-accent/40 text-cr-accent"
                              : "border-cr text-cr-muted hover:border-cr-bright hover:text-cr-text"
                          }`}
                        >
                          {EVENT_TYPE_ICONS[type]} {type}
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <p className="text-[10px] font-mono text-cr-dim uppercase tracking-widest mb-2">
                    Min Severity: {filters.min_severity?.toFixed(1) ?? "0.0"}
                  </p>
                  <input
                    type="range"
                    min={0}
                    max={10}
                    step={0.5}
                    value={filters.min_severity ?? 0}
                    onChange={(e) =>
                      setFilters({ min_severity: parseFloat(e.target.value) || undefined })
                    }
                    className="w-full accent-cr-accent h-1"
                  />
                </div>

                <div>
                  <p className="text-[10px] font-mono text-cr-dim uppercase tracking-widest mb-2">Status</p>
                  <div className="flex gap-1.5">
                    {["active", "monitoring", "resolved"].map((s) => (
                      <button
                        key={s}
                        onClick={() => setFilters({ status: filters.status === s ? undefined : s as any })}
                        className={`text-[10px] font-mono px-2 py-1 rounded-sm border transition-all capitalize ${
                          filters.status === s
                            ? "bg-cr-accent/15 border-cr-accent/40 text-cr-accent"
                            : "border-cr text-cr-muted hover:border-cr-bright"
                        }`}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {isLoading ? (
          <div className="p-4 space-y-3">
            {Array.from({ length: 8 }).map((_, i) => (
              <EventSkeleton key={i} />
            ))}
          </div>
        ) : events.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full gap-3 text-cr-muted">
            <AlertTriangle className="w-8 h-8 opacity-30" />
            <p className="text-xs font-mono">No events match filters</p>
          </div>
        ) : (
          <div className="p-2 space-y-1">
            <AnimatePresence mode="popLayout">
              {events.map((event, i) => (
                <EventCard
                  key={event.id}
                  event={event}
                  index={i}
                  selected={selectedEventId === event.id}
                  onClick={() => handleEventClick(event)}
                />
              ))}
            </AnimatePresence>
          </div>
        )}
      </div>

      {data && data.total_pages > 1 && (
        <div className="px-4 py-2 border-t border-cr flex items-center justify-between">
          <button
            disabled={filters.page === 1}
            onClick={() => setFilters({ page: (filters.page ?? 1) - 1 })}
            className="text-[10px] font-mono text-cr-muted disabled:opacity-30 hover:text-cr-text transition-colors"
          >
            ← Prev
          </button>
          <span className="text-[10px] font-mono text-cr-dim">
            {filters.page ?? 1} / {data.total_pages}
          </span>
          <button
            disabled={(filters.page ?? 1) >= data.total_pages}
            onClick={() => setFilters({ page: (filters.page ?? 1) + 1 })}
            className="text-[10px] font-mono text-cr-muted disabled:opacity-30 hover:text-cr-text transition-colors"
          >
            Next →
          </button>
        </div>
      )}
    </div>
  );
}

const EventCard = forwardRef<HTMLDivElement, {
  event: CrisisEvent;
  index: number;
  selected: boolean;
  onClick: () => void;
}>(function EventCard({ event, index, selected, onClick }, ref) {
  const severity = event.severity_score;
  const severityColor = severity ? SEVERITY_COLORS[severity.severity_level as SeverityLevel] : "#6b7280";

  return (
    <motion.div
      ref={ref}
      layout
      initial={{ opacity: 0, x: -8 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: -8 }}
      transition={{ delay: index * 0.02 }}
      onClick={onClick}
      className={`relative p-3 rounded-sm border cursor-pointer transition-all duration-200 group ${
        selected
          ? "border-cr-accent/50 bg-cr-accent/8 shadow-lg shadow-cr-accent/10"
          : "border-cr hover:border-cr-bright hover:bg-white/3"
      }`}
    >
      <div
        className="absolute left-0 top-0 bottom-0 w-0.5 rounded-full transition-all"
        style={{ backgroundColor: severityColor, opacity: selected ? 1 : 0.5 }}
      />

      <div className="flex items-start justify-between gap-2 pl-2">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-1.5 mb-1">
            <span className="text-sm">{EVENT_TYPE_ICONS[event.event_type]}</span>
            <span className="text-[9px] font-mono text-cr-dim uppercase tracking-widest">
              {event.source} · {event.event_type}
            </span>
            {event.status === "active" && (
              <span className="w-1.5 h-1.5 bg-cr-low rounded-full flex-shrink-0" />
            )}
          </div>
          <p className="text-xs font-syne text-cr-text line-clamp-2 leading-snug group-hover:text-white transition-colors">
            {event.title}
          </p>
          <div className="flex items-center gap-2 mt-1.5">
            {event.location_name && (
              <span className="text-[10px] font-mono text-cr-muted truncate max-w-[120px]">
                📍 {event.location_name}
              </span>
            )}
            <span className="text-[10px] font-mono text-cr-dim">
              {formatDistanceToNow(new Date(event.occurred_at), { addSuffix: true })}
            </span>
          </div>
        </div>

        <div className="flex flex-col items-end gap-1.5 flex-shrink-0">
          {severity && (
            <div
              className="text-[11px] font-mono font-bold tabular-nums"
              style={{ color: severityColor }}
            >
              {severity.score.toFixed(1)}
            </div>
          )}
          {event.magnitude != null && (
            <span className="text-[9px] font-mono text-cr-dim">
              M{event.magnitude.toFixed(1)}
            </span>
          )}
          <ChevronRight className="w-3 h-3 text-cr-dim group-hover:text-cr-accent transition-colors" />
        </div>
      </div>
    </motion.div>
  );
});

function EventSkeleton() {
  return (
    <div className="p-3 rounded-sm border border-cr space-y-2">
      <div className="skeleton h-2 w-24 rounded" />
      <div className="skeleton h-3 w-full rounded" />
      <div className="skeleton h-3 w-3/4 rounded" />
      <div className="flex gap-2">
        <div className="skeleton h-2 w-16 rounded" />
        <div className="skeleton h-2 w-12 rounded" />
      </div>
    </div>
  );
}
