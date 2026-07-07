import { act, renderHook } from "@testing-library/react";
import { useEventStore, useAlertStore, useUIStore, useMapStore, useWSStore } from "@/stores";

const mockEvent = {
  id: "event-001",
  external_id: "us7000test",
  source: "usgs" as const,
  event_type: "earthquake" as const,
  status: "active" as const,
  title: "M6.5 Earthquake near Tokyo",
  location: { latitude: 35.68, longitude: 139.77 },
  location_name: "Near Tokyo, Japan",
  country_code: "JP",
  region: "",
  magnitude: 6.5,
  magnitude_unit: "Richter",
  affected_population: null,
  casualty_count: null,
  confidence_score: 0.95,
  source_url: "https://earthquake.usgs.gov/test",
  occurred_at: new Date().toISOString(),
  ingested_at: new Date().toISOString(),
  severity_score: {
    id: "score-001",
    score: 7.2,
    confidence_lower: 5.8,
    confidence_upper: 8.6,
    severity_level: "high" as const,
    feature_contributions: {},
    model_version: "1.0.0",
    computed_at: new Date().toISOString(),
    explanation: {},
  },
  tags: ["earthquake"],
  cluster_id: null,
};

const mockAlert = {
  id: "alert-001",
  rule_id: "rule-001",
  event_id: "event-001",
  title: "High Severity Alert",
  message: "Severity reached 7.2",
  severity: "high" as const,
  triggered_at: new Date().toISOString(),
  delivery_status: "delivered",
  acknowledged: false,
  acknowledged_by: null,
  reasoning: {},
};

describe("useEventStore", () => {
  beforeEach(() => {
    useEventStore.setState({
      events: [],
      selectedEventId: null,
      filters: { page: 1, page_size: 50, sort_by: "occurred_at", sort_desc: true },
      totalEvents: 0,
      isLoading: false,
    });
  });

  it("initializes with empty events", () => {
    const { result } = renderHook(() => useEventStore());
    expect(result.current.events).toEqual([]);
  });

  it("setEvents replaces all events", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setEvents([mockEvent]));
    expect(result.current.events).toHaveLength(1);
    expect(result.current.events[0].id).toBe("event-001");
  });

  it("addOrUpdateEvent adds new event to front", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.addOrUpdateEvent(mockEvent));
    expect(result.current.events[0].id).toBe("event-001");
  });

  it("addOrUpdateEvent updates existing event", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setEvents([mockEvent]));
    const updated = { ...mockEvent, title: "Updated Title" };
    act(() => result.current.addOrUpdateEvent(updated));
    expect(result.current.events).toHaveLength(1);
    expect(result.current.events[0].title).toBe("Updated Title");
  });

  it("setSelectedEventId updates selection", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setSelectedEventId("event-001"));
    expect(result.current.selectedEventId).toBe("event-001");
  });

  it("setSelectedEventId accepts null", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setSelectedEventId("event-001"));
    act(() => result.current.setSelectedEventId(null));
    expect(result.current.selectedEventId).toBeNull();
  });

  it("setFilters merges with existing filters", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setFilters({ min_severity: 5.0 }));
    expect(result.current.filters.min_severity).toBe(5.0);
    expect(result.current.filters.page).toBe(1);
  });

  it("setFilters resets page to 1", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setFilters({ page: 3 }));
    act(() => result.current.setFilters({ min_severity: 5.0 }));
    expect(result.current.filters.page).toBe(1);
  });

  it("resetFilters restores defaults", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setFilters({ min_severity: 7.0, search_query: "japan" }));
    act(() => result.current.resetFilters());
    expect(result.current.filters.min_severity).toBeUndefined();
    expect(result.current.filters.search_query).toBeUndefined();
  });

  it("setLoading updates loading state", () => {
    const { result } = renderHook(() => useEventStore());
    act(() => result.current.setLoading(true));
    expect(result.current.isLoading).toBe(true);
    act(() => result.current.setLoading(false));
    expect(result.current.isLoading).toBe(false);
  });
});

