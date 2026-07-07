import { apiClient } from "@/services/api";

jest.mock("axios", () => {
  const mockAxiosInstance = {
    get: jest.fn(),
    post: jest.fn(),
    patch: jest.fn(),
    interceptors: {
      request: { use: jest.fn() },
      response: { use: jest.fn() },
    },
    defaults: { headers: { common: {} } },
  };
  const mockAxios = {
    create: jest.fn(() => mockAxiosInstance),
    ...mockAxiosInstance,
  };
  return mockAxios;
});

const mockAxios = require("axios");
const mockInstance = mockAxios.create();

const mockEventResponse = {
  data: {
    items: [
      {
        id: "event-123",
        external_id: "us7000abc",
        source: "usgs",
        event_type: "earthquake",
        status: "active",
        title: "M5.2 Earthquake near Tokyo",
        location: { latitude: 35.68, longitude: 139.77 },
        location_name: "Near Tokyo, Japan",
        country_code: "JP",
        region: "",
        magnitude: 5.2,
        magnitude_unit: "Richter",
        affected_population: null,
        casualty_count: null,
        confidence_score: 0.92,
        source_url: "https://earthquake.usgs.gov/test",
        occurred_at: "2025-01-01T12:00:00Z",
        ingested_at: "2025-01-01T12:01:00Z",
        severity_score: {
          id: "score-123",
          score: 5.8,
          confidence_lower: 4.3,
          confidence_upper: 7.3,
          severity_level: "medium",
          feature_contributions: { magnitude: 2.0 },
          model_version: "1.0.0",
          computed_at: "2025-01-01T12:02:00Z",
          explanation: {},
        },
        tags: ["earthquake"],
        cluster_id: null,
      },
    ],
    total: 1,
    page: 1,
    page_size: 50,
    total_pages: 1,
  },
};

describe("ApiClient.getEvents", () => {
  beforeEach(() => jest.clearAllMocks());

  it("calls the correct endpoint", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    await apiClient.getEvents();
    expect(mockInstance.get).toHaveBeenCalledWith("/events", expect.any(Object));
  });

  it("returns paginated response with items", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    const result = await apiClient.getEvents();
    expect(result.items).toHaveLength(1);
    expect(result.total).toBe(1);
    expect(result.page).toBe(1);
  });

  it("passes page and page_size params", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    await apiClient.getEvents({ page: 2, page_size: 25 });
    const call = mockInstance.get.mock.calls[0];
    expect(call[1].params.page).toBe(2);
    expect(call[1].params.page_size).toBe(25);
  });

  it("passes event_types as comma-joined string", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    await apiClient.getEvents({ event_types: ["earthquake", "wildfire"] });
    const call = mockInstance.get.mock.calls[0];
    expect(call[1].params.event_types).toBe("earthquake,wildfire");
  });

  it("omits event_types when empty", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    await apiClient.getEvents({ event_types: [] });
    const call = mockInstance.get.mock.calls[0];
    expect(call[1].params.event_types).toBeUndefined();
  });

  it("passes min_severity when provided", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    await apiClient.getEvents({ min_severity: 7.5 });
    const call = mockInstance.get.mock.calls[0];
    expect(call[1].params.min_severity).toBe(7.5);
  });

  it("passes search_query when provided", async () => {
    mockInstance.get.mockResolvedValueOnce(mockEventResponse);
    await apiClient.getEvents({ search_query: "japan earthquake" });
    const call = mockInstance.get.mock.calls[0];
    expect(call[1].params.search_query).toBe("japan earthquake");
  });

  it("handles API error gracefully", async () => {
    mockInstance.get.mockRejectedValueOnce(new Error("Network error"));
    await expect(apiClient.getEvents()).rejects.toThrow("Network error");
  });
});

describe("ApiClient.login", () => {
  beforeEach(() => jest.clearAllMocks());

  it("calls auth login endpoint", async () => {
    mockInstance.post.mockResolvedValueOnce({
      data: { access_token: "test_token", token_type: "bearer", expires_in: 3600 },
    });
    await apiClient.login("admin", "password");
    expect(mockInstance.post).toHaveBeenCalledWith("/auth/login", {
      username: "admin",
      password: "password",
    });
  });

  it("returns token data on success", async () => {
    mockInstance.post.mockResolvedValueOnce({
      data: { access_token: "test_jwt_token", token_type: "bearer", expires_in: 3600 },
    });
    const result = await apiClient.login("admin", "password");
    expect(result.access_token).toBe("test_jwt_token");
    expect(result.token_type).toBe("bearer");
  });

  it("throws on invalid credentials", async () => {
    const error = { response: { status: 401, data: { detail: "Invalid credentials" } } };
    mockInstance.post.mockRejectedValueOnce(error);
    await expect(apiClient.login("bad", "creds")).rejects.toMatchObject(error);
  });
});

describe("ApiClient.getStats", () => {
  it("calls stats endpoint", async () => {
    mockInstance.get.mockResolvedValueOnce({
      data: {
        total_events: 1000,
        active_events: 200,
        events_last_24h: 50,
        events_last_7d: 350,
        average_severity: 4.2,
        critical_events: 15,
        events_by_type: { earthquake: 400, wildfire: 200 },
        events_by_source: { usgs: 500, nasa_eonet: 300, reliefweb: 200 },
        top_affected_countries: [{ country_code: "JP", count: 100 }],
        anomaly_rate: 0.05,
        high_escalation_count: 30,
      },
    });
    const result = await apiClient.getStats();
    expect(mockInstance.get).toHaveBeenCalledWith("/stats");
    expect(result.total_events).toBe(1000);
    expect(result.active_events).toBe(200);
    expect(result.events_by_type.earthquake).toBe(400);
  });
});

describe("ApiClient.acknowledgeAlert", () => {
  it("calls patch on correct endpoint", async () => {
    mockInstance.patch.mockResolvedValueOnce({ data: { id: "alert-1", acknowledged: true } });
    await apiClient.acknowledgeAlert("alert-1", "analyst");
    expect(mockInstance.patch).toHaveBeenCalledWith(
      "/alerts/alert-1/acknowledge",
      null,
      { params: { acknowledged_by: "analyst" } }
    );
  });
});
