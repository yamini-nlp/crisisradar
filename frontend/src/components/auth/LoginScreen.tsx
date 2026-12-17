"use client";

import { useState } from "react";
import { Radio } from "lucide-react";
import { useAuthStore } from "@/stores/auth";

function describeError(err: unknown): string {
  const status = (err as { response?: { status?: number } })?.response?.status;
  if (status === 401) return "Invalid username or password";
  if (status === 429) return "Too many failed attempts. Try again shortly.";
  return "Unable to reach the server";
}

export function LoginScreen() {
  const login = useAuthStore((s) => s.login);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await login(username, password);
    } catch (err) {
      setError(describeError(err));
      setPassword("");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="h-screen flex items-center justify-center">
      <form onSubmit={handleSubmit} className="glass-panel-elevated rounded-md p-6 w-full max-w-sm space-y-4">
        <div className="flex items-center gap-2.5">
          <Radio className="w-5 h-5 text-cr-accent" />
          <span className="font-syne font-bold text-sm tracking-widest text-cr-text uppercase">
            Crisis<span className="text-cr-accent">Radar</span>
          </span>
        </div>

        <label className="block">
          <span className="text-[10px] font-mono text-cr-dim uppercase tracking-widest">Username</span>
          <input
            type="text"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
            className="mt-1 w-full bg-cr-surface border border-cr rounded-sm px-3 py-2 text-xs font-mono text-cr-text focus:outline-none focus:border-cr-accent/50"
          />
        </label>

        <label className="block">
          <span className="text-[10px] font-mono text-cr-dim uppercase tracking-widest">Password</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            className="mt-1 w-full bg-cr-surface border border-cr rounded-sm px-3 py-2 text-xs font-mono text-cr-text focus:outline-none focus:border-cr-accent/50"
          />
        </label>

        {error && (
          <p role="alert" className="text-xs font-mono text-cr-critical">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full px-3 py-2 rounded-sm bg-cr-accent/20 text-cr-accent border border-cr-accent/30 text-xs font-mono tracking-wider hover:bg-cr-accent/30 disabled:opacity-50"
        >
          {submitting ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </div>
  );
}
