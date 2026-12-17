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
        "cr-void": "rgb(var(--cr-void-rgb) / <alpha-value>)",
        "cr-deep": "rgb(var(--cr-deep-rgb) / <alpha-value>)",
        "cr-surface": "rgb(var(--cr-surface-rgb) / <alpha-value>)",
        "cr-elevated": "rgb(var(--cr-elevated-rgb) / <alpha-value>)",
        "cr-accent": "rgb(var(--cr-accent-rgb) / <alpha-value>)",
        "cr-critical": "rgb(var(--cr-critical-rgb) / <alpha-value>)",
        "cr-high": "rgb(var(--cr-high-rgb) / <alpha-value>)",
        "cr-medium": "rgb(var(--cr-medium-rgb) / <alpha-value>)",
        "cr-low": "rgb(var(--cr-low-rgb) / <alpha-value>)",
        "cr-minimal": "rgb(var(--cr-minimal-rgb) / <alpha-value>)",
        "cr-text": "rgb(var(--cr-text-rgb) / <alpha-value>)",
        "cr-muted": "rgb(var(--cr-text-muted-rgb) / <alpha-value>)",
        "cr-dim": "rgb(var(--cr-text-dim-rgb) / <alpha-value>)",
        "cr-border": "var(--cr-border)",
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
