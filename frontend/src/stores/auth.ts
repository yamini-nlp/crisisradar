import { create } from "zustand";
import { apiClient, parseTokenClaims } from "@/services/api";
import { useAlertStore, useEventStore, useWSStore } from "@/stores";

interface AuthStore {
  hydrated: boolean;
  token: string | null;
  username: string | null;
  role: string | null;

  hydrate: () => void;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

export const useAuthStore = create<AuthStore>()((set) => ({
  hydrated: false,
  token: null,
  username: null,
  role: null,

  hydrate: () => {
    const token = apiClient.getToken();
    const claims = token ? parseTokenClaims(token) : null;
    if (token && claims && claims.exp * 1000 > Date.now()) {
      set({ hydrated: true, token, username: claims.sub, role: claims.role });
      return;
    }
    apiClient.clearToken();
    set({ hydrated: true, token: null, username: null, role: null });
  },

  login: async (username, password) => {
    const response = await apiClient.login(username, password);
    apiClient.setToken(response.access_token);
    set({
      hydrated: true,
      token: response.access_token,
      username: response.username,
      role: response.role,
    });
  },

  logout: () => {
    apiClient.clearToken();
    useEventStore.setState({ events: [], selectedEventId: null, totalEvents: 0 });
    useAlertStore.setState({ alerts: [], unreadCount: 0 });
    useWSStore.setState({ isConnected: false, lastHeartbeat: null, connectionCount: 0 });
    set({ token: null, username: null, role: null });
  },
}));

apiClient.setUnauthorizedHandler(() => useAuthStore.getState().logout());