describe("useAlertStore", () => {
  beforeEach(() => {
    useAlertStore.setState({ alerts: [], unreadCount: 0, isSoundEnabled: true });
  });

  it("initializes with no alerts", () => {
    const { result } = renderHook(() => useAlertStore());
    expect(result.current.alerts).toEqual([]);
    expect(result.current.unreadCount).toBe(0);
  });

  it("setAlerts updates alerts and unread count", () => {
    const { result } = renderHook(() => useAlertStore());
    act(() => result.current.setAlerts([mockAlert]));
    expect(result.current.alerts).toHaveLength(1);
    expect(result.current.unreadCount).toBe(1);
  });

  it("setAlerts counts acknowledged as 0 unread", () => {
    const { result } = renderHook(() => useAlertStore());
    const acked = { ...mockAlert, acknowledged: true };
    act(() => result.current.setAlerts([acked]));
    expect(result.current.unreadCount).toBe(0);
  });

  it("addAlert prepends to list", () => {
    const { result } = renderHook(() => useAlertStore());
    act(() => result.current.addAlert(mockAlert));
    expect(result.current.alerts[0].id).toBe("alert-001");
    expect(result.current.unreadCount).toBe(1);
  });

  it("acknowledgeAlert marks as acknowledged", () => {
    const { result } = renderHook(() => useAlertStore());
    act(() => result.current.setAlerts([mockAlert]));
    act(() => result.current.acknowledgeAlert("alert-001"));
    expect(result.current.alerts[0].acknowledged).toBe(true);
    expect(result.current.unreadCount).toBe(0);
  });

  it("markAllRead acknowledges all", () => {
    const { result } = renderHook(() => useAlertStore());
    const alerts = [mockAlert, { ...mockAlert, id: "alert-002" }];
    act(() => result.current.setAlerts(alerts));
    expect(result.current.unreadCount).toBe(2);
    act(() => result.current.markAllRead());
    expect(result.current.unreadCount).toBe(0);
    result.current.alerts.forEach((a) => expect(a.acknowledged).toBe(true));
  });

  it("toggleSound flips sound state", () => {
    const { result } = renderHook(() => useAlertStore());
    expect(result.current.isSoundEnabled).toBe(true);
    act(() => result.current.toggleSound());
    expect(result.current.isSoundEnabled).toBe(false);
    act(() => result.current.toggleSound());
    expect(result.current.isSoundEnabled).toBe(true);
  });
});

describe("useUIStore", () => {
  beforeEach(() => {
    useUIStore.setState({
      sidebarOpen: true,
      activePanel: "map",
      theme: "dark",
      detailDrawerOpen: false,
      notificationToasts: [],
    });
  });

  it("initializes with map as active panel", () => {
    const { result } = renderHook(() => useUIStore());
    expect(result.current.activePanel).toBe("map");
  });

  it("setActivePanel updates panel", () => {
    const { result } = renderHook(() => useUIStore());
    act(() => result.current.setActivePanel("trends"));
    expect(result.current.activePanel).toBe("trends");
  });

  it("addToast appends toast", () => {
    const { result } = renderHook(() => useUIStore());
    act(() => result.current.addToast("Test message", "info"));
    expect(result.current.notificationToasts).toHaveLength(1);
    expect(result.current.notificationToasts[0].message).toBe("Test message");
    expect(result.current.notificationToasts[0].type).toBe("info");
  });

  it("removeToast removes by id", () => {
    const { result } = renderHook(() => useUIStore());
    act(() => result.current.addToast("Toast 1"));
    const id = result.current.notificationToasts[0].id;
    act(() => result.current.removeToast(id));
    expect(result.current.notificationToasts).toHaveLength(0);
  });

  it("setSidebarOpen updates sidebar state", () => {
    const { result } = renderHook(() => useUIStore());
    act(() => result.current.setSidebarOpen(false));
    expect(result.current.sidebarOpen).toBe(false);
  });
});

describe("useWSStore", () => {
  it("initializes disconnected", () => {
    const { result } = renderHook(() => useWSStore());
    expect(result.current.isConnected).toBe(false);
  });

  it("setConnected updates connection state", () => {
    const { result } = renderHook(() => useWSStore());
    act(() => result.current.setConnected(true));
    expect(result.current.isConnected).toBe(true);
  });

  it("setConnectionCount updates count", () => {
    const { result } = renderHook(() => useWSStore());
    act(() => result.current.setConnectionCount(42));
    expect(result.current.connectionCount).toBe(42);
  });

  it("setLastHeartbeat updates timestamp", () => {
    const { result } = renderHook(() => useWSStore());
    const ts = new Date().toISOString();
    act(() => result.current.setLastHeartbeat(ts));
    expect(result.current.lastHeartbeat).toBe(ts);
  });
});

describe("useMapStore", () => {
  it("default view state is global overview", () => {
    const { result } = renderHook(() => useMapStore());
    expect(result.current.viewState.zoom).toBe(2);
    expect(result.current.viewState.latitude).toBe(20);
  });

  it("toggleHeatmap flips state", () => {
    const { result } = renderHook(() => useMapStore());
    expect(result.current.showHeatmap).toBe(false);
    act(() => result.current.toggleHeatmap());
    expect(result.current.showHeatmap).toBe(true);
  });

  it("toggleClusters flips state", () => {
    const { result } = renderHook(() => useMapStore());
    expect(result.current.showClusters).toBe(true);
    act(() => result.current.toggleClusters());
    expect(result.current.showClusters).toBe(false);
  });

  it("flyToEvent updates view state", () => {
    const { result } = renderHook(() => useMapStore());
    act(() => result.current.flyToEvent(mockEvent));
    expect(result.current.viewState.latitude).toBeCloseTo(35.68);
    expect(result.current.viewState.longitude).toBeCloseTo(139.77);
    expect(result.current.viewState.zoom).toBe(8);
  });

  it("flyToEvent does nothing without location", () => {
    const { result } = renderHook(() => useMapStore());
    const initialViewState = { ...result.current.viewState };
    const eventWithoutLocation = { ...mockEvent, location: null };
    act(() => result.current.flyToEvent(eventWithoutLocation));
    expect(result.current.viewState.latitude).toBe(initialViewState.latitude);
  });
});
