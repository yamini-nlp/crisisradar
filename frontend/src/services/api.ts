import axios, { AxiosInstance, AxiosRequestConfig } from "axios";
import type {
  Alert,
  AlertRule,
  CrisisCluster,
  CrisisEvent,
  DataQuality,
  EventFilters,
  EventStats,
  ModelVersion,
  PaginatedResponse,
  SourceHealth,
  TrendAnalysis,
  EscalationPrediction,
} from "@/types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

class ApiClient {
  private client: AxiosInstance;
  private token: string | null = null;

  constructor() {
    this.client = axios.create({
      baseURL: BASE_URL,
      timeout: 30000,
      headers: { "Content-Type": "application/json" },
    });

    this.client.interceptors.request.use((config) => {
      const t = this.token ?? (typeof window !== "undefined" ? localStorage.getItem("cr_token") : null);
      if (t) config.headers.Authorization = `Bearer ${t}`;
      return config;
    });

    this.client.interceptors.response.use(
      (r) => r,
      (err) => {
        if (err.response?.status === 401) {
          if (typeof window !== "undefined") {
            localStorage.removeItem("cr_token");
            window.location.href = "/login";
          }
        }
        return Promise.reject(err);
      }
    );
  }

  setToken(token: string) {
    this.token = token;
    if (typeof window !== "undefined") localStorage.setItem("cr_token", token);
  }

  clearToken() {
    this.token = null;
    if (typeof window !== "undefined") localStorage.removeItem("cr_token");
  }

  async login(username: string, password: string): Promise<{ access_token: string; token_type: string; expires_in: number }> {
    const res = await this.client.post("/auth/login", { username, password });
    return res.data;
  }

  async getEvents(filters: EventFilters = {}): Promise<PaginatedResponse<CrisisEvent>> {
    const params: Record<string, string | number | boolean | undefined> = {
      page: filters.page ?? 1,
      page_size: filters.page_size ?? 50,
      sort_by: filters.sort_by ?? "occurred_at",
      sort_desc: filters.sort_desc ?? true,
    };
    if (filters.event_types?.length) params.event_types = filters.event_types.join(",");
    if (filters.sources?.length) params.sources = filters.sources.join(",");
    if (filters.status) params.status = filters.status;
    if (filters.min_severity !== undefined) params.min_severity = filters.min_severity;
    if (filters.max_severity !== undefined) params.max_severity = filters.max_severity;
    if (filters.start_date) params.start_date = filters.start_date;
    if (filters.end_date) params.end_date = filters.end_date;
    if (filters.country_code) params.country_code = filters.country_code;
    if (filters.search_query) params.search_query = filters.search_query;
    if (filters.min_lat !== undefined) params.min_lat = filters.min_lat;
    if (filters.max_lat !== undefined) params.max_lat = filters.max_lat;
    if (filters.min_lon !== undefined) params.min_lon = filters.min_lon;
    if (filters.max_lon !== undefined) params.max_lon = filters.max_lon;

    const res = await this.client.get("/events", { params });
    return res.data;
  }

  async getEvent(id: string): Promise<CrisisEvent> {
    const res = await this.client.get(`/events/${id}`);
    return res.data;
  }

  async getEventPredictions(id: string): Promise<EscalationPrediction> {
    const res = await this.client.get(`/events/${id}/predictions`);
    return res.data;
  }

  async getSimilarEvents(id: string, limit = 10): Promise<CrisisEvent[]> {
    const res = await this.client.get(`/events/${id}/similar`, { params: { limit } });
    return res.data;
  }

  async getStats(): Promise<EventStats> {
    const res = await this.client.get("/stats");
    return res.data;
  }

  async getTrends(params: { interval?: string; event_type?: string; days?: number } = {}): Promise<TrendAnalysis> {
    const res = await this.client.get("/stats/trends", { params });
    return res.data;
  }

  async getClusters(): Promise<CrisisCluster[]> {
    const res = await this.client.get("/clusters");
    return res.data;
  }

  async getAnomalies(page = 1, page_size = 50): Promise<PaginatedResponse<unknown>> {
    const res = await this.client.get("/anomalies", { params: { page, page_size } });
    return res.data;
  }

  async getAlerts(acknowledged?: boolean): Promise<PaginatedResponse<Alert>> {
    const params: Record<string, unknown> = { page: 1, page_size: 100 };
    if (acknowledged !== undefined) params.acknowledged = acknowledged;
    const res = await this.client.get("/alerts", { params });
    return res.data;
  }

  async acknowledgeAlert(id: string, by = "user"): Promise<void> {
    await this.client.patch(`/alerts/${id}/acknowledge`, null, { params: { acknowledged_by: by } });
  }

  async createAlertRule(rule: Omit<AlertRule, "id" | "is_active" | "created_at">): Promise<AlertRule> {
    const res = await this.client.post("/alerts/rules", rule);
    return res.data;
  }

  async getModels(): Promise<ModelVersion[]> {
    const res = await this.client.get("/models");
    return res.data;
  }

  async getQuality(): Promise<{ quality_by_source: DataQuality[]; source_health: SourceHealth[]; overall_health_score: number }> {
    const res = await this.client.get("/quality");
    return res.data;
  }
}

export const apiClient = new ApiClient();
