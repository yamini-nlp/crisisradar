"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { useState } from "react";
import { Toaster } from "react-hot-toast";
import { AuthGate } from "@/components/auth/AuthGate";

const queryClientConfig = {
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 2,
      retryDelay: (attempt: number) => Math.min(1000 * 2 ** attempt, 10_000),
      refetchOnWindowFocus: false,
    },
    mutations: {
      retry: 1,
    },
  },
};

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(() => new QueryClient(queryClientConfig));

  return (
    <QueryClientProvider client={queryClient}>
      <AuthGate>{children}</AuthGate>
      <Toaster
        position="bottom-right"
        toastOptions={{
          duration: 4000,
          style: {
            background: "var(--cr-elevated)",
            color: "var(--cr-text)",
            border: "1px solid var(--cr-border-bright)",
            fontFamily: "var(--font-syne)",
            fontSize: "13px",
            borderRadius: "4px",
          },
          success: { iconTheme: { primary: "#22c55e", secondary: "var(--cr-elevated)" } },
          error: { iconTheme: { primary: "#ef4444", secondary: "var(--cr-elevated)" } },
        }}
      />
      {process.env.NODE_ENV === "development" && <ReactQueryDevtools initialIsOpen={false} />}
    </QueryClientProvider>
  );
}
