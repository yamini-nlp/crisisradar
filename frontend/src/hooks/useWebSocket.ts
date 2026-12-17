"use client";

import { useEffect, useRef } from "react";
import type { WSMessage } from "@/types";
import { apiClient } from "@/services/api";
import { useAlertStore, useEventStore, useUIStore, useWSStore } from "@/stores";
import { useAuthStore } from "@/stores/auth";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws/events";
const RECONNECT_DELAY_MS = 3000;
const MAX_RECONNECT_ATTEMPTS = 10;
const WS_POLICY_VIOLATION = 1008;

export function useWebSocket() {
  const ws = useRef<WebSocket | null>(null);
  const reconnectAttempts = useRef(0);
  const reconnectTimer = useRef<NodeJS.Timeout | null>(null);
  const isUnmounting = useRef(false);

  const { setConnected, setLastHeartbeat, setConnectionCount } = useWSStore();
  const { addOrUpdateEvent, setEvents } = useEventStore();
  const { addAlert } = useAlertStore();
  const { addToast } = useUIStore();

  const connect = () => {
    if (isUnmounting.current) return;
    if (ws.current?.readyState === WebSocket.OPEN) return;

    const token = apiClient.getToken();
    if (!token) return;

    try {
      const socket = new WebSocket(WS_URL);
      ws.current = socket;

      socket.onopen = () => {
        if (ws.current !== socket) return;
        socket.send(JSON.stringify({ type: "auth", token }));
      };

      socket.onmessage = (evt) => {
        if (ws.current !== socket) return;
        try {
          const msg: WSMessage = JSON.parse(evt.data);
          handleMessage(msg);
        } catch {
          return;
        }
      };

      socket.onclose = (evt) => {
        if (ws.current !== socket) return;
        setConnected(false);
        if (evt.code === WS_POLICY_VIOLATION) {
          useAuthStore.getState().logout();
          return;
        }
        if (!isUnmounting.current) {
          scheduleReconnect();
        }
      };

      socket.onerror = () => {
        socket.close();
      };
    } catch {
      scheduleReconnect();
    }
  };

  const handleMessage = (msg: WSMessage) => {
    switch (msg.type) {
      case "initial_state":
        reconnectAttempts.current = 0;
        setConnected(true);
        addToast("Connected to live data stream", "info");
        if (msg.events) setEvents(msg.events);
        if (msg.connection_count !== undefined) setConnectionCount(msg.connection_count);
        if (msg.timestamp) setLastHeartbeat(msg.timestamp);
        break;

      case "new_event":
        if (msg.event) {
          addOrUpdateEvent(msg.event);
          if (msg.event.severity_score && msg.event.severity_score.score >= 7) {
            addToast(`New high-severity event: ${msg.event.title.slice(0, 60)}`, "warning");
          }
        }
        break;

      case "severity_update":
        if (msg.event_id && msg.severity) {
          const { events } = useEventStore.getState();
          const existing = events.find((e) => e.id === msg.event_id);
          if (existing) {
            addOrUpdateEvent({
              ...existing,
              severity_score: { ...existing.severity_score!, ...msg.severity } as typeof existing.severity_score,
            });
          }
        }
        break;

      case "alert":
        if (msg.alert) {
          addAlert(msg.alert);
          addToast(`Alert: ${msg.alert.title}`, "error");
        }
        break;

      case "heartbeat":
        if (msg.timestamp) setLastHeartbeat(msg.timestamp);
        if (msg.connection_count !== undefined) setConnectionCount(msg.connection_count);
        break;

      case "refresh":
        if (msg.events) setEvents(msg.events);
        break;

      default:
        break;
    }
  };

  const scheduleReconnect = () => {
    if (reconnectAttempts.current >= MAX_RECONNECT_ATTEMPTS) return;
    reconnectAttempts.current++;
    const delay = RECONNECT_DELAY_MS * Math.min(reconnectAttempts.current, 5);
    reconnectTimer.current = setTimeout(connect, delay);
  };

  const sendMessage = (msg: Record<string, unknown>) => {
    if (ws.current?.readyState === WebSocket.OPEN) {
      ws.current.send(JSON.stringify(msg));
    }
  };

  const requestRefresh = () => sendMessage({ type: "request_refresh" });
  const ping = () => sendMessage({ type: "ping" });

  useEffect(() => {
    isUnmounting.current = false;
    connect();

    return () => {
      isUnmounting.current = true;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      const socket = ws.current;
      ws.current = null;
      socket?.close();
    };
  }, []);

  return { sendMessage, requestRefresh, ping };
}
