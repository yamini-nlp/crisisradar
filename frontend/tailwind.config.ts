import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        "cr-void": "var(--cr-void)",
        "cr-deep": "var(--cr-deep)",
        "cr-surface": "var(--cr-surface)",
        "cr-elevated": "var(--cr-elevated)",
        "cr-accent": "var(--cr-accent)",
        "cr-critical": "var(--cr-critical)",
        "cr-high": "var(--cr-high)",
        "cr-medium": "var(--cr-medium)",
        "cr-low": "var(--cr-low)",
        "cr-minimal": "var(--cr-minimal)",
        "cr-text": "var(--cr-text)",
        "cr-muted": "var(--cr-text-muted)",
        "cr-dim": "var(--cr-text-dim)",
      },
      fontFamily: {
        syne: ["var(--font-syne)", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
      borderColor: {
        cr: "var(--cr-border)",
        "cr-bright": "var(--cr-border-bright)",
      },
      backgroundOpacity: {
        "8": "0.08",
      },
      animation: {
        "pulse-critical": "pulse-critical 2s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "radar-spin": "radar-spin 4s linear infinite",
        "fade-up": "fade-up 0.4s ease-out",
        shimmer: "shimmer 1.5s infinite",
      },
    },
  },
  plugins: [],
};

export default config;
