import { create } from "zustand";
import { subscribeWithSelector } from "zustand/middleware";
import type { Alert, CrisisEvent, EventFilters, MapViewState, SeverityLevel } from "@/types";

interface EventStore {
  events: CrisisEvent[];
  selectedEventId: string | null;
  filters: EventFilters;
  totalEvents: number;
  isLoading: boolean;

  setEvents: (events: CrisisEvent[]) => void;
  addOrUpdateEvent: (event: CrisisEvent) => void;
  setSelectedEventId: (id: string | null) => void;
  setFilters: (filters: Partial<EventFilters>) => void;
  resetFilters: () => void;
  setTotalEvents: (total: number) => void;
  setLoading: (loading: boolean) => void;
}

interface MapStore {
  viewState: MapViewState;
  showHeatmap: boolean;
  showClusters: boolean;
  showEventPins: boolean;
  selectedClusterId: string | null;

  setViewState: (vs: Partial<MapViewState>) => void;
  toggleHeatmap: () => void;
  toggleClusters: () => void;
  toggleEventPins: () => void;
  setSelectedClusterId: (id: string | null) => void;
  flyToEvent: (event: CrisisEvent) => void;
}

interface AlertStore {
  alerts: Alert[];
  unreadCount: number;
  isSoundEnabled: boolean;

  setAlerts: (alerts: Alert[]) => void;
  addAlert: (alert: Alert) => void;
  acknowledgeAlert: (id: string) => void;
  markAllRead: () => void;
  toggleSound: () => void;
}

interface UIStore {
  sidebarOpen: boolean;
  activePanel: "events" | "map" | "trends" | "models" | "quality" | "alerts";
  theme: "dark" | "light";
  detailDrawerOpen: boolean;
  notificationToasts: Array<{ id: string; message: string; type: "info" | "warning" | "error" }>;

  setSidebarOpen: (open: boolean) => void;
  setActivePanel: (panel: UIStore["activePanel"]) => void;
  setTheme: (theme: UIStore["theme"]) => void;
  setDetailDrawerOpen: (open: boolean) => void;
  addToast: (message: string, type?: UIStore["notificationToasts"][number]["type"]) => void;
  removeToast: (id: string) => void;
}

interface WebSocketStore {
  isConnected: boolean;
  lastHeartbeat: string | null;
  connectionCount: number;

  setConnected: (connected: boolean) => void;
  setLastHeartbeat: (ts: string) => void;
  setConnectionCount: (count: number) => void;
}

const DEFAULT_FILTERS: EventFilters = {
  page: 1,
  page_size: 50,
  sort_by: "occurred_at",
  sort_desc: true,
};

const DEFAULT_VIEW_STATE: MapViewState = {
  longitude: 0,
  latitude: 20,
  zoom: 2,
  pitch: 0,
  bearing: 0,
};

export const useEventStore = create<EventStore>()(
  subscribeWithSelector((set) => ({
    events: [],
    selectedEventId: null,
    filters: DEFAULT_FILTERS,
    totalEvents: 0,
    isLoading: false,

    setEvents: (events) => set({ events }),
    addOrUpdateEvent: (event) =>
      set((state) => {
        const idx = state.events.findIndex((e) => e.id === event.id);
        if (idx >= 0) {
          const updated = [...state.events];
          updated[idx] = event;
          return { events: updated };
        }
        return { events: [event, ...state.events].slice(0, 500) };
      }),
    setSelectedEventId: (id) => set({ selectedEventId: id }),
    setFilters: (filters) =>
      set((state) => ({ filters: { ...state.filters, ...filters, page: filters.page ?? 1 } })),
    resetFilters: () => set({ filters: DEFAULT_FILTERS }),
    setTotalEvents: (total) => set({ totalEvents: total }),
    setLoading: (loading) => set({ isLoading: loading }),
  }))
);

export const useMapStore = create<MapStore>()((set) => ({
  viewState: DEFAULT_VIEW_STATE,
  showHeatmap: false,
  showClusters: true,
  showEventPins: true,
  selectedClusterId: null,

  setViewState: (vs) =>
    set((state) => ({ viewState: { ...state.viewState, ...vs } })),
  toggleHeatmap: () => set((state) => ({ showHeatmap: !state.showHeatmap })),
  toggleClusters: () => set((state) => ({ showClusters: !state.showClusters })),
  toggleEventPins: () => set((state) => ({ showEventPins: !state.showEventPins })),
  setSelectedClusterId: (id) => set({ selectedClusterId: id }),
  flyToEvent: (event) => {
    if (event.location) {
      set({
        viewState: {
          longitude: event.location.longitude,
          latitude: event.location.latitude,
          zoom: 8,
          pitch: 30,
          bearing: 0,
        },
      });
    }
  },
}));

export const useAlertStore = create<AlertStore>()((set) => ({
  alerts: [],
  unreadCount: 0,
  isSoundEnabled: true,

  setAlerts: (alerts) =>
    set({ alerts, unreadCount: alerts.filter((a) => !a.acknowledged).length }),
  addAlert: (alert) =>
    set((state) => ({
      alerts: [alert, ...state.alerts],
      unreadCount: state.unreadCount + (alert.acknowledged ? 0 : 1),
    })),
  acknowledgeAlert: (id) =>
    set((state) => ({
      alerts: state.alerts.map((a) => (a.id === id ? { ...a, acknowledged: true } : a)),
      unreadCount: Math.max(0, state.unreadCount - 1),
    })),
  markAllRead: () =>
    set((state) => ({
      alerts: state.alerts.map((a) => ({ ...a, acknowledged: true })),
      unreadCount: 0,
    })),
  toggleSound: () => set((state) => ({ isSoundEnabled: !state.isSoundEnabled })),
}));

let toastCounter = 0;

export const useUIStore = create<UIStore>()((set) => ({
  sidebarOpen: true,
  activePanel: "map",
  theme: "dark",
  detailDrawerOpen: false,
  notificationToasts: [],

  setSidebarOpen: (open) => set({ sidebarOpen: open }),
  setActivePanel: (panel) => set({ activePanel: panel }),
  setTheme: (theme) => set({ theme }),
  setDetailDrawerOpen: (open) => set({ detailDrawerOpen: open }),
  addToast: (message, type = "info") => {
    const id = `toast_${++toastCounter}`;
    set((state) => ({
      notificationToasts: [...state.notificationToasts, { id, message, type }],
    }));
    setTimeout(() => {
      set((state) => ({
        notificationToasts: state.notificationToasts.filter((t) => t.id !== id),
      }));
    }, 5000);
  },
  removeToast: (id) =>
    set((state) => ({
      notificationToasts: state.notificationToasts.filter((t) => t.id !== id),
    })),
}));

export const useWSStore = create<WebSocketStore>()((set) => ({
  isConnected: false,
  lastHeartbeat: null,
  connectionCount: 0,

  setConnected: (connected) => set({ isConnected: connected }),
  setLastHeartbeat: (ts) => set({ lastHeartbeat: ts }),
  setConnectionCount: (count) => set({ connectionCount: count }),
}));
