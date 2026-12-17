import { apiClient, parseTokenClaims } from "@/services/api";
import { useAuthStore } from "@/stores/auth";
import { useEventStore } from "@/stores";

jest.mock("axios", () => {
  const instance = {
    get: jest.fn(),
    post: jest.fn(),
    patch: jest.fn(),
    interceptors: { request: { use: jest.fn() }, response: { use: jest.fn() } },
    defaults: { headers: { common: {} } },
  };
  return { create: jest.fn(() => instance), ...instance };
});

const mockInstance = require("axios").create();

function makeToken(claims: Record<string, unknown>): string {
  const encode = (value: unknown) =>
    btoa(JSON.stringify(value)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${encode({ alg: "HS256", typ: "JWT" })}.${encode(claims)}.signature`;
}

const futureExp = () => Math.floor(Date.now() / 1000) + 3600;

beforeEach(() => {
  localStorage.clear();
  useAuthStore.setState({ hydrated: false, token: null, username: null, role: null });
  jest.clearAllMocks();
});

describe("parseTokenClaims", () => {
  it("decodes subject, role and expiry", () => {
    const claims = parseTokenClaims(makeToken({ sub: "alice", role: "analyst", exp: 123 }));
    expect(claims).toEqual({ sub: "alice", role: "analyst", exp: 123 });
  });

  it("returns null for malformed tokens", () => {
    expect(parseTokenClaims("not-a-token")).toBeNull();
    expect(parseTokenClaims(makeToken({ role: "x" }))).toBeNull();
  });
});

describe("useAuthStore", () => {
  it("hydrates a valid stored token", () => {
    apiClient.setToken(makeToken({ sub: "alice", role: "admin", exp: futureExp() }));
    useAuthStore.getState().hydrate();
    const state = useAuthStore.getState();
    expect(state.hydrated).toBe(true);
    expect(state.username).toBe("alice");
    expect(state.token).not.toBeNull();
  });

  it("discards an expired stored token", () => {
    apiClient.setToken(makeToken({ sub: "alice", role: "admin", exp: 1 }));
    useAuthStore.getState().hydrate();
    expect(useAuthStore.getState().token).toBeNull();
    expect(apiClient.getToken()).toBeNull();
  });

  it("stores the session after login", async () => {
    const token = makeToken({ sub: "alice", role: "admin", exp: futureExp() });
    mockInstance.post.mockResolvedValueOnce({
      data: { access_token: token, token_type: "bearer", expires_in: 3600, username: "alice", role: "admin" },
    });
    await useAuthStore.getState().login("alice", "pw");
    expect(mockInstance.post).toHaveBeenCalledWith("/auth/login", { username: "alice", password: "pw" });
    expect(apiClient.getToken()).toBe(token);
    expect(useAuthStore.getState().username).toBe("alice");
  });

  it("clears the session and cached data on logout", () => {
    apiClient.setToken("abc");
    useAuthStore.setState({ hydrated: true, token: "abc", username: "alice", role: "admin" });
    useEventStore.setState({ totalEvents: 5 });
    useAuthStore.getState().logout();
    expect(useAuthStore.getState().token).toBeNull();
    expect(apiClient.getToken()).toBeNull();
    expect(useEventStore.getState().totalEvents).toBe(0);
  });
});
