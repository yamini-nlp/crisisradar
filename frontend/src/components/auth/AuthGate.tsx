"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "@/stores/auth";
import { LoginScreen } from "@/components/auth/LoginScreen";

export function AuthGate({ children }: { children: React.ReactNode }) {
  const hydrated = useAuthStore((s) => s.hydrated);
  const token = useAuthStore((s) => s.token);
  const hydrate = useAuthStore((s) => s.hydrate);
  const queryClient = useQueryClient();

  useEffect(() => {
    hydrate();
  }, [hydrate]);

  useEffect(() => {
    if (hydrated && !token) queryClient.clear();
  }, [hydrated, token, queryClient]);

  if (!hydrated) return null;
  if (!token) return <LoginScreen />;
  return <>{children}</>;
}
