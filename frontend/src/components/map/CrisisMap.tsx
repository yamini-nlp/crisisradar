"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Layers, Thermometer, MapPin, ZoomIn, ZoomOut, Navigation2 } from "lucide-react";
import { useEventStore, useMapStore } from "@/stores";
import type { CrisisEvent } from "@/types";
import { SEVERITY_COLORS, EVENT_TYPE_ICONS } from "@/types";
import type { SeverityLevel } from "@/types";

function getSeverityColor(event: CrisisEvent): string {
  if (!event.severity_score) return "#6b7280";
  return SEVERITY_COLORS[event.severity_score.severity_level as SeverityLevel] ?? "#6b7280";
}

function getMarkerRadius(event: CrisisEvent): number {
  const score = event.severity_score?.score ?? 0;
  return Math.max(6, Math.min(20, 6 + score * 1.4));
}

export function CrisisMap() {
  const mapContainer = useRef<HTMLDivElement>(null);
  const mapRef = useRef<unknown>(null);
  const markersRef = useRef<Map<string, unknown>>(new Map());
  const heatLayerRef = useRef<unknown>(null);
  const [mapReady, setMapReady] = useState(false);
  const [hoveredEvent, setHoveredEvent] = useState<CrisisEvent | null>(null);
  const [tooltip, setTooltip] = useState<{ x: number; y: number } | null>(null);

  const {
    showHeatmap, showEventPins,
    toggleHeatmap, toggleEventPins,
    showClusters, toggleClusters,
  } = useMapStore();

  const { events, setSelectedEventId } = useEventStore();

  useEffect(() => {
    if (!mapContainer.current || mapRef.current) return;

    const loadLeaflet = async () => {
      if (typeof window === "undefined") return;

      if (!(window as any).L) {
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
        document.head.appendChild(link);

        await new Promise<void>((resolve) => {
          const script = document.createElement("script");
          script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
          script.onload = () => resolve();
          document.head.appendChild(script);
        });
      }

      const L = (window as any).L;
      if (!mapContainer.current) return;

      const map = L.map(mapContainer.current, {
        center: [20, 0],
        zoom: 2,
        zoomControl: false,
        attributionControl: true,
      });

      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        maxZoom: 19,
      }).addTo(map);

      map.attributionControl.setPrefix(false);

      const style = document.createElement("style");
      style.textContent = `
        .leaflet-container { background: #050811 !important; }
        .leaflet-tile { filter: invert(1) hue-rotate(180deg) saturate(0.6) brightness(0.7); }
        .leaflet-control-attribution {
          background: rgba(13,21,37,0.8) !important;
          color: #3d527a !important;
          font-size: 9px !important;
          font-family: monospace !important;
        }
        .leaflet-control-attribution a { color: #2563ff !important; }
        .crisis-circle-marker {
          border-radius: 50%;
          border: 2px solid rgba(255,255,255,0.25);
          cursor: pointer;
          transition: transform 0.15s ease;
        }
        .crisis-circle-marker:hover {
          transform: scale(1.5);
          z-index: 9999 !important;
        }
        .crisis-pulse {
          animation: cr-pulse 2s cubic-bezier(0.4,0,0.6,1) infinite;
        }
        @keyframes cr-pulse {
          0%,100% { opacity:1; }
          50% { opacity:0.45; }
        }
      `;
      document.head.appendChild(style);

      mapRef.current = map;
      setMapReady(true);
    };

    loadLeaflet();

    return () => {
      if (mapRef.current) {
        (mapRef.current as any).remove();
        mapRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    if (!mapReady || !mapRef.current) return;
    const L = (window as any).L;
    const map = mapRef.current as any;

    const existingIds = new Set(markersRef.current.keys());
    const newIds = new Set(events.filter((e) => e.location).map((e) => e.id));

    existingIds.forEach((id) => {
      if (!newIds.has(id)) {
        (markersRef.current.get(id) as any)?.remove();
        markersRef.current.delete(id);
      }
    });

    if (!showEventPins) {
      markersRef.current.forEach((m) => (m as any).remove());
      markersRef.current.clear();
      return;
    }

    events.forEach((event) => {
      if (!event.location) return;
      if (markersRef.current.has(event.id)) return;

      const color = getSeverityColor(event);
      const radius = getMarkerRadius(event);
      const isCritical = event.severity_score && event.severity_score.score >= 7;

      const icon = L.divIcon({
        className: "",
        html: `<div class="crisis-circle-marker ${isCritical ? "crisis-pulse" : ""}"
          style="
            width:${radius * 2}px;
            height:${radius * 2}px;
            background:${color};
            box-shadow:0 0 ${radius * 2}px ${color}88;
          "></div>`,
        iconSize: [radius * 2, radius * 2],
        iconAnchor: [radius, radius],
      });

      const marker = L.marker([event.location.latitude, event.location.longitude], { icon });
      marker.addTo(map);

      marker.on("mouseover", (e: any) => {
        setHoveredEvent(event);
        setTooltip({ x: e.originalEvent.clientX, y: e.originalEvent.clientY });
      });
      marker.on("mouseout", () => {
        setHoveredEvent(null);
        setTooltip(null);
      });
      marker.on("click", () => {
        setSelectedEventId(event.id);
        map.flyTo([event.location!.latitude, event.location!.longitude], 8, { duration: 1.2 });
      });

      markersRef.current.set(event.id, marker);
    });
  }, [events, mapReady, showEventPins]);

  useEffect(() => {
    if (!mapReady || !mapRef.current) return;
    const L = (window as any).L;
    const map = mapRef.current as any;

    if (heatLayerRef.current) {
      (heatLayerRef.current as any).remove();
      heatLayerRef.current = null;
    }

    if (!showHeatmap || events.length === 0) return;

    const loadHeat = async () => {
      if (!(window as any).HeatLayer) {
        await new Promise<void>((resolve) => {
          const s = document.createElement("script");
          s.src = "https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js";
          s.onload = () => resolve();
          document.head.appendChild(s);
        });
      }

      const points = events
        .filter((e) => e.location)
        .map((e) => [
          e.location!.latitude,
          e.location!.longitude,
          (e.severity_score?.score ?? 0) / 10,
        ]);

      const heatLayer = (L as any).heatLayer(points, {
        radius: 35,
        blur: 25,
        maxZoom: 10,
        max: 1.0,
        gradient: {
          0.0: "#2563ff",
          0.3: "#eab308",
          0.6: "#f97316",
          1.0: "#ef4444",
        },
      });

      heatLayer.addTo(map);
      heatLayerRef.current = heatLayer;
    };

    loadHeat();
  }, [showHeatmap, events, mapReady]);

  const handleZoom = (dir: "in" | "out") => {
    if (!mapRef.current) return;
    if (dir === "in") (mapRef.current as any).zoomIn();
    else (mapRef.current as any).zoomOut();
  };

  const handleRecenter = () => {
    if (!mapRef.current) return;
    (mapRef.current as any).flyTo([20, 0], 2, { duration: 1.5 });
  };

  return (
    <div className="relative w-full h-full">
      <div ref={mapContainer} className="w-full h-full" />

      <div className="absolute top-4 right-4 flex flex-col gap-2 z-[1000]">
        <MapControl icon={<ZoomIn className="w-4 h-4" />} onClick={() => handleZoom("in")} title="Zoom in" />
        <MapControl icon={<ZoomOut className="w-4 h-4" />} onClick={() => handleZoom("out")} title="Zoom out" />
        <MapControl icon={<Navigation2 className="w-4 h-4" />} onClick={handleRecenter} title="Recenter" />
      </div>

      <div className="absolute bottom-8 left-4 z-[1000] flex flex-col gap-2">
        <LayerToggle active={showEventPins} onClick={toggleEventPins} icon={<MapPin className="w-3 h-3" />} label="Events" />
        <LayerToggle active={showHeatmap} onClick={toggleHeatmap} icon={<Thermometer className="w-3 h-3" />} label="Heatmap" />
        <LayerToggle active={showClusters} onClick={toggleClusters} icon={<Layers className="w-3 h-3" />} label="Clusters" />
      </div>

      <div className="absolute bottom-8 right-4 z-[1000] glass-panel px-3 py-1.5 rounded-sm flex items-center gap-4 text-[10px] font-mono text-cr-muted">
        <LegendDot color="#ef4444" label="Critical" />
        <LegendDot color="#f97316" label="High" />
        <LegendDot color="#eab308" label="Medium" />
        <LegendDot color="#22c55e" label="Low" />
      </div>

      <AnimatePresence>
        {hoveredEvent && tooltip && (
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.9 }}
            style={{ left: tooltip.x + 12, top: tooltip.y - 40 }}
            className="fixed z-[9999] glass-panel-elevated p-3 rounded-md max-w-xs pointer-events-none"
          >
            <p className="text-xs font-syne font-semibold text-cr-text line-clamp-2">
              {hoveredEvent.title}
            </p>
            <div className="flex items-center gap-2 mt-1">
              <span className="data-tag">{hoveredEvent.event_type}</span>
              {hoveredEvent.severity_score && (
                <span
                  className="data-tag"
                  style={{ color: getSeverityColor(hoveredEvent) }}
                >
                  {hoveredEvent.severity_score.score.toFixed(1)}/10
                </span>
              )}
              <span className="text-lg">{EVENT_TYPE_ICONS[hoveredEvent.event_type]}</span>
            </div>
            {hoveredEvent.location_name && (
              <p className="text-[10px] text-cr-muted mt-1 font-mono">
                📍 {hoveredEvent.location_name}
              </p>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

function MapControl({ icon, onClick, title }: {
  icon: React.ReactNode; onClick: () => void; title: string;
}) {
  return (
    <button
      onClick={onClick}
      title={title}
      className="glass-panel w-8 h-8 flex items-center justify-center rounded-sm text-cr-muted hover:text-cr-text hover:border-cr-bright transition-all"
    >
      {icon}
    </button>
  );
}

function LayerToggle({ active, onClick, icon, label }: {
  active: boolean; onClick: () => void; icon: React.ReactNode; label: string;
}) {
  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-2 px-3 py-1.5 glass-panel rounded-sm text-[10px] font-mono tracking-wider uppercase transition-all ${
        active
          ? "text-cr-accent border-cr-accent/30 bg-cr-accent/10"
          : "text-cr-muted"
      }`}
    >
      {icon}
      {label}
    </button>
  );
}

function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <div className="flex items-center gap-1.5">
      <div className="w-2 h-2 rounded-full" style={{ backgroundColor: color }} />
      <span>{label}</span>
    </div>
  );
}
