"use client";

import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/services/api";
import type { EventFilters } from "@/types";

export const QUERY_KEYS = {
  events: (filters: EventFilters) => ["events", filters],
  event: (id: string) => ["event", id],
  eventPredictions: (id: string) => ["event-predictions", id],
  similarEvents: (id: string) => ["similar-events", id],
  stats: () => ["stats"],
  trends: (params: { interval?: string; event_type?: string; days?: number }) => ["trends", params],
  clusters: () => ["clusters"],
  anomalies: (page: number) => ["anomalies", page],
  alerts: (acknowledged?: boolean) => ["alerts", acknowledged],
  models: () => ["models"],
  quality: () => ["quality"],
};

export function useEvents(filters: EventFilters = {}) {
  return useQuery({
    queryKey: QUERY_KEYS.events(filters),
    queryFn: () => apiClient.getEvents(filters),
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

export function useEvent(id: string | null) {
  return useQuery({
    queryKey: QUERY_KEYS.event(id ?? ""),
    queryFn: () => apiClient.getEvent(id!),
    enabled: !!id,
    staleTime: 30_000,
  });
}

export function useEventPredictions(id: string | null) {
  return useQuery({
    queryKey: QUERY_KEYS.eventPredictions(id ?? ""),
    queryFn: () => apiClient.getEventPredictions(id!),
    enabled: !!id,
    staleTime: 120_000,
  });
}

export function useSimilarEvents(id: string | null) {
  return useQuery({
    queryKey: QUERY_KEYS.similarEvents(id ?? ""),
    queryFn: () => apiClient.getSimilarEvents(id!, 10),
    enabled: !!id,
    staleTime: 300_000,
  });
}

export function useStats() {
  return useQuery({
    queryKey: QUERY_KEYS.stats(),
    queryFn: () => apiClient.getStats(),
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

export function useTrends(params: { interval?: string; event_type?: string; days?: number } = {}) {
  return useQuery({
    queryKey: QUERY_KEYS.trends(params),
    queryFn: () => apiClient.getTrends(params),
    staleTime: 120_000,
    refetchInterval: 300_000,
  });
}

export function useClusters() {
  return useQuery({
    queryKey: QUERY_KEYS.clusters(),
    queryFn: () => apiClient.getClusters(),
    staleTime: 300_000,
    refetchInterval: 600_000,
  });
}

export function useAnomalies(page = 1) {
  return useQuery({
    queryKey: QUERY_KEYS.anomalies(page),
    queryFn: () => apiClient.getAnomalies(page),
    staleTime: 60_000,
  });
}

export function useAlerts(acknowledged?: boolean) {
  return useQuery({
    queryKey: QUERY_KEYS.alerts(acknowledged),
    queryFn: () => apiClient.getAlerts(acknowledged),
    staleTime: 15_000,
    refetchInterval: 30_000,
  });
}

export function useAcknowledgeAlert() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, by }: { id: string; by?: string }) => apiClient.acknowledgeAlert(id, by),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
    },
  });
}

export function useCreateAlertRule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (rule: Parameters<typeof apiClient.createAlertRule>[0]) =>
      apiClient.createAlertRule(rule),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["alerts"] });
    },
  });
}

export function useModels() {
  return useQuery({
    queryKey: QUERY_KEYS.models(),
    queryFn: () => apiClient.getModels(),
    staleTime: 600_000,
  });
}

export function useQuality() {
  return useQuery({
    queryKey: QUERY_KEYS.quality(),
    queryFn: () => apiClient.getQuality(),
    staleTime: 120_000,
    refetchInterval: 300_000,
  });
}