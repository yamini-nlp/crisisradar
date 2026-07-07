import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import "@testing-library/jest-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

jest.mock("@/services/api", () => ({
  apiClient: {
    getEvents: jest.fn().mockResolvedValue({
      items: [
        {
          id: "event-1",
          external_id: "us7000test1",
          source: "usgs",
          event_type: "earthquake",
          status: "active",
          title: "M6.5 Earthquake near Kushiro, Japan",
          location: { latitude: 43.02, longitude: 144.38 },
          location_name: "Near Kushiro, Japan",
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
            id: "score-1",
            score: 7.2,
            confidence_lower: 5.8,
            confidence_upper: 8.6,
            severity_level: "high",
            feature_contributions: { magnitude: 2.5 },
            model_version: "1.0.0",
            computed_at: new Date().toISOString(),
            explanation: {},
          },
          tags: ["earthquake", "major"],
          cluster_id: null,
        },
        {
          id: "event-2",
          external_id: "eonet_wildfire_001",
          source: "nasa_eonet",
          event_type: "wildfire",
          status: "active",
          title: "Wildfire in Northern California",
          location: { latitude: 40.0, longitude: -122.5 },
          location_name: "Northern California, USA",
          country_code: "US",
          region: "California",
          magnitude: null,
          magnitude_unit: "",
          affected_population: null,
          casualty_count: null,
          confidence_score: 0.85,
          source_url: "https://eonet.gsfc.nasa.gov/test",
          occurred_at: new Date().toISOString(),
          ingested_at: new Date().toISOString(),
          severity_score: {
            id: "score-2",
            score: 5.1,
            confidence_lower: 3.8,
            confidence_upper: 6.4,
            severity_level: "medium",
            feature_contributions: {},
            model_version: "1.0.0",
            computed_at: new Date().toISOString(),
            explanation: {},
          },
          tags: ["wildfire", "california"],
          cluster_id: null,
        },
      ],
      total: 2,
      page: 1,
      page_size: 50,
      total_pages: 1,
    }),
  },
}));

jest.mock("@/stores", () => ({
  useEventStore: () => ({
    filters: { page: 1, page_size: 50, sort_by: "occurred_at", sort_desc: true },
    setFilters: jest.fn(),
    selectedEventId: null,
    setSelectedEventId: jest.fn(),
    totalEvents: 2,
    isLoading: false,
    setTotalEvents: jest.fn(),
    setLoading: jest.fn(),
  }),
  useMapStore: () => ({
    flyToEvent: jest.fn(),
    setViewState: jest.fn(),
    viewState: { longitude: 0, latitude: 20, zoom: 2 },
    showHeatmap: false,
    showClusters: true,
    showEventPins: true,
  }),
}));

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
}

function TestWrapper({ children }: { children: React.ReactNode }) {
  return (
    <QueryClientProvider client={makeQueryClient()}>
      {children}
    </QueryClientProvider>
  );
}

describe("EventFeed Component", () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  it("renders without crashing", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    const { container } = render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    expect(container).toBeTruthy();
  });

  it("shows Event Feed header", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    await waitFor(() => {
      expect(screen.getByText("Event Feed")).toBeInTheDocument();
    });
  });

  it("displays event cards after load", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    await waitFor(() => {
      expect(screen.getByText(/M6\.5 Earthquake/)).toBeInTheDocument();
    });
  });

  it("shows severity scores on cards", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    await waitFor(() => {
      expect(screen.getByText("7.2")).toBeInTheDocument();
    });
  });

  it("shows search input", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    await waitFor(() => {
      expect(screen.getByPlaceholderText("Search events...")).toBeInTheDocument();
    });
  });

  it("shows filter button", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    await waitFor(() => {
      expect(document.querySelector("svg")).toBeTruthy();
    });
  });

  it("displays location names", async () => {
    const { EventFeed } = await import("@/components/events/EventFeed");
    render(
      <TestWrapper>
        <EventFeed />
      </TestWrapper>
    );
    await waitFor(() => {
      expect(screen.getByText(/Near Kushiro/)).toBeInTheDocument();
    });
  });
});

describe("SEVERITY_COLORS mapping", () => {
  it("has all severity levels defined", async () => {
    const { SEVERITY_COLORS } = await import("@/types");
    expect(SEVERITY_COLORS.critical).toBeDefined();
    expect(SEVERITY_COLORS.high).toBeDefined();
    expect(SEVERITY_COLORS.medium).toBeDefined();
    expect(SEVERITY_COLORS.low).toBeDefined();
    expect(SEVERITY_COLORS.minimal).toBeDefined();
  });

  it("critical is red", async () => {
    const { SEVERITY_COLORS } = await import("@/types");
    expect(SEVERITY_COLORS.critical).toBe("#ef4444");
  });

  it("low is green", async () => {
    const { SEVERITY_COLORS } = await import("@/types");
    expect(SEVERITY_COLORS.low).toBe("#22c55e");
  });
});

describe("EVENT_TYPE_ICONS mapping", () => {
  it("has earthquake icon", async () => {
    const { EVENT_TYPE_ICONS } = await import("@/types");
    expect(EVENT_TYPE_ICONS.earthquake).toBe("🌍");
  });

  it("has wildfire icon", async () => {
    const { EVENT_TYPE_ICONS } = await import("@/types");
    expect(EVENT_TYPE_ICONS.wildfire).toBe("🔥");
  });

  it("covers all event types", async () => {
    const { EVENT_TYPE_ICONS } = await import("@/types");
    const expectedTypes = [
      "earthquake", "wildfire", "flood", "hurricane", "tornado",
      "tsunami", "volcanic", "drought", "landslide", "conflict",
      "epidemic", "industrial", "unknown",
    ];
    for (const t of expectedTypes) {
      expect(EVENT_TYPE_ICONS[t as keyof typeof EVENT_TYPE_ICONS]).toBeDefined();
    }
  });
});
